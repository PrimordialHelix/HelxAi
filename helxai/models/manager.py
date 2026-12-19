"""Portable model catalog, hardware recommendation, and streaming GGUF downloader."""

from __future__ import annotations

import ctypes
import json
import os
import threading
import time
from pathlib import Path
from typing import Dict, Optional

import requests

_HF_HOST = "huggingface.co"

MODEL_CATALOG: Dict[str, Dict[str, object]] = {
    "lfm3-1.7b": {
        "id": "lfm3-1.7b",
        "name": "LFM3 1.7B",
        "repo": "LiquidAI/LFM3-1.7B-GGUF",
        "filename": "LFM3-1.7B-Q4_K_M.gguf",
        "size_bytes": 1_150_000_000,
        "size_label": "~1.1 GB",
        "tag": "Lightweight / 4-8 GB RAM & CPU",
        "min_ram_gb": 4,
    },
    "lfm2.5-2.6b": {
        "id": "lfm2.5-2.6b",
        "name": "LFM2.5 2.6B",
        "repo": "LiquidAI/LFM2.5-2.6B-GGUF",
        "filename": "LFM2.5-2.6B-Q4_K_M.gguf",
        "size_bytes": 1_750_000_000,
        "size_label": "~1.7 GB",
        "tag": "Recommended / 8 GB+ RAM or GPU",
        "min_ram_gb": 8,
    },
}


def _catalog_download_url(entry: Dict[str, object]) -> str:
    repo = str(entry["repo"])
    filename = str(entry["filename"])
    return f"https://{_HF_HOST}/{repo}/resolve/main/{filename}"


def get_models_dir(override: Optional[Path | str] = None) -> Path:
    if override is not None:
        return Path(override).expanduser().resolve()
    env_dir = os.getenv("HELX_MODELS_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    if os.name == "nt":
        local_app_data = os.getenv("LOCALAPPDATA", "").strip()
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return (base / "HelxAI" / "models").resolve()
    return (Path.home() / ".local" / "share" / "helxai" / "models").resolve()


def detect_host_ram_gb() -> float:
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
                return round(stat.ullTotalPhys / (1024**3), 1)
        except Exception:
            return 8.0

    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        try:
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        kb = int(parts[1])
                        return round(kb / (1024**2), 1)
        except (OSError, ValueError):
            pass

    if hasattr(os, "sysconf"):
        try:
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            if isinstance(pages, int) and isinstance(page_size, int) and pages > 0:
                return round((pages * page_size) / (1024**3), 1)
        except (OSError, ValueError):
            pass

    return 8.0


def recommend_model_id(ram_gb: Optional[float] = None) -> str:
    detected = detect_host_ram_gb() if ram_gb is None else float(ram_gb)
    return "lfm2.5-2.6b" if detected >= 8.0 else "lfm3-1.7b"


class ModelManager:
    """Manage allowlisted GGUF downloads, selection, and hardware recommendations."""

    def __init__(self, models_dir: Optional[Path | str] = None) -> None:
        self._explicit_dir = models_dir
        self._lock = threading.RLock()
        self._cancel_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._progress: Dict[str, object] = {
            "status": "idle",
            "model_id": None,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "percent": 0.0,
            "speed_bps": 0.0,
            "error": "",
        }

    @property
    def models_dir(self) -> Path:
        return get_models_dir(self._explicit_dir)

    @property
    def settings_path(self) -> Path:
        return self.models_dir / "settings.json"

    def _load_settings(self) -> Dict[str, object]:
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_settings(self, data: Dict[str, object]) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get_active_model(self) -> Optional[str]:
        settings = self._load_settings()
        active = settings.get("active_model")
        if isinstance(active, str) and active in MODEL_CATALOG:
            if self.model_path(active).exists():
                return active
        for model_id in MODEL_CATALOG:
            if self.model_path(model_id).exists():
                return model_id
        return None

    def model_path(self, model_id: str) -> Path:
        if model_id not in MODEL_CATALOG:
            raise ValueError(f"Unknown model_id: {model_id}")
        filename = str(MODEL_CATALOG[model_id]["filename"])
        return self.models_dir / filename

    def get_status(self) -> Dict[str, object]:
        ram_gb = detect_host_ram_gb()
        recommended = recommend_model_id(ram_gb)
        active = self.get_active_model()
        entries = []
        for model_id, meta in MODEL_CATALOG.items():
            path = self.model_path(model_id)
            installed = path.is_file()
            file_size = path.stat().st_size if installed else 0
            entries.append(
                {
                    "id": model_id,
                    "name": meta["name"],
                    "repo": meta["repo"],
                    "filename": meta["filename"],
                    "size_bytes": meta["size_bytes"],
                    "size_label": meta["size_label"],
                    "tag": meta["tag"],
                    "installed": installed,
                    "file_size_bytes": file_size,
                    "recommended": model_id == recommended,
                    "active": model_id == active,
                }
            )
        with self._lock:
            progress = dict(self._progress)
        return {
            "models_dir": str(self.models_dir),
            "ram_gb": ram_gb,
            "recommended_model": recommended,
            "active_model": active,
            "models": entries,
            "download": progress,
        }

    def select_model(self, model_id: str) -> Dict[str, object]:
        if not isinstance(model_id, str) or model_id not in MODEL_CATALOG:
            raise ValueError("Invalid model_id")
        target = self.model_path(model_id)
        if not target.is_file():
            raise ValueError(f"Model '{model_id}' is not installed")
        settings = self._load_settings()
        settings["active_model"] = model_id
        self._save_settings(settings)
        return self.get_status()

    def start_download(self, model_id: str) -> Dict[str, object]:
        if not isinstance(model_id, str) or model_id not in MODEL_CATALOG:
            raise ValueError("Invalid model_id")
        entry = MODEL_CATALOG[model_id]
        target = self.model_path(model_id)

        with self._lock:
            if self._worker_thread and self._worker_thread.is_alive():
                raise RuntimeError("A model download is already in progress")

            if target.is_file():
                size = target.stat().st_size
                self._progress = {
                    "status": "completed",
                    "model_id": model_id,
                    "downloaded_bytes": size,
                    "total_bytes": size,
                    "percent": 100.0,
                    "speed_bps": 0.0,
                    "error": "",
                }
                return dict(self._progress)

            self._cancel_event.clear()
            self._progress = {
                "status": "downloading",
                "model_id": model_id,
                "downloaded_bytes": 0,
                "total_bytes": int(entry["size_bytes"]),
                "percent": 0.0,
                "speed_bps": 0.0,
                "error": "",
            }
            self._worker_thread = threading.Thread(
                target=self._download_worker,
                args=(entry, target),
                daemon=True,
            )
            self._worker_thread.start()
            return dict(self._progress)

    def cancel_download(self) -> Dict[str, object]:
        with self._lock:
            self._cancel_event.set()
            if self._progress.get("status") == "downloading":
                self._progress["status"] = "cancelling"
            return dict(self._progress)

    def wait_for_download(self, timeout: float = 5.0) -> None:
        thread = self._worker_thread
        if thread is not None:
            thread.join(timeout=timeout)

    def _download_worker(self, entry: Dict[str, object], target: Path) -> None:
        model_id = str(entry["id"])
        url = _catalog_download_url(entry)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        part_path = target.with_name(target.name + ".part")
        start_time = time.monotonic()
        downloaded = 0

        try:
            with requests.get(url, stream=True, timeout=30) as response:
                response.raise_for_status()
                header_len = response.headers.get("Content-Length")
                total_bytes = int(header_len) if header_len and header_len.isdigit() else int(entry["size_bytes"])

                with self._lock:
                    self._progress["total_bytes"] = total_bytes

                with open(part_path, "wb") as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 64):
                        if self._cancel_event.is_set():
                            handle.close()
                            self._cleanup_part(part_path)
                            with self._lock:
                                self._progress.update(
                                    {
                                        "status": "cancelled",
                                        "speed_bps": 0.0,
                                        "error": "",
                                    }
                                )
                            return
                        if not chunk:
                            continue
                        handle.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.monotonic() - start_time, 1e-6)
                        percent = round((downloaded / total_bytes) * 100.0, 2) if total_bytes > 0 else 0.0
                        with self._lock:
                            self._progress.update(
                                {
                                    "downloaded_bytes": downloaded,
                                    "total_bytes": total_bytes,
                                    "percent": min(percent, 100.0),
                                    "speed_bps": round(downloaded / elapsed, 1),
                                }
                            )

            if self._cancel_event.is_set():
                self._cleanup_part(part_path)
                with self._lock:
                    self._progress.update({"status": "cancelled", "speed_bps": 0.0, "error": ""})
                return

            os.replace(part_path, target)
            settings = self._load_settings()
            if not settings.get("active_model"):
                settings["active_model"] = model_id
                self._save_settings(settings)

            with self._lock:
                final_size = target.stat().st_size if target.exists() else downloaded
                self._progress.update(
                    {
                        "status": "completed",
                        "downloaded_bytes": final_size,
                        "total_bytes": final_size,
                        "percent": 100.0,
                        "speed_bps": 0.0,
                        "error": "",
                    }
                )
        except Exception as error:
            self._cleanup_part(part_path)
            with self._lock:
                self._progress.update(
                    {
                        "status": "error",
                        "speed_bps": 0.0,
                        "error": str(error),
                    }
                )

    @staticmethod
    def _cleanup_part(part_path: Path) -> None:
        try:
            if part_path.exists():
                part_path.unlink()
        except OSError:
            pass
