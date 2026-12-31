from pathlib import Path

from slidecapture.styles import STYLE_IDS
from slidecapture.window import ControlWindow, web_dir


class _FakeApp:
    def __init__(self):
        self.status = "Paused"
        self.last_action = "Waiting to start"
        self.settings = {"paste_to_flow": True}
        self.session = None
        self.runner = None
        self.target = None
        self.index = None
        self.started = False
        self.applied = False

    def toggle_capture(self):
        self.started = not self.started

    def open_notes(self):
        return None

    def apply_settings(self, updated):
        self.settings = updated
        self.applied = True

    def quit(self, update=False):
        return None


def test_control_window_shows_ready_state():
    app = _FakeApp()
    window = ControlWindow(app)
    window.refresh()
    assert window.status_var.get() == "Ready"
    assert window.action_btn.cget("text") == "Start capturing"
    assert window.count_var.get() == "0"


def test_each_site_style_builds_the_ready_window(monkeypatch):
    monkeypatch.setattr("slidecapture.settings.save_settings", lambda settings: None)
    app = _FakeApp()
    window = ControlWindow(app, style="inspora")
    for style_id in STYLE_IDS:
        window.set_style(style_id)
        window.refresh()
        assert window.style_id == style_id
        assert window.status_var.get() == "Ready"
        assert window.action_btn.cget("text") == "Start capturing"
        assert window.count_var.get() == "0"
        assert window.snapshot()["style"] == style_id
    assert app.applied is False


def test_each_style_has_its_own_html_layout():
    html = (web_dir() / "index.html").read_text(encoding="utf-8")
    css = (web_dir() / "app.css").read_text(encoding="utf-8")
    markers = {
        "inspora": "inspora-grid",
        "affectui": "affect-hero",
        "horizonx": "horizon-bar",
        "landdding": "land-gallery",
        "bencho": "bencho-cards",
        "sixtyfps": "fps-word",
        "boardui": "board-shell",
        "transitions": "trans-prompt",
    }
    for style_id in STYLE_IDS:
        assert f'data-style="{style_id}"' in html
        assert markers[style_id] in html
        assert f'body[data-style="{style_id}"]' in css
    js = (web_dir() / "app.js").read_text(encoding="utf-8")
    assert Path(web_dir() / "app.js").is_file()
    assert "innerHTML" not in js
    assert "windowTitle.value" in js
    assert "Content-Security-Policy" in html
