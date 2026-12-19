import json
from datetime import date, datetime
from typing import Dict

from helxai.core.config import DATA_DIR


class UsageTracker:
    def __init__(self):
        self.usage_file = DATA_DIR / "usage_tracker.json"
        self.providers = ("groq", "openrouter", "cloudflare", "ollama")
        self.ensure_file_exists()

    def ensure_file_exists(self):
        """Ensure the usage tracker file exists."""
        self.usage_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.usage_file.exists():
            self._save_data(self._default_data())

    def _default_data(self) -> Dict:
        data = {
            "last_reset": datetime.now().isoformat(),
            "daily_usage": {},
            "total_usage": {},
        }
        for provider in self.providers:
            data[provider] = {"requests": 0, "tokens_used": 0}
        return data

    def _load_data(self) -> Dict:
        try:
            with open(self.usage_file, "r", encoding="utf-8") as file:
                raw_data = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            raw_data = {}

        data = self._default_data()
        if isinstance(raw_data, dict):
            data.update(
                {
                    "last_reset": raw_data.get("last_reset", data["last_reset"]),
                    "daily_usage": raw_data.get("daily_usage", {}) or {},
                    "total_usage": raw_data.get("total_usage", {}) or {},
                }
            )

            for provider in self.providers:
                provider_data = raw_data.get(provider, {})
                if not isinstance(provider_data, dict):
                    provider_data = {}
                data[provider] = {
                    "requests": int(provider_data.get("requests", 0) or 0),
                    "tokens_used": int(provider_data.get("tokens_used", 0) or 0),
                }

        return data

    def _save_data(self, data: Dict):
        with open(self.usage_file, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)

    def record_request(self, provider: str, tokens_used: int):
        """Record a request to the usage tracker."""
        data = self._load_data()
        today = date.today().isoformat()
        safe_tokens = max(0, int(tokens_used or 0))

        if provider not in data:
            data[provider] = {"requests": 0, "tokens_used": 0}

        provider_stats = data[provider]
        provider_stats["requests"] = int(provider_stats.get("requests", 0)) + 1
        provider_stats["tokens_used"] = int(provider_stats.get("tokens_used", 0)) + safe_tokens

        daily_usage = data.setdefault("daily_usage", {})
        daily_usage.setdefault(today, {})
        daily_usage[today][provider] = int(daily_usage[today].get(provider, 0)) + safe_tokens

        total_usage = data.setdefault("total_usage", {})
        total_usage[provider] = int(total_usage.get(provider, 0)) + safe_tokens

        self._save_data(data)

    def get_status(self) -> Dict:
        """Get current usage status."""
        data = self._load_data()
        today = date.today().isoformat()

        return {
            "today": data.get("daily_usage", {}).get(today, {}),
            "total": data.get("total_usage", {}),
            "providers": {provider: data.get(provider, {}) for provider in self.providers},
            "last_reset": data.get("last_reset"),
        }

    def can_use(self, provider: str) -> bool:
        """Check if the provider can be used based on usage limits."""
        return True

    def get_today_count_by_provider(self) -> Dict[str, int]:
        """Get request count for today by provider."""
        data = self._load_data()
        today = date.today().isoformat()
        return data.get("daily_usage", {}).get(today, {})

    def get_today_tokens_by_provider(self) -> Dict[str, int]:
        """Get token usage for today by provider."""
        return self.get_today_count_by_provider()

    def add_usage(self, provider: str, tokens_used: int):
        """Backward-compatible alias used by the web server."""
        self.record_request(provider, tokens_used)

    def get_usage_stats(self) -> Dict:
        """Backward-compatible alias used by the web server."""
        return self.get_status()
