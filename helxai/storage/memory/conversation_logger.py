import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class ConversationLogger:
    """Append-only, local conversation log with read helpers."""

    def __init__(self, path: Optional[Path] = None) -> None:
        project_root = Path(__file__).resolve().parents[3]
        self.path = Path(path or project_root / "data" / "conversations.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conversations: List[Dict[str, object]] = self._load()

    def _load(self) -> List[Dict[str, object]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
            logger.warning(
                "Conversation log %s does not contain a JSON list; starting empty.",
                self.path,
            )
            return []
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, OSError) as error:
            logger.error("Failed to load conversation log from %s: %s", self.path, error)
            return []

    def _save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.conversations[-500:], indent=2), encoding="utf-8")
        except OSError as error:
            logger.error("Failed to save conversation log to %s: %s", self.path, error)

    def log(self, user_message: str, assistant_response: str, provider: str = "unknown", tokens_used: int = 0) -> Dict[str, object]:
        entry = {
            "timestamp": time.time(),
            "user_message": user_message,
            "assistant_response": assistant_response,
            "provider": provider,
            "tokens_used": max(0, int(tokens_used)),
        }
        self.conversations.append(entry)
        self._save()
        return entry

    def get_recent(self, count: int = 10) -> List[Dict[str, object]]:
        return list(reversed(self.conversations[-max(0, count):]))

    def get_recent_messages(self, limit: int = 12, scope: str = "full") -> List[Dict[str, object]]:
        del scope
        messages: List[Dict[str, object]] = []
        for entry in self.conversations[-max(0, limit // 2):]:
            messages.append({"role": "user", "content": entry.get("user_message", "")})
            messages.append({"role": "assistant", "content": entry.get("assistant_response", "")})
        return messages[-max(0, limit):]

    def search(self, query: str, scope: str = "full", allow_restore: bool = False) -> List[Dict[str, object]]:
        del scope, allow_restore
        needle = (query or "").strip().lower()
        if not needle:
            return []
        return [entry for entry in reversed(self.conversations) if needle in str(entry).lower()][:20]

    def get_relevant_messages(self, query: str, limit: int = 6, scope: str = "full", allow_restore: bool = False) -> List[Dict[str, object]]:
        needle = (query or "").strip().lower()
        matches = self.search(needle, scope=scope, allow_restore=allow_restore)
        messages: List[Dict[str, object]] = []
        for entry in reversed(matches[:max(0, limit // 2)]):
            messages.append({"role": "user", "content": entry.get("user_message", "")})
            messages.append({"role": "assistant", "content": entry.get("assistant_response", "")})
        return messages[-max(0, limit):]
