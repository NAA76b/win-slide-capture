"""Hidden file-based test hooks under %LOCALAPPDATA%\\SlideCapture\\commands.

Used by the Windows smoke test so capture, crash, and quit can be triggered
without clicking the tray or relying on a global hotkey.
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

from slidecapture.crash import write_crash_report
from slidecapture.paths import ensure_app_dirs, local_app_data

log = logging.getLogger(__name__)

COMMANDS = ("start", "stop", "crash", "quit")


def commands_dir() -> Path:
    return local_app_data() / "commands"


def ensure_commands_dir() -> Path:
    ensure_app_dirs()
    path = commands_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def smoke_mode() -> bool:
    return os.environ.get("SLIDECAPTURE_SMOKE", "").strip() in {"1", "true", "yes"}


class CommandWatcher:
    def __init__(self, app):
        self.app = app
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, name="commands", daemon=True)

    def start(self) -> None:
        ensure_commands_dir()
        self.thread.start()

    def shutdown(self) -> None:
        self.stop.set()

    def _loop(self) -> None:
        folder = ensure_commands_dir()
        while not self.stop.wait(0.3):
            for name in COMMANDS:
                path = folder / name
                if not path.exists():
                    continue
                try:
                    path.unlink()
                except OSError:
                    continue
                log.info("Test command: %s", name)
                try:
                    self._dispatch(name)
                except Exception:
                    log.exception("Test command %s failed", name)

    def _dispatch(self, name: str) -> None:
        if name == "start":
            self.app.start_capture()
        elif name == "stop":
            self.app.stop_from_user()
        elif name == "quit":
            self.app.quit(False)
        elif name == "crash":
            try:
                raise RuntimeError("Forced smoke-test crash")
            except RuntimeError:
                import sys

                write_crash_report(*sys.exc_info(), kind="smoke-crash", extra="Forced by test hook")
            os._exit(1)
