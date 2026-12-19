import json
import re
from pathlib import Path

from helxai.core.config import DATA_DIR


class KnowledgeEngine:
    def __init__(self, data_dir=None):
        base_dir = Path(data_dir) if data_dir else DATA_DIR
        base_dir.mkdir(parents=True, exist_ok=True)
        self.file = base_dir / "knowledge.json"
        self.knowledge = self.load()

    def load(self):
        try:
            with open(self.file, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def save(self):
        with open(self.file, "w", encoding="utf-8") as file:
            json.dump(self.knowledge, file, indent=2)

    def add_entry(self, question, answer):
        entry = {
            "question": (question or "").lower(),
            "answer": answer,
        }
        if not entry["question"] or not answer:
            return
        self.knowledge.append(entry)
        self.knowledge = self.knowledge[-200:]
        self.save()

    def _tokenize(self, text):
        return {token for token in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(token) > 2}

    def search(self, user_input):
        user_text = (user_input or "").lower()
        if not user_text:
            return None

        user_tokens = self._tokenize(user_text)
        best_answer = None
        best_score = 0.0

        for entry in reversed(self.knowledge):
            question = entry.get("question", "")
            if not question:
                continue

            if question == user_text:
                return entry.get("answer", "").strip() or None

            question_tokens = self._tokenize(question)
            if len(question_tokens) < 3 or not user_tokens:
                continue

            overlap = len(user_tokens & question_tokens)
            score = overlap / max(len(question_tokens), 1)
            if overlap >= 3 and score >= 0.72 and score > best_score:
                best_score = score
                best_answer = entry.get("answer", "").strip()

        return best_answer or None
