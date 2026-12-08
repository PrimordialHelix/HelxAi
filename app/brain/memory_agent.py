from typing import Dict, List


class MemoryAgent:
    """Retrieves and ranks relevant memory for the active turn."""

    def __init__(self, memory_manager, identity_memory):
        self.memory_manager = memory_manager
        self.identity_memory = identity_memory

    def _allow_old_memory(self, user_input: str) -> bool:
        lower = (user_input or "").lower()
        markers = [
            "remember this",
            "use old chat",
            "from before",
            "from our old chat",
            "remember earlier",
            "use earlier context",
            "what did i ask you to remember",
            "what did i tell you",
            "what is my favorite",
            "what is my preferred",
            "what's my favorite",
            "what's my preferred",
            "do you remember",
        ]
        return any(marker in lower for marker in markers)

    def run(self, user_input: str, emotion_state: Dict, private_mode: bool = False) -> Dict:
        if private_mode:
            return {"agent": "memory", "memories": [], "identity": {}, "summary": "private mode"}

        memories = self.memory_manager.search_memory(
            user_input,
            emotion=emotion_state.get("emotion", "neutral"),
            limit=3,
            allow_older=self._allow_old_memory(user_input),
            max_age_hours=72,
        )
        identity = self.identity_memory.get_profile()
        summary = [memory.get("summary") or memory.get("user", "") for memory in memories[:3]]
        return {
            "agent": "memory",
            "memories": memories[:3],
            "identity": identity,
            "summary": summary,
            "debug": {
                "memory_retrieval_ms": self.memory_manager.last_debug.get("memory_retrieval_ms"),
                "selection_reasons": [memory.get("selection_reasons", []) for memory in memories[:3]],
            },
        }
