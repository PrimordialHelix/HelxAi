# HELX Desktop Build

```powershell
python scripts\desktop_doctor.py
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_sidecar.ps1
```

Equivalent direct PyInstaller command:

```powershell
python -m PyInstaller --noconfirm --clean helx_backend.spec
```

```powershell
npm install
npm run desktop:build
```

```powershell
npm run tauri:dev
```

```powershell
python app\helx_sidecar.py --port 8080 --quiet
```

## If No `.exe` Appears

```powershell
python scripts\desktop_doctor.py
```

Common blocker now:

- Visual C++ Build Tools are still installing or `link.exe` is not yet available

Check:

```powershell
Get-ChildItem -Path (if ($env:BUILD_TOOLS_ROOT) { $env:BUILD_TOOLS_ROOT } else { Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\2022\BuildTools" }) -Recurse -Filter link.exe
```

Once `link.exe` exists, run:

```powershell
npm run desktop:build
```

## Production Notes

- HELX runtime/state stays under the configured runtime root through `app/config.py`
- backend sidecar is built from `app/helx_sidecar.py`
- primary backend executable is copied to:
  - `<project-root>/helx_backend.exe`
- PyInstaller diagnostics live at:
  - `build\helx_backend\warn-helx_backend.txt`
  - `build\helx_backend\xref-helx_backend.html`
- packaged desktop app still uses internet AI providers
- stronger web search now uses multiple fallback sources
- full architecture doc:
  - `docs/DESKTOP_ARCHITECTURE.md`
