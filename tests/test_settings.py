from pathlib import Path

from slidecapture.settings import load_settings, save_settings


def test_settings_roundtrip(tmp_path: Path):
    path = tmp_path / "settings.json"
    data = load_settings(path)
    assert data["poll_seconds"] == 10.0
    assert data["auto_update"] is True
    assert data["paste_into_notes"] is True
    assert data["change_detection"] is True
    assert data["follow_wispr_flow"] is True
    data["keepalive"] = True
    data["window_title"] = "Zoom"
    data["capture_mode"] = "window"
    save_settings(data, path)
    loaded = load_settings(path)
    assert loaded["keepalive"] is True
    assert loaded["window_title"] == "Zoom"
    assert loaded["capture_mode"] == "window"


def test_settings_reads_utf8_bom(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_bytes(b'\xef\xbb\xbf{\n  "window_title": "BomNotes",\n  "capture_mode": "window"\n}\n')
    loaded = load_settings(path)
    assert loaded["window_title"] == "BomNotes"
    assert loaded["capture_mode"] == "window"
