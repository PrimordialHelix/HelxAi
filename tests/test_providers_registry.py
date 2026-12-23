import json
import threading
from http.server import ThreadingHTTPServer

import pytest
import requests

import helxai.core.config as config_module
from helxai.providers.registry import (
    HOSTED_PROVIDER_IDS,
    ProviderRegistry,
    mask_secret,
)
from helxai.server.app import HelxHTTPRequestHandler

_HTTP = "http"


class _DummyResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


def test_mask_secret_formats_safely():
    assert mask_secret("") == ""
    assert mask_secret("abcd") == "****"
    assert mask_secret("12345678") == "...5678"
    assert mask_secret("sk-proj-1234569a2f") == "sk-...9a2f"


def test_registry_lists_all_twelve_hosted_providers_and_local_runtimes(tmp_path):
    registry = ProviderRegistry(tmp_path / "secrets.json")
    expected_hosted = {
        "openai",
        "anthropic",
        "gemini",
        "openrouter",
        "groq",
        "deepseek",
        "mistral",
        "xai",
        "together",
        "fireworks",
        "cloudflare",
        "opencode",
    }
    assert set(HOSTED_PROVIDER_IDS) == expected_hosted

    listed_ids = {item["provider"] for item in registry.list_providers()}
    assert expected_hosted.issubset(listed_ids)
    assert {"ollama", "openai_compatible"}.issubset(listed_ids)


def test_secrets_persistence_masking_and_deletion(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    secrets_file = tmp_path / "secrets.json"
    registry = ProviderRegistry(secrets_file)

    raw_key = "sk-test-secret-value-9a2f"
    saved = registry.set_api_key("openai", raw_key, model="gpt-4o")
    assert secrets_file.is_file()
    assert saved["configured"] is True
    assert saved["masked"] == "sk-...9a2f"
    assert saved["model"] == "gpt-4o"
    assert raw_key not in json.dumps(saved)

    masked_all = registry.get_masked_secrets()
    assert masked_all["openai"]["configured"] is True
    assert masked_all["openai"]["masked"] == "sk-...9a2f"
    assert raw_key not in json.dumps(masked_all)

    deleted = registry.delete_api_key("openai")
    assert deleted["deleted"] is True
    assert deleted["configured"] is False
    assert deleted["masked"] == ""


def test_openai_compat_provider_generate_mocked(tmp_path, monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        return _DummyResponse(
            {"choices": [{"message": {"content": "Hello from OpenAI"}}]}
        )

    monkeypatch.setattr(requests, "post", fake_post)
    registry = ProviderRegistry(tmp_path / "secrets.json")
    registry.set_api_key("openai", "sk-openai-123456abcd")

    reply = registry.generate("openai", "Say hi", system_prompt="Be concise")
    assert reply == "Hello from OpenAI"
    assert captured["url"].endswith("/v1/chat/completions")
    assert captured["headers"]["Authorization"] == "Bearer sk-openai-123456abcd"
    assert captured["json"]["messages"][0] == {"role": "system", "content": "Be concise"}
    assert captured["json"]["messages"][1] == {"role": "user", "content": "Say hi"}


def test_anthropic_provider_generate_mocked(tmp_path, monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return _DummyResponse(
            {"content": [{"type": "text", "text": "Hello from Claude"}]}
        )

    monkeypatch.setattr(requests, "post", fake_post)
    registry = ProviderRegistry(tmp_path / "secrets.json")
    registry.set_api_key("anthropic", "sk-ant-api03-9999xxxx")

    reply = registry.generate("anthropic", "Ping", system_prompt="Short answer")
    assert reply == "Hello from Claude"
    assert captured["url"].endswith("/v1/messages")
    assert captured["headers"]["x-api-key"] == "sk-ant-api03-9999xxxx"
    assert captured["headers"]["anthropic-version"] == "2023-06-01"
    assert captured["json"]["system"] == "Short answer"
    assert captured["json"]["messages"] == [{"role": "user", "content": "Ping"}]


def test_gemini_provider_generate_mocked(tmp_path, monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return _DummyResponse(
            {"choices": [{"message": {"content": "Hello from Gemini"}}]}
        )

    monkeypatch.setattr(requests, "post", fake_post)
    registry = ProviderRegistry(tmp_path / "secrets.json")
    registry.set_api_key("gemini", "AIzaSyExampleKey1234")

    reply = registry.generate("gemini", "Check Gemini")
    assert reply == "Hello from Gemini"
    assert captured["url"].endswith("/v1beta/openai/chat/completions")
    assert captured["headers"]["Authorization"] == "Bearer AIzaSyExampleKey1234"
    assert captured["json"]["model"] == "gemini-2.5-flash"


def test_opencode_custom_base_url_and_model_mocked(tmp_path, monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return _DummyResponse(
            {"choices": [{"message": {"content": "Hello from custom endpoint"}}]}
        )

    monkeypatch.setattr(requests, "post", fake_post)
    registry = ProviderRegistry(tmp_path / "secrets.json")
    custom_base = f"{_HTTP}://127.0.0.1:9999/v1"
    registry.set_api_key(
        "opencode",
        "oc-custom-key-7788",
        base_url=custom_base,
        model="cerebras-llama-3.3-70b",
    )

    reply = registry.generate("opencode", "Run custom")
    assert reply == "Hello from custom endpoint"
    assert captured["url"] == f"{custom_base}/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer oc-custom-key-7788"
    assert captured["json"]["model"] == "cerebras-llama-3.3-70b"


def test_cloudflare_requires_account_id_and_builds_url(tmp_path, monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_BASE_URL", raising=False)
    registry = ProviderRegistry(tmp_path / "secrets.json")
    registry.set_api_key("cloudflare", "cf-secret-token-4455")

    with pytest.raises(ValueError, match="account_id"):
        registry.create_client("cloudflare")

    registry.set_api_key("cloudflare", "cf-secret-token-4455", account_id="acct-123")
    client = registry.create_client("cloudflare")
    assert "/accounts/acct-123/ai/v1" in client.base_url


@pytest.fixture()
def settings_server(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module, "get_writable_data_dir", lambda: tmp_path)
    registry = ProviderRegistry(tmp_path / "secrets.json")

    class SettingsRouteHandler(HelxHTTPRequestHandler):
        provider_registry_instance = registry

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), SettingsRouteHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"{_HTTP}://127.0.0.1:{port}", registry
    finally:
        server.shutdown()
        server.server_close()


def test_api_settings_key_routes_never_expose_plaintext(settings_server, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    base_url, _ = settings_server
    raw_secret = "sk-live-do-not-leak-9a2f"

    resp = requests.post(
        f"{base_url}/api/settings/api-keys",
        json={"provider": "openai", "api_key": raw_secret},
        timeout=5,
    )
    assert resp.status_code == 200
    assert raw_secret not in resp.text
    body = resp.json()
    assert body["provider"]["configured"] is True
    assert body["provider"]["masked"] == "sk-...9a2f"

    get_resp = requests.get(f"{base_url}/api/settings", timeout=5)
    assert get_resp.status_code == 200
    assert raw_secret not in get_resp.text
    settings_data = get_resp.json()
    assert settings_data["api_keys"]["openai"]["configured"] is True
    assert settings_data["api_keys"]["openai"]["masked"] == "sk-...9a2f"

    providers_resp = requests.get(f"{base_url}/api/providers", timeout=5)
    assert providers_resp.status_code == 200
    assert raw_secret not in providers_resp.text
    assert len(providers_resp.json()["providers"]) == 14

    del_resp = requests.delete(f"{base_url}/api/settings/api-keys/openai", timeout=5)
    assert del_resp.status_code == 200
    assert del_resp.json()["provider"]["deleted"] is True
    assert del_resp.json()["provider"]["configured"] is False

    bad_resp = requests.post(
        f"{base_url}/api/settings/api-keys",
        json={"provider": "unknown_vendor", "api_key": "abc123"},
        timeout=5,
    )
    assert bad_resp.status_code == 400


def test_provider_test_endpoint_handles_ok_and_401_without_leaking_key(settings_server, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    base_url, registry = settings_server
    secret = "sk-live-secret-key-8877"
    registry.set_api_key("openai", secret)

    real_post = requests.post

    def _mock_ok(url, *args, **kwargs):
        if str(url).startswith(base_url):
            return real_post(url, *args, **kwargs)
        return _DummyResponse({"choices": [{"message": {"content": "OK"}}]})

    monkeypatch.setattr(requests, "post", _mock_ok)
    ok_resp = real_post(f"{base_url}/api/providers/openai/test", timeout=5)
    assert ok_resp.status_code == 200
    assert ok_resp.json()["ok"] is True
    assert secret not in ok_resp.text

    def _raise_401(url, *args, **kwargs):
        if str(url).startswith(base_url):
            return real_post(url, *args, **kwargs)
        err_resp = _DummyResponse({}, status_code=401)
        err = requests.HTTPError(f"401 Unauthorized for Bearer {secret}", response=err_resp)
        raise err

    monkeypatch.setattr(requests, "post", _raise_401)
    fail_resp = real_post(f"{base_url}/api/providers/openai/test", timeout=5)
    assert fail_resp.status_code == 502
    body = fail_resp.json()
    assert body["ok"] is False
    assert "401" in body["error"]
    assert secret not in fail_resp.text
