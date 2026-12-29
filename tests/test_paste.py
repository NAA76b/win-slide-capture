from PIL import Image

from slidecapture.notes import CaptureSession
from slidecapture.paste import is_note_target, is_note_window
from slidecapture.settings import load_settings


def test_note_targets():
    assert is_note_target("Untitled - Notepad") is True
    assert is_note_target("Wispr Flow") is True
    assert is_note_target("My thoughts") is True
    assert is_note_target("Scratchpad") is True
    assert is_note_target("Slide Capture") is False
    assert is_note_target("Zoom Meeting") is False
    assert is_note_target("Weekly notes", extra_hints=["weekly notes"]) is True


def test_note_windows_match_process_names():
    assert is_note_window("Untitled - Notepad", r"C:\Windows\System32\notepad.exe") is True
    assert is_note_window("Weekly standup", r"C:\Users\me\AppData\Local\WisprFlow\app-1.6\Wispr Flow.exe") is True
    assert is_note_window("Wispr Flow Helper", r"C:\Users\me\AppData\Local\WisprFlow\Wispr Flow Helper.exe") is False
    assert is_note_window("Zoom Meeting", r"C:\Program Files\Zoom\bin\Zoom.exe") is False
    assert is_note_window("Slide Capture", r"C:\Users\me\AppData\Local\Programs\SlideCapture\SlideCapture.exe") is False


def test_change_detection_can_be_turned_off(tmp_path):
    session = CaptureSession(tmp_path / "sess", keepalive=False, change_detection=False)
    first = Image.new("RGB", (320, 180), (40, 80, 160))
    second = Image.new("RGB", (320, 180), (40, 80, 160))
    assert session.consider(first, None) == "saved-first"
    assert session.consider(second, None) == "saved-every-poll"
    assert session.count == 2


def test_quiet_defaults(tmp_path):
    data = load_settings(tmp_path / "settings.json")
    assert data["change_detection"] is True
    assert data["paste_into_notes"] is True
    assert data["quiet_notifications"] is True
    assert data["poll_seconds"] >= 10
    assert data["start_with_windows"] is False
    assert data["follow_wispr_flow"] is True
