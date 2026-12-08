# HELX Desktop Product Architecture

## Goals

- Keep the HELX core intact
- ship a native-feeling installer and desktop app
- keep runtime/state under the configured project runtime root
- allow internet-backed AI providers and online updates
- preserve Python backend logic while packaging it as a sidecar executable

## Runtime Topology

```text
HELX Desktop Window (Tauri)
    -> Frontend UI (HTML/CSS/JS)
    -> Local Python sidecar (helx_backend.exe)
    -> Internet AI providers (Groq / OpenRouter / Cloudflare / future OpenAI)
    -> Optional native helpers (C/C++ DLL/EXE) for hotspots only
```

## Folder Layout

```text
<project-root>
|-- app\
|   |-- helx_server.py
|   |-- helx_sidecar.py
|   |-- brain\
|   |-- memory\
|   |-- tools\
|-- ui\
|   |-- reconstructed\
|-- src-tauri\
|   |-- src\
|   |-- bin\
|   |-- icons\
|   |-- tauri.conf.json
|-- scripts\
|   |-- build_sidecar.ps1
|   |-- build_desktop.ps1
|   |-- desktop_doctor.py
|-- docs\
|   |-- DESKTOP_ARCHITECTURE.md
|-- data\
|-- logs\
|-- memory\
|-- cache\
|-- updates\
|-- dist\
```

## Packaging Strategy

### Frontend

- Served from `ui/reconstructed`
- loaded by Tauri as packaged static assets

### Backend

- `app/helx_sidecar.py` is frozen with PyInstaller into `helx_backend.exe`
- copied into `src-tauri/bin/`
- launched by the Rust shell as a sidecar

### Native Acceleration

- optional future native components live in a separate `native/` area
- should be used only for profiling-proven bottlenecks
- current recommendation:
  - keep the HELX core in Python
  - use C/C++ only for isolated ranking, parsing, vector math, or audio DSP helpers

## Installer Strategy

### Windows

- Tauri bundle target: MSI/WiX
- future custom game-style installer options:
  - install directory selection
  - per-user vs machine-wide install
  - shortcuts
  - optional component toggles
  - updater channel selection

### Updates

- use Tauri updater feed for app binaries
- keep HELX backend/provider libraries updateable through normal package refreshes and sidecar rebuilds
- recommended channels:
  - `stable`
  - `beta`
  - `nightly`

## Build Order

1. `python scripts/desktop_doctor.py`
2. `npm install`
3. `powershell -ExecutionPolicy Bypass -File scripts/build_sidecar.ps1`
4. install Visual C++ Build Tools if `link.exe` is missing
5. `powershell -ExecutionPolicy Bypass -File scripts/build_desktop.ps1`

## Resilience

- all persistent runtime directories stay under `F:\Alfred` via `app/config.py`
- backend startup failure should surface a user-readable error in the desktop shell
- all internet-provider errors should fail safely without corrupting memory or logs

## Long-Term Maintenance

- keep build scripts deterministic
- avoid moving core business logic into native code
- isolate packaging concerns from HELX logic
- make every external binary reproducible from scripts in `scripts/`
