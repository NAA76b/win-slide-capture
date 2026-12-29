"""Detect when Wispr Flow Notetaker is actively recording on this PC.

Reads the local Wispr Flow database read-only. Does not copy notes, audio,
or transcripts. Dictation alone does not count as note capture.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

LIVE_FRESH_S = 120.0


@dataclass(frozen=True)
class WisprNoteStatus:
    active: bool
    meeting_id: str = ""
    title: str = ""
    reason: str = ""


def wispr_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / "Wispr Flow"
    return Path.home() / "Library" / "Application Support" / "Wispr Flow"


def wispr_db_path() -> Path:
    return wispr_data_dir() / "flow.sqlite"


def wispr_meetings_dir() -> Path:
    return wispr_data_dir() / "meetings"


def wispr_flow_running() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        kernel32 = ctypes.windll.kernel32
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == -1:
            return False
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            if not kernel32.Process32FirstW(snap, ctypes.byref(entry)):
                return False
            while True:
                name = (entry.szExeFile or "").lower()
                if name == "wispr flow.exe":
                    return True
                if not kernel32.Process32NextW(snap, ctypes.byref(entry)):
                    break
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        log.exception("Could not check whether Wispr Flow is running")
    return False


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    except sqlite3.Error:
        return set()
    return {str(row[1]) for row in rows}


def _active_meeting_from_db(db_path: Path) -> WisprNoteStatus | None:
    if not db_path.is_file():
        return None
    try:
        uri = db_path.resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(uri, uri=True, timeout=2) as conn:
            conn.row_factory = sqlite3.Row
            cols = _table_columns(conn, "Meetings")
            if not cols or "id" not in cols:
                return None
            where = ["1=1"]
            if "isDeleted" in cols:
                where.append("isDeleted=0")
            if "finalized" in cols:
                where.append("finalized=0")
            if "endedAt" in cols:
                where.append("endedAt IS NULL")
            title_sql = "title" if "title" in cols else "''"
            created_sql = "createdAt" if "createdAt" in cols else "id"
            sql = (
                f"SELECT id, {title_sql} AS title FROM Meetings "
                f"WHERE {' AND '.join(where)} ORDER BY {created_sql} DESC LIMIT 1"
            )
            row = conn.execute(sql).fetchone()
    except sqlite3.Error:
        log.exception("Could not read Wispr Flow meeting state")
        return None
    if row is None:
        return WisprNoteStatus(False, reason="no-active-meeting")
    title = str(row["title"] or "").strip()
    return WisprNoteStatus(True, meeting_id=str(row["id"]), title=title, reason="active-meeting")


def _fresh_live_transcript(meetings_dir: Path, now: float | None = None) -> WisprNoteStatus | None:
    if not meetings_dir.is_dir():
        return None
    cutoff = (now or time.time()) - LIVE_FRESH_S
    newest: tuple[float, Path] | None = None
    try:
        for live in meetings_dir.glob("*/live.ndjson"):
            try:
                mtime = live.stat().st_mtime
            except OSError:
                continue
            if mtime < cutoff:
                continue
            if newest is None or mtime > newest[0]:
                newest = (mtime, live)
    except OSError:
        return None
    if newest is None:
        return None
    meeting_id = newest[1].parent.name
    return WisprNoteStatus(True, meeting_id=meeting_id, title="", reason="live-transcript")


def notetaker_status(
    db_path: Path | None = None,
    meetings_dir: Path | None = None,
    wispr_running: bool | None = None,
) -> WisprNoteStatus:
    """Return whether Wispr Flow Notetaker is recording right now."""
    running = wispr_flow_running() if wispr_running is None else bool(wispr_running)
    if not running and (wispr_running is False or sys.platform == "win32"):
        return WisprNoteStatus(False, reason="wispr-not-running")

    db = db_path or wispr_db_path()
    meetings = meetings_dir or wispr_meetings_dir()
    from_db = _active_meeting_from_db(db)
    if from_db is not None:
        return from_db

    live = _fresh_live_transcript(meetings)
    if live is not None and running:
        return live
    return WisprNoteStatus(False, reason="wispr-unavailable")
