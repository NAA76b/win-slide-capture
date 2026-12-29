"""Keep the app quiet and light: no beeps, no mouse clicks, low CPU priority."""
from __future__ import annotations

import logging
import sys

log = logging.getLogger(__name__)

BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def lower_process_priority() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.kernel32.SetPriorityClass(handle, BELOW_NORMAL_PRIORITY_CLASS)
        log.info("Process priority set to below normal")
    except Exception:
        log.exception("Could not lower process priority")


def send_ctrl_v() -> None:
    """Paste with the keyboard only. Never clicks the mouse."""
    if sys.platform != "win32":
        return
    import ctypes

    KEYEVENTF_KEYUP = 0x0002
    VK_CONTROL = 0x11
    VK_V = 0x56
    user32 = ctypes.windll.user32
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_V, 0, 0, 0)
    user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
