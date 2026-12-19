import json
import logging
import threading
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from helxai.core.config import MEMORY_DIR
except ImportError:
    MEMORY_DIR = Path(__file__).resolve().parent.parent.parent / "memory"

try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False
    pyttsx3 = None


class TTSEngine:
    """Offline text-to-speech engine backed by pyttsx3."""

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or MEMORY_DIR / "speech_config.json"
        self.config = self._load_config()
        self.engine = None
        self.is_speaking = False
        self._lock = threading.Lock()

        if TTS_AVAILABLE:
            self._init_engine()

    def _load_config(self) -> dict:
        default_config = {
            "enabled": True,
            "voice": "auto",
            "rate": 150,
            "volume": 0.8,
            "language": "en",
        }
        try:
            if self.config_path.exists():
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        default_config.update(loaded)
        except FileNotFoundError:
            pass
        except (json.JSONDecodeError, OSError) as error:
            logger.warning("Failed to load TTS config from %s: %s", self.config_path, error)

        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self._save_config(default_config)
        return default_config

    def _save_config(self, config: dict):
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2)
        except OSError as error:
            logger.error("Failed to save TTS config to %s: %s", self.config_path, error)

    def _init_engine(self):
        if not TTS_AVAILABLE:
            return

        try:
            self.engine = pyttsx3.init()
            self.engine.setProperty("rate", self.config.get("rate", 150))
            self.engine.setProperty("volume", self.config.get("volume", 0.8))

            voice = self.config.get("voice", "auto")
            if voice == "auto" or not self._set_voice_by_name(voice):
                self._set_voice_by_language(self.config.get("language", "en"))
        except Exception as error:
            logger.warning("TTS engine initialization failed: %s", error)
            self.engine = None

    def _set_voice_by_name(self, voice_name: str) -> bool:
        if not self.engine:
            return False

        try:
            voices = self.engine.getProperty("voices")
            for voice in voices:
                if voice.name == voice_name:
                    self.engine.setProperty("voice", voice.id)
                    return True
        except Exception as error:
            logger.warning("Failed to set TTS voice %r: %s", voice_name, error)
        return False

    def _set_voice_by_language(self, language: str):
        if not self.engine:
            return

        try:
            voices = self.engine.getProperty("voices")
            preferred_voices = [
                voice
                for voice in voices
                if language in voice.languages or language.lower() in voice.name.lower()
            ]
            if preferred_voices:
                self.engine.setProperty("voice", preferred_voices[0].id)
            elif voices:
                self.engine.setProperty("voice", voices[0].id)
        except Exception as error:
            logger.warning("Failed to set TTS voice for language %r: %s", language, error)

    def speak(self, text: str, blocking: bool = False):
        """Speak text via TTS, optionally blocking until finished."""
        if not self.config.get("enabled", True) or not TTS_AVAILABLE or not self.engine:
            return
        if not text or not text.strip():
            return

        clean_text = self._clean_text(text)

        with self._lock:
            if self.is_speaking:
                self.stop()
                time.sleep(0.1)

            self.is_speaking = True

            if blocking:
                self.engine.say(clean_text)
                self.engine.runAndWait()
                self.is_speaking = False
            else:
                def speak_thread():
                    try:
                        self.engine.say(clean_text)
                        self.engine.runAndWait()
                    finally:
                        with self._lock:
                            self.is_speaking = False

                thread = threading.Thread(target=speak_thread, daemon=True)
                thread.start()

    def stop(self):
        """Stop current speech."""
        if not TTS_AVAILABLE or not self.engine:
            return

        with self._lock:
            if self.is_speaking:
                try:
                    self.engine.stop()
                    self.is_speaking = False
                except Exception as error:
                    logger.warning("Failed to stop TTS engine: %s", error)

    def is_available(self) -> bool:
        return TTS_AVAILABLE and self.engine is not None

    def get_status(self) -> dict:
        return {
            "available": self.is_available(),
            "speaking": self.is_speaking,
            "config": self.config,
            "voices": self._get_available_voices() if self.engine else [],
        }

    def _get_available_voices(self) -> list:
        if not self.engine:
            return []

        try:
            voices = self.engine.getProperty("voices")
            return [
                {"id": voice.id, "name": voice.name, "languages": voice.languages}
                for voice in voices
            ]
        except Exception as error:
            logger.warning("Failed to list TTS voices: %s", error)
            return []

    def _clean_text(self, text: str) -> str:
        text = text.replace("**", "").replace("*", "")
        text = text.replace("__", "").replace("_", "")
        text = text.replace("```", "").replace("`", "")
        text = " ".join(text.split())
        if len(text) > 2000:
            text = text[:2000] + "... (text truncated)"
        return text

    def update_config(self, **kwargs):
        self.config.update(kwargs)
        self._save_config(self.config)

        if self.engine:
            self.engine.setProperty("rate", self.config.get("rate", 150))
            self.engine.setProperty("volume", self.config.get("volume", 0.8))
            if "voice" in kwargs:
                self._set_voice_by_name(kwargs["voice"])
            elif "language" in kwargs:
                self._set_voice_by_language(kwargs["language"])


_tts_engine = None


def get_tts_engine() -> TTSEngine:
    global _tts_engine
    if _tts_engine is None:
        _tts_engine = TTSEngine()
    return _tts_engine


def speak(text: str, blocking: bool = False):
    get_tts_engine().speak(text, blocking)


def stop_speaking():
    get_tts_engine().stop()


def is_tts_available() -> bool:
    return get_tts_engine().is_available()
