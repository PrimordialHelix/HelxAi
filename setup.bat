@echo off
setlocal
cd /d "%~dp0"

echo HELX Setup Script
echo ====================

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
echo Installing dependencies from requirements.txt...
call %PYTHON_CMD% -m pip install -r requirements.txt
if errorlevel 1 (
    echo Failed to install requirements. Check requirements.txt and internet connection.
    pause
    exit /b 1
)

echo Setup complete.
echo.
echo All dependencies installed successfully.
echo You can now run launch.bat to start HELX.
echo.
echo =====================
echo Next steps:
echo 1. Run launch.bat to start HELX
echo 2. Open http://localhost:8080 in your browser
pause
