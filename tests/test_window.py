from slidecapture.window import ControlWindow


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
    window.root.update_idletasks()
    window.refresh()
    assert window.status_var.get() == "Ready"
    assert window.action_btn.cget("text") == "Start capturing"
    assert window.count_var.get() == "0"
    window.root.destroy()


def test_each_site_style_builds_the_ready_window(monkeypatch):
    from slidecapture.styles import STYLE_IDS

    monkeypatch.setattr("slidecapture.settings.save_settings", lambda settings: None)
    app = _FakeApp()
    window = ControlWindow(app, style="inspora")
    for style_id in STYLE_IDS:
        window.set_style(style_id)
        window.root.update_idletasks()
        window.refresh()
        assert window.style_id == style_id
        assert window.status_var.get() == "Ready"
        assert window.action_btn.cget("text") == "Start capturing"
        assert window.count_var.get() == "0"
    assert app.applied is False
    window.root.destroy()
