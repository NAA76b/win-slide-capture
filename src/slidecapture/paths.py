"""Filesystem locations for settings, logs, crashes, and notes."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from slidecapture.store import package_family_name
from slidecapture.version import APP_ID


def _home() -> Path:
    return Path.home()


def local_app_data() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            family = package_family_name()
            if family:
                # Windows redirects AppData for Store apps. Use the real folder so Explorer can open it.
                return Path(base) / "Packages" / family / "LocalCache" / "Local" / APP_ID
            return Path(base) / APP_ID
    return _home() / ".local" / "share" / APP_ID


def documents_dir() -> Path:
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            CSIDL_PERSONAL = 5
            SHGFP_TYPE_CURRENT = 0
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_PERSONAL, None, SHGFP_TYPE_CURRENT, buf)
            if buf.value:
                return Path(buf.value)
        except Exception:
            pass
        userprofile = os.environ.get("USERPROFILE")
        if userprofile:
            return Path(userprofile) / "Documents"
    return _home() / "Documents"


def default_notes_dir() -> Path:
    return documents_dir() / APP_ID


def settings_path() -> Path:
    return local_app_data() / "settings.json"


def logs_dir() -> Path:
    return local_app_data() / "logs"


def crashes_dir() -> Path:
    return local_app_data() / "crashes"


def sessions_db_path() -> Path:
    return local_app_data() / "sessions.db"


def updates_dir() -> Path:
    return local_app_data() / "updates"


def lock_path() -> Path:
    return local_app_data() / "app.lock"


def watchdog_lock_path() -> Path:
    return local_app_data() / "watchdog.lock"


def quit_flag_path() -> Path:
    return local_app_data() / "clean_quit.flag"


def update_flag_path() -> Path:
    return local_app_data() / "update_in_progress.flag"


def ensure_app_dirs() -> None:
    for path in (local_app_data(), logs_dir(), crashes_dir(), updates_dir()):
        path.mkdir(parents=True, exist_ok=True)
