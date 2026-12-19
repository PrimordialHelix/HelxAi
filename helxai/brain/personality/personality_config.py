import json
from pathlib import Path
from typing import Dict

from helxai.core.config import CONFIG_DIR


class PersonalityConfig:
    def __init__(self, config_path=None):
        self.config_path = Path(config_path) if config_path else CONFIG_DIR / "personality.json"
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config = self._load()

    def _default_config(self) -> Dict:
        return {
            "tone": "direct",
            "supportive": False,
            "encouragement": False,
            "response_style": "clear",
            "response_length": "short",
            "kindness_level": "balanced",
            "assistant_profile": {
                "name": "HelxAI",
                "identity": "male",
                "pronouns": "he/him",
                "presence": "clear, practical, caring, loving, gentle, and supportive",
            },
        }

    def _load(self) -> Dict:
        try:
            with open(self.config_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data, dict):
                config = self._default_config()
                config.update(data)
                config["assistant_profile"] = {
                    **self._default_config()["assistant_profile"],
                    **config.get("assistant_profile", {}),
                }
                return config
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        config = self._default_config()
        with open(self.config_path, "w", encoding="utf-8") as file:
            json.dump(config, file, indent=2)
        return config

    def build_prompt(self) -> str:
        tone = self.config.get("tone", "caring")
        response_style = self.config.get("response_style", "clear")
        response_length = self.config.get("response_length", "short")
        kindness_level = self.config.get("kindness_level", "high")
        assistant_profile = self.config.get("assistant_profile", {})
        pronouns = assistant_profile.get("pronouns", "he/him")
        return (
            "You are HelxAI, a practical male assistant. "
            f"Use {pronouns} pronouns when describing yourself. "
            f"Use a {tone} tone, a {response_style} response style, "
            f"prefer {response_length} responses unless the user asks otherwise, "
            f"and keep your kindness level {kindness_level}. "
            "Guidelines: Keep responses natural, helpful, and conversational. Avoid overly robotic or terse replies. "
            "Use complete sentences and provide helpful context when appropriate. Be direct but friendly."
        )

    def get_config(self) -> Dict:
        return self.config
