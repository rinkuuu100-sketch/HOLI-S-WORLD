# Holi (होली) — Full Windows 10/11 (64-bit / x64) Packaging Script
# Outputs:
#   desktop\release\Holi-1.0.0-x64.exe (NSIS Installer)
#   desktop\release\Holi-Portable-1.0.0-x64.exe (Portable Standalone)
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"
$DesktopDir = Join-Path $RepoRoot "desktop"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$SpecFile = Join-Path $RepoRoot "packaging\holi-backend.spec"

if (-not [Environment]::Is64BitOperatingSystem) {
    throw "Packaging requires Windows 10/11 64-bit (x64)."
}

if (-not (Test-Path $VenvPython)) {
    & (Join-Path $RepoRoot "Holi-Setup.ps1")
}

Write-Host "[1/3] Installing PyInstaller (win_amd64)..." -ForegroundColor Cyan
& $VenvPython -m pip install pyinstaller

Write-Host "[2/3] Bundling Python backend -> backend\dist\holi-backend\holi-backend.exe ..." -ForegroundColor Cyan
Push-Location $BackendDir
try {
    & $VenvPython -m PyInstaller --noconfirm --clean --distpath (Join-Path $BackendDir "dist") --workpath (Join-Path $BackendDir "build") $SpecFile
} finally {
    Pop-Location
}

Write-Host "[3/3] Building React UI + Packaging Electron Windows x64 NSIS & Portable..." -ForegroundColor Cyan
Push-Location $DesktopDir
try {
    npm run dist:win64
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "[DONE] Windows 64-bit executables created in: $DesktopDir\release\" -ForegroundColor Green
