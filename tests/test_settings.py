from pathlib import Path

from slidecapture.settings import load_settings, save_settings


def test_settings_roundtrip(tmp_path: Path):
    path = tmp_path / "settings.json"
    data = load_settings(path)
    assert data["poll_seconds"] == 10.0
    assert data["auto_update"] is True
    data["keepalive"] = True
    data["window_title"] = "Zoom"
    data["capture_mode"] = "window"
    save_settings(data, path)
    loaded = load_settings(path)
    assert loaded["keepalive"] is True
    assert loaded["window_title"] == "Zoom"
    assert loaded["capture_mode"] == "window"
