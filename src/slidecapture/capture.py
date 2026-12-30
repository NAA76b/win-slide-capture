"""Screen and window capture helpers. Window capture prefers PrintWindow, then the window rectangle."""
from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes
from typing import Callable

from PIL import Image

log = logging.getLogger(__name__)

Grabber = Callable[[], Image.Image | None]


def list_monitors() -> list[tuple[int, dict]]:
    import mss

    with mss.mss() as sct:
        # index 0 is the virtual desktop; 1..n are monitors
        return list(enumerate(sct.monitors))


def grab_monitor(index: int) -> Image.Image:
    import mss

    with mss.mss() as sct:
        monitors = sct.monitors
        if index < 1 or index >= len(monitors):
            index = 1 if len(monitors) > 1 else 0
        mon = monitors[index]
        raw = sct.grab(mon)
        return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


def _win_windows() -> list[tuple[int, str]]:
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    results: list[tuple[int, str]] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if title:
            results.append((int(hwnd), title))
        return True

    user32.EnumWindows(cb, 0)
    return results


def list_windows() -> list[tuple[int, str]]:
    return _win_windows()


def find_window(substr: str) -> list[tuple[int, str]]:
    needle = substr.lower()
    return [(h, t) for h, t in _win_windows() if needle in t.lower()]


def window_exists(hwnd: int) -> bool:
    if sys.platform != "win32":
        return False
    return bool(ctypes.windll.user32.IsWindow(hwnd))


MEETING_HINTS = (
    "microsoft teams",
    "zoom meeting",
    "zoom webinar",
    "google meet",
    "meet -",
)
MEETING_SKIP = ("meeting recorder", "wispr flow", "slide capture")


def find_meeting_window() -> tuple[int, str] | None:
    """Largest visible Teams, Zoom, or Meet window. Flow's own recorder is ignored."""
    best: tuple[int, str, int] | None = None
    user32 = ctypes.windll.user32
    for hwnd, title in _win_windows():
        low = title.lower()
        if any(skip in low for skip in MEETING_SKIP):
            continue
        if not any(hint in low for hint in MEETING_HINTS):
            continue
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            continue
        area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
        if area < 200 * 200:
            continue
        if best is None or area > best[2]:
            best = (hwnd, title, area)
    if best is None:
        return None
    return best[0], best[1]


def grab_window_print(hwnd: int) -> Image.Image | None:
    """Capture a window even when another window covers it."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    if not user32.IsWindow(hwnd):
        return None
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w < 8 or h < 8:
        return None

    hwnd_dc = user32.GetWindowDC(hwnd)
    if not hwnd_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(hwnd_dc)
    bmp = gdi32.CreateCompatibleBitmap(hwnd_dc, w, h)
    old = gdi32.SelectObject(mem_dc, bmp)
    try:
        ok = user32.PrintWindow(hwnd, mem_dc, 2)  # PW_RENDERFULLCONTENT
        if not ok:
            return None

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        buf = (ctypes.c_char * (w * h * 4))()
        got = gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
        if not got:
            return None
        img = Image.frombuffer("RGB", (w, h), bytes(buf), "raw", "BGRX", 0, 1)
        extrema = img.convert("L").getextrema()
        if extrema[1] <= 8:
            return None
        return img.copy()
    finally:
        gdi32.SelectObject(mem_dc, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(hwnd, hwnd_dc)


def grab_window(hwnd: int) -> Image.Image | None:
    """Capture a window. Prefer PrintWindow so a covering window is not photographed."""
    printed = grab_window_print(hwnd)
    if printed is not None:
        return printed
    if sys.platform != "win32":
        raise RuntimeError("Window capture is Windows-only")
    user32 = ctypes.windll.user32
    if not user32.IsWindow(hwnd):
        return None

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rect = RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w < 8 or h < 8:
        return None
    import mss

    with mss.mss() as sct:
        raw = sct.grab({"left": rect.left, "top": rect.top, "width": w, "height": h})
        return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


class CaptureTarget:
    """Resolves a monitor or window and recovers if the target disappears."""

    def __init__(self, mode: str, monitor: int, window_title: str, prefer_meeting: bool = False):
        self.mode = mode if mode in ("monitor", "window") else "monitor"
        self.monitor = max(1, int(monitor or 1))
        self.window_title = (window_title or "").strip()
        self.prefer_meeting = bool(prefer_meeting)
        self.hwnd: int | None = None
        self.label = ""
        self.resolve()

    def resolve(self) -> str:
        if self.mode == "window" and self.window_title:
            hits = find_window(self.window_title)
            if hits:
                self.hwnd, title = hits[0]
                self.label = f"window: {title}"
                log.info("Capture target %s (hwnd %s)", self.label, self.hwnd)
                return self.label
            log.warning("No window title contains %r; falling back to monitor %s", self.window_title, self.monitor)
        self.hwnd = None
        if self.prefer_meeting and not (self.mode == "window" and self.window_title):
            meeting = find_meeting_window()
            if meeting:
                self.hwnd, title = meeting
                self.label = f"meeting: {title}"
                log.info("Capture target %s (hwnd %s)", self.label, self.hwnd)
                return self.label
        self.label = f"monitor {self.monitor}"
        log.info("Capture target %s", self.label)
        return self.label

    def grab(self) -> Image.Image | None:
        explicit_window = self.mode == "window" and bool(self.window_title)
        if explicit_window:
            if self.hwnd is None or not window_exists(self.hwnd):
                hits = find_window(self.window_title)
                if not hits:
                    log.warning("Window %r is gone; capturing the monitor until it returns", self.window_title)
                    return grab_monitor(self.monitor)
                self.hwnd, title = hits[0]
                self.label = f"window: {title}"
                log.info("Reattached to %s (hwnd %s)", self.label, self.hwnd)
            return grab_window(self.hwnd)
        if self.prefer_meeting:
            meeting = find_meeting_window()
            if meeting:
                hwnd, title = meeting
                if self.hwnd != hwnd:
                    self.hwnd = hwnd
                    self.label = f"meeting: {title}"
                    log.info("Capture target %s (hwnd %s)", self.label, self.hwnd)
                img = grab_window(hwnd)
                if img is not None:
                    return img
            elif self.hwnd is not None:
                self.hwnd = None
                self.label = f"monitor {self.monitor}"
        try:
            return grab_monitor(self.monitor)
        except Exception:
            log.exception("Monitor %s grab failed; trying primary", self.monitor)
            self.monitor = 1
            return grab_monitor(1)
