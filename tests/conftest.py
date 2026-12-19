import pytest

_LIVE_API_ENV_VARS = (
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
    "SERPER_API_KEY",
    "BRAVE_API_KEY",
)


@pytest.fixture(autouse=True)
def _isolate_live_env(monkeypatch):
    for key in _LIVE_API_ENV_VARS:
        monkeypatch.delenv(key, raising=False)
