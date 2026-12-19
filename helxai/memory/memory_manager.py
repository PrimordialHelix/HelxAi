import time
from typing import Dict, List


class MemoryManager:
    def __init__(self) -> None:
        self.short_term: List[Dict[str, object]] = []
        self.last_debug: Dict[str, object] = {"memory_retrieval_ms": None}

    def get_short_term_context(self, limit: int = 5) -> List[Dict[str, object]]:
        return list(self.short_term[-max(0, limit):])

    def add_short_term(self, user_message: str, assistant_response: str, emotion: str = "neutral") -> None:
        self.short_term.append({"user": user_message, "ai": assistant_response, "emotion": emotion, "timestamp": time.time()})
        if len(self.short_term) > 100:
            self.short_term = self.short_term[-100:]

    def save_memory(self, **entries):
        return entries

    def get_pattern_snapshot(self) -> Dict:
        return {"topics": [], "frequent_emotions": []}

    def search_memory(self, query: str, limit: int = 3) -> List[Dict[str, object]]:
        needle = (query or "").lower()
        if not needle:
            return []
        return [entry for entry in reversed(self.short_term) if needle in str(entry).lower()][:limit]

    def _age_hours(self, timestamp: float) -> float:
        return max(0.0, (time.time() - float(timestamp)) / 3600.0)
