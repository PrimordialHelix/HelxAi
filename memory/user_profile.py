from typing import Dict


class UserProfileStore:
    def __init__(self) -> None:
        self.profile = {"user_name": None, "preferences": {}, "topics": []}

    def get_profile(self) -> Dict:
        return dict(self.profile)

    def build_system_prompt(self) -> str:
        return ""

    def update_from_message(self, message: str) -> None:
        del message

    def is_topic_blocked(self, text: str) -> bool:
        del text
        return False
