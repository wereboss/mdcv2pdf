#!/usr/bin/env pwsh
$ErrorActionPreference = "Stop"

# Zero-config launcher for Windows PowerShell / PowerShell Core.
# Auto-provisions .venv on first run and forwards all arguments to cv2pdf.

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvDir = Join-Path $ScriptDir ".venv"
$Cv2PdfExe = Join-Path $VenvDir "Scripts\cv2pdf.exe"
$PipExe = Join-Path $VenvDir "Scripts\pip.exe"

if (-not (Test-Path $Cv2PdfExe)) {
    Write-Host "First run: provisioning virtual environment in $VenvDir ..."
    python -m venv $VenvDir
    $ReqFile = Join-Path $ScriptDir "requirements.txt"
    if (Test-Path $ReqFile) {
        & $PipExe install -r $ReqFile
    }
    & $PipExe install --no-build-isolation --no-deps $ScriptDir
}

& $Cv2PdfExe @args
exit $LASTEXITCODE
