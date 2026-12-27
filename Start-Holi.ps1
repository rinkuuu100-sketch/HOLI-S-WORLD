# Holi (होली) — Windows 10/11 (64-bit / x64) Launcher
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"
$DesktopDir = Join-Path $RepoRoot "desktop"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$RunScript = Join-Path $BackendDir "run_holi.py"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Virtual environment not found. Running Holi-Setup.ps1 first..." -ForegroundColor Yellow
    & (Join-Path $RepoRoot "Holi-Setup.ps1")
}

$env:HOLI_HOST = "127.0.0.1"
$env:HOLI_PORT = "8765"
if (-not $env:HOLI_DATA_DIR) {
    $env:HOLI_DATA_DIR = Join-Path $env:APPDATA "Holi"
}

Write-Host "[..] Starting Holi (होली) Backend Server on http://127.0.0.1:8765 ..." -ForegroundColor Cyan
$BackendProc = Start-Process -FilePath $VenvPython -ArgumentList $RunScript -WorkingDirectory $BackendDir -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 2

$ElectronBin = Join-Path $DesktopDir "node_modules\.bin\electron.cmd"
if (Test-Path $ElectronBin) {
    Write-Host "[OK] Launching Holi Desktop Studio (Electron win32-x64)..." -ForegroundColor Green
    $env:HOLI_DEV_URL = "http://127.0.0.1:8765"
    Push-Location $DesktopDir
    try {
        & $ElectronBin .
    } finally {
        Pop-Location
        if ($BackendProc -and -not $BackendProc.HasExited) {
            Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
        }
    }
} else {
    Write-Host "[OK] Opening Holi Studio in your default Windows browser: http://127.0.0.1:8765" -ForegroundColor Green
    Start-Process "http://127.0.0.1:8765"
    Write-Host "Press Enter to stop Holi backend..." -ForegroundColor Yellow
    Read-Host | Out-Null
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
