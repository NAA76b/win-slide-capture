"""Write the Windows version resource PyInstaller embeds in SlideCapture.exe."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from slidecapture.version import APP_NAME, __version__  # noqa: E402

PUBLISHER = "NAA76b"
COPYRIGHT = "Copyright (c) 2026 NAA76b"


def version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = [int(part) for part in version.split(".")]
    while len(parts) < 3:
        parts.append(0)
    return parts[0], parts[1], parts[2], 0


def render(version: str = __version__) -> str:
    major, minor, patch, build = version_tuple(version)
    dotted = f"{major}.{minor}.{patch}.{build}"
    return f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({major}, {minor}, {patch}, {build}),
    prodvers=({major}, {minor}, {patch}, {build}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        '040904B0',
        [StringStruct('CompanyName', '{PUBLISHER}'),
        StringStruct('FileDescription', '{APP_NAME}'),
        StringStruct('FileVersion', '{dotted}'),
        StringStruct('InternalName', 'SlideCapture'),
        StringStruct('LegalCopyright', '{COPYRIGHT}'),
        StringStruct('OriginalFilename', 'SlideCapture.exe'),
        StringStruct('ProductName', '{APP_NAME}'),
        StringStruct('ProductVersion', '{dotted}')])
      ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def write(path: Path | None = None, version: str = __version__) -> Path:
    target = path or (ROOT / "packaging" / "file_version_info.txt")
    target.write_text(render(version), encoding="utf-8")
    return target


if __name__ == "__main__":
    print(write())
