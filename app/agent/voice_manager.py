from typing import Dict, Optional

try:
    import speech_recognition as sr
except ImportError:
    sr = None

from speech.tts_engine import get_tts_engine


class VoiceManager:
    """Wake-word, speech input, and speech output layer for HELX."""

    def __init__(self):
        self.tts_engine = get_tts_engine()
        self.listening = False

    def detect_wake_word(self, audio: str) -> bool:
        text = (audio or "").lower()
        return "hey helx" in text or "helx" in text

    def listen(self, audio_input: Optional[str] = None) -> str:
        if isinstance(audio_input, str) and audio_input.strip():
            self.listening = True
            return audio_input.strip()

        if sr is None:
            return ""

        recognizer = sr.Recognizer()
        try:
            with sr.Microphone() as source:
                self.listening = True
                audio = recognizer.listen(source, timeout=5, phrase_time_limit=12)
            return recognizer.recognize_google(audio).strip()
        except Exception:
            return ""
        finally:
            self.listening = False

    def speak(self, text: str, blocking: bool = False) -> Dict[str, object]:
        clean_text = (text or "").strip()
        if not clean_text:
            return {"spoken": False, "reason": "empty_text"}

        if not self.tts_engine.is_available():
            return {"spoken": False, "reason": "tts_unavailable", "text": clean_text}

        self.tts_engine.speak(clean_text, blocking=blocking)
        return {"spoken": True, "text": clean_text}
