"""Check GitHub Releases, verify SHA256, and run the installer silently."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from slidecapture.paths import ensure_app_dirs, update_flag_path, updates_dir
from slidecapture.version import RELEASES_API, __version__

log = logging.getLogger(__name__)

USER_AGENT = f"SlideCapture/{__version__}"
UPDATE_EXIT = 42
VERSION_RE = re.compile(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", re.IGNORECASE)
INSTALLER_RE = re.compile(r"setup.*\.exe$", re.IGNORECASE)
CHECKSUM_NAMES = ("sha256sums.txt", "checksums.txt", "sha256.txt")


@dataclass(frozen=True)
class ReleaseInfo:
    tag: str
    version: tuple[int, int, int]
    installer_name: str
    installer_url: str
    checksums_url: str | None
    html_url: str


def parse_version(value: str) -> tuple[int, int, int]:
    text = (value or "").strip()
    match = VERSION_RE.search(text)
    if not match:
        raise ValueError(f"not a version: {value!r}")
    major = int(match.group(1))
    minor = int(match.group(2) or 0)
    patch = int(match.group(3) or 0)
    return major, minor, patch


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def parse_checksums(text: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest, name = parts[0].lower(), parts[-1].lstrip("*")
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            mapping[Path(name).name.lower()] = digest
    return mapping


def pick_installer_asset(assets: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    named = list(assets)
    for asset in named:
        name = str(asset.get("name") or "")
        if INSTALLER_RE.search(name):
            return asset
    for asset in named:
        name = str(asset.get("name") or "").lower()
        if name.endswith(".exe") and "setup" in name:
            return asset
    return None


def pick_checksums_asset(assets: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    for asset in assets:
        name = str(asset.get("name") or "").lower()
        if name in CHECKSUM_NAMES or name.endswith("sha256sums.txt"):
            return asset
    return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _request(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_latest_release(api_url: str = RELEASES_API) -> dict[str, Any]:
    raw = _request(api_url)
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("unexpected releases payload")
    return data


def release_from_payload(payload: dict[str, Any]) -> ReleaseInfo | None:
    tag = str(payload.get("tag_name") or "")
    if not tag:
        return None
    assets = payload.get("assets") or []
    installer = pick_installer_asset(assets)
    if installer is None:
        return None
    checksums = pick_checksums_asset(assets)
    return ReleaseInfo(
        tag=tag,
        version=parse_version(tag),
        installer_name=str(installer.get("name")),
        installer_url=str(installer.get("browser_download_url")),
        checksums_url=str(checksums.get("browser_download_url")) if checksums else None,
        html_url=str(payload.get("html_url") or ""),
    )


def check_for_update(current: str = __version__) -> ReleaseInfo | None:
    payload = fetch_latest_release()
    info = release_from_payload(payload)
    if info is None:
        log.info("No installer asset on latest release")
        return None
    if not is_newer(info.tag, current):
        log.info("Already up to date (%s)", current)
        return None
    log.info("Update available: %s -> %s", current, info.tag)
    return info


def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)
    return dest


def download_and_verify(info: ReleaseInfo) -> Path:
    if not info.checksums_url:
        raise RuntimeError("Release is missing SHA256 checksums; refusing to install")
    ensure_app_dirs()
    folder = updates_dir()
    installer_path = folder / info.installer_name
    checksums_path = folder / "SHA256SUMS.txt"
    download_file(info.checksums_url, checksums_path)
    mapping = parse_checksums(checksums_path.read_text(encoding="utf-8", errors="replace"))
    expected = mapping.get(info.installer_name.lower())
    if not expected:
        raise RuntimeError(f"No SHA256 for {info.installer_name} in checksums file")
    download_file(info.installer_url, installer_path)
    actual = sha256_file(installer_path)
    if actual.lower() != expected.lower():
        installer_path.unlink(missing_ok=True)
        raise RuntimeError("Installer SHA256 mismatch; download discarded")
    log.info("Verified %s sha256=%s", installer_path.name, actual)
    return installer_path


def launch_silent_installer(installer: Path) -> None:
    """Start the installer detached. Caller should exit so files can be replaced."""
    ensure_app_dirs()
    update_flag_path().write_text("1", encoding="utf-8")
    args = [
        str(installer),
        "/VERYSILENT",
        "/NORESTART",
        "/SUPPRESSMSGBOXES",
        "/CLOSEAPPLICATIONS",
        "/RESTARTAPPLICATIONS",
    ]
    log.info("Launching installer: %s", installer)
    if sys.platform == "win32":
        subprocess.Popen(args, close_fds=True)
    else:
        raise RuntimeError("Silent installer is Windows-only")


def current_executable() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable)
    return Path(sys.argv[0]).resolve()
