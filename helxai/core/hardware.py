"""Cross-platform hardware profiler with zero-console-flash subprocess probing."""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Optional


def detect_cpu_info() -> Dict[str, object]:
    """Detect CPU name, core counts, and architecture without spawning consoles."""
    logical_cores = os.cpu_count() or 1
    physical_cores = logical_cores
    architecture = platform.machine() or "unknown"
    cpu_name = platform.processor().strip()

    if not cpu_name and os.name == "nt":
        cpu_name = os.environ.get("PROCESSOR_IDENTIFIER", "").strip()

    if os.name != "nt":
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.exists():
            try:
                core_ids = set()
                for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if not cpu_name and line.lower().startswith("model name"):
                        _, _, value = line.partition(":")
                        if value.strip():
                            cpu_name = value.strip()
                    elif line.lower().startswith("core id"):
                        _, _, value = line.partition(":")
                        if value.strip():
                            core_ids.add(value.strip())
                if core_ids:
                    physical_cores = len(core_ids)
            except OSError:
                pass

    return {
        "name": cpu_name or "Unknown CPU",
        "physical_cores": max(1, int(physical_cores)),
        "logical_cores": max(1, int(logical_cores)),
        "architecture": architecture,
    }


def detect_ram_info() -> Dict[str, float]:
    """Detect total and available RAM in GB using stdlib OS interfaces."""
    if os.name == "nt":
        try:
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return {
                    "total_gb": round(stat.ullTotalPhys / (1024**3), 1),
                    "available_gb": round(stat.ullAvailPhys / (1024**3), 1),
                }
        except Exception:
            return {"total_gb": 8.0, "available_gb": 4.0}

    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        try:
            total_kb = None
            avail_kb = None
            for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("MemTotal:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        total_kb = int(parts[1])
                elif line.startswith("MemAvailable:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        avail_kb = int(parts[1])
            if total_kb is not None:
                total_gb = round(total_kb / (1024**2), 1)
                avail_gb = round((avail_kb if avail_kb is not None else total_kb // 2) / (1024**2), 1)
                return {"total_gb": total_gb, "available_gb": avail_gb}
        except (OSError, ValueError):
            pass

    if hasattr(os, "sysconf"):
        try:
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            if isinstance(pages, int) and isinstance(page_size, int) and pages > 0:
                total_gb = round((pages * page_size) / (1024**3), 1)
                return {"total_gb": total_gb, "available_gb": round(total_gb * 0.5, 1)}
        except (OSError, ValueError):
            pass

    return {"total_gb": 8.0, "available_gb": 4.0}


def detect_gpu_info() -> Dict[str, object]:
    """Detect NVIDIA GPU and VRAM via nvidia-smi without flashing a console window."""
    fallback = {
        "name": "CPU only",
        "vendor": "None",
        "vram_gb": 0.0,
        "available": False,
    }
    cmd = [
        "nvidia-smi",
        "--query-gpu=name,memory.total",
        "--format=csv,noheader,nounits",
    ]
    kwargs: Dict[str, object] = {
        "capture_output": True,
        "text": True,
        "timeout": 3,
        "shell": False,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    try:
        result = subprocess.run(cmd, **kwargs)
    except (OSError, subprocess.SubprocessError):
        return fallback

    if result.returncode != 0 or not (result.stdout or "").strip():
        return fallback

    first_line = result.stdout.strip().splitlines()[0]
    parts = [part.strip() for part in first_line.split(",")]
    if len(parts) < 2:
        return fallback

    gpu_name = parts[0] or "NVIDIA GPU"
    try:
        vram_mb = float(parts[1])
    except ValueError:
        return fallback

    return {
        "name": gpu_name,
        "vendor": "NVIDIA",
        "vram_gb": round(vram_mb / 1024.0, 1),
        "available": True,
    }


def detect_storage_info(target_dir: Optional[Path | str] = None) -> Dict[str, object]:
    """Detect free and total disk space on the drive holding target_dir."""
    probe = Path(target_dir).expanduser().resolve() if target_dir is not None else Path.cwd()
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    try:
        usage = shutil.disk_usage(probe)
        return {
            "path": str(probe),
            "free_gb": round(usage.free / (1024**3), 1),
            "total_gb": round(usage.total / (1024**3), 1),
            "free_bytes": int(usage.free),
            "total_bytes": int(usage.total),
        }
    except OSError:
        return {
            "path": str(probe),
            "free_gb": 0.0,
            "total_gb": 0.0,
            "free_bytes": 0,
            "total_bytes": 0,
        }


def compute_fit_budget_gb(ram_total_gb: float, gpu_vram_gb: float) -> float:
    """Compute recommended local model budget in GB from VRAM (>= 4 GB) or RAM."""
    if float(gpu_vram_gb) >= 4.0:
        return round(float(gpu_vram_gb) * 0.85, 1)
    return round(float(ram_total_gb) * 0.65, 1)


def classify_model_fit(model_size_gb: float, profile: Dict[str, object]) -> Dict[str, str]:
    """Classify a model size against detected GPU VRAM and system RAM."""
    size = float(model_size_gb)
    gpu = profile.get("gpu", {}) if isinstance(profile, dict) else {}
    ram = profile.get("ram", {}) if isinstance(profile, dict) else {}
    vram_gb = float(gpu.get("vram_gb", 0.0) or 0.0)
    ram_total_gb = float(ram.get("total_gb", 0.0) or 0.0)

    if vram_gb >= 4.0 and size <= round(vram_gb * 0.85, 1):
        return {"status": "fits_gpu", "label": "Runs on your PC"}
    if size <= round(ram_total_gb * 0.75, 1):
        return {"status": "fits_ram", "label": "Runs on CPU (RAM)"}
    return {"status": "too_large", "label": "Needs more memory"}


def get_hardware_profile(models_dir: Optional[Path | str] = None) -> Dict[str, object]:
    """Return structured CPU, RAM, GPU, storage, and model-fit budget profile."""
    cpu = detect_cpu_info()
    ram = detect_ram_info()
    gpu = detect_gpu_info()
    storage = detect_storage_info(models_dir)
    fit_budget_gb = compute_fit_budget_gb(ram["total_gb"], float(gpu["vram_gb"]))
    return {
        "cpu": cpu,
        "ram": ram,
        "gpu": gpu,
        "storage": storage,
        "fit_budget_gb": fit_budget_gb,
    }
