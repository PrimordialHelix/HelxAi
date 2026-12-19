import json
import logging
from pathlib import Path
from typing import Dict

logger = logging.getLogger(__name__)


class LongTermMemoryStore:
    def __init__(self) -> None:
        self.path = Path(__file__).resolve().parents[3] / "data" / "user_memory.json"
        self.data = {}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                self.data = loaded
            else:
                logger.warning(
                    "Long-term memory file %s does not contain a JSON object; starting empty.",
                    self.path,
                )
        except FileNotFoundError:
            pass
        except (json.JSONDecodeError, OSError) as error:
            logger.error("Failed to load long-term memory from %s: %s", self.path, error)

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
