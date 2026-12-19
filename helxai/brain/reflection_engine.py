import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from helxai.core.config import DATA_DIR


class ReflectionEngine:
    def __init__(self, reflections_path=None):
        self.reflections_path = Path(reflections_path) if reflections_path else DATA_DIR / "reflections.json"
        self.reflections_path.parent.mkdir(parents=True, exist_ok=True)
        self.reflections = self._load()

    def _load(self) -> List[Dict]:
        try:
            with open(self.reflections_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save(self):
        with open(self.reflections_path, "w", encoding="utf-8") as file:
            json.dump(self.reflections[-200:], file, indent=2)

    def _quality_score(self, response_text: str) -> int:
        if not response_text:
            return 1
        lower = response_text.lower()
        weak_markers = ["i don't know", "tell me more", "processing", "cannot access", "encountered an error"]
        if any(marker in lower for marker in weak_markers):
            return 2
        if len(response_text.split()) < 8:
            return 3
        if len(response_text.split()) > 140:
            return 4
        return 5

    def _emotion_alignment(self, response_text: str, emotion: Optional[Dict]) -> bool:
        emotion_name = (emotion or {}).get("emotion", "neutral")
        lower = response_text.lower()
        if emotion_name in {"sad", "lonely"}:
            return any(marker in lower for marker in ["with you", "help", "we can", "you do not have to", "let us"])
        if emotion_name in {"stressed", "anxious"}:
            return any(marker in lower for marker in ["step", "plan", "first", "next", "focus"])
        return True

    def record(
        self,
        user_input: str,
        response: str,
        intent: str,
        restrictions_followed: bool,
        concise_target: bool,
        emotion: Optional[Dict] = None,
        provider: str = "",
    ):
        response_text = (response or "").strip()
        quality_score = self._quality_score(response_text)
        emotional_alignment = self._emotion_alignment(response_text, emotion)
        reflection = {
            "intent": intent,
            "accurate_enough": bool(response_text),
            "concise": len(response_text) <= 700 if concise_target else True,
            "followed_memory_rules": bool(restrictions_followed),
            "quality_score": quality_score,
            "emotional_alignment": emotional_alignment,
            "relevance": bool(user_input and response_text),
            "next_response_focus": "be more specific" if quality_score <= 3 else "maintain tone and relevance",
        }
        self.reflections.append(
            {
                "timestamp": datetime.now().isoformat(),
                "provider": provider,
                "user_input": user_input,
                "response": response_text,
                "emotion": emotion or {},
                "reflection": reflection,
            }
        )
        self._save()
        return reflection

    def latest(self) -> Dict:
        if not self.reflections:
            return {}
        return self.reflections[-1]
