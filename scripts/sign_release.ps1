# Sign Slide Capture release files with a real code-signing certificate.
# The certificate is read from the environment and is never written into the repo.
# WINDOWS_CERTIFICATE_BASE64  Base64 of a .pfx issued by a trusted certificate authority
# WINDOWS_CERTIFICATE_PASSWORD  Password for that .pfx
param(
    [Parameter(Mandatory = $true)]
    [string[]]$Path
)

$ErrorActionPreference = "Stop"

if (-not $env:WINDOWS_CERTIFICATE_BASE64) {
    Write-Host "No signing certificate configured. Leaving files unsigned."
    exit 0
}
if (-not $env:WINDOWS_CERTIFICATE_PASSWORD) {
    throw "WINDOWS_CERTIFICATE_PASSWORD is required when WINDOWS_CERTIFICATE_BASE64 is set."
}

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName |
    Select-Object -Last 1
if (-not $signtool) {
    throw "signtool.exe was not found. Install the Windows SDK signing tools."
}

$pfx = Join-Path $env:TEMP ("slidecapture-sign-" + [guid]::NewGuid().ToString() + ".pfx")
try {
    [IO.File]::WriteAllBytes($pfx, [Convert]::FromBase64String($env:WINDOWS_CERTIFICATE_BASE64))
    foreach ($file in $Path) {
        if (-not (Test-Path $file)) { throw "missing $file" }
        & $signtool.FullName sign /f $pfx /p $env:WINDOWS_CERTIFICATE_PASSWORD /fd SHA256 /td SHA256 /tr "http://timestamp.digicert.com" /d "Slide Capture" $file
        if ($LASTEXITCODE -ne 0) { throw "signtool sign failed for $file" }
        $sig = Get-AuthenticodeSignature -FilePath $file
        if ($sig.Status -ne "Valid") {
            throw "Signature on $file is $($sig.Status): $($sig.StatusMessage)"
        }
        Write-Host "Signed $file as $($sig.SignerCertificate.Subject)"
    }
}
finally {
    if (Test-Path $pfx) { Remove-Item $pfx -Force }
}
