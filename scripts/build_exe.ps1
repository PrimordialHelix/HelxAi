# Build portable Windows desktop bundle: dist\HelxAI\HelxAI.exe
# Compatible with Windows PowerShell 5.1+

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $PythonExe = $VenvPython
} else {
    $PythonExe = "python"
}

& $PythonExe -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller is not installed. Run: $PythonExe -m pip install -r requirements-desktop.txt"
    exit 1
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
    "--name", "HelxAI",
    "--paths", $RepoRoot,
    "--hidden-import", "helxai.server.app",
    "--hidden-import", "helxai.desktop"
)

foreach ($AssetDir in @("ui", "knowledge", "assets")) {
    $SourcePath = Join-Path $RepoRoot $AssetDir
    if (Test-Path $SourcePath) {
        $PyInstallerArgs += "--add-data"
        $PyInstallerArgs += "$SourcePath;$AssetDir"
    }
}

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
    & $PythonExe @PyInstallerArgs
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}

$BuiltExe = Join-Path $RepoRoot "dist\HelxAI\HelxAI.exe"
if (Test-Path $BuiltExe) {
    Write-Host "Build complete: $BuiltExe"
} else {
    Write-Error "Build finished without producing $BuiltExe"
    exit 1
}
