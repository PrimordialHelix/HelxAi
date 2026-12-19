# Build portable Windows desktop bundle: dist\HelxAI\HelxAI.exe
# Compatible with Windows PowerShell 5.1+
param(
    [switch]$CreateDesktopShortcut
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$UvCmd = Get-Command uv -ErrorAction SilentlyContinue
$UseUv = $null -ne $UvCmd
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $PythonExe = $VenvPython
} else {
    $PythonExe = "python"
}

if ($UseUv) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & uv run --no-sync --group desktop python -c "import PyInstaller"
    $uvProbeExit = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($uvProbeExit -ne 0) {
        $UseUv = $false
    }
}

if (-not $UseUv) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $PythonExe -c "import PyInstaller"
    $pyProbeExit = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($pyProbeExit -ne 0) {
        Write-Error "PyInstaller is not installed. Run: uv sync --group desktop"
        exit 1
    }
}

$EntryScript = Join-Path $RepoRoot "helxai\desktop.py"
if (-not (Test-Path $EntryScript)) {
    Write-Error "Entry script not found: $EntryScript"
    exit 1
}

$PyInstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onedir",
    "--noconsole",
    "--windowed",
    "--name", "HelxAI",
    "--paths", $RepoRoot,
    "--hidden-import", "helxai.server.app",
    "--hidden-import", "helxai.desktop",
    "--hidden-import", "helxai.core.hardware"
)

foreach ($AssetDir in @("ui", "knowledge", "assets")) {
    $SourcePath = Join-Path $RepoRoot $AssetDir
    if (Test-Path $SourcePath) {
        $PyInstallerArgs += "--add-data"
        $PyInstallerArgs += "$SourcePath;$AssetDir"
    }
}

$IconFile = $null
$AssetsRoot = Join-Path $RepoRoot "assets"
if (Test-Path $AssetsRoot) {
    $IconFile = Get-ChildItem -Path $AssetsRoot -Filter "*.ico" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -ne $IconFile) {
        $PyInstallerArgs += "--icon"
        $PyInstallerArgs += $IconFile.FullName
    }
}

$PyInstallerArgs += $EntryScript

Push-Location $RepoRoot
try {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    if ($UseUv) {
        & uv run --no-sync --group desktop python @PyInstallerArgs
    } else {
        & $PythonExe @PyInstallerArgs
    }
    $buildExit = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($buildExit -ne 0) {
        exit $buildExit
    }
} finally {
    Pop-Location
}

$BuiltExe = Join-Path $RepoRoot "dist\HelxAI\HelxAI.exe"
if (-not (Test-Path $BuiltExe)) {
    Write-Error "Build finished without producing $BuiltExe"
    exit 1
}

Write-Host "Build complete: $BuiltExe"

if ($CreateDesktopShortcut) {
    $DesktopDir = [Environment]::GetFolderPath("Desktop")
    $ShortcutPath = Join-Path $DesktopDir "HelxAI.lnk"
    $WshShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $BuiltExe
    $Shortcut.WorkingDirectory = Split-Path -Parent $BuiltExe
    $Shortcut.Description = "HelxAI Studio"
    if ($null -ne $IconFile) {
        $Shortcut.IconLocation = $IconFile.FullName
    }
    $Shortcut.Save()
    Write-Host "Desktop shortcut created: $ShortcutPath"
} else {
    Write-Host "To create a Desktop shortcut with zero CMD window, run: .\scripts\build_exe.ps1 -CreateDesktopShortcut"
}
