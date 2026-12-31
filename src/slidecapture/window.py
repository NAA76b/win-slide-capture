"""Main Slide Capture window, drawn as HTML in the Edge WebView."""
from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path
from typing import Callable

from slidecapture.flow_note import live_meeting
from slidecapture.styles import STYLE_IDS, STYLE_SIZES
from slidecapture.version import APP_NAME

log = logging.getLogger(__name__)


class _Text:
    def __init__(self, value: str = ""):
        self._value = value

    def get(self) -> str:
        return self._value

    def set(self, value: str) -> None:
        self._value = value


class _Action:
    def __init__(self):
        self.text = "Start capturing"

    def cget(self, key: str) -> str:
        if key == "text":
            return self.text
        raise KeyError(key)


class _Root:
    """Stand-in so tray code can ask whether the window is hidden."""

    def __init__(self, window: "ControlWindow"):
        self._window = window

    def state(self) -> str:
        return "normal" if self._window.visible else "withdrawn"


def web_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "slidecapture" / "web"
    return Path(__file__).resolve().parent / "web"


class Bridge:
    def __init__(self, window: "ControlWindow"):
        self._window = window

    def snapshot(self) -> dict:
        self._window.refresh()
        return self._window.snapshot()

    def toggle(self) -> dict:
        self._window.app.toggle_capture()
        self._window.refresh()
        return self._window.snapshot()

    def open_notes(self) -> None:
        self._window.app.open_notes()

    def set_style(self, style_id: str) -> dict:
        self._window.set_style(style_id)
        return self._window.snapshot()

    def sessions(self) -> list[dict]:
        index = getattr(self._window.app, "index", None)
        if index is None:
            return []
        return [
            {
                "id": record.id,
                "title": record.title,
                "started": record.started_at,
                "images": record.image_count,
            }
            for record in index.list()
        ]

    def open_session(self, session_id: int) -> None:
        index = getattr(self._window.app, "index", None)
        if index is None:
            return
        record = index.get(int(session_id))
        if record is None:
            return
        from slidecapture.ui import open_path

        open_path(Path(record.folder))

    def settings(self) -> dict:
        settings = self._window.app.settings
        return {
            "capture_mode": settings.get("capture_mode") or "monitor",
            "monitor": int(settings.get("monitor") or 1),
            "window_title": settings.get("window_title") or "",
            "poll_seconds": float(settings.get("poll_seconds") or 10),
            "paste_to_flow": bool(settings.get("paste_to_flow", True)),
            "keepalive": bool(settings.get("keepalive")),
        }

    def save_settings(self, payload: dict) -> dict:
        updated = dict(self._window.app.settings)
        try:
            poll_s = float(payload.get("poll_seconds") or updated.get("poll_seconds") or 10)
            monitor = int(payload.get("monitor") or updated.get("monitor") or 1)
        except (TypeError, ValueError):
            return self._window.snapshot()
        mode = payload.get("capture_mode") or "monitor"
        if mode not in ("monitor", "window"):
            mode = "monitor"
        updated.update(
            {
                "capture_mode": mode,
                "monitor": max(1, monitor),
                "window_title": str(payload.get("window_title") or "").strip(),
                "poll_seconds": max(2.0, poll_s),
                "paste_to_flow": bool(payload.get("paste_to_flow")),
                "keepalive": bool(payload.get("keepalive")),
            }
        )
        self._window.app.apply_settings(updated)
        self._window.refresh()
        return self._window.snapshot()


class ControlWindow:
    def __init__(self, app, style: str | None = None):
        self.app = app
        chosen = style or (app.settings or {}).get("ui_style") or "affectui"
        self.style_id = chosen if chosen in STYLE_IDS else "affectui"
        self.status_var = _Text("Ready")
        self.status_detail_var = _Text("Press Start when the share begins.")
        self.flow_var = _Text("Checking Wispr Flow…")
        self.target_var = _Text("Starts when you press Start")
        self.count_var = _Text("0")
        self.action_var = _Text("Waiting to start")
        self.action_btn = _Action()
        self.root = _Root(self)
        self.visible = True
        self.view = None
        self.api = Bridge(self)
        self.refresh()

    def snapshot(self) -> dict:
        flow = self.flow_var.get()
        target = self.target_var.get()
        return {
            "style": self.style_id,
            "status": self.status_var.get(),
            "detail": self.status_detail_var.get(),
            "flow": flow,
            "target": target,
            "count": self.count_var.get(),
            "action": self.action_var.get(),
            "actionLabel": self.action_btn.text,
            "flowShort": "On" if "is open" in flow else "Off",
            "targetShort": "Live" if target not in {"Starts when you press Start", "Looking for the meeting window"} else ("Seek" if target.startswith("Looking") else "Idle"),
        }

    def set_style(self, style_id: str) -> None:
        if style_id not in STYLE_IDS:
            return
        self.style_id = style_id
        settings = getattr(self.app, "settings", None)
        if isinstance(settings, dict):
            settings["ui_style"] = style_id
            if "hotkey" in settings:
                try:
                    from slidecapture.settings import save_settings

                    save_settings(settings)
                except Exception:
                    log.exception("Could not save the selected style")
        self.refresh()
        if self.view is not None:
            width, height = STYLE_SIZES[style_id]
            try:
                self.view.resize(width, height)
            except Exception:
                log.exception("Could not resize the style window")

    def call(self, fn: Callable) -> None:
        threading.Thread(target=self._run_call, args=(fn,), daemon=True).start()

    def _run_call(self, fn: Callable) -> None:
        try:
            fn()
        except Exception:
            log.exception("UI action failed")

    def hide(self) -> None:
        self.visible = False
        if self.view is not None:
            try:
                self.view.hide()
            except Exception:
                log.exception("Could not hide the Slide Capture window")

    def show(self) -> None:
        self.visible = True
        if self.view is not None:
            try:
                self.view.show()
                self.view.restore()
            except Exception:
                log.exception("Could not show the Slide Capture window")
        self.refresh()

    def close(self) -> None:
        if self.view is not None:
            try:
                self.view.destroy()
            except Exception:
                log.exception("Could not close the Slide Capture window")

    def refresh(self) -> None:
        capturing = bool(self.app.runner and self.app.runner.running.is_set())
        recovering = str(self.app.status).startswith("Recovering")
        if recovering:
            self.status_var.set(self.app.status)
            self.status_detail_var.set("Capture paused while Slide Capture recovers.")
        elif capturing:
            self.status_var.set("Capturing")
            self.status_detail_var.set("Watching the shared screen. A new slide is saved once.")
        else:
            self.status_var.set("Ready")
            self.status_detail_var.set("Press Start when the share begins.")

        self.action_btn.text = "Stop capturing" if capturing else "Start capturing"

        meeting = live_meeting()
        if meeting is None:
            flow = "No meeting note is recording. Slides still save to your notes folder."
        else:
            title = meeting[1].strip() or "Untitled meeting"
            if self.app.settings.get("paste_to_flow", True):
                flow = f'Note "{title}" is open. New slides paste there.'
            else:
                flow = f'Note "{title}" is open. Pasting is turned off in Settings.'
        self.flow_var.set(flow)

        if self.app.target is not None and capturing:
            target = self.app.target.label or "Meeting window"
        elif capturing:
            target = "Looking for the meeting window"
        else:
            target = "Starts when you press Start"
        self.target_var.set(target)

        count = self.app.session.count if self.app.session is not None else 0
        self.count_var.set(str(count))
        self.action_var.set(getattr(self.app, "last_action", "") or self.app.status)

    def run(self) -> None:
        import webview

        html = web_dir() / "index.html"
        log.info("Opening HTML window from %s", html)
        width, height = STYLE_SIZES[self.style_id]
        self.view = webview.create_window(
            APP_NAME,
            url=html.as_uri(),
            js_api=self.api,
            width=width,
            height=height,
            min_size=(420, 520),
            background_color="#FFFFFF",
        )

        def on_closing():
            self.hide()
            return False

        self.view.events.closing += on_closing
        webview.start(gui="edgechromium")
