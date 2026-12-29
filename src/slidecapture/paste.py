"""Paste a saved slide into Notepad or Wispr Flow (My thoughts / Scratchpad)."""
from __future__ import annotations

import io
import logging
import sys
import time
from typing import Iterable

from PIL import Image

from slidecapture.capture import list_windows
from slidecapture.quiet import send_ctrl_v

log = logging.getLogger(__name__)

# Window-title fragments for the note apps the owner actually uses.
NOTE_TARGET_HINTS = (
    "notepad",
    "wispr",
    "wispr flow",
    "my thoughts",
    "scratchpad",
    "flow notepad",
)

OWN_WINDOW_HINTS = (
    "slide capture",
    "slidecapturesmokeslide",
)


def is_note_target(title: str, extra_hints: Iterable[str] | None = None) -> bool:
    text = (title or "").strip().lower()
    if not text:
        return False
    if any(hint in text for hint in OWN_WINDOW_HINTS):
        return False
    hints = list(NOTE_TARGET_HINTS)
    if extra_hints:
        hints.extend(h.strip().lower() for h in extra_hints if h and h.strip())
    return any(hint in text for hint in hints)


def find_note_window(extra_hints: Iterable[str] | None = None) -> tuple[int, str] | None:
    for hwnd, title in list_windows():
        if is_note_target(title, extra_hints):
            return hwnd, title
    return None


def copy_image_to_clipboard(image: Image.Image) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Clipboard image paste is Windows-only")
    import ctypes

    CF_DIB = 8
    GMEM_MOVEABLE = 0x0002
    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32

    buf = io.BytesIO()
    image.convert("RGB").save(buf, "BMP")
    dib = buf.getvalue()[14:]  # strip the 14-byte BITMAPFILEHEADER

    if not user32.OpenClipboard(None):
        raise RuntimeError("Could not open the clipboard")
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(dib))
        if not handle:
            raise RuntimeError("GlobalAlloc failed")
        locked = kernel32.GlobalLock(handle)
        ctypes.memmove(locked, dib, len(dib))
        kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(CF_DIB, handle):
            raise RuntimeError("SetClipboardData failed")
    finally:
        user32.CloseClipboard()


def paste_image_into_notes(image: Image.Image, extra_hints: Iterable[str] | None = None) -> str:
    """Copy the slide and paste it into an open note window. No mouse clicks."""
    if sys.platform != "win32":
        return "paste-skipped-not-windows"
    target = find_note_window(extra_hints)
    if target is None:
        log.info("No Notepad or Wispr Flow window open; slide saved only to the notes folder")
        return "paste-skipped-no-window"

    import ctypes

    hwnd, title = target
    user32 = ctypes.windll.user32
    previous = user32.GetForegroundWindow()
    try:
        copy_image_to_clipboard(image)
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.15)
        send_ctrl_v()
        time.sleep(0.1)
        log.info("Pasted slide into %s", title)
        return f"pasted:{title}"
    except Exception:
        log.exception("Could not paste slide into %s", title)
        return "paste-failed"
    finally:
        if previous:
            try:
                user32.SetForegroundWindow(previous)
            except Exception:
                pass
