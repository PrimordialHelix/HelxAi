from typing import Dict


class IdentityMemory:
    _session = {"identity": "User", "mode": "normal", "style": "helpful"}

    def __init__(self) -> None:
        self.profile = {"user_profile": {"user_tone": "neutral", "mood_pattern": [], "common_topics": [], "stress_triggers": []}}

    @classmethod
    def get_global_session(cls) -> Dict[str, str]:
        return dict(cls._session)

    def get_session_identity(self) -> Dict[str, str]:
        return dict(self._session)

    def set_session_identity(self, identity: str, mode: str, response_style: str) -> None:
        self._session.update({"identity": identity or "User", "mode": mode or "normal", "style": response_style or "helpful"})

    def get_profile(self) -> Dict:
        return self.profile

    def build_identity_prompt(self) -> str:
        return "Identity: User. Mode: normal."

    def update_identity(self, **updates):
        return updates
