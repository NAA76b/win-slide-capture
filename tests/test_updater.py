"""Updater version comparison, asset picking, and checksum parsing."""
from slidecapture.updater import (
    is_newer,
    parse_checksums,
    parse_version,
    pick_checksums_asset,
    pick_installer_asset,
    release_from_payload,
)


def test_parse_version_strips_v_prefix():
    assert parse_version("v0.1.0") == (0, 1, 0)
    assert parse_version("0.1.0") == (0, 1, 0)
    assert parse_version("v1.2") == (1, 2, 0)


def test_is_newer_semver_order():
    assert is_newer("0.2.0", "0.1.0") is True
    assert is_newer("v0.1.10", "0.1.9") is True
    assert is_newer("0.1.0", "0.1.0") is False
    assert is_newer("0.1.0", "0.2.0") is False
    assert is_newer("v1.0.0", "v0.9.9") is True


def test_pick_installer_and_checksums():
    assets = [
        {"name": "SlideCapture.exe", "browser_download_url": "https://example/exe"},
        {"name": "SlideCapture-Setup-v0.2.0.exe", "browser_download_url": "https://example/setup"},
        {"name": "SHA256SUMS.txt", "browser_download_url": "https://example/sums"},
    ]
    installer = pick_installer_asset(assets)
    checksums = pick_checksums_asset(assets)
    assert installer is not None
    assert installer["name"].startswith("SlideCapture-Setup")
    assert checksums is not None
    assert checksums["name"] == "SHA256SUMS.txt"


def test_parse_checksums():
    text = """
# comment
aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa  SlideCapture.exe
bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb *SlideCapture-Setup-v0.1.0.exe
"""
    mapping = parse_checksums(text)
    assert mapping["slidecapture.exe"].startswith("aaa")
    assert mapping["slidecapture-setup-v0.1.0.exe"].startswith("bbb")


def test_release_from_payload_requires_installer():
    payload = {
        "tag_name": "v0.2.0",
        "html_url": "https://github.com/NAA76b/win-slide-capture/releases/tag/v0.2.0",
        "assets": [
            {"name": "SlideCapture-Setup-v0.2.0.exe", "browser_download_url": "https://example/setup"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example/sums"},
        ],
    }
    info = release_from_payload(payload)
    assert info is not None
    assert info.tag == "v0.2.0"
    assert info.installer_name.endswith(".exe")
    assert info.checksums_url.endswith("/sums")
