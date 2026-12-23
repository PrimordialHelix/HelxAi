import json
import logging
import math
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def _default_private_path(shared_path: Optional[Path]) -> Path:
    if shared_path is not None:
        return Path(shared_path).parent / "private_conversations.json"
    try:
        from helxai.core.config import PRIVATE_LOGCON_DIR

        return Path(PRIVATE_LOGCON_DIR) / "private_conversations.json"
    except Exception as error:
        logger.warning("Falling back to local data dir for private conversations: %s", error)
        return Path(__file__).resolve().parents[3] / "data" / "private_conversations.json"


class ConversationStore:
    def __init__(self, path: Optional[Path] = None, private_path: Optional[Path] = None) -> None:
        self.path = Path(path or Path(__file__).resolve().parents[3] / "data" / "conversations.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.private_path = Path(private_path) if private_path else _default_private_path(path)
        self.private_path.parent.mkdir(parents=True, exist_ok=True)
        self.conversations = self._load_file(self.path)
        self._private_conversations = self._load_file(self.private_path)
        self._migrate_legacy_private()

    def _load_file(self, target_path: Path) -> List[Dict[str, object]]:
        try:
            data = json.loads(target_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
            logger.warning(
                "Conversation store file %s does not contain a JSON list; starting empty.",
                target_path,
            )
            return []
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, OSError) as error:
            logger.error("Failed to load conversations from %s: %s", target_path, error)
            return []

    def _load(self) -> List[Dict[str, object]]:
        return self._load_file(self.path)

    def _save_file(self, target_path: Path, items: List[Dict[str, object]]) -> None:
        try:
            target_path.write_text(json.dumps(items[-500:], indent=2), encoding="utf-8")
        except OSError as error:
            logger.error("Failed to save conversations to %s: %s", target_path, error)

    def _save(self) -> None:
        self._save_file(self.path, self.conversations)

    def _save_private(self) -> None:
        self._save_file(self.private_path, self._private_conversations)

    def _migrate_legacy_private(self) -> None:
        private_entries = [c for c in self.conversations if c.get("is_private")]
        if not private_entries:
            return
        self.conversations = [c for c in self.conversations if not c.get("is_private")]
        merged = {int(c.get("id", 0)): c for c in self._private_conversations}
        for entry in private_entries:
            merged[int(entry.get("id", 0))] = entry
        self._private_conversations = list(merged.values())
        self._save()
        self._save_private()

    def _new_id(self) -> int:
        existing = {int(c.get("id", 0)) for c in self.conversations}
        existing.update(int(c.get("id", 0)) for c in self._private_conversations)
        new_id = int(time.time() * 1000)
        while new_id in existing:
            new_id += 1
        return new_id

    def list_conversations(self) -> List[Dict[str, object]]:
        return list(reversed(self.conversations))

    def get_conversation(self, conversation_id: int) -> Optional[Dict[str, object]]:
        target = int(conversation_id)
        for bucket in (self.conversations, self._private_conversations):
            for conversation in bucket:
                if int(conversation.get("id", 0)) == target:
                    return conversation
        return None

    def create_conversation(
        self, title: str = "New Conversation", is_private: bool = False
    ) -> Dict[str, object]:
        conversation = {
            "id": self._new_id(),
            "title": (title or "New Conversation").strip()[:200],
            "is_private": bool(is_private),
            "created_at": time.time(),
            "messages": [],
        }
        if is_private:
            self._private_conversations.append(conversation)
            self._save_private()
        else:
            self.conversations.append(conversation)
            self._save()
        return conversation

    def rename_conversation(self, conversation_id: int, title: str) -> Optional[Dict[str, object]]:
        target = int(conversation_id)
        for bucket, saver in (
            (self.conversations, self._save),
            (self._private_conversations, self._save_private),
        ):
            for conversation in bucket:
                if int(conversation.get("id", 0)) == target:
                    conversation["title"] = (title or "New Conversation").strip()[:200]
                    saver()
                    return conversation
        return None

    def delete_conversation(self, conversation_id: int) -> bool:
        target = int(conversation_id)
        for attr, saver in (
            ("conversations", self._save),
            ("_private_conversations", self._save_private),
        ):
            bucket = getattr(self, attr)
            before = len(bucket)
            updated = [item for item in bucket if int(item.get("id", 0)) != target]
            if len(updated) != before:
                setattr(self, attr, updated)
                saver()
                return True
        return False

    def append_turn(
        self,
        conversation_id: int,
        user_content: str,
        ai_content: str,
        model: str = "",
        provider: str = "",
    ) -> Tuple[Dict[str, object], Dict[str, object]]:
        conversation = self.get_conversation(conversation_id)
        if conversation is None:
            conversation = self.create_conversation(is_private=False)
        user_entry = {
            "id": len(conversation["messages"]) + 1,
            "sender": "user",
            "content": str(user_content)[:10000],
        }
        ai_entry = {
            "id": len(conversation["messages"]) + 2,
            "sender": "ai",
            "content": str(ai_content)[:10000],
            "model": model,
            "provider": provider,
        }
        conversation["messages"].extend([user_entry, ai_entry])
        conversation["updated_at"] = time.time()
        if conversation.get("is_private"):
            self._save_private()
        else:
            self._save()
        return user_entry, ai_entry

    def import_conversations(self, items: List[Dict[str, object]]) -> Dict[str, int]:
        """Merge validated conversation records without overwriting existing IDs."""
        if not isinstance(items, list):
            raise ValueError("conversations must be a list")
        if len(items) > 500:
            raise ValueError("Backup exceeds maximum of 500 conversations per import")

        existing_ids = {int(c.get("id", 0)) for c in self.conversations}
        existing_ids.update(int(c.get("id", 0)) for c in self._private_conversations)

        imported = 0
        skipped = 0
        touched_public = False
        touched_private = False

        for idx, raw in enumerate(items):
            if not isinstance(raw, dict):
                raise ValueError(f"Conversation entry at index {idx} must be an object")

            raw_id = raw.get("id")
            if raw_id is not None:
                if isinstance(raw_id, bool) or not isinstance(raw_id, int) or raw_id <= 0:
                    raise ValueError(f"Conversation entry at index {idx} has invalid id")
                if raw_id in existing_ids:
                    skipped += 1
                    continue
                conv_id = raw_id
            else:
                conv_id = self._new_id()
                while conv_id in existing_ids:
                    conv_id += 1

            raw_title = raw.get("title", "Imported Conversation")
            if raw_title is None:
                raw_title = "Imported Conversation"
            if not isinstance(raw_title, str):
                raise ValueError(f"Conversation entry at index {idx} has non-string title")
            title = (raw_title.strip() or "Imported Conversation")[:200]

            is_private = bool(raw.get("is_private", False))

            raw_created = raw.get("created_at")
            if raw_created is None:
                created_at: object = time.time()
            elif isinstance(raw_created, bool) or not isinstance(raw_created, (int, float, str)):
                raise ValueError(f"Conversation entry at index {idx} has invalid created_at")
            elif isinstance(raw_created, float) and not math.isfinite(raw_created):
                raise ValueError(f"Conversation entry at index {idx} has invalid created_at")
            else:
                created_at = raw_created

            raw_updated = raw.get("updated_at")
            if raw_updated is not None and (
                isinstance(raw_updated, bool)
                or not isinstance(raw_updated, (int, float, str))
                or (isinstance(raw_updated, float) and not math.isfinite(raw_updated))
            ):
                raise ValueError(f"Conversation entry at index {idx} has invalid updated_at")

            raw_messages = raw.get("messages", [])
            if raw_messages is None:
                raw_messages = []
            if not isinstance(raw_messages, list):
                raise ValueError(f"Conversation entry at index {idx} has non-list messages")
            if len(raw_messages) > 1000:
                raise ValueError(
                    f"Conversation entry at index {idx} exceeds 1000 messages"
                )

            normalized_messages: List[Dict[str, object]] = []
            for m_idx, msg in enumerate(raw_messages):
                if not isinstance(msg, dict):
                    raise ValueError(
                        f"Message {m_idx} in conversation {idx} must be an object"
                    )
                sender = msg.get("sender")
                if not isinstance(sender, str):
                    raise ValueError(
                        f"Message {m_idx} in conversation {idx} must include string sender"
                    )
                norm_sender = sender.strip().lower()
                if norm_sender == "assistant":
                    norm_sender = "ai"
                if norm_sender not in {"user", "ai"}:
                    raise ValueError(
                        f"Message {m_idx} in conversation {idx} has invalid sender '{sender}'"
                    )
                content = msg.get("content", "")
                if not isinstance(content, str):
                    raise ValueError(
                        f"Message {m_idx} in conversation {idx} must include string content"
                    )
                entry: Dict[str, object] = {
                    "id": len(normalized_messages) + 1,
                    "sender": norm_sender,
                    "content": content[:10000],
                }
                if isinstance(msg.get("model"), str):
                    entry["model"] = msg["model"][:200]
                if isinstance(msg.get("provider"), str):
                    entry["provider"] = msg["provider"][:200]
                normalized_messages.append(entry)

            record: Dict[str, object] = {
                "id": conv_id,
                "title": title,
                "is_private": is_private,
                "created_at": created_at,
                "messages": normalized_messages,
            }
            if raw_updated is not None:
                record["updated_at"] = raw_updated

            existing_ids.add(conv_id)
            if is_private:
                self._private_conversations.append(record)
                touched_private = True
            else:
                self.conversations.append(record)
                touched_public = True
            imported += 1

        if touched_public:
            self._save()
        if touched_private:
            self._save_private()

        return {
            "imported": imported,
            "skipped": skipped,
            "total": len(self.conversations),
        }
