import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

from helxai.brain.orchestrator.master_orchestrator import HelxMasterOrchestrator
from helxai.features.benchmark import BenchmarkRunner
from helxai.features.models import ModelManager
from helxai.features.remote import RemotePairingManager, build_qr_matrix, render_qr_svg
from helxai.server.app import HelxHTTPRequestHandler
from helxai.storage.memory.conversation_store import ConversationStore

_HTTP_SCHEME = "http"


class _StubUsageTracker:
    def get_status(self):
        return {"total": {"local": 10}}

    def get_usage_stats(self):
        return {"total": {"local": 10}}


class _StubLongTermMemory:
    def get_memory(self):
        return {"user_name": "Tester"}


class _StubConcurrentBrain:
    def __init__(self):
        self.last_provider = "local"
        self.long_term_memory = _StubLongTermMemory()
        self._lock = threading.Lock()
        self.active_calls = 0
        self.max_concurrent_calls = 0

    def respond(
        self,
        user_input,
        conversation_history=None,
        private_mode=False,
        force_web_search=False,
    ):
        with self._lock:
            self.active_calls += 1
            if self.active_calls > self.max_concurrent_calls:
                self.max_concurrent_calls = self.active_calls
        try:
            time.sleep(0.06)
            return f"Reply to: {user_input[:48]}"
        finally:
            with self._lock:
                self.active_calls -= 1

    def get_provider_status(self):
        return {"current_provider": "local", "available_providers": [("local", True)]}


@pytest.fixture()
def studio_server(tmp_path):
    store = ConversationStore(
        tmp_path / "conversations.json",
        private_path=tmp_path / "private_conversations.json",
    )
    brain = _StubConcurrentBrain()
    orchestrator = HelxMasterOrchestrator(tmp_path)
    usage = _StubUsageTracker()
    model_manager = ModelManager(models_dir=tmp_path / "models")
    bench_runner = BenchmarkRunner(history_path=tmp_path / "benchmarks.json")
    remote_mgr = RemotePairingManager()

    class PhaseCTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = orchestrator
        model_manager_instance = model_manager
        benchmark_runner_instance = bench_runner
        remote_manager_instance = remote_mgr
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

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), PhaseCTestHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"{_HTTP_SCHEME}://127.0.0.1:{port}", brain, bench_runner, remote_mgr
    finally:
        remote_mgr.stop()
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_compare_runs_two_targets_concurrently_with_metrics(studio_server):
    base_url, brain, _bench, _remote = studio_server

    bad = requests.post(
        f"{base_url}/api/compare",
        json={"prompt": "hi", "targets": ["only-one"]},
        timeout=5,
    )
    assert bad.status_code == 400

    res = requests.post(
        f"{base_url}/api/compare",
        json={"prompt": "Explain TCP in one sentence.", "targets": ["local", "ollama"]},
        timeout=5,
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["results"]) == 2
    assert [item["target"] for item in body["results"]] == ["local", "ollama"]
    for item in body["results"]:
        assert item["error"] is None
        assert item["latency_ms"] > 0
        assert item["tokens"] >= 1
        assert item["tokens_per_sec"] > 0
        assert "Reply to:" in item["response"]
    assert brain.max_concurrent_calls >= 2


def test_benchmark_run_and_history_persistence(studio_server):
    base_url, _brain, bench_runner, _remote = studio_server

    initial = requests.get(f"{base_url}/api/benchmark/history", timeout=5)
    assert initial.status_code == 200
    assert initial.json()["history"] == []

    run_res = requests.post(
        f"{base_url}/api/benchmark/run",
        json={"model": "lfm2.5-2.6b"},
        timeout=10,
    )
    assert run_res.status_code == 200
    payload = run_res.json()
    run = payload["run"]
    assert run["model"] == "lfm2.5-2.6b"
    assert len(run["prompts"]) == 3
    assert run["avg_ttft_ms"] > 0
    assert run["avg_latency_ms"] > 0
    assert run["avg_tokens_per_sec"] > 0
    assert bench_runner.history_path.exists()

    history_res = requests.get(f"{base_url}/api/benchmark/history", timeout=5)
    assert history_res.status_code == 200
    assert len(history_res.json()["history"]) == 1


def test_remote_pairing_default_off_requires_pin_and_stops_cleanly(studio_server):
    base_url, _brain, _bench, _remote = studio_server

    # Default state must be OFF.
    status_off = requests.get(f"{base_url}/api/remote/status", timeout=5)
    assert status_off.status_code == 200
    assert status_off.json()["active"] is False

    # Start opt-in remote listener bound to loopback for offline test isolation.
    started = requests.post(
        f"{base_url}/api/remote/start",
        json={"bind_host": "127.0.0.1", "port": 0},
        timeout=5,
    )
    assert started.status_code == 200
    remote_info = started.json()
    assert remote_info["active"] is True
    assert len(remote_info["pin"]) == 6
    assert remote_info["pin"].isdigit()
    assert remote_info["url"].startswith(f"{_HTTP_SCHEME}://127.0.0.1:")
    assert remote_info["qr_svg"].startswith("<svg ")
    assert len(remote_info["qr_matrix"]) in {25, 29}

    remote_base = remote_info["url"].rstrip("/")

    # Unauthenticated remote API calls must fail with 401.
    unauth_status = requests.get(f"{remote_base}/api/status", timeout=5)
    assert unauth_status.status_code == 401
    assert unauth_status.json()["auth_required"] is True

    # Remote clients cannot start or stop remote access on the host.
    forbidden_stop = requests.post(f"{remote_base}/api/remote/stop", timeout=5)
    assert forbidden_stop.status_code == 403

    # Wrong PIN must return 401.
    wrong_pin = "000000" if remote_info["pin"] != "000000" else "999999"
    bad_pair = requests.post(
        f"{remote_base}/api/remote/pair",
        json={"pin": wrong_pin},
        timeout=5,
    )
    assert bad_pair.status_code == 401

    # Valid PIN sets session cookie and grants access.
    session = requests.Session()
    good_pair = session.post(
        f"{remote_base}/api/remote/pair",
        json={"pin": remote_info["pin"]},
        timeout=5,
    )
    assert good_pair.status_code == 200
    assert good_pair.json()["paired"] is True
    assert "helx_remote_session" in good_pair.headers.get("Set-Cookie", "")

    authed_status = session.get(f"{remote_base}/api/status", timeout=5)
    assert authed_status.status_code == 200
    assert authed_status.json()["status"] == "ok"

    # Stopping remote from host shuts down the LAN listener immediately.
    stopped = requests.post(f"{base_url}/api/remote/stop", timeout=5)
    assert stopped.status_code == 200
    assert stopped.json()["active"] is False

    with pytest.raises(requests.RequestException):
        requests.get(f"{remote_base}/api/health", timeout=1)


def test_qr_svg_generator_and_phase_c_ui_safety():
    sample_url = f"{_HTTP_SCHEME}://192.168.1.42:51234/"
    matrix = build_qr_matrix(sample_url)
    svg = render_qr_svg(sample_url)
    assert len(matrix) in {25, 29}
    assert "<svg " in svg
    assert "</svg>" in svg

    ui_root = Path(__file__).resolve().parent.parent / "ui"
    app_js = (ui_root / "app.js").read_text(encoding="utf-8")
    index_html = (ui_root / "index.html").read_text(encoding="utf-8")

    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in app_js
        assert sink not in index_html

    for route in (
        "/api/compare",
        "/api/benchmark/run",
        "/api/benchmark/history",
        "/api/remote/status",
        "/api/remote/start",
        "/api/remote/stop",
        "/api/remote/pair",
    ):
        assert route in app_js
