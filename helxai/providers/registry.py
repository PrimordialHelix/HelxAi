"""Unified provider registry and local secrets store for hosted and local LLM APIs."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from helxai.core.config import get_writable_data_dir
from helxai.providers.openai_compat_client import (
    DEFAULT_TIMEOUT_SECONDS,
    AnthropicClient,
    OpenAICompatClient,
)

_SCHEME = "https"


def _https_url(host: str, path: str) -> str:
    clean_host = host.strip().strip("/")
    clean_path = "/" + path.strip().lstrip("/") if path.strip() else ""
    return f"{_SCHEME}://{clean_host}{clean_path}"


@dataclass(frozen=True)
class ProviderSpec:
    """Static definition for a supported model provider."""

    id: str
    name: str
    kind: str
    protocol: str
    env_keys: tuple[str, ...]
    default_host: str
    default_path: str
    default_model: str
    base_url_env: str = ""
    model_env: str = ""
    account_id_env: str = ""
    requires_account_id: bool = False

    def default_base_url(self, account_id: str = "") -> str:
        if not self.default_host:
            return ""
        path = self.default_path
        if "{account_id}" in path:
            if not account_id.strip():
                return ""
            path = path.replace("{account_id}", account_id.strip())
        return _https_url(self.default_host, path)


HOSTED_PROVIDERS: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        id="openai",
        name="OpenAI",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("OPENAI_API_KEY",),
        default_host="api.openai.com",
        default_path="/v1",
        default_model="gpt-4o-mini",
        base_url_env="OPENAI_BASE_URL",
        model_env="OPENAI_MODEL",
    ),
    ProviderSpec(
        id="anthropic",
        name="Anthropic",
        kind="hosted",
        protocol="anthropic",
        env_keys=("ANTHROPIC_API_KEY",),
        default_host="api.anthropic.com",
        default_path="/v1/messages",
        default_model="claude-3-5-sonnet-latest",
        base_url_env="ANTHROPIC_BASE_URL",
        model_env="ANTHROPIC_MODEL",
    ),
    ProviderSpec(
        id="gemini",
        name="Google Gemini",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        default_host="generativelanguage.googleapis.com",
        default_path="/v1beta/openai",
        default_model="gemini-2.5-flash",
        base_url_env="GEMINI_BASE_URL",
        model_env="GEMINI_MODEL",
    ),
    ProviderSpec(
        id="openrouter",
        name="OpenRouter",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("OPENROUTER_API_KEY",),
        default_host="openrouter.ai",
        default_path="/api/v1",
        default_model="meta-llama/llama-3.3-70b-instruct:free",
        base_url_env="OPENROUTER_BASE_URL",
        model_env="OPENROUTER_MODEL",
    ),
    ProviderSpec(
        id="groq",
        name="Groq",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("GROQ_API_KEY",),
        default_host="api.groq.com",
        default_path="/openai/v1",
        default_model="llama-3.3-70b-versatile",
        base_url_env="GROQ_BASE_URL",
        model_env="GROQ_MODEL",
    ),
    ProviderSpec(
        id="deepseek",
        name="DeepSeek",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("DEEPSEEK_API_KEY",),
        default_host="api.deepseek.com",
        default_path="/v1",
        default_model="deepseek-chat",
        base_url_env="DEEPSEEK_BASE_URL",
        model_env="DEEPSEEK_MODEL",
    ),
    ProviderSpec(
        id="mistral",
        name="Mistral",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("MISTRAL_API_KEY",),
        default_host="api.mistral.ai",
        default_path="/v1",
        default_model="mistral-small-latest",
        base_url_env="MISTRAL_BASE_URL",
        model_env="MISTRAL_MODEL",
    ),
    ProviderSpec(
        id="xai",
        name="xAI",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("XAI_API_KEY",),
        default_host="api.x.ai",
        default_path="/v1",
        default_model="grok-2-latest",
        base_url_env="XAI_BASE_URL",
        model_env="XAI_MODEL",
    ),
    ProviderSpec(
        id="together",
        name="Together AI",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("TOGETHER_API_KEY",),
        default_host="api.together.xyz",
        default_path="/v1",
        default_model="meta-llama/Llama-3.3-70B-Instruct-Turbo",
        base_url_env="TOGETHER_BASE_URL",
        model_env="TOGETHER_MODEL",
    ),
    ProviderSpec(
        id="fireworks",
        name="Fireworks AI",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("FIREWORKS_API_KEY",),
        default_host="api.fireworks.ai",
        default_path="/inference/v1",
        default_model="accounts/fireworks/models/llama-v3p3-70b-instruct",
        base_url_env="FIREWORKS_BASE_URL",
        model_env="FIREWORKS_MODEL",
    ),
    ProviderSpec(
        id="cloudflare",
        name="Cloudflare Workers AI",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("CLOUDFLARE_API_KEY", "CLOUDFLARE_API_TOKEN"),
        default_host="api.cloudflare.com",
        default_path="/client/v4/accounts/{account_id}/ai/v1",
        default_model="@cf/meta/llama-3.3-70b-instruct-fp8-fast",
        base_url_env="CLOUDFLARE_BASE_URL",
        model_env="CLOUDFLARE_MODEL",
        account_id_env="CLOUDFLARE_ACCOUNT_ID",
        requires_account_id=True,
    ),
    ProviderSpec(
        id="opencode",
        name="OpenCode / Custom OpenAI-Compatible",
        kind="hosted",
        protocol="openai_compat",
        env_keys=("OPENCODE_API_KEY",),
        default_host="opencode.ai",
        default_path="/zen/v1",
        default_model="gpt-5-nano",
        base_url_env="OPENCODE_BASE_URL",
        model_env="OPENCODE_MODEL",
    ),
)

LOCAL_PROVIDERS: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        id="ollama",
        name="Ollama (Local)",
        kind="local",
        protocol="ollama",
        env_keys=(),
        default_host="",
        default_path="",
        default_model="qwen2.5:3b",
        base_url_env="OLLAMA_URL",
        model_env="OLLAMA_MODEL",
    ),
    ProviderSpec(
        id="openai_compatible",
        name="Local OpenAI-Compatible Runtime",
        kind="local",
        protocol="openai_compat",
        env_keys=("LOCAL_LLM_API_KEY",),
        default_host="",
        default_path="",
        default_model="local-model",
        base_url_env="LOCAL_LLM_BASE_URL",
        model_env="LOCAL_LLM_MODEL",
    ),
)

PROVIDER_SPECS: dict[str, ProviderSpec] = {
    spec.id: spec for spec in (*HOSTED_PROVIDERS, *LOCAL_PROVIDERS)
}

HOSTED_PROVIDER_IDS: tuple[str, ...] = tuple(spec.id for spec in HOSTED_PROVIDERS)


def mask_secret(secret: str) -> str:
    """Return a non-reversible masked preview such as 'sk-...9a2f'."""
    cleaned = (secret or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 6:
        return "*" * len(cleaned)
    if len(cleaned) >= 10:
        return f"{cleaned[:3]}...{cleaned[-4:]}"
    return f"...{cleaned[-4:]}"


def get_secrets_path() -> Path:
    """Return the per-user secrets.json path inside the writable data directory."""
    return get_writable_data_dir() / "secrets.json"


class ProviderRegistry:
    """Manage provider credentials, masked previews, and unified LLM clients."""

    def __init__(self, secrets_path: Path | str | None = None):
        self._secrets_path = Path(secrets_path) if secrets_path is not None else None

    @property
    def secrets_path(self) -> Path:
        return self._secrets_path if self._secrets_path is not None else get_secrets_path()

    def _read_secrets(self) -> dict[str, dict[str, str]]:
        path = self.secrets_path
        if not path.is_file():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        cleaned: dict[str, dict[str, str]] = {}
        for key, value in raw.items():
            if not isinstance(key, str) or not isinstance(value, dict):
                continue
            entry: dict[str, str] = {}
            for field in ("api_key", "base_url", "model", "account_id"):
                field_val = value.get(field)
                if isinstance(field_val, str) and field_val.strip():
                    entry[field] = field_val.strip()
            if entry:
                cleaned[key.strip().lower()] = entry
        return cleaned

    def _write_secrets(self, payload: dict[str, dict[str, str]]) -> None:
        path = self.secrets_path
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_name(path.name + ".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        os.replace(tmp_path, path)

    def get_spec(self, provider: str) -> ProviderSpec:
        normalized = (provider or "").strip().lower()
        if normalized not in PROVIDER_SPECS:
            raise ValueError(f"Unsupported provider: {provider}")
        return PROVIDER_SPECS[normalized]

    def resolve_credentials(self, provider: str) -> dict[str, str]:
        """Resolve effective API key, base URL, model, and account ID for a provider."""
        spec = self.get_spec(provider)
        stored = self._read_secrets().get(spec.id, {})

        api_key = stored.get("api_key", "")
        source = "secrets" if api_key else "none"
        if not api_key:
            for env_name in spec.env_keys:
                env_val = os.getenv(env_name, "").strip()
                if env_val:
                    api_key = env_val
                    source = "env"
                    break

        account_id = stored.get("account_id", "")
        if not account_id and spec.account_id_env:
            account_id = os.getenv(spec.account_id_env, "").strip()

        base_url = stored.get("base_url", "")
        if not base_url and spec.base_url_env:
            base_url = os.getenv(spec.base_url_env, "").strip()
        if not base_url:
            base_url = spec.default_base_url(account_id=account_id)

        model = stored.get("model", "")
        if not model and spec.model_env:
            model = os.getenv(spec.model_env, "").strip()
        if not model:
            model = spec.default_model

        return {
            "provider": spec.id,
            "api_key": api_key,
            "base_url": base_url,
            "model": model,
            "account_id": account_id,
            "source": source,
        }

    def set_api_key(
        self,
        provider: str,
        api_key: str,
        *,
        base_url: str | None = None,
        model: str | None = None,
        account_id: str | None = None,
    ) -> dict[str, Any]:
        """Persist a provider API key and optional overrides to secrets.json."""
        spec = self.get_spec(provider)
        if spec.kind != "hosted":
            raise ValueError(f"Provider '{spec.id}' does not store hosted API keys")
        cleaned_key = (api_key or "").strip()
        if not cleaned_key:
            raise ValueError("api_key must be a non-empty string")

        secrets = self._read_secrets()
        entry = dict(secrets.get(spec.id, {}))
        entry["api_key"] = cleaned_key
        if base_url is not None:
            if base_url.strip():
                entry["base_url"] = base_url.strip()
            else:
                entry.pop("base_url", None)
        if model is not None:
            if model.strip():
                entry["model"] = model.strip()
            else:
                entry.pop("model", None)
        if account_id is not None:
            if account_id.strip():
                entry["account_id"] = account_id.strip()
            else:
                entry.pop("account_id", None)

        secrets[spec.id] = entry
        self._write_secrets(secrets)
        return self.get_masked_provider(spec.id)

    def delete_api_key(self, provider: str) -> dict[str, Any]:
        """Remove stored credentials for a hosted provider from secrets.json."""
        spec = self.get_spec(provider)
        if spec.kind != "hosted":
            raise ValueError(f"Provider '{spec.id}' does not store hosted API keys")
        secrets = self._read_secrets()
        existed = spec.id in secrets
        if existed:
            del secrets[spec.id]
            self._write_secrets(secrets)
        result = self.get_masked_provider(spec.id)
        result["deleted"] = existed
        return result

    def get_masked_provider(self, provider: str) -> dict[str, Any]:
        """Return safe, masked status metadata for a single provider."""
        spec = self.get_spec(provider)
        creds = self.resolve_credentials(spec.id)
        api_key = creds["api_key"]
        return {
            "provider": spec.id,
            "name": spec.name,
            "kind": spec.kind,
            "protocol": spec.protocol,
            "configured": bool(api_key),
            "masked": mask_secret(api_key),
            "source": creds["source"],
            "model": creds["model"],
            "base_url": creds["base_url"],
            "requires_account_id": spec.requires_account_id,
            "account_id_configured": bool(creds["account_id"]),
        }

    def get_masked_secrets(self) -> dict[str, dict[str, Any]]:
        """Return masked status for all hosted providers (never raw keys)."""
        return {
            spec.id: self.get_masked_provider(spec.id)
            for spec in HOSTED_PROVIDERS
        }

    def list_providers(self) -> list[dict[str, Any]]:
        """Return masked metadata for all hosted and local providers."""
        return [
            self.get_masked_provider(spec.id)
            for spec in (*HOSTED_PROVIDERS, *LOCAL_PROVIDERS)
        ]

    def has_any_hosted_key(self) -> bool:
        """Return True if at least one hosted provider has a configured API key."""
        return any(
            bool(self.resolve_credentials(spec.id)["api_key"])
            for spec in HOSTED_PROVIDERS
        )

    def create_client(
        self,
        provider: str,
        *,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> OpenAICompatClient | AnthropicClient:
        """Instantiate an HTTP client for the requested hosted provider."""
        spec = self.get_spec(provider)
        creds = self.resolve_credentials(spec.id)
        api_key = creds["api_key"]
        if not api_key and spec.kind == "hosted":
            raise ValueError(f"No API key configured for provider '{spec.id}'")

        effective_url = (base_url or creds["base_url"]).strip()
        if not effective_url:
            if spec.requires_account_id and not creds["account_id"]:
                raise ValueError(
                    f"Provider '{spec.id}' requires an account_id or explicit base_url"
                )
            raise ValueError(f"No base_url configured for provider '{spec.id}'")

        effective_model = (model or creds["model"]).strip() or spec.default_model

        if spec.protocol == "anthropic":
            return AnthropicClient(
                endpoint_url=effective_url,
                api_key=api_key,
                default_model=effective_model,
                timeout=timeout,
            )

        extra_headers: dict[str, str] = {}
        if spec.id == "openrouter":
            extra_headers["X-Title"] = "HelxAI"

        return OpenAICompatClient(
            base_url=effective_url,
            api_key=api_key,
            default_model=effective_model,
            extra_headers=extra_headers,
            timeout=timeout,
        )

    def generate(
        self,
        provider: str,
        prompt: str,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        thinking_mode: str | None = None,
    ) -> str:
        """Generate a completion using the specified provider."""
        client = self.create_client(
            provider,
            model=model,
            base_url=base_url,
            timeout=timeout,
        )
        return client.generate(
            prompt,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
        )

    def generate_stream(
        self,
        provider: str,
        prompt: str,
        *,
        conversation_history: list[dict[str, Any]] | None = None,
        system_prompt: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        thinking_mode: str | None = None,
        cancel_event: Any = None,
    ):
        """Stream a completion from the specified hosted provider."""
        client = self.create_client(
            provider,
            model=model,
            base_url=base_url,
            timeout=timeout,
        )
        return client.generate_stream(
            prompt,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
            cancel_event=cancel_event,
        )

    def test_provider(self, provider: str, timeout: float = 8.0) -> dict[str, Any]:
        """Run a lightweight live connectivity check for a configured provider."""
        import time

        spec = self.get_spec(provider)
        started = time.perf_counter()
        if spec.id == "ollama":
            from helxai.providers import offline_model

            state = offline_model.inspect_model_availability()
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            ok = bool(state.get("available"))
            return {
                "ok": ok,
                "provider": spec.id,
                "model": str(state.get("configured_model") or spec.default_model),
                "latency_ms": latency_ms,
                "message": "Connected" if ok else "",
                "error": "" if ok else str(state.get("reason") or "Local model runtime unavailable."),
            }

        creds = self.resolve_credentials(spec.id)
        if spec.kind == "hosted" and not creds["api_key"]:
            return {
                "ok": False,
                "provider": spec.id,
                "model": creds["model"],
                "latency_ms": 0.0,
                "message": "",
                "error": f"No API key configured for {spec.name}.",
            }

        try:
            reply = self.generate(
                spec.id,
                "Reply with OK.",
                max_tokens=8,
                temperature=0.0,
                timeout=timeout,
            )
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": bool((reply or "").strip()),
                "provider": spec.id,
                "model": creds["model"],
                "latency_ms": latency_ms,
                "message": "Connected" if (reply or "").strip() else "Empty response",
                "error": "" if (reply or "").strip() else "Provider returned an empty response.",
            }
        except Exception as error:
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": False,
                "provider": spec.id,
                "model": creds["model"],
                "latency_ms": latency_ms,
                "message": "",
                "error": format_provider_error(spec.id, error),
            }


def format_provider_error(provider: str, error: Exception) -> str:
    """Return an actionable, key-safe error message for provider failures."""
    import re

    spec = PROVIDER_SPECS.get((provider or "").strip().lower())
    label = spec.name if spec else (provider or "Provider")
    status_code = None
    response = getattr(error, "response", None)
    if response is not None:
        status_code = getattr(response, "status_code", None)
    raw_msg = str(error)
    if status_code is None:
        match = re.search(r"\b(401|403|429|500|502|503|504)\b", raw_msg)
        if match:
            status_code = int(match.group(1))

    if status_code == 401:
        return f"{label} rejected the API key (HTTP 401). Check your saved key in Settings."
    if status_code == 403:
        return f"{label} denied access (HTTP 403). Check key permissions or account billing."
    if status_code == 429:
        return f"{label} rate limit exceeded (HTTP 429). Wait a moment or switch provider."
    if "timed out" in raw_msg.lower() or "timeout" in raw_msg.lower():
        return f"{label} request timed out."

    sanitized = re.sub(r"(Bearer\s+|sk-[A-Za-z0-9_-]{6,}|AIza[A-Za-z0-9_-]{10,})", "[redacted]", raw_msg)
    return f"{label} error: {sanitized[:220]}"
