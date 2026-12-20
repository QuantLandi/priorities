# Launch Life Priorities dashboard (Streamlit + Edge app window).
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms

$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectDir

$UvExe = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
if (-not (Test-Path $UvExe)) {
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($uvCmd) { $UvExe = $uvCmd.Source }
}
if (-not $UvExe -or -not (Test-Path $UvExe)) {
    [System.Windows.Forms.MessageBox]::Show(
        "Could not find uv. Install it from https://docs.astral.sh/uv/",
        "Life Priorities",
        "OK",
        "Error"
    ) | Out-Null
    exit 1
}

$EdgeCandidates = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$EdgeExe = $EdgeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $EdgeExe) {
    [System.Windows.Forms.MessageBox]::Show(
        "Microsoft Edge was not found. Open http://localhost:8501 in your browser.",
        "Life Priorities",
        "OK",
        "Warning"
    ) | Out-Null
}

function Test-ServerReady {
    try {
        $resp = Invoke-WebRequest -Uri "http://localhost:8501" -UseBasicParsing -TimeoutSec 2
        return $resp.StatusCode -eq 200
    } catch {
        return $false
    }
}

function Test-PortListening([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

$Port = 8501
if (-not (Test-PortListening $Port)) {
    Start-Process -FilePath $UvExe `
        -ArgumentList @("run", "streamlit", "run", "src/app.py", "--server.port", "$Port") `
        -WorkingDirectory $ProjectDir `
        -WindowStyle Hidden
}

$deadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $deadline) {
    if (Test-ServerReady) { break }
    Start-Sleep -Milliseconds 500
}

if (-not (Test-ServerReady)) {
    [System.Windows.Forms.MessageBox]::Show(
        "The dashboard server did not start on port $Port within 30 seconds.",
        "Life Priorities",
        "OK",
        "Error"
    ) | Out-Null
    exit 1
}

if ($EdgeExe) {
    Start-Process -FilePath $EdgeExe -ArgumentList "--app=http://localhost:${Port}"
} else {
    Start-Process "http://localhost:${Port}"
}
