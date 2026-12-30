"""Optional Start with Windows via the current-user Run key."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from slidecapture.store import is_store_build
from slidecapture.version import APP_ID

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _exe_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable)}"'
    return f'"{sys.executable}" -m slidecapture'


def set_start_with_windows(enabled: bool) -> None:
    if sys.platform != "win32":
        log.info("Start with Windows is only applied on Windows (enabled=%s)", enabled)
        return
    if is_store_build():
        log.info("Start with Windows is managed in Windows Settings for the Store version")
        return
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_ID, 0, winreg.REG_SZ, _exe_command())
            log.info("Enabled start with Windows")
        else:
            try:
                winreg.DeleteValue(key, APP_ID)
            except FileNotFoundError:
                pass
            log.info("Disabled start with Windows")


def is_start_with_windows() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_ID)
            return True
    except FileNotFoundError:
        return False
