# Microsoft Store submission

## Build
1. Reserve the app name in Partner Center.
2. Copy three values from **Product identity** into GitHub repository variables: `STORE_IDENTITY_NAME` (Package/Identity/Name), `STORE_PUBLISHER` (Package/Identity/Publisher), `STORE_PUBLISHER_DISPLAY_NAME` (PublisherDisplayName).
3. Run the **Store package** workflow and download the `.msix`. A file ending in `-TEST` has the test identity and cannot be uploaded.

The Store version is always one major number ahead: app 0.1.0 is Store 1.1.0.0. The Store does not accept a version starting with 0.

## Listing
**Short description:** Saves each new slide while someone shares their screen.

**Description:** Slide Capture watches the monitor or meeting window you choose and saves a picture when a new slide appears. It skips blank screens and slides it already saved, so going back does not create duplicates. Pictures and a simple note stay in your Documents folder. Press Ctrl+Alt+S to start or stop. If you use Wispr Flow, you can also turn on pasting each new slide into your open note. Slide Capture is not affiliated with Wispr Flow, Microsoft Teams, Zoom, or Google. Get permission before capturing other people's content.

**Personal information:** Yes. **Privacy policy:** https://github.com/NAA76b/win-slide-capture/blob/main/PRIVACY.md

## Why it needs runFullTrust
Slide Capture is a packaged Win32 desktop app. It captures the monitor or window the user selects, registers a global start/stop shortcut, shows a notification area icon, and saves pictures to the user's Documents folder. It does not run as administrator.

## Notes for certification
No account is needed. Open the app, press Start capturing, then show several different full-screen slides about 15 seconds apart. Pictures appear in Documents\SlideCapture. Wispr Flow pasting is off by default and needs a separate app.

## Check on a real Windows PC first
- Capture, shortcut, tray icon, Open notes, Open logs
- Settings survive a restart
- Slide Capture appears under Windows Settings > Apps > Startup, off by default
- Wispr Flow pasting, after turning it on
- Uninstall leaves pictures in Documents
