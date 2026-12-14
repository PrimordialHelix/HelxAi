import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple


class ConversationStore:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path or Path(__file__).resolve().parents[1] / "data" / "conversations.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conversations = self._load()

    def _load(self) -> List[Dict[str, object]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return []

    def _save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.conversations[-500:], indent=2), encoding="utf-8")
        except OSError:
            return

    def list_conversations(self) -> List[Dict[str, object]]:
        return list(reversed(self.conversations))

    def get_conversation(self, conversation_id: int) -> Optional[Dict[str, object]]:
        for conversation in self.conversations:
            if int(conversation.get("id", 0)) == int(conversation_id):
                return conversation
        return None

    def create_conversation(self, title: str = "New Conversation", is_private: bool = False) -> Dict[str, object]:
        conversation_id = int(time.time() * 1000)
        conversation = {
            "id": conversation_id,
            "title": (title or "New Conversation").strip()[:200],
            "is_private": bool(is_private),
            "created_at": time.time(),
            "messages": [],
        }
        self.conversations.append(conversation)
        self._save()
        return conversation

    def rename_conversation(self, conversation_id: int, title: str) -> Optional[Dict[str, object]]:
        conversation = self.get_conversation(conversation_id)
        if conversation is None:
            return None
        conversation["title"] = (title or "New Conversation").strip()[:200]
        self._save()
        return conversation

    def delete_conversation(self, conversation_id: int) -> bool:
        before = len(self.conversations)
        self.conversations = [item for item in self.conversations if int(item.get("id", 0)) != int(conversation_id)]
        if len(self.conversations) != before:
            self._save()
            return True
        return False

    def append_turn(self, conversation_id: int, user_content: str, ai_content: str, model: str = "", provider: str = "") -> Tuple[Dict[str, object], Dict[str, object]]:
        conversation = self.get_conversation(conversation_id)
        if conversation is None:
            conversation = self.create_conversation(is_private=False)
        user_entry = {"id": len(conversation["messages"]) + 1, "sender": "user", "content": str(user_content)[:10000]}
        ai_entry = {"id": len(conversation["messages"]) + 2, "sender": "ai", "content": str(ai_content)[:10000], "model": model, "provider": provider}
        conversation["messages"].extend([user_entry, ai_entry])
        conversation["updated_at"] = time.time()
        self._save()
        return user_entry, ai_entry
