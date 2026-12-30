"""Lay out the Microsoft Store package and run MakeAppx on it.

The three identity values come from Partner Center > Product identity, after the app name is reserved.
Without them the package uses a test identity: good for checking the build, not for uploading.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from slidecapture.version import APP_NAME, __version__  # noqa: E402

TEST_IDENTITY = ("NAA76b.SlideCapture.Test", "CN=SlideCaptureTest", "NAA76b")
LOGOS = {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}


def store_version(version: str) -> str:
    """The Store rejects a first number of 0 and keeps the fourth, so 0.1.0 becomes 1.1.0.0."""
    parts = [int(part) for part in version.split(".")]
    if len(parts) > 3:
        raise ValueError(f"expected up to three numbers: {version!r}")
    while len(parts) < 3:
        parts.append(0)
    return f"{parts[0] + 1}.{parts[1]}.{parts[2]}.0"


def identity_from_env() -> tuple[str, str, str]:
    values = tuple(
        os.environ.get(key, "").strip()
        for key in ("STORE_IDENTITY_NAME", "STORE_PUBLISHER", "STORE_PUBLISHER_DISPLAY_NAME")
    )
    if all(values):
        return values  # type: ignore[return-value]
    if any(values):
        raise SystemExit("Set all three STORE_ identity values, or none of them.")
    return TEST_IDENTITY


def render_manifest(identity: tuple[str, str, str], version: str = __version__) -> str:
    name, publisher, display = (escape(value, {'"': "&quot;"}) for value in identity)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Package
  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap desktop rescap">
  <Identity Name="{name}" Publisher="{publisher}" Version="{store_version(version)}" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>{APP_NAME}</DisplayName>
    <PublisherDisplayName>{display}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
  </Resources>
  <Applications>
    <Application Id="SlideCapture" Executable="SlideCapture.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements
        DisplayName="{APP_NAME}"
        Description="Saves each new slide while someone shares their screen"
        BackgroundColor="transparent"
        Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png" />
      <Extensions>
        <desktop:Extension Category="windows.startupTask" Executable="SlideCapture.exe" EntryPoint="Windows.FullTrustApplication">
          <desktop:StartupTask TaskId="SlideCaptureStartup" Enabled="false" DisplayName="{APP_NAME}" />
        </desktop:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def stage(exe: Path, folder: Path, identity: tuple[str, str, str]) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    (folder / "Assets").mkdir(parents=True)
    shutil.copy2(exe, folder / "SlideCapture.exe")
    (folder / "AppxManifest.xml").write_text(render_manifest(identity), encoding="utf-8")
    with Image.open(ROOT / "assets" / "icon.png") as icon:
        for filename, size in LOGOS.items():
            icon.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS).save(folder / "Assets" / filename)


def find_makeappx() -> Path:
    kits = Path(os.environ.get("ProgramFiles(x86)", "")) / "Windows Kits" / "10" / "bin"
    found = sorted(kits.glob("*/x64/makeappx.exe"))
    if found:
        return found[-1]
    on_path = shutil.which("makeappx")
    if on_path:
        return Path(on_path)
    raise SystemExit("makeappx.exe was not found. Install the Windows SDK or the MSIX Toolkit.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "dist" / "SlideCapture.exe")
    args = parser.parse_args()
    if not args.exe.exists():
        raise SystemExit(f"Build the app first: {args.exe} is missing")
    identity = identity_from_env()
    folder = ROOT / "build" / "msix"
    stage(args.exe, folder, identity)
    suffix = "-TEST" if identity == TEST_IDENTITY else ""
    target = ROOT / "dist" / f"SlideCapture-Store-{store_version(__version__)}{suffix}.msix"
    subprocess.run([str(find_makeappx()), "pack", "/o", "/d", str(folder), "/p", str(target)], check=True)
    print(f"Built {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
