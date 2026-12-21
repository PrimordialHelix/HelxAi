import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from helxai.core.config import DEFAULT_USER_SETTINGS, _coerce_setting_value
from helxai.providers import offline_model
from helxai.server import app as server_app
from helxai.server.app import HelxHTTPRequestHandler


def test_thinking_mode_setting_validation():
    assert DEFAULT_USER_SETTINGS["thinking_mode"] == "auto"
    for mode in ("off", "auto", "low", "medium", "high"):
        assert _coerce_setting_value("thinking_mode", mode) == mode
    assert _coerce_setting_value("thinking_mode", "invalid") == "auto"


def test_build_thinking_payload_fields():
    assert offline_model.normalize_thinking_mode("HIGH") == "high"
    assert offline_model.normalize_thinking_mode("bogus") == "auto"

    off_fields = offline_model.build_thinking_payload_fields("off")
    assert off_fields["enable_thinking"] is False

    low_fields = offline_model.build_thinking_payload_fields("low")
    assert low_fields["enable_thinking"] is True
    assert low_fields["reasoning_effort"] == "low"
    assert low_fields["thinking_budget"] > 0

    high_fields = offline_model.build_thinking_payload_fields("high")
    assert high_fields["reasoning_effort"] == "high"
    assert high_fields["thinking_budget"] > low_fields["thinking_budget"]


def test_resolve_compute_mode():
    assert server_app._resolve_compute_mode("groq") == "Cloud"
    assert server_app._resolve_compute_mode("openrouter") == "Cloud"
    assert server_app._resolve_compute_mode("anthropic") == "Cloud"


def test_chat_stream_emits_separate_thinking_and_telemetry_events(monkeypatch):
    def _fake_handle_chat(
        message,
        session_id=None,
        user_id="default",
        private=False,
        persona="default",
        sampling=None,
        thinking_mode=None,
    ):
        return {
            "response": "Final answer.",
            "thinking": "Step one reasoning.",
            "thinking_mode": thinking_mode or "auto",
            "thinking_duration_ms": 420.0,
            "tokens_out": 2,
            "tokens_per_sec": 45.0,
            "ttft_ms": 180.0,
            "compute_mode": "CPU",
            "provider": "offline",
            "latency_ms": 460.0,
            "session_id": session_id or "test-session",
        }

    monkeypatch.setattr(HelxHTTPRequestHandler, "handle_chat", staticmethod(_fake_handle_chat))
    server = ThreadingHTTPServer(("127.0.0.1", 0), HelxHTTPRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/chat/stream",
            data=json.dumps({"message": "hi", "thinking_mode": "medium"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read().decode("utf-8")
    finally:
        server.shutdown()
        server.server_close()

    assert "event: thinking" in body
    assert "Step one reasoning." in body
    assert "event: chunk" in body
    assert "Final answer." in body
    assert "event: done" in body

    done_line = body.split("event: done\n", 1)[1].split("\n", 1)[0]
    done_payload = json.loads(done_line.removeprefix("data: ").strip())
    assert done_payload["ttft_ms"] == 180.0
    assert done_payload["tokens_per_sec"] == 45.0
    assert done_payload["tokens_out"] == 2
    assert done_payload["compute_mode"] == "CPU"
    assert done_payload["thinking_mode"] == "medium"
