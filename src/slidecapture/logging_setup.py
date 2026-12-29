"""Rotating file logs in %LOCALAPPDATA%\\SlideCapture\\logs."""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from slidecapture.paths import ensure_app_dirs, logs_dir

LOG_NAME = "slidecapture.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 5


def log_file() -> Path:
    return logs_dir() / LOG_NAME


def setup_logging(level: int = logging.INFO) -> Path:
    ensure_app_dirs()
    path = log_file()
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    # Windowed PyInstaller builds have no stdout; only attach a console handler when one exists.
    if sys.stderr is not None:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        root.addHandler(stream)
    logging.captureWarnings(True)
    return path


def read_log_tail(max_bytes: int = 16_384) -> str:
    path = log_file()
    if not path.exists():
        return ""
    try:
        data = path.read_bytes()
        if len(data) > max_bytes:
            data = data[-max_bytes:]
        return data.decode("utf-8", errors="replace")
    except Exception:
        return ""
