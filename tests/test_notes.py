"""Session folders, markdown notes, and the SQLite index."""
from pathlib import Path

from PIL import Image

from slidecapture.notes import CaptureSession, SessionIndex, sanitize_title, unique_session_dir


def test_sanitize_title():
    assert sanitize_title("Weekly sync!") == "Weekly sync"
    assert sanitize_title("???") == "Capture"


def test_unique_session_dir(tmp_path: Path):
    first = unique_session_dir(tmp_path, "Demo")
    first.mkdir()
    second = unique_session_dir(tmp_path, "Demo")
    assert first.name == "Demo"
    assert second.name == "Demo (2)"


def test_capture_session_writes_png_and_note(tmp_path: Path):
    session = CaptureSession(tmp_path / "sess", keepalive=False, title="Demo")
    img = Image.new("RGB", (320, 180), (40, 80, 160))
    status = session.consider(img, None)
    assert status == "saved-first"
    assert (tmp_path / "sess" / "slides" / "001.png").exists()
    note = (tmp_path / "sess" / "note.md").read_text(encoding="utf-8")
    assert "Demo" in note
    assert "slides/001.png" in note


def test_session_index_rename_and_delete(tmp_path: Path):
    db = tmp_path / "sessions.db"
    index = SessionIndex(db)
    folder = tmp_path / "notes" / "Alpha"
    folder.mkdir(parents=True)
    (folder / "note.md").write_text("hi", encoding="utf-8")
    sid = index.add("Alpha", folder, "2026-12-29 10:00:00")
    rec = index.rename(sid, "Beta meeting")
    assert rec is not None
    assert rec.title == "Beta meeting"
    assert Path(rec.folder).exists()
    listed = index.list()
    assert len(listed) == 1
    index.delete(sid, remove_files=True)
    assert index.list() == []
    assert not Path(rec.folder).exists()
