# Full-screen changing slides for the Windows smoke test.
param(
    [string]$StateFile = "$env:TEMP\slidecapture-smoke-slide.txt"
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

if (-not (Test-Path $StateFile)) {
    Set-Content -Path $StateFile -Value "1" -Encoding ascii
}

$form = New-Object System.Windows.Forms.Form
$form.Text = "SlideCaptureSmokeSlide"
$form.WindowState = "Maximized"
$form.FormBorderStyle = "None"
$form.TopMost = $true
$form.BackColor = [System.Drawing.Color]::FromArgb(20, 40, 90)

$label = New-Object System.Windows.Forms.Label
$label.Dock = "Fill"
$label.TextAlign = "MiddleCenter"
$label.Font = New-Object System.Drawing.Font("Segoe UI", 96, [System.Drawing.FontStyle]::Bold)
$label.ForeColor = [System.Drawing.Color]::White
$form.Controls.Add($label)

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 250
$timer.Add_Tick({
    $n = "1"
    if (Test-Path $StateFile) {
        $n = (Get-Content $StateFile -Raw).Trim()
    }
    $label.Text = "Slide $n"
    switch ($n) {
        "1" { $form.BackColor = [System.Drawing.Color]::FromArgb(20, 40, 90) }
        "2" { $form.BackColor = [System.Drawing.Color]::FromArgb(20, 110, 50) }
        default { $form.BackColor = [System.Drawing.Color]::FromArgb(120, 30, 30) }
    }
})
$timer.Start()
[System.Windows.Forms.Application]::Run($form)
