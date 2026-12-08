
#!/usr/bin/env python3
"""
BackendHelx launcher - starts BackHelx.exe subprocess.
"""

import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
BACKHELX_EXE = PROJECT_ROOT / "dist" / "BackHelx.exe"

if not BACKHELX_EXE.exists():
    print(f"BackHelx.exe not found at {BACKHELX_EXE}")
    print("Run 'pyinstaller BackHelx.spec' first")
    sys.exit(1)

print("Starting BackendHelx...")
print("Launching BackHelx core...")

proc = subprocess.Popen(
    [str(BACKHELX_EXE)],
    cwd=str(PROJECT_ROOT),
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0,
    text=True
)

try:
    stdout, stderr = proc.communicate()
    print("BackHelx stdout:", stdout)
    if stderr:
        print("BackHelx stderr:", stderr)
except KeyboardInterrupt:
    proc.terminate()
    print("\nBackendHelx stopped.")

