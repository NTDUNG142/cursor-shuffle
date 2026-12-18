<# 
.SYNOPSIS
    Build Cursor Shuffle Windows installer (NSIS).

.DESCRIPTION
    This script builds the Windows installer using PyInstaller and NSIS.
    Run from the repository root on Windows (or in GitHub Actions windows-latest).

.NOTES
    Requires: Python 3.10+, PyInstaller, NSIS (makensis), pywin32, pillow
#>

param(
    [string]$Version = "1.0.1",
    [string]$Arch = "x64",
    [switch]$SkipPyInstaller,
    [switch]$SkipNSIS
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ROOT = $PSScriptRoot
$DIST_DIR = "$ROOT\dist\cursor-shuffle"
$APPDIR = "$ROOT\AppDir"
$OUTPUT_DIR = "$ROOT\dist"
$INSTALLER_NAME = "Cursor_Shuffle_Setup_${Version}_${Arch}.exe"
$PORTABLE_NAME = "Cursor_Shuffle_Portable_${Version}_${Arch}.zip"

Write-Host "==> Cursor Shuffle Windows Build" -ForegroundColor Cyan
Write-Host "    Version: $Version"
Write-Host "    Arch: $Arch"
Write-Host "    Root: $ROOT"

# Check for .venv
$VENV_PYTHON = "$ROOT\.venv\Scripts\python.exe"
if (-not (Test-Path $VENV_PYTHON)) {
    Write-Error "Error: .venv\Scripts\python.exe not found. Create it with: python -m venv .venv"
    exit 1
}

# Check PyInstaller
try {
    & $VENV_PYTHON -c "import PyInstaller" 2>$null
} catch {
    Write-Error "Error: PyInstaller not found in .venv. Install with: pip install pyinstaller"
    exit 1
}

if (-not $SkipPyInstaller) {
    Write-Host "`n==> Running PyInstaller..." -ForegroundColor Yellow

    # Clean previous builds
    Remove-Item -Recurse -Force "$ROOT\dist", "$ROOT\build", "$APPDIR" -ErrorAction SilentlyContinue

    # Run PyInstaller
    & $VENV_PYTHON -m PyInstaller `
        --noconfirm `
        --clean `
        "$ROOT\cursor-shuffle-win.spec"

    if (-not (Test-Path "$DIST_DIR\cursor-shuffle.exe")) {
        Write-Error "Error: PyInstaller did not create cursor-shuffle.exe"
        exit 1
    }

    Write-Host "==> PyInstaller completed successfully" -ForegroundColor Green
}

# Create portable ZIP
if (-not $SkipNSIS) {
    Write-Host "`n==> Creating portable ZIP..." -ForegroundColor Yellow

    $PORTABLE_DIR = "$OUTPUT_DIR\Cursor_Shuffle_Portable_${Version}_${Arch}"
    Remove-Item -Recurse -Force $PORTABLE_DIR -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Path $PORTABLE_DIR | Out-Null

    # Copy the PyInstaller output
    Copy-Item -Recurse -Force "$DIST_DIR\*" "$PORTABLE_DIR\"

    # Create ZIP
    Compress-Archive -Path "$PORTABLE_DIR\*" -DestinationPath "$OUTPUT_DIR\$PORTABLE_NAME" -Force
    Write-Host "==> Portable ZIP created: $PORTABLE_NAME" -ForegroundColor Green
}

# Build NSIS Installer
if (-not $SkipNSIS) {
    Write-Host "`n==> Building NSIS Installer..." -ForegroundColor Yellow

    # Check for NSIS
    $MAKENSIS = "makensis"
    if (-not (Get-Command $MAKENSIS -ErrorAction SilentlyContinue)) {
        # Try common install locations
        $NSIS_PATHS = @(
            "C:\Program Files (x86)\NSIS\makensis.exe",
            "C:\Program Files\NSIS\makensis.exe",
            "$env:ProgramFiles\NSIS\makensis.exe",
            "$env:ProgramFiles(x86)\NSIS\makensis.exe"
        )
        foreach ($path in $NSIS_PATHS) {
            if (Test-Path $path) {
                $MAKENSIS = $path
                break
            }
        }
    }

    if (-not (Get-Command $MAKENSIS -ErrorAction SilentlyContinue)) {
        Write-Warning "NSIS (makensis) not found. Skipping installer build."
        Write-Warning "Install NSIS from https://nsis.sourceforge.io/ to create the .exe installer."
    } else {
        $NSIS_SCRIPT = "$ROOT\installer.nsi"
        if (-not (Test-Path $NSIS_SCRIPT)) {
            Write-Error "NSIS script not found: $NSIS_SCRIPT"
            exit 1
        }

        # Define NSIS variables
        $NSIS_DEFINES = @(
            "/DVERSION=$Version",
            "/DARCH=$Arch",
            "/DAPPNAME=Cursor Shuffle",
            "/DAPPID=io.github.tx207.cursor-shuffle",
            "/DOUTPUT=$OUTPUT_DIR\$INSTALLER_NAME",
            "/DSOURCEDIR=$PORTABLE_DIR"
        )

        & $MAKENSIS $NSIS_DEFINES $NSIS_SCRIPT

        if (Test-Path "$OUTPUT_DIR\$INSTALLER_NAME") {
            Write-Host "==> NSIS Installer created: $INSTALLER_NAME" -ForegroundColor Green
            Write-Host "    Size: $([math]::Round((Get-Item "$OUTPUT_DIR\$INSTALLER_NAME").Length / 1MB, 1)) MB" -ForegroundColor Gray
        } else {
            Write-Error "NSIS build failed - installer not found"
            exit 1
        }
    }
}

Write-Host "`n==> Build completed successfully!" -ForegroundColor Cyan
Write-Host "Output directory: $OUTPUT_DIR"
if (Test-Path "$OUTPUT_DIR\$INSTALLER_NAME") {
    Write-Host "  - $INSTALLER_NAME (NSIS Installer)"
}
if (Test-Path "$OUTPUT_DIR\$PORTABLE_NAME") {
    Write-Host "  - $PORTABLE_NAME (Portable ZIP)"
}