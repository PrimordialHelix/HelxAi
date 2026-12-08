#!/usr/bin/env python3
"""
Startup verification and installer bootstrap for HelxAI.
"""

from __future__ import annotations

import importlib.metadata
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

PROJECT_DIR = Path(__file__).resolve().parent
REQUIREMENTS_FILE = PROJECT_DIR / "requirements.txt"
MIN_PYTHON = (3, 10)
REQUIRED_DIRS = ("app", "config", "data", "memory", "ui", "LogCon", "Helx", "Helx\\HelxAi", "Helx\\Ollama")
REQUIRED_FILES = (
    "main.py",
    "requirements.txt",
    "launch_helxai.bat",
    "ui/helx_integrated.html",
)
PIP_INSTALL_FLAGS = ("--disable-pip-version-check", "--no-input")
BOOTSTRAP_TOOLS = ("pip", "setuptools", "wheel")


def _run_command(args: Sequence[str], capture_output: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(args),
        cwd=PROJECT_DIR,
        check=False,
        capture_output=capture_output,
        text=True,
    )


def _read_requirements() -> List[str]:
    if not REQUIREMENTS_FILE.exists():
        return []

    requirements: List[str] = []
    for line in REQUIREMENTS_FILE.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        requirements.append(cleaned)
    return requirements


def _package_name(requirement: str) -> str:
    cleaned = requirement.split(";", 1)[0].strip()
    cleaned = re.split(r"(==|>=|<=|~=|!=|>|<)", cleaned, maxsplit=1)[0].strip()
    if "[" in cleaned:
        cleaned = cleaned.split("[", 1)[0].strip()
    return cleaned


def _is_installed(package_name: str) -> bool:
    if not package_name:
        return True
    try:
        importlib.metadata.version(package_name)
        return True
    except importlib.metadata.PackageNotFoundError:
        return False


def _format_failure(result: subprocess.CompletedProcess) -> str:
    error_output = (result.stderr or result.stdout or "").strip()
    return error_output or "Unknown installation error."


def _ensure_pip() -> bool:
    result = _run_command([sys.executable, "-m", "pip", "--version"])
    if result.returncode == 0:
        return True

    print("pip is not available. Attempting to bootstrap pip...")
    ensure_result = _run_command([sys.executable, "-m", "ensurepip", "--upgrade"])
    if ensure_result.returncode == 0:
        print("pip bootstrapped successfully.")
        return True

    print("Unable to initialize pip automatically.")
    print(_format_failure(ensure_result))
    return False


def _ensure_bootstrap_tools() -> bool:
    missing_tools = [tool for tool in BOOTSTRAP_TOOLS if not _is_installed(tool)]
    if not missing_tools:
        print("Installer tools are ready.")
        return True

    print("Repairing installer tools...")
    result = _run_command(
        [sys.executable, "-m", "pip", "install", *PIP_INSTALL_FLAGS, "--upgrade", *missing_tools]
    )
    if result.returncode == 0:
        print("Installer tools updated.")
        return True

    print("Installer tools could not be fully updated.")
    print(_format_failure(result))
    print("Continuing with existing pip setup.")
    return False


def _install_requirement(requirement: str) -> Tuple[bool, str]:
    print(f"  - Installing {requirement}")
    result = _run_command([sys.executable, "-m", "pip", "install", *PIP_INSTALL_FLAGS, requirement])
    if result.returncode == 0:
        return True, ""
    return False, _format_failure(result)


def _install_missing(requirements: List[str]) -> Tuple[bool, List[str]]:
    missing = [req for req in requirements if not _is_installed(_package_name(req))]
    if not missing:
        print("All requirements satisfied.")
        return True, []

    if not _ensure_pip():
        return False, missing

    if not _ensure_bootstrap_tools():
        return False, missing

    print("Installing missing packages...")
    failed: List[str] = []
    for requirement in missing:
        success, error_output = _install_requirement(requirement)
        if not success:
            failed.append(requirement)
            print(f"    Failed: {requirement}")
            if error_output:
                print(f"    {error_output}")

    if failed:
        print("Some packages could not be installed.")
        return False, failed

    print("All requirements satisfied.")
    return True, []


def _ensure_project_structure() -> bool:
    print("Checking HelxAI files and folders...")
    ok = True

    for relative_dir in REQUIRED_DIRS:
        path = PROJECT_DIR / relative_dir
        path.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            print(f"Missing required directory: {relative_dir}")
            ok = False

    for relative_file in REQUIRED_FILES:
        path = PROJECT_DIR / relative_file
        if not path.exists():
            print(f"Missing required file: {relative_file}")
            ok = False

    return ok


def _environment_summary() -> None:
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    print(f"Project directory: {PROJECT_DIR}")
    print(f"Python executable: {sys.executable}")
    print(f"Python version OK: {sys.version.split()[0]}")
    print(f"Virtual environment: {'yes' if in_venv else 'no'}")


def _show_pip_version() -> None:
    result = _run_command([sys.executable, "-m", "pip", "--version"])
    if result.returncode == 0 and result.stdout.strip():
        print(result.stdout.strip())


def check_environment() -> int:
    print("Checking HelxAI dependencies...")

    if sys.version_info < MIN_PYTHON:
        print(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or later is required. "
            f"Current version: {sys.version.split()[0]}"
        )
        return 1

    _environment_summary()

    if not _ensure_project_structure():
        print("Project structure check failed.")
        return 1

    if not _ensure_pip():
        return 1

    _show_pip_version()

    _ensure_bootstrap_tools()

    requirements = _read_requirements()
    if not requirements:
        print("No requirements listed. Continuing.")
        return 0

    success, failed = _install_missing(requirements)
    if not success:
        print("Dependency setup finished with errors.")
        if failed:
            print("Still missing:")
            for requirement in failed:
                print(f"  - {requirement}")
        return 1

    print("HelxAI startup check completed successfully.")
    return 0


if __name__ == "__main__":
    os.chdir(PROJECT_DIR)
    raise SystemExit(check_environment())