# Slide Capture

**[Download the latest installer here](https://github.com/NAA76b/win-slide-capture/releases/latest)**

Windows 10/11 tray app that saves screenshots when a shared screen changes, writes them into a Markdown note, and pastes each new unique slide into the open Wispr Flow meeting note. Modeled on Granola's snapshot loop, for your own PC.

## Install (easiest)

1. Open the download link above.
2. Download `SlideCapture-Setup-v….exe`.
3. Double-click it. You do **not** need administrator rights.
4. Leave "Start Slide Capture" checked, then Finish.

If Windows SmartScreen says "Windows protected your PC", click **More info**, then **Run anyway**. The current download is not code-signed yet. A trusted code-signing certificate is what lets Windows show a publisher name. SmartScreen can still warn on a newly signed file until that file builds a download reputation. A self-signed certificate does not do this.

## Windows signing

Release builds can sign `SlideCapture.exe` and the installer when these GitHub Actions secrets are set:

- `WINDOWS_CERTIFICATE_BASE64` — a Base64 `.pfx` from a trusted certificate authority
- `WINDOWS_CERTIFICATE_PASSWORD` — the password for that `.pfx`

The certificate has to be issued to you after identity checks. The build cannot create one, and a self-signed certificate will not satisfy Windows. Until those secrets exist, releases stay unsigned and still include the Windows file details: publisher `NAA76b`, product name `Slide Capture`, and the version.

Microsoft's current signing options are on [Code signing options for Windows app developers](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options). Azure Artifact Signing is Microsoft's hosted option. A normal OV certificate from a certificate authority also works with the `.pfx` secrets above.

The installer adds a Start Menu shortcut, an optional "start with Windows" checkbox, and an uninstaller in Settings → Apps.

## Use it

- Slide Capture opens a window with **Start capturing**, the Wispr Flow note status, and the slide count. Closing the window leaves the app in the tray (near the clock).
- Press **Ctrl+Alt+S** to start or stop capturing. The tray menu also has **Open Slide Capture**, **Start**, **Stop**, and **Quit**.
- Default capture is the primary monitor. If a Teams, Zoom, or Meet window is open, capture uses that window so a covering note window is not saved instead of the share.
- Each start creates a folder under `Documents\SlideCapture\` with PNG slides and `note.md`.
- While a Wispr Flow meeting note is open, each new unique slide is pasted into that note. Going back to a slide already captured in this session does not paste it again. Turn this off in Settings.
- Tray **Open notes** opens that folder. **Sessions…** lets you open, rename, or delete past captures.

It does **not** detect "someone is sharing" by itself. Start it when the share begins.

## What it does

- Polls every **10 seconds**.
- Compares frames on a **320×176 luma grid**, 8×8 blocks. A block counts as changed if its mean difference is over 16.
- If something changed, waits **1 second** and samples again. Blocks that moved between those two samples are treated as motion (cursor, presenter video) and ignored.
- Skips blank/black frames.
- Skips a page that was already saved in this session, including when the share goes back to an earlier slide.
- Optional **30 second** keep-alive save of an unchanged frame (Settings). A keep-alive of a slide already saved is skipped.

## Logs, crashes, updates

- Logs: `%LOCALAPPDATA%\SlideCapture\logs` (tray **Open logs**).
- Crash reports: `%LOCALAPPDATA%\SlideCapture\crashes`.
- **Report a problem** opens a GitHub issue draft. Nothing is uploaded automatically.
- The app checks GitHub Releases on startup and once a day, verifies SHA256, and can install updates silently. Turn this off in Settings.

## Limits

- The Wispr Flow note has to be open on **My thoughts** for the paste to land. If Flow is closed, the slide is still saved in the Slide Capture folder.
- No automatic share detection, no transcript, no AI keep/skip.
- Hotkeys can fail if another app owns Ctrl+Alt+S.

## Developers

```bat
py -m pip install -r requirements.txt -r requirements-dev.txt
set PYTHONPATH=src
py -m slidecapture --app
py -m pytest -q
```
