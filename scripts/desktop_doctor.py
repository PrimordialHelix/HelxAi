import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_check(label: str, command: list[str]) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except FileNotFoundError:
        return False, f"{label}: missing"
    except Exception as error:
        return False, f"{label}: error: {error}"

    output = (completed.stdout or completed.stderr or "").strip()
    if completed.returncode == 0:
        return True, f"{label}: ok: {output.splitlines()[0] if output else 'available'}"
    return False, f"{label}: failed: {output.splitlines()[0] if output else 'unknown failure'}"


def main() -> int:
    checks: list[tuple[bool, str]] = []

    checks.append((Path(PROJECT_ROOT / "package.json").exists(), "package.json: ok" if Path(PROJECT_ROOT / "package.json").exists() else "package.json: missing"))
    checks.append((Path(PROJECT_ROOT / "src-tauri" / "tauri.conf.json").exists(), "tauri.conf.json: ok" if Path(PROJECT_ROOT / "src-tauri" / "tauri.conf.json").exists() else "tauri.conf.json: missing"))

    cargo_path = shutil.which("cargo")
    checks.append((bool(cargo_path), f"cargo: ok: {cargo_path}" if cargo_path else "cargo: missing"))

    rustc_path = shutil.which("rustc")
    checks.append((bool(rustc_path), f"rustc: ok: {rustc_path}" if rustc_path else "rustc: missing"))

    node_path = shutil.which("node")
    checks.append((bool(node_path), f"node: ok: {node_path}" if node_path else "node: missing"))

    npm_path = shutil.which("npm")
    checks.append((bool(npm_path), f"npm: ok: {npm_path}" if npm_path else "npm: missing"))

    link_path = shutil.which("link")
    checks.append((bool(link_path), f"link.exe: ok: {link_path}" if link_path else "link.exe: missing"))

    pyinstaller_ok, pyinstaller_message = run_check("pyinstaller", [sys.executable, "-m", "PyInstaller", "--version"])
    checks.append((pyinstaller_ok, pyinstaller_message))

    overall_ok = True
    print("HELX Desktop Doctor")
    print("===================")
    for passed, message in checks:
        print(message)
        if not passed:
            overall_ok = False

    print("")
    if overall_ok:
        print("Desktop build prerequisites look ready.")
        return 0

    print("Desktop build is blocked.")
    print("Fix these first:")
    if not cargo_path or not rustc_path:
        print("- Install Rust so `cargo` and `rustc` are available.")
    if not link_path:
        print("- Install Visual C++ Build Tools so `link.exe` is available for Rust/Tauri packaging.")
    if not pyinstaller_ok:
        print("- Fix PyInstaller. It is currently not runnable through `python -m PyInstaller`.")
    if not node_path or not npm_path:
        print("- Install Node.js and npm.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
