"""Unified provider registry for local and hosted LLM backends."""

from __future__ import annotations

import os
from typing import Any

PROVIDER_SPECS: tuple[dict[str, Any], ...] = (
    {
        "id": "openai_compatible",
        "label": "OpenAI-Compatible Local Server",
        "kind": "local",
        "env_var": "LOCAL_LLM_BASE_URL",
    },
    {
        "id": "ollama",
        "label": "Ollama",
        "kind": "local",
        "env_var": "OLLAMA_BASE_URL",
    },
    {
        "id": "anthropic",
        "label": "Anthropic",
        "kind": "hosted",
        "env_var": "ANTHROPIC_API_KEY",
    },
    {
        "id": "gemini",
        "label": "Google Gemini",
        "kind": "hosted",
        "env_var": "GEMINI_API_KEY",
    },
    {
        "id": "groq",
        "label": "Groq",
        "kind": "hosted",
        "env_var": "GROQ_API_KEY",
    },
    {
        "id": "openrouter",
        "label": "OpenRouter",
        "kind": "hosted",
        "env_var": "OPENROUTER_API_KEY",
    },
    {
        "id": "cloudflare",
        "label": "Cloudflare Workers AI",
        "kind": "hosted",
        "env_var": "CLOUDFLARE_API_TOKEN",
    },
)


def list_registered_providers() -> list[dict[str, Any]]:
    """Return provider metadata with current configuration status."""
    items: list[dict[str, Any]] = []
    for spec in PROVIDER_SPECS:
        env_var = spec["env_var"]
        configured = bool(os.getenv(env_var, "").strip()) or spec["kind"] == "local"
        items.append(
            {
                "id": spec["id"],
                "label": spec["label"],
                "kind": spec["kind"],
                "env_var": env_var,
                "configured": configured,
            }
        )
    return items
