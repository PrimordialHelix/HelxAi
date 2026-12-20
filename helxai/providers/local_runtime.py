"""Silent local llama-server process manager with hardware-aware resource tuning."""

from __future__ import annotations

import atexit
import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests

from helxai.core.config import get_resource_path, get_writable_data_dir, load_user_settings
from helxai.core.hardware import get_hardware_profile

_HTTP = "http"
LOOPBACK_HOST = "127.0.0.1"
DEFAULT_IDLE_UNLOAD_MINUTES = 10
INSTALL_HINT = "llama-server is not installed. Run: winget install llama.cpp (or set HELX_LLAMA_SERVER_BIN)."


def _binary_name() -> str:
    return "llama-server.exe" if os.name == "nt" else "llama-server"


def find_llama_server_binary() -> Optional[Path]:
    """Locate the llama-server executable without spawning any console."""
    env_override = os.getenv("HELX_LLAMA_SERVER_BIN", "").strip()
    if env_override:
        candidate = Path(env_override).expanduser()
        if candidate.is_file():
            return candidate.resolve()

    bin_name = _binary_name()
    candidates = [
        get_resource_path("bin", bin_name),
        get_writable_data_dir() / "bin" / bin_name,
    ]
    for path in candidates:
        if path.is_file():
            return path.resolve()

    on_path = shutil.which(bin_name) or shutil.which("llama-server")
    if on_path:
        return Path(on_path).resolve()

    return None


def validate_gguf_model_path(
    model_path: Path | str,
    allowed_dir: Optional[Path | str] = None,
) -> Path:
    """Validate that model_path points to an existing .gguf file with no traversal."""
    raw = str(model_path or "").strip()
    if not raw:
        raise ValueError("Model path must not be empty")
    raw_path = Path(raw)
    if ".." in raw_path.parts:
        raise ValueError("Path traversal is not allowed in model path")
    resolved = raw_path.expanduser().resolve()
    if resolved.suffix.lower() != ".gguf":
        raise ValueError("Model file must have a .gguf extension")
    if not resolved.is_file():
        raise ValueError(f"GGUF model file not found: {resolved}")
    if allowed_dir is not None:
        root = Path(allowed_dir).expanduser().resolve()
        if not resolved.is_relative_to(root):
            raise ValueError("Model path escapes the allowed models directory")
    return resolved


def compute_runtime_flags(
    model_size_gb: float,
    hardware: Dict[str, Any],
    settings: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute safe GPU offload, CPU thread count, context window, and memory flags."""
    cfg = settings if isinstance(settings, dict) else {}
    cpu = hardware.get("cpu", {}) if isinstance(hardware, dict) else {}
    ram = hardware.get("ram", {}) if isinstance(hardware, dict) else {}
    gpu = hardware.get("gpu", {}) if isinstance(hardware, dict) else {}

    size_gb = max(0.1, float(model_size_gb or 0.1))
    physical_cores = max(1, int(cpu.get("physical_cores") or cpu.get("logical_cores") or 2))
    ram_total_gb = float(ram.get("total_gb") or 8.0)
    vram_gb = float(gpu.get("vram_gb") or 0.0)
    gpu_available = bool(gpu.get("available")) and vram_gb > 0.0

    gpu_mode = str(cfg.get("gpu_mode", "auto") or "auto").strip().lower()
    if gpu_mode not in {"auto", "gpu", "cpu"}:
        gpu_mode = "auto"

    if gpu_mode == "cpu":
        gpu_layers = 0
    elif gpu_mode == "gpu":
        gpu_layers = 99
    elif not gpu_available:
        gpu_layers = 0
    elif vram_gb >= size_gb + 1.2:
        gpu_layers = 99
    else:
        usable_vram = max(0.0, vram_gb - 1.2)
        if usable_vram <= 0.0:
            gpu_layers = 0
        else:
            ratio = min(0.95, usable_vram / size_gb)
            gpu_layers = max(4, min(48, int(round(ratio * 32))))

    raw_threads = cfg.get("cpu_threads", 0)
    try:
        override_threads = int(raw_threads or 0)
    except (TypeError, ValueError):
        override_threads = 0
    if override_threads > 0:
        threads = max(1, min(128, override_threads))
    else:
        threads = max(2, physical_cores - 1)

    raw_ctx = cfg.get("ctx_size", 0)
    try:
        override_ctx = int(raw_ctx or 0)
    except (TypeError, ValueError):
        override_ctx = 0
    if override_ctx > 0:
        ctx_size = max(512, min(262144, override_ctx))
    else:
        ctx_size = 8192 if (vram_gb >= 6.0 or ram_total_gb >= 16.0) else 4096

    flash_attn = gpu_layers > 0
    mlock = bool(cfg.get("mlock", False))

    return {
        "gpu_mode": gpu_mode,
        "gpu_layers": gpu_layers,
        "threads": threads,
        "ctx_size": ctx_size,
        "flash_attn": flash_attn,
        "mlock": mlock,
    }


def _find_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((LOOPBACK_HOST, 0))
        return int(sock.getsockname()[1])


class LocalRuntimeManager:
    """Manage a single loopback llama-server child process with idle auto-unload."""

    def __init__(self, idle_unload_minutes: int = DEFAULT_IDLE_UNLOAD_MINUTES):
        self._lock = threading.RLock()
        self._process: Optional[subprocess.Popen] = None
        self._port: Optional[int] = None
        self._active_model_path: Optional[Path] = None
        self._active_flags: Dict[str, Any] = {}
        self._idle_unload_minutes = max(0, int(idle_unload_minutes))
        self._idle_timer: Optional[threading.Timer] = None
        self._last_activity = 0.0

    def _is_process_alive(self) -> bool:
        return self._process is not None and self._process.poll() is None

    @property
    def running(self) -> bool:
        with self._lock:
            return self._is_process_alive()

    @property
    def base_url(self) -> str:
        with self._lock:
            if not self._is_process_alive() or self._port is None:
                return ""
            return f"{_HTTP}://{LOOPBACK_HOST}:{self._port}/v1"

    @property
    def active_model_path(self) -> str:
        with self._lock:
            if not self._is_process_alive() or self._active_model_path is None:
                return ""
            return str(self._active_model_path)

    @property
    def pid(self) -> Optional[int]:
        with self._lock:
            if not self._is_process_alive() or self._process is None:
                return None
            return int(self._process.pid)

    def _cancel_idle_timer(self) -> None:
        if self._idle_timer is not None:
            self._idle_timer.cancel()
            self._idle_timer = None

    def _schedule_idle_timer(self) -> None:
        self._cancel_idle_timer()
        if self._idle_unload_minutes <= 0 or not self._is_process_alive():
            return
        delay_seconds = float(self._idle_unload_minutes) * 60.0
        timer = threading.Timer(delay_seconds, self._on_idle_timeout)
        timer.daemon = True
        timer.start()
        self._idle_timer = timer

    def _on_idle_timeout(self) -> None:
        with self._lock:
            if not self._is_process_alive():
                self._cancel_idle_timer()
                return
            idle_limit = float(self._idle_unload_minutes) * 60.0
            if idle_limit <= 0:
                return
            if (time.monotonic() - self._last_activity) >= idle_limit:
                self.unload()
            else:
                self._schedule_idle_timer()

    def touch_activity(self) -> None:
        """Record active inference traffic and reset the idle auto-unload timer."""
        with self._lock:
            self._last_activity = time.monotonic()
            if self._is_process_alive():
                self._schedule_idle_timer()

    def _poll_health(self, port: int, timeout: float = 30.0, interval: float = 0.2) -> bool:
        health_url = f"{_HTTP}://{LOOPBACK_HOST}:{port}/health"
        deadline = time.monotonic() + max(0.2, float(timeout))
        while time.monotonic() < deadline:
            if not self._is_process_alive():
                return False
            try:
                response = requests.get(health_url, timeout=1.5)
                if response.status_code == 200:
                    return True
            except requests.exceptions.RequestException:
                pass
            time.sleep(interval)
        return False

    def start(
        self,
        model_path: Path | str,
        *,
        settings: Optional[Dict[str, Any]] = None,
        hardware: Optional[Dict[str, Any]] = None,
        allowed_dir: Optional[Path | str] = None,
        ready_timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """Validate model_path, compute hardware flags, and launch llama-server silently."""
        resolved_model = validate_gguf_model_path(model_path, allowed_dir=allowed_dir)
        binary = find_llama_server_binary()
        if binary is None:
            raise FileNotFoundError(INSTALL_HINT)

        effective_settings = settings
        if effective_settings is None:
            try:
                effective_settings = load_user_settings().get("settings", {})
            except Exception:
                effective_settings = {}
        effective_hardware = hardware if hardware is not None else get_hardware_profile()
        model_size_gb = round(resolved_model.stat().st_size / (1024**3), 2)
        flags = compute_runtime_flags(model_size_gb, effective_hardware, effective_settings)

        idle_minutes = effective_settings.get("idle_unload_minutes", self._idle_unload_minutes)
        try:
            self._idle_unload_minutes = max(0, int(idle_minutes))
        except (TypeError, ValueError):
            self._idle_unload_minutes = DEFAULT_IDLE_UNLOAD_MINUTES

        with self._lock:
            if (
                self._is_process_alive()
                and self._active_model_path == resolved_model
                and self._active_flags == flags
            ):
                self.touch_activity()
                return self.get_status()

            self.unload()
            port = _find_free_loopback_port()
            cmd = [
                str(binary),
                "-m",
                str(resolved_model),
                "--host",
                LOOPBACK_HOST,
                "--port",
                str(port),
                "-ngl",
                str(flags["gpu_layers"]),
                "-t",
                str(flags["threads"]),
                "-c",
                str(flags["ctx_size"]),
            ]
            if flags["flash_attn"]:
                cmd.append("--flash-attn")
            if flags["mlock"]:
                cmd.append("--mlock")

            popen_kwargs: Dict[str, Any] = {
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
                "shell": False,
            }
            if os.name == "nt":
                popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

            self._process = subprocess.Popen(cmd, **popen_kwargs)
            self._port = port
            self._active_model_path = resolved_model
            self._active_flags = dict(flags)
            self._last_activity = time.monotonic()

            if not self._poll_health(port, timeout=ready_timeout):
                self.unload()
                raise RuntimeError(
                    f"llama-server failed to become ready on {LOOPBACK_HOST}:{port} within {ready_timeout:.1f}s"
                )

            self._schedule_idle_timer()
            return self.get_status()

    def unload(self) -> Dict[str, Any]:
        """Terminate the running llama-server process cleanly and free VRAM/RAM."""
        with self._lock:
            self._cancel_idle_timer()
            proc = self._process
            self._process = None
            self._port = None
            self._active_model_path = None
            self._active_flags = {}

            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        pass
                except OSError:
                    pass

            return self.get_status()

    def get_status(self) -> Dict[str, Any]:
        """Return current binary availability, process state, active model, and tuning flags."""
        with self._lock:
            binary = find_llama_server_binary()
            alive = self._is_process_alive()
            if not alive and self._process is not None:
                self._cancel_idle_timer()
                self._process = None
                self._port = None
                self._active_model_path = None
                self._active_flags = {}

            return {
                "binary_found": binary is not None,
                "binary_path": str(binary) if binary is not None else "",
                "install_hint": "" if binary is not None else INSTALL_HINT,
                "running": alive,
                "pid": int(self._process.pid) if alive and self._process is not None else None,
                "base_url": f"{_HTTP}://{LOOPBACK_HOST}:{self._port}/v1"
                if alive and self._port is not None
                else "",
                "active_model_path": str(self._active_model_path)
                if alive and self._active_model_path is not None
                else "",
                "active_model_name": self._active_model_path.name
                if alive and self._active_model_path is not None
                else "",
                "flags": dict(self._active_flags) if alive else {},
                "idle_unload_minutes": self._idle_unload_minutes,
            }


_DEFAULT_RUNTIME_MANAGER: Optional[LocalRuntimeManager] = None
_MANAGER_LOCK = threading.Lock()


def get_local_runtime_manager() -> LocalRuntimeManager:
    """Return the process-wide LocalRuntimeManager singleton."""
    global _DEFAULT_RUNTIME_MANAGER
    with _MANAGER_LOCK:
        if _DEFAULT_RUNTIME_MANAGER is None:
            _DEFAULT_RUNTIME_MANAGER = LocalRuntimeManager()
        return _DEFAULT_RUNTIME_MANAGER


def shutdown_local_runtime() -> None:
    """Unload the process-wide llama-server runtime during app or desktop exit."""
    global _DEFAULT_RUNTIME_MANAGER
    with _MANAGER_LOCK:
        manager = _DEFAULT_RUNTIME_MANAGER
    if manager is not None:
        manager.unload()


atexit.register(shutdown_local_runtime)
