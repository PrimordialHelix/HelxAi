from typing import Dict


class RestrictionStore:
    def __init__(self) -> None:
        self.restrictions = {"banned_topics": [], "restricted_actions": []}

    def get_restrictions(self) -> Dict:
        return dict(self.restrictions)

    def is_blocked(self, text: str) -> bool:
        lower = (text or "").lower()
        return any(topic.lower() in lower for topic in self.restrictions["banned_topics"] if topic)

    def update_from_message(self, message: str):
        del message
        return None
