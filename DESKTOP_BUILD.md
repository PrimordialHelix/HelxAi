# Desktop Sidecar Build

This repository can package the Python backend as a Windows executable with
PyInstaller. A complete Tauri desktop application is not configured yet:
`package.json` and `src-tauri/tauri.conf.json` are absent.

## Prerequisites

- Python 3.10 or newer
- Runtime dependencies from `requirements.txt`
- PyInstaller from `requirements-dev.txt`

For Windows builds, install the Visual C++ Build Tools if PyInstaller reports
that `link.exe` is missing.

## Build the backend executable

From the repository root, build the sidecar:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_sidecar.ps1
```

The script runs PyInstaller using `helx_backend.spec` and copies
`dist\helx_backend.exe` to the repository root and `src-tauri\bin\`.

To check local packaging prerequisites:

```powershell
python .\scripts\desktop_doctor.py
```

The desktop doctor also checks for Tauri and Node.js files/tools. It reports
the current Tauri setup as incomplete until the missing project files are
added.

## Run the backend without packaging

Run the sidecar entry point directly:

```powershell
python .\app\helx_sidecar.py --port 8080
```

Then open `http://localhost:8080`. Use `--quiet` to reduce backend logging.
