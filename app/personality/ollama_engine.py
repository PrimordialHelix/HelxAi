import requests

from app.config import OLLAMA_URL, OLLAMA_MODEL
import os


class OllamaEngine:

    def __init__(self, model=None, url=None):
        # allow overriding via constructor for testing or dynamic config
        self.url = url or OLLAMA_URL
        self.model = model or OLLAMA_MODEL
        # optionally we could remind the user about model directory if set
        self.model_dir = os.getenv("HELX_OLLAMA_MODEL_DIR")

    def respond(self, prompt):
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False
        }

        try:
            r = requests.post(self.url, json=payload, timeout=30)

            if r.status_code == 200:
                data = r.json()
                return data.get("response", "").strip()

            # non-200 errors are logged for debugging
            print(f"OllamaEngine HTTP {r.status_code}: {r.text}")

        except Exception as e:
            print("OllamaEngine error:", e)
            return None

        return None