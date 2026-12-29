# Slide Capture

**[Download the latest installer here](https://github.com/NAA76b/win-slide-capture/releases/latest)**

Windows 10/11 tray app that saves screenshots when a shared screen changes, and writes them into a Markdown note. Modeled on Granola's snapshot loop, for your own PC.

## Install (easiest)

1. Open the download link above.
2. Download `SlideCapture-Setup-v….exe`.
3. Double-click it. You do **not** need administrator rights.
4. Leave "Start Slide Capture" checked, then Finish.

If Windows SmartScreen says "Windows protected your PC", click **More info**, then **Run anyway**. The app is new and not code-signed yet.

The installer adds a Start Menu shortcut, an optional "start with Windows" checkbox, and an uninstaller in Settings → Apps.

## Use it

- The app lives in the tray (near the clock).
- Press **Ctrl+Alt+S** to start or stop capturing. The tray menu also has **Start**, **Stop**, and **Quit**.
- Default capture is the primary monitor. Use **Choose monitor or window…** if you want a Zoom / Meet / Teams window.
- Each start creates a folder under `Documents\SlideCapture\` with PNG slides and `note.md`.
- Tray **Open notes** opens that folder. **Sessions…** lets you open, rename, or delete past captures.

It does **not** detect "someone is sharing" by itself. Start it when the share begins.

## What it does

- Polls every **10 seconds**.
- Compares frames on a **320×176 luma grid**, 8×8 blocks. A block counts as changed if its mean difference is over 16.
- If something changed, waits **1 second** and samples again. Blocks that moved between those two samples are treated as motion (cursor, presenter video) and ignored.
- Skips blank/black frames.
- Optional **30 second** keep-alive save of an unchanged frame (Settings).

## Logs, crashes, updates

- Logs: `%LOCALAPPDATA%\SlideCapture\logs` (tray **Open logs**).
- Crash reports: `%LOCALAPPDATA%\SlideCapture\crashes`.
- **Report a problem** opens a GitHub issue draft. Nothing is uploaded automatically.
- The app checks GitHub Releases on startup and once a day, verifies SHA256, and can install updates silently. Turn this off in Settings.

## Limits

- Window capture uses the window rectangle. A window sitting on top of the meeting can be included.
- No automatic share detection, no transcript, no AI keep/skip.
- Hotkeys can fail if another app owns Ctrl+Alt+S.

## Developers

```bat
py -m pip install -r requirements.txt -r requirements-dev.txt
set PYTHONPATH=src
py -m slidecapture --app
py -m pytest -q
```
