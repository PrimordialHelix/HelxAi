import os
import requests


class GroqEngine:
    """Groq chat completions API wrapper."""

    def __init__(self, api_key=None, model="mixtral-8x7b-32768"):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        self.available = self.api_key is not None

    def respond(self, prompt, system_prompt=None):
        """Send request to Groq and return response with token estimate."""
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
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            
            tokens_used = len(prompt.split()) + len(text.split()) + 50
            return text.strip(), tokens_used

        except requests.exceptions.RequestException as e:
            print(f"GroqEngine error: {e}")
            return None, 0

    def is_available(self):
        """Check if API key is configured."""
        return self.available
