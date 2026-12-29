"""Lightweight supervisor: restart the tray app if it crashes."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

from slidecapture.commands import smoke_mode
from slidecapture.instance import acquire_watchdog_lock
from slidecapture.paths import ensure_app_dirs, quit_flag_path, update_flag_path
from slidecapture.version import APP_NAME

log = logging.getLogger(__name__)

CLEAN_EXIT = 0
UPDATE_EXIT = 42
MAX_BACKOFF = 30.0
CRASH_WINDOW_S = 120.0
CRASH_LIMIT = 6


def app_command() -> list[str]:
    extra = [a for a in sys.argv[1:] if a not in {"--watchdog", "--app"}]
    if getattr(sys, "frozen", False):
        return [sys.executable, "--app", *extra]
    return [sys.executable, "-m", "slidecapture", "--app", *extra]


def _clear_flag(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def run_watchdog() -> int:
    ensure_app_dirs()
    try:
        from slidecapture.quiet import lower_process_priority

        lower_process_priority()
    except Exception:
        pass
    lock = acquire_watchdog_lock()
    if lock is None:
        log.info("Watchdog already running")
        if sys.platform == "win32" and not smoke_mode():
            try:
                import ctypes

                ctypes.windll.user32.MessageBoxW(
                    0,
                    "Slide Capture is already running. Look for the icon near the clock.",
                    APP_NAME,
                    0x0,
                )
            except Exception:
                pass
        return 0

    _clear_flag(quit_flag_path())
    crashes: list[float] = []
    backoff = 1.0
    log.info("%s watchdog starting", APP_NAME)

    while True:
        if update_flag_path().exists():
            log.info("Update in progress; watchdog exiting")
            return 0
        cmd = app_command()
        log.info("Launching app: %s", cmd)
        creationflags = 0
        if sys.platform == "win32":
            creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        proc = subprocess.Popen(cmd, close_fds=False, creationflags=creationflags)
        code = proc.wait()
        log.info("App exited with code %s", code)

        if quit_flag_path().exists() or code == CLEAN_EXIT:
            _clear_flag(quit_flag_path())
            log.info("Clean quit")
            return 0
        if code == UPDATE_EXIT or update_flag_path().exists():
            log.info("App exiting for update")
            return UPDATE_EXIT

        now = time.time()
        crashes = [t for t in crashes if now - t <= CRASH_WINDOW_S]
        crashes.append(now)
        if len(crashes) >= CRASH_LIMIT:
            log.error("App crashed %s times in %.0fs; watchdog giving up", len(crashes), CRASH_WINDOW_S)
            return 1
        log.warning("App crashed; restarting in %.0fs", backoff)
        time.sleep(backoff)
        backoff = min(MAX_BACKOFF, backoff * 2)
