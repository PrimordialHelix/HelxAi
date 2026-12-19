import time
from typing import Dict, List, Optional


class MemoryManager:
    def __init__(self) -> None:
        self.short_term: List[Dict[str, object]] = []
        self.last_debug: Dict[str, object] = {"memory_retrieval_ms": None}

    def get_short_term_context(self, limit: int = 5) -> List[Dict[str, object]]:
        return list(self.short_term[-max(0, limit):])

    def add_short_term(
        self,
        user_message: str,
        assistant_response: str,
        emotion: str = "neutral",
    ) -> None:
        self.short_term.append(
            {
                "user": user_message,
                "ai": assistant_response,
                "emotion": emotion,
                "timestamp": time.time(),
            }
        )
        if len(self.short_term) > 100:
            self.short_term = self.short_term[-100:]

    def save_memory(self, **entries):
        return entries

    def get_pattern_snapshot(self) -> Dict:
        return {"topics": [], "frequent_emotions": []}

    def search_memory(
        self,
        query: str,
        limit: int = 3,
        emotion: Optional[str] = None,
        allow_older: bool = True,
        max_age_hours: Optional[float] = None,
    ) -> List[Dict[str, object]]:
        started = time.perf_counter()
        needle = (query or "").strip().lower()
        if not needle or limit <= 0:
            self.last_debug["memory_retrieval_ms"] = round((time.perf_counter() - started) * 1000, 3)
            return []

        tokens = [token for token in needle.split() if len(token) >= 2]
        target_emotion = (emotion or "").strip().lower()
        scored: List[tuple[int, Dict[str, object]]] = []

        for entry in reversed(self.short_term):
            if not allow_older and max_age_hours is not None:
                entry_ts = entry.get("timestamp")
                if entry_ts is not None and self._age_hours(float(entry_ts)) > float(max_age_hours):
                    continue

            haystack = f"{entry.get('user', '')} {entry.get('ai', '')}".lower()
            reasons: List[str] = []
            score = 0

            if needle in haystack:
                score += 3
                reasons.append("query_match")
            elif tokens and any(token in haystack for token in tokens):
                score += sum(1 for token in tokens if token in haystack)
                reasons.append("token_match")
            else:
                continue

            entry_emotion = str(entry.get("emotion", "")).strip().lower()
            if target_emotion and target_emotion != "neutral" and entry_emotion == target_emotion:
                score += 1
                reasons.append("emotion_match")

            item = dict(entry)
            item["selection_reasons"] = reasons
            scored.append((score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        results = [item for _, item in scored[:limit]]
        self.last_debug["memory_retrieval_ms"] = round((time.perf_counter() - started) * 1000, 3)
        return results

    def _age_hours(self, timestamp: float) -> float:
        return max(0.0, (time.time() - float(timestamp)) / 3600.0)
