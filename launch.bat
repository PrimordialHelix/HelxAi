@echo off
setlocal
cd /d "%~dp0"

echo HELX Launch Script
echo =====================

set "PYTHON_CMD="

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_CMD=.venv\Scripts\python.exe"
) else if exist "venv\Scripts\python.exe" (
    set "PYTHON_CMD=venv\Scripts\python.exe"
) else (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_CMD=py -3"
    ) else (
        set "PYTHON_CMD=python"
    )
)

call %PYTHON_CMD% --version >nul 2>&1
if errorlevel 1 (
    echo Python not found. Install Python 3.10+ and try again.
    pause
    exit /b 1
)

echo Python ready
echo Checking runtime packages...
call %PYTHON_CMD% -c "import requests, dotenv" >nul 2>&1
if errorlevel 1 (
    echo Installing missing runtime packages...
    call %PYTHON_CMD% -m pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo Package installation failed. Check requirements.txt and your internet connection.
        pause
        exit /b 1
    )
)

echo Starting HELX server on port 8080...
start "HELX Server" cmd /k call %PYTHON_CMD% -m helxai.cli 8080

echo Waiting for HELX to become available...
set "READY="
for /l %%I in (1,1,20) do (
    powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8080/api/status' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        set "READY=1"
        goto :open_ui
    )
    timeout /t 1 >nul
)

:open_ui
if defined READY (
    echo Opening UI at http://localhost:8080
    start "" http://localhost:8080
) else (
    echo HELX is still starting. Open http://localhost:8080 once the server is ready.
)

echo HELX ready
echo http://localhost:8080
echo =====================
echo Press Ctrl+C in the server window to stop HELX
pause >nul
