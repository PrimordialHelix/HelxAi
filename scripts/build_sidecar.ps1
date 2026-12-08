$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$distDir = Join-Path $projectRoot "dist"
$binDir = Join-Path $projectRoot "src-tauri\\bin"
$rootExe = Join-Path $projectRoot "helx_backend.exe"

if (!(Test-Path $binDir)) {
    New-Item -ItemType Directory -Path $binDir | Out-Null
}

try {
    $pyinstallerVersion = python -m PyInstaller --version 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw ($pyinstallerVersion | Out-String)
    }
}
catch {
    Write-Error "PyInstaller is not usable right now through python -m PyInstaller."
    throw
}

$specFile = Join-Path $projectRoot "helx_backend.spec"

if (!(Test-Path $specFile)) {
    throw "PyInstaller spec not found: $specFile"
}

python -m PyInstaller --noconfirm --clean $specFile

$builtExe = Join-Path $distDir "helx_backend.exe"
$windowsTargetExe = Join-Path $binDir "helx_backend-x86_64-pc-windows-msvc.exe"
$windowsDevExe = Join-Path $binDir "helx_backend.exe"

if (!(Test-Path $builtExe)) {
    throw "Backend sidecar build failed. Expected file not found: $builtExe"
}

Get-Process helx_backend -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500

Copy-Item $builtExe $rootExe -Force
Copy-Item $builtExe $windowsTargetExe -Force
Copy-Item $builtExe $windowsDevExe -Force

Write-Host "HELX backend executable ready at:"
Write-Host " - $rootExe"
Write-Host " - $windowsDevExe"
Write-Host " - $windowsTargetExe"
