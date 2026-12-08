import os
import requests


class OpenRouterEngine:
    """OpenRouter API wrapper for cost-aware multi-model routing.
    
    OpenRouter aggregates many models with a unified free tier:
    - ~7.5M tokens/day free tier
    - Access to diverse model architectures
    - Transparent pricing per model
    
    Free tier models: Allows free tier requests within token budget
    """

    def __init__(self, api_key=None, model="meta-llama/llama-2-7b-chat"):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.model = model
        self.base_url = "https://openrouter.io/api/v1/chat/completions"
        self.available = self.api_key is not None

    def respond(self, prompt, system_prompt=None):
        """Send request to OpenRouter."""
        if not self.available:
            return None, 0

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 500,
            "temperature": 0.7
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://github.com/alfred-ai/helx",
            "X-Title": "ALFRED AI Assistant",
            "Content-Type": "application/json"
        }

        try:
            response = requests.post(
                self.base_url,
                json=payload,
                headers=headers,
                timeout=20
            )
            response.raise_for_status()
            data = response.json()
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            
            # OpenRouter returns usage info
            usage = data.get("usage", {})
            tokens_used = usage.get("total_tokens", len(prompt.split()) + len(text.split()) + 50)
            
            return text.strip(), tokens_used

        except requests.exceptions.RequestException as e:
            print(f"OpenRouterEngine error: {e}")
            return None, 0

    def is_available(self):
        """Check if API key is configured."""
        return self.available
