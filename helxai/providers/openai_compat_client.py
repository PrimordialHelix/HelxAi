"""Unified HTTP clients for OpenAI-compatible and Anthropic Messages endpoints."""

from __future__ import annotations

from typing import Any

import requests

DEFAULT_TIMEOUT_SECONDS = 30.0
ANTHROPIC_VERSION = "2023-06-01"


class OpenAICompatClient:
    """Minimal OpenAI-compatible /chat/completions client."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        default_model: str,
        extra_headers: dict[str, str] | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.default_model = default_model
        self.extra_headers = dict(extra_headers or {})
        self.timeout = float(timeout)

    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
    ) -> str:
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            **self.extra_headers,
        }
        payload: dict[str, Any] = {
            "model": (model or self.default_model).strip(),
            "messages": messages,
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
        }
        if thinking_mode in {"low", "medium", "high"}:
            payload["reasoning_effort"] = thinking_mode
        elif thinking_mode == "off":
            payload["enable_thinking"] = False
        url = f"{self.base_url}/chat/completions"
        response = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("Provider returned no completion choices")
        message = choices[0].get("message") or {}
        content = message.get("content", "")
        if isinstance(content, list):
            parts = [
                str(block.get("text", ""))
                for block in content
                if isinstance(block, dict) and block.get("text")
            ]
            return "".join(parts).strip()
        return str(content).strip()


class AnthropicClient:
    """Minimal Anthropic Messages API client."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        api_key: str,
        default_model: str,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ):
        self.endpoint_url = endpoint_url.rstrip("/")
        self.api_key = api_key
        self.default_model = default_model
        self.timeout = float(timeout)

    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
    ) -> str:
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }
        payload: dict[str, Any] = {
            "model": (model or self.default_model).strip(),
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_prompt:
            payload["system"] = system_prompt
        budget_map = {"low": 1024, "medium": 4096, "high": 8192}
        if thinking_mode in budget_map:
            payload["thinking"] = {"type": "enabled", "budget_tokens": budget_map[thinking_mode]}

        response = requests.post(
            self.endpoint_url,
            headers=headers,
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        data = response.json()
        blocks = data.get("content") or []
        texts = [
            str(block.get("text", ""))
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if not texts:
            raise ValueError("Anthropic returned no text content blocks")
        return "\n".join(texts).strip()
