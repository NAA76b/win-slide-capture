# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: one-file windowed SlideCapture.exe."""
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src"
ICON = ROOT / "assets" / "icon.ico"
VERSION_INFO = ROOT / "packaging" / "file_version_info.txt"
MANIFEST = ROOT / "packaging" / "slidecapture.manifest"

sys.path.insert(0, str(ROOT / "packaging"))
from write_version_info import write as write_version_info

write_version_info(VERSION_INFO)

a = Analysis(
    [str(ROOT / "run_slidecapture.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[(str(SRC / "slidecapture" / "web"), "slidecapture/web")],
    hiddenimports=[
        "pystray._win32",
        "pynput.keyboard._win32",
        "pynput.mouse._win32",
        "PIL._tkinter_finder",
        "numpy",
        "mss",
        "sqlite3",
        "webview",
        "webview.platforms.edgechromium",
        "clr",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SlideCapture",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON) if ICON.exists() else None,
    version=str(VERSION_INFO),
    manifest=str(MANIFEST),
)
