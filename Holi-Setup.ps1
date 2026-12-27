# Holi (होली) — One-Click Windows 10/11 (64-bit / x64) Setup Script
$ErrorActionPreference = "Stop"

Write-Host "=====================================================" -ForegroundColor Magenta
Write-Host "  Holi (होली) — Windows 10/11 x64 Setup" -ForegroundColor Cyan
Write-Host "=====================================================" -ForegroundColor Magenta

# Verify 64-bit OS
if (-not [Environment]::Is64BitOperatingSystem) {
    throw "Holi requires Windows 10/11 64-bit (x64)."
}

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"
$DesktopDir = Join-Path $RepoRoot "desktop"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

# 1. Check Python 3.11+ x64
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python 3.11+ (64-bit / x64) not found on PATH. Install from https://www.python.org/downloads/windows/"
}

$PyArch = python -c "import platform; print(platform.architecture()[0])"
if ($PyArch -ne "64bit") {
    throw "Detected $PyArch Python. Please install Windows x64 (64-bit) Python."
}
Write-Host "[OK] Python ($PyArch) detected." -ForegroundColor Green

# 2. Create backend virtual environment
if (-not (Test-Path $VenvPython)) {
    Write-Host "[..] Creating Python virtual environment at $VenvDir" -ForegroundColor Yellow
    python -m venv $VenvDir
}

Write-Host "[..] Upgrading pip and installing Holi core dependencies..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt")

# 3. Optional Windows x64 extras (pywinauto, playwright, rapidocr)
if ($args -contains "-WithExtras") {
    Write-Host "[..] Installing Windows x64 optional extras (pywinauto, playwright, OCR)..." -ForegroundColor Yellow
    & $VenvPython -m pip install -r (Join-Path $BackendDir "requirements-windows-extras.txt")
    & $VenvPython -m playwright install chromium
}

# 4. Node.js & Desktop UI build
if (Get-Command npm -ErrorAction SilentlyContinue) {
    Write-Host "[..] Installing Electron + React desktop UI dependencies..." -ForegroundColor Yellow
    Push-Location $DesktopDir
    try {
        npm install
        npm run build
    } finally {
        Pop-Location
    }
    Write-Host "[OK] Desktop UI built at $DesktopDir\dist" -ForegroundColor Green
} else {
    Write-Host "[WARN] Node.js/npm not found. Install Node.js 20 LTS (x64) to run/package the Electron shell." -ForegroundColor DarkYellow
}

Write-Host ""
Write-Host "[DONE] Holi (होली) is ready! Run .\Start-Holi.ps1 or double-click Start-Holi.bat" -ForegroundColor Green
