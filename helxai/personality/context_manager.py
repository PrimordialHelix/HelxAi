import json
from pathlib import Path


class ContextManager:
    def __init__(self, memory_path):
        self.memory_path = Path(memory_path)
        self.memory_path.parent.mkdir(parents=True, exist_ok=True)
        self.memory = self.load_memory()

    def load_memory(self):
        try:
            with open(self.memory_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {"last_emotion": "neutral"}

    def update_emotion(self, emotion):
        self.memory["last_emotion"] = emotion
        with open(self.memory_path, "w", encoding="utf-8") as f:
            json.dump(self.memory, f, indent=2)

    def get_last_emotion(self):
        return self.memory.get("last_emotion", "neutral")
