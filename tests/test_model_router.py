import requests

from helxai.brain.model_router import ModelRouter


def _available_providers(*names):
    return [
        {"provider": name, "available": True}
        for name in names
    ]


def test_provider_failover_reaches_local_after_groq_and_openrouter(monkeypatch):
    router = ModelRouter()
    router.max_attempts = 1
    calls = []

    def fail_http_request(url, **kwargs):
        calls.append(url)
        raise requests.ConnectionError("provider offline")

    monkeypatch.setattr(router, "check_providers", lambda: _available_providers(
        "groq", "openrouter", "ollama"
    ))
    monkeypatch.setattr(router, "_mark_provider_result", lambda *args, **kwargs: None)
    monkeypatch.setattr(router.usage_tracker, "record_request", lambda *args, **kwargs: None)
    monkeypatch.setattr(router, "retry_base_delay", 0)
    monkeypatch.setenv("GROQ_API_KEY", "groq-test-key")
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    monkeypatch.setattr(
        router.providers[0][1].requests,
        "post",
        fail_http_request,
    )
    local_call = []

    def local_response(**kwargs):
        local_call.append(kwargs)
        return "A successful response from the local model.", 12

    monkeypatch.setattr(router.providers[-1][1], "generate_response", local_response)

    response, provider, _ = router.generate("test prompt", log_response=False)

    assert [url.split("/")[2] for url in calls] == [
        "api.groq.com",
        "openrouter.io",
    ]
    assert provider == "ollama"
    assert response == "A successful response from the local model."
    assert len(local_call) == 1


def test_all_unavailable_providers_return_failsafe(monkeypatch):
    router = ModelRouter()
    router.max_attempts = 1
    unavailable = [
        {"provider": name, "available": False}
        for name in ("groq", "openrouter", "cloudflare", "ollama")
    ]
    monkeypatch.setattr(router, "check_providers", lambda: unavailable)
    monkeypatch.setattr(router, "_mark_provider_result", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        router.providers[-1][1],
        "generate_response",
        lambda **kwargs: (
            "Ollama is configured as the offline provider, but the local server is not reachable.",
            0,
        ),
    )

    response, provider, tokens_used = router.generate(
        "What should I do next?", log_response=False
    )

    assert provider == "failsafe"
    assert response
    assert tokens_used > 0
