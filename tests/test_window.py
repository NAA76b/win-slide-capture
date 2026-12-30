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

    def toggle_capture(self):
        self.started = not self.started

    def open_notes(self):
        return None

    def apply_settings(self, updated):
        self.settings = updated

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
