from slidecapture.commands import COMMANDS, commands_dir, smoke_mode
from slidecapture.updater import is_newer


def test_command_names():
    assert "start" in COMMANDS
    assert "crash" in COMMANDS
    assert commands_dir().name == "commands"


def test_smoke_mode_env(monkeypatch):
    monkeypatch.delenv("SLIDECAPTURE_SMOKE", raising=False)
    assert smoke_mode() is False
    monkeypatch.setenv("SLIDECAPTURE_SMOKE", "1")
    assert smoke_mode() is True


def test_newer_tag_probe():
    assert is_newer("v9.9.9", "0.1.0") is True
    assert is_newer("v0.1.0", "0.1.0") is False
