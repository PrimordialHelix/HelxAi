import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

import helxai.server.app as server_app
from helxai.brain.orchestrator.master_orchestrator import HelxMasterOrchestrator
from helxai.cli import build_parser
from helxai.server.app import HelxHTTPRequestHandler, resolve_bind_host, run_server
from helxai.storage.memory.conversation_store import ConversationStore


class _StubUsageTracker:
    def get_status(self):
        return {"total": {}}

    def get_usage_stats(self):
        return {"total": {}}


class _StubLongTermMemory:
    def get_memory(self):
        return {}


class _StubBrain:
    last_provider = "local"
    long_term_memory = _StubLongTermMemory()

    def get_provider_status(self):
        return {"current_provider": "local", "available_providers": [("local", True)]}


@pytest.fixture()
def security_server(tmp_path):
    store = ConversationStore(
        tmp_path / "conversations.json",
        private_path=tmp_path / "private_conversations.json",
    )
    brain = _StubBrain()
    orchestrator = HelxMasterOrchestrator(tmp_path)
    usage = _StubUsageTracker()

    class SecurityTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = orchestrator
        response_cache = {}

        def __init__(self, *args, **kwargs):
            self.usage_tracker = usage
            self.brain = brain
            self.conversation_store = store
            super(HelxHTTPRequestHandler, self).__init__(*args, **kwargs)

        @classmethod
        def _get_brain(cls, session_key="global"):
            return brain

        def log_message(self, format, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), SecurityTestHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_default_bind_host_is_loopback_with_explicit_overrides(monkeypatch):
    monkeypatch.delenv("HELX_HOST", raising=False)
    assert resolve_bind_host() == "127.0.0.1"

    monkeypatch.setenv("HELX_HOST", "127.0.0.2")
    assert resolve_bind_host() == "127.0.0.2"
    assert resolve_bind_host("127.0.0.3") == "127.0.0.3"

    parsed_default = build_parser().parse_args([])
    assert parsed_default.host is None
    parsed_custom = build_parser().parse_args(["--host", "127.0.0.9", "9090"])
    assert parsed_custom.host == "127.0.0.9"
    assert parsed_custom.port == 9090

    captured = {}

    class _FakeServer:
        def __init__(self, address, handler):
            self.server_address = address
            captured["address"] = address

        def serve_forever(self):
            raise KeyboardInterrupt

        def shutdown(self):
            return

        def server_close(self):
            return

    monkeypatch.delenv("HELX_HOST", raising=False)
    monkeypatch.setattr(server_app, "HelxHTTPServer", _FakeServer)
    run_server(port=8123)
    assert captured["address"] == ("127.0.0.1", 8123)


def test_cors_allows_localhost_and_omits_non_localhost_origins(security_server):
    base = f"http://127.0.0.1:{security_server}"
    local_origin = "http:" + "//localhost:8080"
    loopback_origin = "http:" + f"//127.0.0.1:{security_server}"
    external_origin = "https:" + "//untrusted.invalid"
    spoof_origin = "http:" + "//localhost.untrusted.invalid"

    ok_local = requests.get(
        f"{base}/api/status",
        headers={"Origin": local_origin},
        timeout=5,
    )
    assert ok_local.status_code == 200
    assert ok_local.headers.get("Access-Control-Allow-Origin") == local_origin

    ok_loopback = requests.options(
        f"{base}/api/chat",
        headers={"Origin": loopback_origin},
        timeout=5,
    )
    assert ok_loopback.status_code == 204
    assert ok_loopback.headers.get("Access-Control-Allow-Origin") == loopback_origin

    blocked_external = requests.get(
        f"{base}/api/status",
        headers={"Origin": external_origin},
        timeout=5,
    )
    assert blocked_external.status_code == 200
    assert "Access-Control-Allow-Origin" not in blocked_external.headers

    blocked_spoof = requests.options(
        f"{base}/api/chat",
        headers={"Origin": spoof_origin},
        timeout=5,
    )
    assert blocked_spoof.status_code == 204
    assert "Access-Control-Allow-Origin" not in blocked_spoof.headers


def test_path_traversal_requests_are_blocked(security_server):
    base = f"http://127.0.0.1:{security_server}"
    for bad_path in (
        "/../.env",
        "/%2e%2e/pyproject.toml",
        "/..%2fpyproject.toml",
        "/styles.css/../../.env",
    ):
        response = requests.get(f"{base}{bad_path}", timeout=5)
        assert response.status_code in {403, 404}


def test_package_has_no_shell_true_wildcard_cors_or_wildcard_bind():
    package_root = Path(__file__).resolve().parents[1] / "helxai"
    forbidden = [
        re.compile(r"shell\s*=\s*True"),
        re.compile(r"Access-Control-Allow-Origin.*\*"),
        re.compile(r"0\.0\.0\.0"),
    ]
    for py_file in package_root.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for pattern in forbidden:
            assert pattern.search(content) is None, f"{pattern.pattern} found in {py_file}"
