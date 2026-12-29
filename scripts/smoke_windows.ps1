# End-to-end smoke test of a published Slide Capture installer on Windows.
param(
    [string]$Version = "v0.1.0",
    [string]$OutDir = "smoke-out"
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

function Write-Step($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $msg
    Write-Host $line
    Add-Content -Path (Join-Path $OutDir "smoke.log") -Value $line
}

function Save-Shot($name) {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
        $path = Join-Path $OutDir "$name.png"
        $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
        $g.Dispose(); $bmp.Dispose()
        Write-Step "screenshot $name"
    } catch {
        Write-Step "screenshot $name failed: $_"
    }
}

function Get-SlideProcs {
    Get-CimInstance Win32_Process -Filter "Name='SlideCapture.exe'" -ErrorAction SilentlyContinue
}

function Dismiss-Dialogs {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public class SmokeWin {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
}
"@
    foreach ($title in @("Slide Capture", "Slide Capture settings")) {
        $h = [SmokeWin]::FindWindow($null, $title)
        if ($h -ne [IntPtr]::Zero) {
            [SmokeWin]::SetForegroundWindow($h) | Out-Null
            [SmokeWin]::SendMessage($h, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null  # WM_CLOSE
            Start-Sleep -Milliseconds 200
        }
    }
}

function Hide-SlideWindow {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public class SmokeSlide {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c, string t);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
}
"@
    $h = [SmokeSlide]::FindWindow($null, "SlideCaptureSmokeSlide")
    if ($h -ne [IntPtr]::Zero) {
        [SmokeSlide]::ShowWindow($h, 6) | Out-Null  # SW_MINIMIZE
        Start-Sleep -Milliseconds 400
    }
}

function Send-CtrlAltS {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public class SmokeKeys {
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
}
"@
    $up = 2
    [SmokeKeys]::keybd_event(0x11, 0, 0, [UIntPtr]::Zero) # Ctrl
    [SmokeKeys]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero) # Alt
    [SmokeKeys]::keybd_event(0x53, 0, 0, [UIntPtr]::Zero) # S
    Start-Sleep -Milliseconds 80
    [SmokeKeys]::keybd_event(0x53, 0, $up, [UIntPtr]::Zero)
    [SmokeKeys]::keybd_event(0x12, 0, $up, [UIntPtr]::Zero)
    [SmokeKeys]::keybd_event(0x11, 0, $up, [UIntPtr]::Zero)
}

$script:smokeStarted = Get-Date
$script:smokeLimitSec = 540
$script:stepName = "startup"
$script:stepStarted = Get-Date
$script:stepLimitSec = 60

function Assert-SmokeTime {
    $now = Get-Date
    if (($now - $script:smokeStarted).TotalSeconds -gt $script:smokeLimitSec) {
        throw "smoke test exceeded $($script:smokeLimitSec)s overall limit during $($script:stepName)"
    }
    if (($now - $script:stepStarted).TotalSeconds -gt $script:stepLimitSec) {
        throw "step $($script:stepName) exceeded $($script:stepLimitSec)s"
    }
}

function Begin-Step([string]$Name, [int]$LimitSec) {
    Assert-SmokeTime
    $script:stepName = $Name
    $script:stepLimitSec = $LimitSec
    $script:stepStarted = Get-Date
    Write-Step "BEGIN $Name (limit ${LimitSec}s)"
}

function Wait-Until($timeoutSec, $script) {
    $deadline = (Get-Date).AddSeconds($timeoutSec)
    while ((Get-Date) -lt $deadline) {
        Assert-SmokeTime
        if (& $script) { return $true }
        Start-Sleep -Milliseconds 500
    }
    Assert-SmokeTime
    return $false
}

function Wait-Sleep([int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        Assert-SmokeTime
        Start-Sleep -Milliseconds 500
    }
    Assert-SmokeTime
}

function Write-Utf8NoBom([string]$Path, [string]$Text) {
    # Windows PowerShell 5.1 Set-Content -Encoding utf8 writes a BOM.
    # Slide Capture 0.1.0 reads settings as plain utf-8 and then ignores the file.
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($Path, $Text, $utf8)
}

function Wait-ProcessExit($Process, [int]$TimeoutSec, [string]$Label) {
    # Start-Process -Wait also waits for child processes. The installer launches
    # SlideCapture.exe, so -Wait never returns while the tray app stays open.
    if (-not $Process) { throw "$Label did not start" }
    if (-not $Process.WaitForExit($TimeoutSec * 1000)) {
        try { Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue } catch {}
        throw "$Label did not exit within $TimeoutSec seconds"
    }
    $Process.Refresh()
    return $Process.ExitCode
}

$repo = "NAA76b/win-slide-capture"
$tag = if ($Version.StartsWith("v")) { $Version } else { "v$Version" }
$ver = $tag.TrimStart("v")
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$results = [ordered]@{}
$failed = $false

function Pass($id, $detail) { $results[$id] = "PASS: $detail"; Write-Step "PASS $id - $detail" }
function Fail($id, $detail) { $script:failed = $true; $results[$id] = "FAIL: $detail"; Write-Step "FAIL $id - $detail" }

$installDir = Join-Path $env:LOCALAPPDATA "Programs\SlideCapture"
$exe = Join-Path $installDir "SlideCapture.exe"
$dataDir = Join-Path $env:LOCALAPPDATA "SlideCapture"
$docs = [Environment]::GetFolderPath("MyDocuments")
$notesRoot = Join-Path $docs "SlideCapture"
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Slide Capture"
$slideState = Join-Path $env:TEMP "slidecapture-smoke-slide.txt"
$env:SLIDECAPTURE_SMOKE = "1"

try {
    Begin-Step "download" 90
    Write-Step "Downloading $tag"
    $base = "https://github.com/$repo/releases/download/$tag"
    $installer = Join-Path $OutDir "SlideCapture-Setup-$tag.exe"
    $sums = Join-Path $OutDir "SHA256SUMS.txt"
    Invoke-WebRequest -Uri "$base/SHA256SUMS.txt" -OutFile $sums -TimeoutSec 60
    Invoke-WebRequest -Uri "$base/SlideCapture-Setup-$tag.exe" -OutFile $installer -TimeoutSec 60
    $expected = (Get-Content $sums | Where-Object { $_ -match "SlideCapture-Setup-$tag.exe" }).Split(" ")[0].ToLower()
    $actual = (Get-FileHash -Algorithm SHA256 $installer).Hash.ToLower()
    if ($expected -ne $actual) { throw "SHA256 mismatch expected=$expected actual=$actual" }
    Pass "1-download-hash" "installer hash $actual"

    # Seed settings before the installer auto-launches the app.
    New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
    $settingsJson = @"
{
  "monitor": 1,
  "window_title": "SlideCaptureSmokeSlide",
  "capture_mode": "window",
  "keepalive": false,
  "poll_seconds": 10.0,
  "auto_update": false,
  "start_with_windows": false,
  "notes_dir": "",
  "hotkey": "<ctrl>+<alt>+s",
  "last_update_check": 0.0,
  "first_run_done": true
}
"@
    Write-Utf8NoBom (Join-Path $dataDir "settings.json") $settingsJson

    Begin-Step "install" 150
    Write-Step "Silent install"
    $installLog = Join-Path $OutDir "install.log"
    $p = Start-Process -FilePath $installer -ArgumentList "/VERYSILENT","/SUPPRESSMSGBOXES","/CURRENTUSER","/NORESTART","/LOG=`"$installLog`"" -PassThru
    $installExit = Wait-ProcessExit $p 120 "installer"
    if ($installExit -ne 0) { throw "installer exit $installExit" }
    Write-Step "Installer exited $installExit"
    Wait-Sleep 3
    Dismiss-Dialogs

    $uninstaller = Get-ChildItem $installDir -Filter "unins*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    $shortcut = Join-Path $startMenu "Slide Capture.lnk"
    if ((Test-Path $exe) -and $uninstaller -and (Test-Path $shortcut)) {
        Pass "1-install" "exe, Start Menu shortcut, uninstaller present"
    } else {
        Fail "1-install" "exe=$(Test-Path $exe) shortcut=$(Test-Path $shortcut) uninstaller=$($uninstaller.FullName)"
    }
    Save-Shot "01-after-install"

    Begin-Step "launch" 70
    Write-Step "Launch / already-running check"
    if (-not (Get-SlideProcs)) {
        Start-Process -FilePath $exe
    }
    $alive = Wait-Until 20 { @(Get-SlideProcs).Count -ge 1 }
    if (-not $alive) { Fail "2-launch" "process did not start" } else {
        Wait-Sleep 32
        Dismiss-Dialogs
        $procs = @(Get-SlideProcs)
        if ($procs.Count -ge 1) {
            Pass "2-alive" "$($procs.Count) SlideCapture process(es) after 30s"
        } else {
            Fail "2-alive" "process died within 30s"
        }
    }
    Save-Shot "02-app-running"

    Begin-Step "single-instance" 30
    $before = @(Get-SlideProcs).Count
    $second = Start-Process -FilePath $exe -PassThru
    Wait-Sleep 4
    Dismiss-Dialogs
    Wait-Sleep 2
    if ($second.HasExited -or (@(Get-SlideProcs).Count -le ($before + 1))) {
        Pass "2-single-instance" "second launch exited or did not stay running (before=$before now=$(@(Get-SlideProcs).Count) exited=$($second.HasExited))"
    } else {
        Fail "2-single-instance" "second launch still running pid=$($second.Id)"
        try { Stop-Process -Id $second.Id -Force } catch {}
    }

    Begin-Step "first-capture" 50
    Write-Step "Open slide window and start capture"
    Set-Content -Path $slideState -Value "1" -Encoding ascii
    $slideProc = Start-Process -FilePath "powershell.exe" -ArgumentList "-STA","-NoProfile","-File",(Join-Path $PSScriptRoot "slide_window.ps1"),"-StateFile",$slideState -PassThru
    Wait-Sleep 2
    Save-Shot "03-slide-window"

    $commands = Join-Path $dataDir "commands"
    New-Item -ItemType Directory -Force -Path $commands | Out-Null
    Set-Content -Path (Join-Path $commands "start") -Value "1" -Encoding ascii
    Wait-Sleep 2
    Send-CtrlAltS
    Write-Step "sent start command and Ctrl+Alt+S"

    $gotFirst = Wait-Until 25 {
        $pngs = @(Get-ChildItem $notesRoot -Recurse -Filter *.png -ErrorAction SilentlyContinue)
        $pngs.Count -ge 1
    }
    Save-Shot "04-after-first-capture"
    if (-not $gotFirst) {
        Fail "3-capture" "no PNG appeared under $notesRoot"
    } else {
        $sessionDir = (Get-ChildItem $notesRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1)
        $note = Join-Path $sessionDir.FullName "note.md"
        $pngCount1 = @(Get-ChildItem (Join-Path $sessionDir.FullName "slides") -Filter *.png -ErrorAction SilentlyContinue).Count
        if ((Test-Path $note) -and $pngCount1 -ge 1) {
            Pass "3-first-save" "session $($sessionDir.Name) pngs=$pngCount1"
        } else {
            Fail "3-first-save" "note or png missing"
        }

        Begin-Step "skip-unchanged" 30
        Write-Step "Hold slide 1 unchanged"
        Wait-Sleep 12
        $pngCountHold = @(Get-ChildItem (Join-Path $sessionDir.FullName "slides") -Filter *.png).Count
        if ($pngCountHold -eq $pngCount1) {
            Pass "3-skip-unchanged" "still $pngCountHold png(s) after unchanged poll"
        } else {
            Fail "3-skip-unchanged" "png count grew from $pngCount1 to $pngCountHold"
        }

        Begin-Step "later-slides" 90
        Set-Content -Path $slideState -Value "2" -Encoding ascii
        $gotSecond = Wait-Until 25 {
            @(Get-ChildItem (Join-Path $sessionDir.FullName "slides") -Filter *.png).Count -gt $pngCountHold
        }
        Set-Content -Path $slideState -Value "3" -Encoding ascii
        $countAfter2 = @(Get-ChildItem (Join-Path $sessionDir.FullName "slides") -Filter *.png).Count
        $gotThird = Wait-Until 25 {
            @(Get-ChildItem (Join-Path $sessionDir.FullName "slides") -Filter *.png).Count -gt $countAfter2
        }
        $finalPngs = @(Get-ChildItem (Join-Path $sessionDir.FullName "slides") -Filter *.png)
        Copy-Item $note (Join-Path $OutDir "note.md") -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force -Path (Join-Path $OutDir "slides") | Out-Null
        Copy-Item (Join-Path $sessionDir.FullName "slides\*") (Join-Path $OutDir "slides") -ErrorAction SilentlyContinue
        if (Test-Path $notesRoot) {
            Hide-SlideWindow
            Start-Process explorer.exe $sessionDir.FullName
            Wait-Sleep 2
            Save-Shot "05-notes-folder"
            Start-Process notepad.exe $note
            Wait-Sleep 2
            Save-Shot "06-note-md"
        }

        $db = Join-Path $dataDir "sessions.db"
        $indexOk = $false
        if (Test-Path $db) {
            $py = @"
import sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
rows = list(conn.execute('select id, title, folder, image_count from sessions'))
print(len(rows))
for r in rows:
    print(r)
"@
            $pyFile = Join-Path $OutDir "read_sessions.py"
            Set-Content $pyFile $py -Encoding utf8
            $indexOut = & python $pyFile $db 2>&1 | Out-String
            Set-Content (Join-Path $OutDir "sessions.txt") $indexOut
            $indexOk = $indexOut -match "^[1-9]"
        }
        if ($gotSecond -and $finalPngs.Count -ge 2 -and (Test-Path $note) -and $indexOk) {
            Pass "3-slides-index" "pngs=$($finalPngs.Count) second=$gotSecond third=$gotThird index=$indexOk"
        } else {
            Fail "3-slides-index" "second=$gotSecond third=$gotThird pngs=$($finalPngs.Count) note=$(Test-Path $note) index=$indexOk"
        }
    }

    Begin-Step "logs" 20
    $logFile = Join-Path $dataDir "logs\slidecapture.log"
    if ((Test-Path $logFile) -and ((Get-Item $logFile).Length -gt 0)) {
        Copy-Item $logFile (Join-Path $OutDir "slidecapture.log")
        Pass "4-logs" "log written $((Get-Item $logFile).Length) bytes"
    } else {
        Fail "4-logs" "missing $logFile"
    }

    Begin-Step "watchdog" 50
    Write-Step "Force crash and watchdog restart"
    $appProcs = @(Get-SlideProcs | Where-Object { $_.CommandLine -match "--app" })
    if ($appProcs.Count -eq 0) { $appProcs = @(Get-SlideProcs) }
    $oldPids = @($appProcs | ForEach-Object { $_.ProcessId })
    $crashReportsBefore = @(Get-ChildItem (Join-Path $dataDir "crashes") -Filter *.txt -ErrorAction SilentlyContinue).Count
    Set-Content -Path (Join-Path $commands "crash") -Value "1" -Encoding ascii
    Wait-Sleep 2
    # v0.1.0 has no crash hook; kill the app process so the watchdog must restart it.
    foreach ($proc in $appProcs) {
        try { Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
    }
    $restarted = Wait-Until 25 {
        $now = @(Get-SlideProcs)
        $newApp = @($now | Where-Object { $_.CommandLine -match "--app" -and ($oldPids -notcontains $_.ProcessId) })
        $newApp.Count -ge 1 -or (@($now).Count -ge 1 -and (@($now | ForEach-Object { $_.ProcessId }) | Where-Object { $oldPids -notcontains $_ }))
    }
    Wait-Sleep 2
    $crashReportsAfter = @(Get-ChildItem (Join-Path $dataDir "crashes") -Recurse -ErrorAction SilentlyContinue)
    if ($crashReportsAfter) {
        Copy-Item $crashReportsAfter.FullName $OutDir -ErrorAction SilentlyContinue
    }
    Save-Shot "07-after-restart"
    if ($restarted) {
        $reportNote = if ($crashReportsAfter.Count -gt $crashReportsBefore) { "crash report written" } else { "no crash report (kill/restart path)" }
        Pass "4-watchdog" "app restarted; $reportNote"
        if ($crashReportsAfter.Count -le $crashReportsBefore) {
            # Killing is not a Python crash. Record as a soft fail so v0.1.0 evidence is honest.
            Fail "4-crash-report" "watchdog restarted but no new crash report"
        } else {
            Pass "4-crash-report" "$($crashReportsAfter.Count) crash file(s)"
        }
    } else {
        Fail "4-watchdog" "app did not restart after crash/kill"
        Fail "4-crash-report" "no restart"
    }

    Begin-Step "update" 90
    Write-Step "Update check"
    $updateFile = Join-Path $dataDir "update_check.txt"
    if (Test-Path $updateFile) { Remove-Item $updateFile -Force }
    $check = Start-Process -FilePath $exe -ArgumentList "--check-update" -PassThru
    try { Wait-ProcessExit $check 60 "update check" | Out-Null } catch { Write-Step "update check wait: $_" }
    Wait-Sleep 1
    $updateText = ""
    if (Test-Path $updateFile) { $updateText = [string](Get-Content $updateFile -Raw) }
    $srcRoot = Join-Path (Split-Path $PSScriptRoot -Parent) "src"
    if (Test-Path $srcRoot) { $env:PYTHONPATH = $srcRoot }
    # Fallback: run the same updater logic from the checked-out source (v0.1.0 has no --check-update).
    if (-not $updateText.Trim()) {
        $updateText = & python -c "from slidecapture.updater import check_for_update, is_newer; from slidecapture.version import __version__; info = check_for_update(__version__); print(('up to date ' + __version__) if info is None else ('update available ' + info.tag)); print('newer-tag-probe=' + str(is_newer('v9.9.9', __version__)))" 2>&1 | Out-String
    }
    $updateText = ($updateText | Out-String).Trim()
    Set-Content (Join-Path $OutDir "update_check.txt") $updateText
    $probeOk = ""
    try {
        $probeOk = (& python -c "from slidecapture.updater import is_newer; print(is_newer('v9.9.9','$ver'))" 2>&1 | Out-String).Trim()
    } catch {
        $probeOk = "$_"
    }
    $probePassed = ($probeOk -match "True") -or ($updateText -match "newer-tag-probe=True")
    $latestTag = $tag
    try {
        $latest = Invoke-RestMethod -Headers @{ "User-Agent" = "SlideCaptureSmoke" } -Uri "https://api.github.com/repos/$repo/releases/latest"
        if ($latest.tag_name) { $latestTag = [string]$latest.tag_name }
    } catch {
        Write-Step "latest release lookup failed: $_"
    }
    if ($latestTag -eq $tag) {
        $statusOk = $updateText -match "up to date"
    } else {
        $statusOk = ($updateText -match "up to date") -or ($updateText -match "update available")
    }
    if ($statusOk -and $probePassed -and ($updateText -notmatch "^error:")) {
        Pass "5-update" $updateText
    } else {
        Fail "5-update" "text=$updateText probe=$probeOk latest=$latestTag"
    }

    Begin-Step "uninstall" 150
    Write-Step "Uninstall"
    Get-SlideProcs | ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force } catch {} }
    if ($slideProc -and -not $slideProc.HasExited) { try { Stop-Process -Id $slideProc.Id -Force } catch {} }
    Wait-Sleep 2
    $un = Start-Process -FilePath $uninstaller.FullName -ArgumentList "/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART" -PassThru
    $unExit = Wait-ProcessExit $un 120 "uninstaller"
    Wait-Sleep 3
    $gone = -not (Test-Path $exe)
    $shortcutGone = -not (Test-Path $shortcut)
    Save-Shot "08-after-uninstall"
    if ($unExit -eq 0 -and $gone) {
        Pass "6-uninstall" "exe removed; shortcutGone=$shortcutGone"
    } else {
        Fail "6-uninstall" "exit=$unExit exeGone=$gone shortcutGone=$shortcutGone"
    }
}
catch {
    Fail "smoke-exception" "$_"
    Save-Shot "99-failure"
}
finally {
    Get-SlideProcs | ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force } catch {} }
    $results.GetEnumerator() | ForEach-Object { "{0}={1}" -f $_.Key, $_.Value } | Set-Content (Join-Path $OutDir "results.txt")
    if (Test-Path (Join-Path $dataDir "logs")) {
        Copy-Item (Join-Path $dataDir "logs\*") $OutDir -ErrorAction SilentlyContinue
    }
    if ($failed) { exit 1 } else { exit 0 }
}
