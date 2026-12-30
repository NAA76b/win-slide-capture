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


def _page(color, label: str) -> Image.Image:
    from PIL import ImageDraw

    img = Image.new("RGB", (640, 360), color)
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 40, 600, 320), fill=(255, 255, 255))
    draw.rectangle((60, 70, 400, 140), fill=color)
    draw.text((80, 90), label, fill=(255, 255, 255))
    return img


def test_going_back_to_a_saved_slide_is_not_saved_again(tmp_path: Path):
    session = CaptureSession(tmp_path / "sess", keepalive=True, title="Demo")
    first = _page((20, 20, 20), "SLIDE ONE")
    second = _page((230, 230, 230), "SLIDE TWO")
    assert session.consider(first, None) == "saved-first"
    assert session.consider(second, second) == "saved-content-changed"
    assert session.consider(first, first) == "repeat"
    assert session.count == 2
    assert session.last_path is not None
    assert session.last_path.name == "002.png"
    session.last_saved_at = 0
    assert session.consider(first, None) == "repeat"
    assert session.count == 2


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
