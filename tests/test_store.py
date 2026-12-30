import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging"))

import build_msix
from slidecapture import autostart, paths, settings, store

NS = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"


def test_normal_build_is_not_a_store_build():
    assert store.is_store_build() is False


def test_store_version_is_accepted_and_keeps_increasing():
    versions = ["0.1.0", "0.2.0", "0.10.3", "1.0.0", "1.2"]
    mapped = [tuple(map(int, build_msix.store_version(v).split("."))) for v in versions]
    assert mapped[0] == (1, 1, 0, 0)
    assert mapped == sorted(mapped)
    assert all(v[0] >= 1 and v[3] == 0 for v in mapped)


def test_manifest_escapes_and_carries_identity():
    root = ET.fromstring(build_msix.render_manifest(("A.B", "CN=X & Y", "X & Y"), "0.1.0").encode())
    identity = root.find(f"{NS}Identity")
    assert identity.attrib["Publisher"] == "CN=X & Y"
    assert identity.attrib["Version"] == "1.1.0.0"


def test_partial_identity_is_refused(monkeypatch):
    monkeypatch.setenv("STORE_IDENTITY_NAME", "A.B")
    monkeypatch.delenv("STORE_PUBLISHER", raising=False)
    monkeypatch.delenv("STORE_PUBLISHER_DISPLAY_NAME", raising=False)
    with pytest.raises(SystemExit):
        build_msix.identity_from_env()


def test_stage_writes_every_file_the_manifest_names(tmp_path):
    exe = tmp_path / "SlideCapture.exe"
    exe.write_bytes(b"MZ")
    out = tmp_path / "msix"
    build_msix.stage(exe, out, build_msix.TEST_IDENTITY)
    manifest = (out / "AppxManifest.xml").read_text(encoding="utf-8")
    for name in build_msix.LOGOS:
        assert (out / "Assets" / name).exists()
        assert name in manifest


def test_store_settings_leave_flow_paste_off_until_chosen(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "is_store_build", lambda: True)
    path = tmp_path / "settings.json"
    data = settings.load_settings(path)
    assert data["paste_to_flow"] is False
    data["paste_to_flow"] = True
    settings.save_settings(data, path)
    assert settings.load_settings(path)["paste_to_flow"] is True


def test_store_paths_use_the_real_package_folder(monkeypatch):
    monkeypatch.setattr(paths.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", "base")
    monkeypatch.setattr(paths, "package_family_name", lambda: "Fam_123")
    assert paths.local_app_data() == Path("base/Packages/Fam_123/LocalCache/Local/SlideCapture")
    monkeypatch.setattr(paths, "package_family_name", lambda: None)
    assert paths.local_app_data() == Path("base/SlideCapture")
