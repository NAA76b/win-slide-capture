"""Session folders, Markdown notes, and a SQLite index of capture sessions."""
from __future__ import annotations

import logging
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image

from slidecapture.diff import compare, fingerprint, is_blank, same_slide
from slidecapture.paths import ensure_app_dirs, sessions_db_path

log = logging.getLogger(__name__)

KEEPALIVE_S = 30.0
_SAFE = re.compile(r"[^\w\s.-]+", re.UNICODE)


def now_local() -> datetime:
    return datetime.now().astimezone()


def sanitize_title(title: str) -> str:
    cleaned = _SAFE.sub("", title).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:80] or "Capture"


def default_session_title(when: datetime | None = None) -> str:
    stamp = (when or now_local()).strftime("%Y-%m-%d %H-%M")
    return f"{stamp} Capture"


def unique_session_dir(root: Path, title: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    base = sanitize_title(title)
    candidate = root / base
    n = 2
    while candidate.exists():
        candidate = root / f"{base} ({n})"
        n += 1
    return candidate


@dataclass
class SessionRecord:
    id: int
    title: str
    folder: str
    started_at: str
    ended_at: str | None
    image_count: int


class SessionIndex:
    def __init__(self, db_path: Path | None = None):
        ensure_app_dirs()
        self.db_path = db_path or sessions_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    folder TEXT NOT NULL UNIQUE,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    image_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def add(self, title: str, folder: Path, started_at: str) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO sessions (title, folder, started_at, image_count) VALUES (?, ?, ?, 0)",
                (title, str(folder), started_at),
            )
            return int(cur.lastrowid)

    def update_count(self, session_id: int, image_count: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE sessions SET image_count = ? WHERE id = ?", (image_count, session_id))

    def finish(self, session_id: int, ended_at: str, image_count: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET ended_at = ?, image_count = ? WHERE id = ?",
                (ended_at, image_count, session_id),
            )

    def rename(self, session_id: int, new_title: str) -> SessionRecord | None:
        rec = self.get(session_id)
        if rec is None:
            return None
        title = sanitize_title(new_title)
        old = Path(rec.folder)
        new_folder = old
        if old.exists():
            dest = unique_session_dir(old.parent, title)
            if dest != old:
                old.rename(dest)
                new_folder = dest
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET title = ?, folder = ? WHERE id = ?",
                (title, str(new_folder), session_id),
            )
        return self.get(session_id)

    def delete(self, session_id: int, remove_files: bool = True) -> None:
        rec = self.get(session_id)
        if rec is None:
            return
        if remove_files:
            folder = Path(rec.folder)
            if folder.exists():
                shutil.rmtree(folder, ignore_errors=True)
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def get(self, session_id: int) -> SessionRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return _row_to_record(row) if row else None

    def list(self, limit: int = 200) -> list[SessionRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY started_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [_row_to_record(r) for r in rows]


def _row_to_record(row: sqlite3.Row) -> SessionRecord:
    return SessionRecord(
        id=int(row["id"]),
        title=str(row["title"]),
        folder=str(row["folder"]),
        started_at=str(row["started_at"]),
        ended_at=row["ended_at"],
        image_count=int(row["image_count"]),
    )


class CaptureSession:
    """One meeting/capture run: PNGs plus note.md, using Granola-style diffing."""

    def __init__(self, out_dir: Path, keepalive: bool, title: str | None = None):
        self.out_dir = out_dir
        self.slides = out_dir / "slides"
        self.note = out_dir / "note.md"
        self.keepalive = keepalive
        self.title = title or out_dir.name
        self.slides.mkdir(parents=True, exist_ok=True)
        if not self.note.exists():
            stamp = now_local().strftime("%Y-%m-%d %H:%M:%S %Z")
            self.note.write_text(f"# {self.title}\n\nStarted {stamp}\n\n", encoding="utf-8")
        self.prev_fp = None
        self.prev_size = None
        self.last_saved_at = 0.0
        self.count = 0
        self.first = True
        self.saved_fps: list[tuple[object, tuple[int, int]]] = []
        self.last_path: Path | None = None

    def _remember(self, fp, size: tuple[int, int]) -> None:
        self.prev_fp = fp
        self.prev_size = size

    def _already_saved(self, fp, size: tuple[int, int]) -> bool:
        return any(same_slide(saved_fp, fp, saved_size, size) for saved_fp, saved_size in self.saved_fps)

    def consider(self, image: Image.Image, motion_image: Image.Image | None) -> str:
        fp = fingerprint(image)
        if is_blank(fp):
            return "blank"
        t = time.time()
        if self.prev_fp is None:
            self._save(image, "first", fp)
            self._remember(fp, image.size)
            return "saved-first"

        motion_fp = fingerprint(motion_image) if motion_image is not None else None
        result = compare(self.prev_fp, fp, motion_fp, self.prev_size, image.size)
        if result.changed:
            if self._already_saved(fp, image.size):
                self._remember(fp, image.size)
                return "repeat"
            self._save(image, result.reason, fp)
            self._remember(fp, image.size)
            return "saved-" + result.reason

        if self.keepalive and (t - self.last_saved_at) >= KEEPALIVE_S:
            if self._already_saved(fp, image.size):
                self._remember(fp, image.size)
                return "repeat"
            self._save(image, "keepalive", fp)
            self._remember(fp, image.size)
            return "saved-keepalive"

        # Advance the baseline on unchanged polls so slow drift does not accumulate.
        # Content changes are judged against the immediately previous poll (10s cadence).
        self._remember(fp, image.size)
        return result.reason

    def _save(self, image: Image.Image, reason: str, fp=None) -> None:
        self.count += 1
        name = f"{self.count:03d}.png"
        path = self.slides / name
        image.save(path, "PNG")
        self.last_path = path
        if fp is None:
            fp = fingerprint(image)
        self.saved_fps.append((fp, image.size))
        stamp = now_local().strftime("%H:%M:%S")
        line = f"- **{stamp}** ({reason}) ![](slides/{name})\n"
        with self.note.open("a", encoding="utf-8") as f:
            f.write(line)
        self.last_saved_at = time.time()
        log.info("saved %s (%s)", path, reason)

    def finish(self) -> None:
        stamp = now_local().strftime("%Y-%m-%d %H:%M:%S %Z")
        with self.note.open("a", encoding="utf-8") as f:
            f.write(f"\nStopped {stamp}. {self.count} image(s).\n")
