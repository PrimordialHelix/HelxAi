"""Offline tests for /api/hardware, /api/settings persistence, and MemoryManager.search_memory."""

import json
import threading
import time
from http.server import ThreadingHTTPServer

import pytest
import requests

from helxai.brain.memory_agent import MemoryAgent
from helxai.core.config import load_user_settings, save_user_settings
from helxai.features.models import ModelManager
from helxai.server.app import HelxHTTPRequestHandler
from helxai.storage.memory.memory_manager import MemoryManager


@pytest.fixture()
def settings_server(tmp_path, monkeypatch):
    monkeypatch.setenv("HELX_DATA_DIR", str(tmp_path))
    model_manager = ModelManager(models_dir=tmp_path / "models")

    class _SettingsHandler(HelxHTTPRequestHandler):
        model_manager_instance = model_manager

        def log_message(self, format, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _SettingsHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    scheme = "http"
    try:
        yield f"{scheme}://127.0.0.1:{port}", tmp_path
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_settings_load_creates_defaults_and_masks_api_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("HELX_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GROQ_API_KEY", "gsk_super_secret_value_12345")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    payload = load_user_settings()
    settings_file = tmp_path / "settings.json"
    assert settings_file.is_file()
    assert payload["settings"]["temperature"] == 0.1
    assert payload["settings"]["thinking_enabled"] is True
    assert payload["api_keys"]["groq"]["configured"] is True
    assert payload["api_keys"]["groq"]["masked"] == "gsk...2345"
    assert payload["api_keys"]["openrouter"]["configured"] is False
    assert payload["api_keys"]["openrouter"]["masked"] == ""
    assert "gsk_super_secret_value_12345" not in json.dumps(payload)


def test_settings_api_get_post_and_validation(settings_server, monkeypatch):
    base_url, data_dir = settings_server
    monkeypatch.setenv("GROQ_API_KEY", "gsk_hidden_token_999")

    hw = requests.get(f"{base_url}/api/hardware", timeout=5)
    assert hw.status_code == 200
    hw_body = hw.json()
    assert "cpu" in hw_body
    assert "ram" in hw_body
    assert "gpu" in hw_body
    assert "storage" in hw_body
    assert "fit_budget_gb" in hw_body

    initial = requests.get(f"{base_url}/api/settings", timeout=5)
    assert initial.status_code == 200
    body = initial.json()
    assert body["api_keys"]["groq"]["configured"] is True
    assert "gsk_hidden_token_999" not in initial.text

    updated = requests.post(
        f"{base_url}/api/settings",
        json={
            "temperature": 0.4,
            "top_k": 40,
            "compact_mode": True,
            "GROQ_API_KEY": "should_not_be_saved",
        },
        timeout=5,
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["settings"]["temperature"] == 0.4
    assert updated_body["settings"]["top_k"] == 40
    assert updated_body["settings"]["compact_mode"] is True

    persisted = json.loads((data_dir / "settings.json").read_text(encoding="utf-8"))
    assert persisted["temperature"] == 0.4
    assert "GROQ_API_KEY" not in persisted

    bad = requests.post(
        f"{base_url}/api/settings",
        json={"temperature": "not-a-number"},
        timeout=5,
    )
    assert bad.status_code == 400

    with pytest.raises(ValueError):
        save_user_settings({"top_k": "invalid"})


def test_memory_manager_search_memory_accepts_emotion_and_age_filters():
    manager = MemoryManager()
    manager.add_short_term("I love building Python tools", "Great choice.", emotion="happy")
    manager.add_short_term("Old Python note", "Stored long ago.", emotion="neutral")
    manager.short_term[-1]["timestamp"] = time.time() - (96 * 3600)

    recent = manager.search_memory(
        "Python",
        emotion="happy",
        limit=3,
        allow_older=False,
        max_age_hours=72,
    )
    assert len(recent) == 1
    assert "building Python tools" in str(recent[0]["user"])
    assert "emotion_match" in recent[0]["selection_reasons"]

    class _StubIdentity:
        def get_profile(self):
            return {"name": "Tester"}

    agent = MemoryAgent(manager, _StubIdentity())
    result = agent.run("Tell me about Python", {"emotion": "happy"}, private_mode=False)
    assert result["agent"] == "memory"
    assert len(result["memories"]) == 1
