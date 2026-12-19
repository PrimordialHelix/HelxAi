"""Offline tests for PyInstaller-safe paths and native desktop window lifecycle."""

import json
import socket
import sys
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from helxai import cli, desktop
from helxai.core import config
from helxai.server.app import HelxHTTPRequestHandler


def test_frozen_meipass_resource_paths(tmp_path, monkeypatch):
    bundle_dir = tmp_path / "meipass_bundle"
    bundle_dir.mkdir()

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle_dir), raising=False)

    assert config.is_frozen() is True
    assert config.get_bundle_root() == bundle_dir.resolve()

    assets = config.get_bundled_asset_paths()
    assert assets["ui"] == (bundle_dir / "ui").resolve()
    assert assets["knowledge"] == (bundle_dir / "knowledge").resolve()
    assert assets["assets"] == (bundle_dir / "assets").resolve()
    assert config.get_resource_path("ui", "index.html") == (bundle_dir / "ui" / "index.html").resolve()

    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)

    assert config.is_frozen() is False
    assert config.get_bundle_root() == config.PROJECT_DIR
    assert config.get_resource_path("ui") == config.PROJECT_DIR / "ui"


def test_frozen_writable_user_data_paths(tmp_path, monkeypatch):
    local_app_data = tmp_path / "LocalAppData"
    local_app_data.mkdir()

    monkeypatch.delenv("HELX_DATA_DIR", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    expected_root = (local_app_data / "HelxAI").resolve()
    assert config.get_writable_data_dir() == expected_root

    paths = config.get_user_data_paths()
    assert paths["root"] == expected_root
    assert paths["conversations"] == expected_root / "conversations"
    assert paths["memory"] == expected_root / "memory"
    assert paths["settings"] == expected_root / "settings.json"
    assert paths["models"] == expected_root / "models"

    custom_dir = tmp_path / "custom_data"
    monkeypatch.setenv("HELX_DATA_DIR", str(custom_dir))
    assert config.get_writable_data_dir() == custom_dir.resolve()

    monkeypatch.delenv("HELX_DATA_DIR", raising=False)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert config.get_writable_data_dir() == (config.PROJECT_DIR / "data").resolve()


def test_health_endpoint_and_wait_for_server_ready_avoid_heavy_init(monkeypatch):
    def _fail_if_called(*args, **kwargs):
        raise AssertionError("Heavy dependency should not initialize on /api/health")

    monkeypatch.setattr(HelxHTTPRequestHandler, "_get_brain", classmethod(_fail_if_called))
    monkeypatch.setattr(HelxHTTPRequestHandler, "_get_orchestrator", classmethod(_fail_if_called))
    monkeypatch.setattr(
        HelxHTTPRequestHandler, "_get_conversation_store", classmethod(_fail_if_called)
    )

    server, thread, port = desktop.start_background_server(host="127.0.0.1", port=0)
    scheme = "http"
    base_url = f"{scheme}://127.0.0.1:{port}"
    try:
        assert desktop.wait_for_server_ready(base_url, timeout=5.0) is True
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{base_url}/api/health", timeout=2.5) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8")) == {"status": "ok"}
    finally:
        desktop.stop_background_server(server, thread)


def test_desktop_launch_free_port_and_clean_shutdown(monkeypatch):
    def _fail_if_called(*args, **kwargs):
        raise AssertionError("Heavy dependency should not initialize during desktop readiness")

    monkeypatch.setattr(HelxHTTPRequestHandler, "_get_brain", classmethod(_fail_if_called))
    monkeypatch.setattr(HelxHTTPRequestHandler, "_get_orchestrator", classmethod(_fail_if_called))
    monkeypatch.setattr(
        HelxHTTPRequestHandler, "_get_conversation_store", classmethod(_fail_if_called)
    )

    recorded = {}

    def _fake_create_window(title, url, width=None, height=None, min_size=None):
        recorded["title"] = title
        recorded["url"] = url
        recorded["width"] = width
        recorded["height"] = height
        recorded["min_size"] = min_size

    def _fake_start():
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{recorded['url']}/api/health", timeout=2.5) as resp:
            recorded["health_while_open"] = resp.status

    fake_webview = SimpleNamespace(create_window=_fake_create_window, start=_fake_start)
    monkeypatch.setattr(desktop, "_import_webview", lambda: fake_webview)

    exit_code = desktop.launch_desktop(host="127.0.0.1", port=0, ready_timeout=5.0)
    assert exit_code == 0
    assert recorded["title"] == "HelxAI Studio"
    assert recorded["width"] == 1280
    assert recorded["height"] == 820
    assert recorded["min_size"] == (960, 640)
    assert recorded["health_while_open"] == 200

    port = int(recorded["url"].rsplit(":", 1)[1])
    assert port > 0

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with pytest.raises((urllib.error.URLError, OSError)):
        opener.open(f"{recorded['url']}/api/health", timeout=1.0)

    # Confirm socket is released cleanly after shutdown.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))


def test_desktop_missing_pywebview_exits_cleanly(monkeypatch, capsys):
    monkeypatch.setattr(desktop, "_import_webview", lambda: None)

    started = []
    monkeypatch.setattr(
        desktop,
        "start_background_server",
        lambda *a, **kw: started.append((a, kw)),
    )

    exit_code = desktop.launch_desktop(host="127.0.0.1", port=0, browser_fallback=False)
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "requirements-desktop.txt" in captured.out
    assert started == []


def test_desktop_frozen_unhandled_error_writes_desktop_log(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("HELX_DATA_DIR", str(tmp_path))

    def _boom(*args, **kwargs):
        raise RuntimeError("simulated startup crash")

    monkeypatch.setattr(desktop, "launch_desktop", _boom)

    assert desktop.main([]) == 1
    log_file = tmp_path / "desktop.log"
    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "Unhandled desktop startup error" in content
    assert "simulated startup crash" in content


def test_cli_desktop_flag_dispatches_to_launcher(monkeypatch):
    calls = []

    def _fake_launch_desktop(host="127.0.0.1", port=0, browser_fallback=False, ready_timeout=15.0):
        calls.append((host, port, browser_fallback))
        return 0

    monkeypatch.setattr(desktop, "launch_desktop", _fake_launch_desktop)

    assert cli.main(["--desktop"]) == 0
    assert calls == [("127.0.0.1", 0, False)]
