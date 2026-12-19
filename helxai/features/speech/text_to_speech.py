from typing import Dict

from helxai.features.speech.tts_engine import get_tts_engine


class TextToSpeech:
    """Backend TTS wrapper for HELX endpoints."""

    def __init__(self):
        self.engine = get_tts_engine()

    def speak(self, text: str, blocking: bool = False) -> Dict[str, object]:
        cleaned = (text or "").strip()
        if not cleaned:
            return {"spoken": False, "reason": "empty_text"}

        if not self.engine.is_available():
            return {"spoken": False, "reason": "tts_unavailable", "text": cleaned}

        self.engine.speak(cleaned, blocking=blocking)
        return {"spoken": True, "text": cleaned}


_tts = TextToSpeech()


def speak_text(text: str, blocking: bool = False) -> Dict[str, object]:
    return _tts.speak(text, blocking=blocking)
