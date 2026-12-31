"""JSON settings stored under %LOCALAPPDATA%\\SlideCapture."""
from __future__ import annotations

import json
import logging
from copy import deepcopy
from pathlib import Path
from typing import Any

from slidecapture.paths import default_notes_dir, ensure_app_dirs, settings_path
from slidecapture.store import is_store_build

log = logging.getLogger(__name__)

DEFAULTS: dict[str, Any] = {
    "monitor": 1,
    "window_title": "",
    "capture_mode": "monitor",  # "monitor" or "window"
    "keepalive": False,
    "poll_seconds": 10.0,
    "auto_update": True,
    "start_with_windows": False,
    "notes_dir": "",
    "hotkey": "<ctrl>+<alt>+s",
    "last_update_check": 0.0,
    "first_run_done": False,
    "paste_to_flow": True,
    "ui_style": "affectui",
}


def notes_dir_from(settings: dict[str, Any]) -> Path:
    raw = (settings.get("notes_dir") or "").strip()
    return Path(raw) if raw else default_notes_dir()


def load_settings(path: Path | None = None) -> dict[str, Any]:
    ensure_app_dirs()
    target = path or settings_path()
    data = deepcopy(DEFAULTS)
    if is_store_build():
        # Reading another app's note and pasting into it is opt-in for Store users.
        data["paste_to_flow"] = False
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                data.update({k: loaded[k] for k in loaded if k in DEFAULTS})
        except Exception:
            log.exception("Could not read settings from %s; using defaults", target)
    data["poll_seconds"] = float(data.get("poll_seconds") or 10.0)
    data["monitor"] = int(data.get("monitor") or 1)
    data["keepalive"] = bool(data.get("keepalive"))
    data["auto_update"] = bool(data.get("auto_update"))
    data["start_with_windows"] = bool(data.get("start_with_windows"))
    data["paste_to_flow"] = bool(data.get("paste_to_flow", True))
    if data.get("capture_mode") not in ("monitor", "window"):
        data["capture_mode"] = "monitor"
    if data.get("ui_style") not in {
        "inspora",
        "affectui",
        "horizonx",
        "landdding",
        "bencho",
        "sixtyfps",
        "boardui",
        "transitions",
    }:
        data["ui_style"] = "affectui"
    return data


def save_settings(settings: dict[str, Any], path: Path | None = None) -> None:
    ensure_app_dirs()
    target = path or settings_path()
    payload = deepcopy(DEFAULTS)
    payload.update({k: settings[k] for k in settings if k in DEFAULTS})
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)
