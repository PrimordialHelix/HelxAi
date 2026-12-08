import os
import requests


class CloudflareEngine:
    """Cloudflare Workers AI API wrapper.
    
    Cloudflare Workers AI free tier:
    - Only 10 requests/day (VERY LIMITED)
    - Should be used only when Groq and OpenRouter are exhausted
    - Fast response times
    
    This should be your last resort before going offline.
    """

    def __init__(self, account_id=None, api_token=None, model="@cf/meta/llama-2-7b-chat-int8"):
        self.account_id = account_id or os.getenv("CLOUDFLARE_ACCOUNT_ID")
        self.api_token = api_token or os.getenv("CLOUDFLARE_API_TOKEN")
        self.model = model
        self.base_url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}"
        self.available = self.account_id is not None and self.api_token is not None

    def respond(self, prompt, system_prompt=None):
        """Send request to Cloudflare Workers AI."""
        if not self.available:
            return None, 0

        # Cloudflare format
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "messages": messages,
            "max_tokens": 500
        }

        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json"
        }

        try:
            response = requests.post(
                self.base_url,
                json=payload,
                headers=headers,
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            # Cloudflare response format
            result = data.get("result", {})
            text = result.get("response", "")
            
            # estimate tokens
            tokens_used = len(prompt.split()) + len(text.split()) + 50
            
            return text.strip(), tokens_used

        except requests.exceptions.RequestException as e:
            print(f"CloudflareEngine error: {e}")
            return None, 0

    def is_available(self):
        """Check if credentials are configured."""
        return self.available
