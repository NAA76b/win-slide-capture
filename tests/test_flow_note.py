import sqlite3
from pathlib import Path

from slidecapture.flow_note import live_meeting, meeting_image_ids


def _db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE Meetings (
            id TEXT PRIMARY KEY,
            title TEXT,
            modifiedAt TEXT,
            isDeleted INTEGER,
            finalized INTEGER,
            endedAt INTEGER,
            notes TEXT
        )
        """
    )
    conn.execute(
        "INSERT INTO Meetings VALUES (?, ?, ?, 0, 1, 10, ?)",
        ("old", "Yesterday", "2026-12-28", ""),
    )
    conn.execute(
        "INSERT INTO Meetings VALUES (?, ?, ?, 0, 0, NULL, ?)",
        (
            "live",
            "testtttt",
            "2026-12-29",
            "[img:aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa:1024x768]\n"
            "[img:bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb:800x450]\n",
        ),
    )
    conn.commit()
    conn.close()


def test_live_meeting_picks_the_open_note(tmp_path: Path):
    path = tmp_path / "flow.sqlite"
    _db(path)
    assert live_meeting(path) == ("live", "testtttt")
    assert meeting_image_ids("live", path) == [
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
    ]


def test_live_meeting_missing_db(tmp_path: Path):
    assert live_meeting(tmp_path / "missing.sqlite") is None
