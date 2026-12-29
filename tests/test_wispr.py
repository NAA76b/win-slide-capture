import sqlite3
import time
from pathlib import Path

from slidecapture.wispr import notetaker_status


def _make_db(path: Path, rows: list[tuple]) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE Meetings (
            id TEXT PRIMARY KEY,
            title TEXT,
            createdAt TEXT,
            finalized INTEGER,
            endedAt TEXT,
            isDeleted INTEGER
        )
        """
    )
    conn.executemany(
        "INSERT INTO Meetings (id, title, createdAt, finalized, endedAt, isDeleted) VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


def test_active_meeting_starts_follow(tmp_path: Path):
    db = tmp_path / "flow.sqlite"
    _make_db(
        db,
        [
            ("old", "Yesterday", "2026-12-28", 1, "2026-12-28T18:00:00", 0),
            ("live", "Weekly standup", "2026-12-29", 0, None, 0),
        ],
    )
    status = notetaker_status(db_path=db, meetings_dir=tmp_path / "meetings", wispr_running=True)
    assert status.active is True
    assert status.meeting_id == "live"
    assert status.title == "Weekly standup"


def test_finished_meeting_is_not_active(tmp_path: Path):
    db = tmp_path / "flow.sqlite"
    _make_db(db, [("done", "Done", "2026-12-29", 1, "2026-12-29T18:00:00", 0)])
    status = notetaker_status(db_path=db, meetings_dir=tmp_path / "meetings", wispr_running=True)
    assert status.active is False


def test_wispr_not_running_is_inactive(tmp_path: Path):
    db = tmp_path / "flow.sqlite"
    _make_db(db, [("live", "Call", "2026-12-29", 0, None, 0)])
    status = notetaker_status(db_path=db, meetings_dir=tmp_path / "meetings", wispr_running=False)
    assert status.active is False
    assert status.reason == "wispr-not-running"


def test_fresh_live_transcript_fallback(tmp_path: Path):
    meetings = tmp_path / "meetings" / "abc123"
    meetings.mkdir(parents=True)
    live = meetings / "live.ndjson"
    live.write_text("{}\n", encoding="utf-8")
    now = time.time()
    status = notetaker_status(
        db_path=tmp_path / "missing.sqlite",
        meetings_dir=tmp_path / "meetings",
        wispr_running=True,
    )
    assert status.active is True
    assert status.meeting_id == "abc123"
    assert live.stat().st_mtime <= now + 1
