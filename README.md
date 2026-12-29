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

- A simple **Slide Capture** window opens with big **START** and **STOP** buttons.
- If **Wispr Flow** starts taking notes on this PC, capture starts by itself and stops when that note recording ends. Turn this off in the window if you want manual start only.
- The app also lives in the tray (near the clock). Press **Ctrl+Alt+S** to start or stop.
- Turn on **Start Slide Capture when Windows starts** if you want this ready after a reboot.
- Default capture is the primary monitor. Use **Choose monitor or window…** if you want a Zoom / Meet / Teams window.
- Each start creates a folder under `Documents\SlideCapture\` with PNG slides and `note.md`. Dates and start/stop times are listed in the window.
- If **Notepad** or the **Wispr Flow** notepad is open, new slides paste into that note. Click **My thoughts** first so the picture lands there. Turn paste on or off in the window.
- **Save a slide only when the screen changes** is the normal Granola-style logic. Turn it off only if you want a picture every check.

The app does not create Windows alarms or scheduled tasks. It does not click the mouse, and it stays quiet: no ding sounds. Checks are every 10 seconds or slower so it does not bog the PC down.

It starts when Wispr Flow Notetaker is recording. It does **not** watch Zoom or Meet by itself.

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
