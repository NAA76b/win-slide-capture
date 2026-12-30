"""Paste a captured slide into the open Wispr Flow meeting note."""
from __future__ import annotations

import ctypes
import io
import logging
import os
import sqlite3
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PIL import Image

log = logging.getLogger(__name__)

if sys.platform == "win32":
    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32
    _user32.OpenClipboard.argtypes = [wintypes.HWND]
    _user32.OpenClipboard.restype = wintypes.BOOL
    _user32.GetClipboardData.argtypes = [wintypes.UINT]
    _user32.GetClipboardData.restype = wintypes.HANDLE
    _user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    _user32.SetClipboardData.restype = wintypes.HANDLE
    _user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    _user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    _kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    _kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    _kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    _kernel32.GlobalLock.restype = ctypes.c_void_p
    _kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    _kernel32.GlobalUnlock.restype = wintypes.BOOL

CF_DIB = 8
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
KEYEVENTF_KEYUP = 0x0002
SW_MAXIMIZE = 3
INPUT_KEYBOARD = 1


def flow_db_path() -> Path | None:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    path = Path(appdata) / "Wispr Flow" / "flow.sqlite"
    return path if path.exists() else None


def _connect(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def live_meeting(path: Path | None = None) -> tuple[str, str] | None:
    """Return (meeting id, title) for the unfinished Flow meeting, if one is recording."""
    db = path or flow_db_path()
    if db is None or not db.exists():
        return None
    try:
        with _connect(db) as conn:
            row = conn.execute(
                """
                SELECT id, title FROM Meetings
                WHERE coalesce(isDeleted, 0) = 0
                  AND coalesce(finalized, 0) = 0
                  AND endedAt IS NULL
                ORDER BY modifiedAt DESC
                LIMIT 1
                """
            ).fetchone()
    except Exception:
        log.exception("Could not read the Wispr Flow meeting list")
        return None
    if row is None:
        return None
    return str(row["id"]), str(row["title"] or "")


def meeting_image_ids(meeting_id: str, path: Path | None = None) -> list[str]:
    db = path or flow_db_path()
    if db is None:
        return []
    try:
        with _connect(db) as conn:
            notes = conn.execute("SELECT notes FROM Meetings WHERE id = ?", (meeting_id,)).fetchone()
    except Exception:
        log.exception("Could not read Wispr Flow notes")
        return []
    text = (notes["notes"] if notes else "") or ""
    ids: list[str] = []
    for part in text.split("[img:"):
        if "]" not in part:
            continue
        token = part.split("]", 1)[0]
        image_id = token.split(":", 1)[0].strip()
        if image_id:
            ids.append(image_id)
    return ids


def find_flow_note_window(title: str = "") -> int | None:
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    found: list[tuple[int, str]] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        found.append((int(hwnd), buf.value.strip()))
        return True

    user32.EnumWindows(cb, 0)
    for hwnd, text in found:
        if text == "Meeting Recorder":
            return hwnd
    needle = title.strip().lower()
    if needle:
        for hwnd, text in found:
            if needle in text.lower() and "wispr" not in text.lower():
                return hwnd
    return None


def _clipboard_text() -> str | None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    if not user32.OpenClipboard(None):
        return None
    try:
        if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return None
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        locked = kernel32.GlobalLock(handle)
        if not locked:
            return None
        try:
            return ctypes.wstring_at(locked)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _set_clipboard_text(text: str) -> None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    data = text.encode("utf-16-le") + b"\x00\x00"
    if not user32.OpenClipboard(None):
        return
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        locked = kernel32.GlobalLock(handle)
        ctypes.memmove(locked, data, len(data))
        kernel32.GlobalUnlock(handle)
        user32.SetClipboardData(CF_UNICODETEXT, handle)
    finally:
        user32.CloseClipboard()


def set_clipboard_image(image: Image.Image) -> None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "BMP")
    dib = buf.getvalue()[14:]
    if not user32.OpenClipboard(None):
        raise OSError("OpenClipboard failed")
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(dib))
        locked = kernel32.GlobalLock(handle)
        ctypes.memmove(locked, dib, len(dib))
        kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(CF_DIB, handle):
            raise OSError("SetClipboardData failed")
    finally:
        user32.CloseClipboard()


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("ki", _KEYBDINPUT), ("padding", ctypes.c_ubyte * 8)]


def _send_vk(vk: int, up: bool = False) -> None:
    inp = _INPUT()
    inp.type = INPUT_KEYBOARD
    inp.ki.wVk = vk
    inp.ki.dwFlags = KEYEVENTF_KEYUP if up else 0
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def _chord(modifier: int, vk: int) -> None:
    _send_vk(modifier)
    _send_vk(vk)
    _send_vk(vk, True)
    _send_vk(modifier, True)


def _click(x: int, y: int) -> None:
    user32 = ctypes.windll.user32
    user32.SetCursorPos(x, y)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)


def _force_foreground(hwnd: int) -> bool:
    """Bring Flow forward even when another window currently owns the keyboard."""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    if user32.GetForegroundWindow() == hwnd:
        return True
    # A synthetic Alt tap lets a background process take the foreground.
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, KEYEVENTF_KEYUP, 0)
    user32.ShowWindow(hwnd, SW_MAXIMIZE)
    user32.SetForegroundWindow(hwnd)
    if user32.GetForegroundWindow() == hwnd:
        return True
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None)
    target_tid = user32.GetWindowThreadProcessId(hwnd, None)
    cur = kernel32.GetCurrentThreadId()
    user32.AttachThreadInput(cur, fg_tid, True)
    user32.AttachThreadInput(cur, target_tid, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(cur, fg_tid, False)
    user32.AttachThreadInput(cur, target_tid, False)
    return user32.GetForegroundWindow() == hwnd


def _paste_once(hwnd: int) -> None:
    user32 = ctypes.windll.user32
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width = max(1, rect.right - rect.left)
    height = max(1, rect.bottom - rect.top)
    # Click the note body, then move the caret to the end so the slide lands after existing notes.
    _click(rect.left + width // 2, rect.top + int(height * 0.78))
    time.sleep(0.2)
    _chord(0x11, 0x23)  # Ctrl+End
    time.sleep(0.15)
    _chord(0x11, 0x56)  # Ctrl+V


def paste_image_into_flow_note(image: Image.Image) -> bool:
    """Paste image into the open Flow meeting note. Returns True when the note gained an image."""
    if sys.platform != "win32":
        return False
    meeting = live_meeting()
    if meeting is None:
        log.info("No live Wispr Flow meeting; slide was not pasted")
        return False
    meeting_id, title = meeting
    hwnd = find_flow_note_window(title)
    if hwnd is None:
        log.warning("Wispr Flow meeting note is not open; slide was not pasted")
        return False

    before = meeting_image_ids(meeting_id)
    previous_text = _clipboard_text()
    user32 = ctypes.windll.user32
    previous_fg = user32.GetForegroundWindow()
    try:
        set_clipboard_image(image)
        if not _force_foreground(hwnd):
            log.warning("Could not focus the Wispr Flow note window")
        time.sleep(0.4)
        for attempt in range(2):
            set_clipboard_image(image)
            _force_foreground(hwnd)
            time.sleep(0.25)
            _paste_once(hwnd)
            deadline = time.time() + 4.0
            while time.time() < deadline:
                after = meeting_image_ids(meeting_id)
                if len(after) > len(before):
                    log.info("Pasted slide into Wispr Flow note %s", title or meeting_id)
                    return True
                time.sleep(0.25)
            log.warning("Wispr Flow paste attempt %s did not add an image", attempt + 1)
        return False
    except Exception:
        log.exception("Could not paste slide into Wispr Flow")
        return False
    finally:
        if previous_text is not None:
            try:
                _set_clipboard_text(previous_text)
            except Exception:
                log.exception("Could not restore clipboard text")
        if previous_fg:
            try:
                user32.SetForegroundWindow(previous_fg)
            except Exception:
                pass
