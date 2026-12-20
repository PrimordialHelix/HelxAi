import logging
import os
from typing import List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)


class GroqClient:
    """Client for Groq API with quota tracking."""

    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY", "")
        self.daily_quota = int(os.getenv("DAILY_QUOTA_GROQ", "10000"))
        self.used_tokens = 0
        self.last_reset = None

    def generate_response(
        self,
        prompt: str,
        conversation_history: Optional[List[dict]] = None,
        system_prompt: Optional[str] = None,
        thinking_mode: Optional[str] = None,
    ) -> Tuple[Optional[str], int]:
        """Generate response from Groq API."""
        if not self.api_key:
            return "I'm sorry, I cannot access the Groq API at this time.", 0

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if conversation_history:
            messages.extend(conversation_history)
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": messages,
            "max_tokens": 1000,
            "temperature": 0.7,
        }
        if thinking_mode in {"low", "medium", "high"}:
            payload["reasoning_effort"] = thinking_mode
        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")

            usage = data.get("usage", {})
            tokens_used = usage.get("total_tokens", len(prompt.split()) + len(text.split()) + 50)
            self.used_tokens += tokens_used

            if len(text) > 1500:
                text = text[:1500] + "... [response truncated for token safety]"

            return text.strip(), tokens_used
        except requests.exceptions.RequestException as error:
            logger.warning("Groq API request failed: %s", error)
            response = getattr(error, "response", None)
            if response is not None and getattr(response, "text", None):
                logger.debug("Groq response body: %s", response.text[:500])
            return "I'm sorry, I encountered an error while generating a response.", 0

    def is_available(self) -> bool:
        """Check if Groq API is available and within quota."""
        return bool(self.api_key) and self.used_tokens < self.daily_quota

    def get_status(self) -> dict:
        """Get current status and usage."""
        return {
            "available": self.is_available(),
            "used_tokens": self.used_tokens,
            "daily_quota": self.daily_quota,
            "remaining": max(0, self.daily_quota - self.used_tokens),
        }

    def reset_quota(self):
        """Reset daily quota."""
        self.used_tokens = 0
        self.last_reset = None


def generate_response(
    prompt: str,
    conversation_history: Optional[List[dict]] = None,
    system_prompt: Optional[str] = None,
    thinking_mode: Optional[str] = None,
) -> Tuple[Optional[str], int]:
    """Generate response from Groq API (legacy function)."""
    client = GroqClient()
    return client.generate_response(
        prompt, conversation_history, system_prompt, thinking_mode=thinking_mode
    )


def is_available() -> bool:
    """Check if Groq API is available (legacy function)."""
    return bool(os.getenv("GROQ_API_KEY", ""))
