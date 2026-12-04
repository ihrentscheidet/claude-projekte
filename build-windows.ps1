# Baut den Blackpill-Installer (Blackpill_<version>_x64-setup.exe) unter Windows.
# Voraussetzungen: Rust (https://rustup.rs) und die "Desktop development with C++"-Tools
# aus dem Visual Studio Installer. Start in PowerShell:  .\build-windows.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command cargo-packager -ErrorAction SilentlyContinue)) {
    cargo install cargo-packager --version 0.11.8 --locked
}

# Die Packager-Konfiguration erwartet eine macOS-Asset-Datei. Unter Windows reicht ein Platzhalter.
$gen = "packages\oneclient_app\icons\generated"
New-Item -ItemType Directory -Force $gen | Out-Null
if (-not (Test-Path "$gen\Assets.car")) { New-Item -ItemType File "$gen\Assets.car" | Out-Null }

cargo build --release --bin blackpill
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

cargo packager --release --formats nsis
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Get-ChildItem target\release\*-setup.exe | ForEach-Object { Write-Host "Fertig: $($_.FullName)" }
