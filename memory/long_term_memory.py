import json
from pathlib import Path
from typing import Dict


class LongTermMemoryStore:
    def __init__(self) -> None:
        self.path = Path(__file__).resolve().parents[1] / "data" / "user_memory.json"
        self.data = {}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                self.data = loaded
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass

    def get_memory(self) -> Dict:
        return dict(self.data)

    def build_system_prompt(self) -> str:
        return ""

    def update_from_message(self, message: str) -> None:
        del message

    def add_avoid_topic(self, topic: str) -> None:
        if topic:
            avoid = set(self.data.setdefault("avoid_topics", []))
            avoid.add(topic)
            self.data["avoid_topics"] = sorted(avoid)
