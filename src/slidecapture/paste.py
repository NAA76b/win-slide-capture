"""Paste a saved slide into Notepad or Wispr Flow (My thoughts / Scratchpad)."""
from __future__ import annotations

import ctypes
import io
import logging
import sys
import time
from typing import Iterable

from PIL import Image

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

NOTEPAD_PROCESSES = ("notepad.exe",)
WISPR_PROCESS_MARKERS = ("wispr flow.exe", "wisprflow.exe", "wispr")
SKIP_PROCESS_MARKERS = ("wispr flow helper", "helper.exe")

WM_PASTE = 0x0302
MIN_NOTE_WIDTH = 240
MIN_NOTE_HEIGHT = 160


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


def is_note_window(
    title: str,
    process_name: str = "",
    extra_hints: Iterable[str] | None = None,
) -> bool:
    """True when this window is Notepad or a Wispr Flow note surface."""
    text = (title or "").strip().lower()
    proc = (process_name or "").strip().lower().replace("/", "\\")
    proc_base = proc.rsplit("\\", 1)[-1]
    if any(hint in text for hint in OWN_WINDOW_HINTS):
        return False
    if any(marker in proc_base for marker in SKIP_PROCESS_MARKERS) and "wispr" in proc_base:
        return False
    if proc_base in NOTEPAD_PROCESSES:
        return True
    if any(marker in proc_base for marker in WISPR_PROCESS_MARKERS):
        return True
    return is_note_target(title, extra_hints)


def _window_score(title: str, process_name: str, width: int, height: int, foreground: bool) -> int:
    text = (title or "").strip().lower()
    proc = (process_name or "").strip().lower()
    score = 0
    if foreground:
        score += 100
    if any(hint in text for hint in ("my thoughts", "scratchpad", "notepad")):
        score += 50
    if proc.endswith("notepad.exe"):
        score += 40
    if "wispr" in proc and "helper" not in proc:
        score += 20
    if width >= MIN_NOTE_WIDTH and height >= MIN_NOTE_HEIGHT:
        score += 10
    else:
        score -= 40
    return score


def _process_name(hwnd: int) -> str:
    if sys.platform != "win32":
        return ""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    pid = ctypes.c_ulong(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        size = ctypes.c_ulong(260)
        buf = ctypes.create_unicode_buffer(260)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _window_size(hwnd: int) -> tuple[int, int]:
    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rect = RECT()
    if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return 0, 0
    return max(0, rect.right - rect.left), max(0, rect.bottom - rect.top)


def list_candidate_windows() -> list[tuple[int, str, str, int, int]]:
    """Visible titled windows as (hwnd, title, process, width, height)."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    results: list[tuple[int, str, str, int, int]] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        process = _process_name(int(hwnd))
        width, height = _window_size(int(hwnd))
        if title or process:
            results.append((int(hwnd), title, process, width, height))
        return True

    user32.EnumWindows(cb, 0)
    return results


def find_note_window(extra_hints: Iterable[str] | None = None) -> tuple[int, str] | None:
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    foreground = int(user32.GetForegroundWindow() or 0)
    best: tuple[int, str, int] | None = None
    for hwnd, title, process, width, height in list_candidate_windows():
        if not is_note_window(title, process, extra_hints):
            continue
        if (width < MIN_NOTE_WIDTH or height < MIN_NOTE_HEIGHT) and not is_note_target(title, extra_hints):
            continue
        score = _window_score(title, process, width, height, hwnd == foreground)
        if best is None or score > best[2]:
            best = (hwnd, title or process, score)
    if best is None:
        return None
    return best[0], best[1]


def _clipboard_unicode() -> str | None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    CF_UNICODETEXT = 13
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


def _set_clipboard_unicode(text: str) -> None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    data = text.encode("utf-16-le") + b"\x00\x00"
    handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not handle:
        return
    locked = kernel32.GlobalLock(handle)
    ctypes.memmove(locked, data, len(data))
    kernel32.GlobalUnlock(handle)
    user32.EmptyClipboard()
    user32.SetClipboardData(CF_UNICODETEXT, handle)


def copy_image_to_clipboard(image: Image.Image) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Clipboard image paste is Windows-only")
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


def _notepad_edit(hwnd: int) -> int:
    user32 = ctypes.windll.user32
    found = ctypes.c_void_p(0)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(child, _lp):
        buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(child, buf, 64)
        name = buf.value.lower()
        if name in {"edit", "richeditd2dpt", "richedit50w", "richedit20w"}:
            found.value = child
            return False
        return True

    user32.EnumChildWindows(hwnd, cb, 0)
    return int(found.value or 0)


def _paste_into_notepad(hwnd: int) -> bool:
    edit = _notepad_edit(hwnd)
    if not edit:
        return False
    ctypes.windll.user32.SendMessageW(edit, WM_PASTE, 0, 0)
    return True


def _focus_window(hwnd: int) -> None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    previous = user32.GetForegroundWindow()
    prev_tid = user32.GetWindowThreadProcessId(previous, None) if previous else 0
    cur_tid = kernel32.GetCurrentThreadId()
    attached = False
    try:
        if prev_tid and prev_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(cur_tid, prev_tid, True))
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur_tid, prev_tid, False)


def paste_image_into_notes(image: Image.Image, extra_hints: Iterable[str] | None = None) -> str:
    """Copy the slide and paste it into an open note window. No mouse clicks."""
    if sys.platform != "win32":
        return "paste-skipped-not-windows"
    target = find_note_window(extra_hints)
    if target is None:
        log.info("No Notepad or Wispr Flow window open; slide saved only to the notes folder")
        return "paste-skipped-no-window"

    from slidecapture.quiet import send_ctrl_v

    hwnd, title = target
    user32 = ctypes.windll.user32
    previous = user32.GetForegroundWindow()
    saved_text = None
    opened = False
    try:
        if user32.OpenClipboard(None):
            opened = True
            saved_text = _clipboard_unicode()
            user32.CloseClipboard()
            opened = False
        copy_image_to_clipboard(image)
        process = _process_name(hwnd).lower()
        pasted = False
        if process.endswith("notepad.exe"):
            pasted = _paste_into_notepad(hwnd)
        if not pasted:
            _focus_window(hwnd)
            time.sleep(0.12)
            send_ctrl_v()
            time.sleep(0.12)
        log.info("Pasted slide into %s", title)
        return f"pasted:{title}"
    except Exception:
        log.exception("Could not paste slide into %s", title)
        return "paste-failed"
    finally:
        if previous and int(previous) != int(hwnd):
            try:
                _focus_window(int(previous))
            except Exception:
                pass
        if saved_text is not None:
            try:
                if user32.OpenClipboard(None):
                    opened = True
                    _set_clipboard_unicode(saved_text)
            except Exception:
                log.exception("Could not restore clipboard text")
            finally:
                if opened:
                    try:
                        user32.CloseClipboard()
                    except Exception:
                        pass
