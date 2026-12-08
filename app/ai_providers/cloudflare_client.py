import logging
import os
from typing import List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)


class CloudflareClient:
    """Client for Cloudflare AI API with quota tracking."""

    def __init__(self):
        self.account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        self.api_token = os.getenv("CLOUDFLARE_API_TOKEN", "")
        self.model = os.getenv("CLOUDFLARE_MODEL", "@cf/meta/llama-2-7b-chat-int8")
        self.daily_quota = int(os.getenv("DAILY_QUOTA_CLOUDFLARE", "10000"))
        self.used_tokens = 0
        self.last_reset = None

    def generate_response(
        self,
        prompt: str,
        conversation_history: Optional[List[dict]] = None,
        system_prompt: Optional[str] = None,
    ) -> Tuple[Optional[str], int]:
        """Generate response from Cloudflare AI API."""
        if not (self.account_id and self.api_token):
            return "I'm sorry, I cannot access the Cloudflare AI API at this time.", 0

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if conversation_history:
            messages.extend(conversation_history)
        messages.append({"role": "user", "content": prompt})

        payload = {"messages": messages, "max_tokens": 1000}
        headers = {"Authorization": f"Bearer {self.api_token}", "Content-Type": "application/json"}
        try:
            url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"
            response = requests.post(url, json=payload, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            text = data.get("result", {}).get("response", "")
            tokens_used = len(prompt.split()) + len(text.split()) + 50

            # Track usage
            self.used_tokens += tokens_used

            # Token safety: limit response length
            if len(text) > 1500:
                text = text[:1500] + "... [response truncated for token safety]"

            return text.strip(), tokens_used
        except requests.exceptions.RequestException as error:
            logger.warning("Cloudflare API request failed: %s", error)
            return "I'm sorry, I encountered an error while generating a response.", 0

    def is_available(self) -> bool:
        """Check if Cloudflare API is available and within quota."""
        return bool(self.account_id and self.api_token) and self.used_tokens < self.daily_quota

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
) -> Tuple[Optional[str], int]:
    """Generate response from Cloudflare AI API (legacy function)."""
    client = CloudflareClient()
    return client.generate_response(prompt, conversation_history, system_prompt)


def is_available() -> bool:
    """Check if Cloudflare API is available (legacy function)."""
    return bool(os.getenv("CLOUDFLARE_ACCOUNT_ID", "") and os.getenv("CLOUDFLARE_API_TOKEN", ""))
