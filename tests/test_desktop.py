"""Offline tests for PyInstaller-safe paths and native desktop window lifecycle."""

import socket
import sys
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from helxai import cli, config, desktop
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


def test_desktop_launch_free_port_and_clean_shutdown(monkeypatch):
    class _StubBrain:
        last_provider = "local"
        session_identity = "Helx"
        session_mode = "normal"
        preferred_response_style = "concise"

        def get_provider_status(self):
            return {"local": True}

    class _StubOrchestrator:
        last_trace = {"route": ["stub"], "latency_ms": 1}

        def get_avatar_state(self):
            return {"mood": "neutral"}

    monkeypatch.setattr(HelxHTTPRequestHandler, "brain_instances", {"global": _StubBrain()})
    monkeypatch.setattr(HelxHTTPRequestHandler, "orchestrator_instance", _StubOrchestrator())
    monkeypatch.setattr(HelxHTTPRequestHandler, "conversation_store_instance", object())

    recorded = {}

    def _fake_create_window(title, url, width=None, height=None, min_size=None):
        recorded["title"] = title
        recorded["url"] = url
        recorded["width"] = width
        recorded["height"] = height
        recorded["min_size"] = min_size

    def _fake_start():
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{recorded['url']}/api/status", timeout=3.0) as resp:
            recorded["status_while_open"] = resp.status

    fake_webview = SimpleNamespace(create_window=_fake_create_window, start=_fake_start)
    monkeypatch.setattr(desktop, "_import_webview", lambda: fake_webview)

    exit_code = desktop.launch_desktop(host="127.0.0.1", port=0, ready_timeout=5.0)
    assert exit_code == 0
    assert recorded["title"] == "HelxAI Studio"
    assert recorded["width"] == 1280
    assert recorded["height"] == 820
    assert recorded["min_size"] == (960, 640)
    assert recorded["status_while_open"] == 200

    port = int(recorded["url"].rsplit(":", 1)[1])
    assert port > 0

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with pytest.raises((urllib.error.URLError, OSError)):
        opener.open(f"{recorded['url']}/api/status", timeout=1.0)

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


def test_cli_desktop_flag_dispatches_to_launcher(monkeypatch):
    calls = []

    def _fake_launch_desktop(host="127.0.0.1", port=0, browser_fallback=False, ready_timeout=15.0):
        calls.append((host, port, browser_fallback))
        return 0

    monkeypatch.setattr(desktop, "launch_desktop", _fake_launch_desktop)

    assert cli.main(["--desktop"]) == 0
    assert calls == [("127.0.0.1", 0, False)]
