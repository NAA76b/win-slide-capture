"""Screen and window capture helpers. Window capture uses the window rectangle via mss."""
from __future__ import annotations

import ctypes
import logging
import sys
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


def grab_window(hwnd: int) -> Image.Image | None:
    """Capture a window rectangle with mss. Occluding windows can appear on top."""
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

    def __init__(self, mode: str, monitor: int, window_title: str):
        self.mode = mode if mode in ("monitor", "window") else "monitor"
        self.monitor = max(1, int(monitor or 1))
        self.window_title = (window_title or "").strip()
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
        self.mode = "monitor" if not self.window_title else self.mode
        self.hwnd = None
        self.label = f"monitor {self.monitor}"
        log.info("Capture target %s", self.label)
        return self.label

    def grab(self) -> Image.Image | None:
        if self.mode == "window" and self.window_title:
            if self.hwnd is None or not window_exists(self.hwnd):
                hits = find_window(self.window_title)
                if not hits:
                    log.warning("Window %r is gone", self.window_title)
                    return None
                self.hwnd, title = hits[0]
                self.label = f"window: {title}"
                log.info("Reattached to %s (hwnd %s)", self.label, self.hwnd)
            return grab_window(self.hwnd)
        try:
            return grab_monitor(self.monitor)
        except Exception:
            log.exception("Monitor %s grab failed; trying primary", self.monitor)
            self.monitor = 1
            return grab_monitor(1)
