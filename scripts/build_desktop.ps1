$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$cargoRoot = Join-Path $env:USERPROFILE ".cargo\bin"
$nodeRoot = Join-Path $env:LOCALAPPDATA "Programs\nodejs"
$buildToolsRoot = if ($env:BUILD_TOOLS_ROOT) { $env:BUILD_TOOLS_ROOT } else { Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\2022\BuildTools" }
$vcvars = Get-ChildItem -Path $buildToolsRoot -Recurse -Filter vcvars64.bat -ErrorAction SilentlyContinue | Select-Object -First 1

if (!(Test-Path (Join-Path $cargoRoot "cargo.exe"))) {
    throw "cargo.exe not found. Install Rust first."
}

if (!(Test-Path (Join-Path $nodeRoot "npm.cmd"))) {
    throw "npm.cmd not found. Install Node.js first."
}

if ($null -eq $vcvars) {
    throw "vcvars64.bat not found. Install Visual C++ Build Tools first."
}

Write-Host "Using vcvars:" $vcvars.FullName

$buildCommand = @"
call `"$($vcvars.FullName)`"
cd /d `"$projectRoot`"
`"$nodeRoot\npm.cmd`" install
powershell -ExecutionPolicy Bypass -File `"$projectRoot\scripts\build_sidecar.ps1`"
`"$nodeRoot\npm.cmd`" run tauri:build
"@

cmd /c $buildCommand
