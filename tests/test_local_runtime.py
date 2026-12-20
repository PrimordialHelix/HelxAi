import subprocess
import threading
import time
from http.server import ThreadingHTTPServer

import pytest
import requests

import helxai.core.config as config_module
import helxai.providers.local_runtime as local_runtime
from helxai.features.models import ModelManager
from helxai.providers import offline_model
from helxai.providers.local_runtime import (
    LocalRuntimeManager,
    compute_runtime_flags,
    validate_gguf_model_path,
)
from helxai.server.app import HelxHTTPRequestHandler

_HTTP = "http"


class _DummyHealthResponse:
    def __init__(self, status_code=200):
        self.status_code = status_code


class _FakeProcess:
    def __init__(self, pid=43210, hang_on_terminate=False):
        self.pid = pid
        self.hang_on_terminate = hang_on_terminate
        self._returncode = None
        self.terminated = False
        self.killed = False

    def poll(self):
        return self._returncode

    def terminate(self):
        self.terminated = True
        if not self.hang_on_terminate:
            self._returncode = 0

    def wait(self, timeout=None):
        if self._returncode is None and self.hang_on_terminate:
            raise subprocess.TimeoutExpired(cmd="llama-server", timeout=timeout or 3.0)
        return self._returncode if self._returncode is not None else 0

    def kill(self):
        self.killed = True
        self._returncode = -9


def test_compute_runtime_flags_cpu_only_8gb():
    hw = {
        "cpu": {"physical_cores": 4, "logical_cores": 8},
        "ram": {"total_gb": 8.0, "available_gb": 4.0},
        "gpu": {"available": False, "vram_gb": 0.0, "name": "CPU only"},
    }
    flags = compute_runtime_flags(1.7, hw)
    assert flags["gpu_layers"] == 0
    assert flags["threads"] == 3
    assert flags["ctx_size"] == 4096
    assert flags["flash_attn"] is False
    assert flags["mlock"] is False


def test_compute_runtime_flags_rtx_4050_6gb_full_and_partial():
    hw = {
        "cpu": {"physical_cores": 6, "logical_cores": 12},
        "ram": {"total_gb": 16.0, "available_gb": 10.0},
        "gpu": {"available": True, "vram_gb": 6.0, "name": "RTX 4050"},
    }
    small_flags = compute_runtime_flags(2.6, hw)
    assert small_flags["gpu_layers"] == 99
    assert small_flags["threads"] == 5
    assert small_flags["ctx_size"] == 8192
    assert small_flags["flash_attn"] is True

    larger_flags = compute_runtime_flags(5.5, hw)
    assert 0 < larger_flags["gpu_layers"] < 99
    assert larger_flags["flash_attn"] is True


def test_compute_runtime_flags_16gb_gpu_and_overrides():
    hw = {
        "cpu": {"physical_cores": 8, "logical_cores": 16},
        "ram": {"total_gb": 32.0, "available_gb": 24.0},
        "gpu": {"available": True, "vram_gb": 16.0, "name": "RTX 4080"},
    }
    auto_flags = compute_runtime_flags(8.0, hw)
    assert auto_flags["gpu_layers"] == 99
    assert auto_flags["threads"] == 7
    assert auto_flags["ctx_size"] == 8192
    assert auto_flags["flash_attn"] is True

    cpu_override = compute_runtime_flags(
        8.0,
        hw,
        {"gpu_mode": "cpu", "cpu_threads": 4, "ctx_size": 2048},
    )
    assert cpu_override["gpu_layers"] == 0
    assert cpu_override["threads"] == 4
    assert cpu_override["ctx_size"] == 2048
    assert cpu_override["flash_attn"] is False


def test_validate_gguf_model_path_rejects_traversal_and_non_gguf(tmp_path):
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError, match="extension"):
        validate_gguf_model_path(txt_file)

    with pytest.raises(ValueError, match="traversal"):
        validate_gguf_model_path(str(tmp_path / ".." / "escape.gguf"))

    gguf = tmp_path / "model.gguf"
    gguf.write_bytes(b"GGUF")
    assert validate_gguf_model_path(gguf, allowed_dir=tmp_path) == gguf.resolve()


def test_silent_launch_unload_and_idle_timeout(tmp_path, monkeypatch):
    fake_bin = tmp_path / "llama-server.exe"
    fake_bin.write_bytes(b"MZ")
    gguf = tmp_path / "tiny.gguf"
    gguf.write_bytes(b"GGUF" * 1024)

    captured = {}
    fake_proc = _FakeProcess(pid=7777, hang_on_terminate=True)

    def fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return fake_proc

    monkeypatch.setattr(local_runtime, "find_llama_server_binary", lambda: fake_bin)
    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(requests, "get", lambda url, timeout=None: _DummyHealthResponse(200))

    hw = {
        "cpu": {"physical_cores": 6, "logical_cores": 12},
        "ram": {"total_gb": 16.0, "available_gb": 10.0},
        "gpu": {"available": True, "vram_gb": 6.0, "name": "RTX 4050"},
    }
    manager = LocalRuntimeManager(idle_unload_minutes=1)
    status = manager.start(gguf, settings={"gpu_mode": "auto", "idle_unload_minutes": 1}, hardware=hw)

    assert status["running"] is True
    assert status["pid"] == 7777
    assert status["base_url"].startswith(f"{_HTTP}://127.0.0.1:")
    assert captured["kwargs"]["shell"] is False
    if local_runtime.os.name == "nt":
        assert captured["kwargs"]["creationflags"] == getattr(
            subprocess, "CREATE_NO_WINDOW", 0x08000000
        )
    assert "--host" in captured["cmd"]
    host_idx = captured["cmd"].index("--host")
    assert captured["cmd"][host_idx + 1] == "127.0.0.1"
    assert "--flash-attn" in captured["cmd"]
    assert "--mlock" not in captured["cmd"]

    # Confirm offline_model prefers running LocalRuntimeManager base_url.
    monkeypatch.setattr(local_runtime, "_DEFAULT_RUNTIME_MANAGER", manager)
    assert offline_model._local_openai_base_url() == status["base_url"]

    # Trigger idle timeout and verify terminate -> kill fallback works cleanly.
    manager._last_activity = time.monotonic() - 120.0
    manager._on_idle_timeout()
    assert fake_proc.terminated is True
    assert fake_proc.killed is True
    assert manager.running is False


@pytest.fixture()
def runtime_server(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "get_writable_data_dir", lambda: tmp_path)
    runtime_mgr = LocalRuntimeManager(idle_unload_minutes=10)
    model_mgr = ModelManager(models_dir=tmp_path / "models")

    class RuntimeRouteHandler(HelxHTTPRequestHandler):
        local_runtime_instance = runtime_mgr
        model_manager_instance = model_mgr

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), RuntimeRouteHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"{_HTTP}://127.0.0.1:{port}", runtime_mgr
    finally:
        runtime_mgr.unload()
        server.shutdown()
        server.server_close()


def test_runtime_status_unload_and_settings_routes(runtime_server, monkeypatch):
    base_url, runtime_mgr = runtime_server
    monkeypatch.setattr(local_runtime, "find_llama_server_binary", lambda: None)

    resp = requests.get(f"{base_url}/api/runtime/status", timeout=5)
    assert resp.status_code == 200
    body = resp.json()
    assert body["binary_found"] is False
    assert "winget install llama.cpp" in body["install_hint"]
    assert body["running"] is False

    unload_resp = requests.post(f"{base_url}/api/models/unload", timeout=5)
    assert unload_resp.status_code == 200
    assert unload_resp.json()["runtime"]["running"] is False

    save_resp = requests.post(
        f"{base_url}/api/settings",
        json={
            "gpu_mode": "cpu",
            "cpu_threads": 4,
            "ctx_size": 4096,
            "idle_unload_minutes": 15,
        },
        timeout=5,
    )
    assert save_resp.status_code == 200
    saved = save_resp.json()["settings"]
    assert saved["gpu_mode"] == "cpu"
    assert saved["cpu_threads"] == 4
    assert saved["ctx_size"] == 4096
    assert saved["idle_unload_minutes"] == 15

    bad_resp = requests.post(
        f"{base_url}/api/settings",
        json={"gpu_mode": "quantum"},
        timeout=5,
    )
    assert bad_resp.status_code == 400
