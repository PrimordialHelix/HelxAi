from typing import Dict, List


class ConversationSearch:
    def __init__(self) -> None:
        self.entries: List[Dict[str, object]] = []

    def conversation_count(self) -> int:
        return len(self.entries)

    def summarize_results(self, query: str) -> str:
        query = (query or "").strip()
        return f"No saved conversations matched: {query}" if query else "No conversation query was provided."
