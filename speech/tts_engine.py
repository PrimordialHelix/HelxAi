import json
import threading
import time
from pathlib import Path
from typing import Optional

try:
    from app.config import MEMORY_DIR
except Exception:
    MEMORY_DIR = Path(__file__).resolve().parent.parent / "memory"

try:
    import pyttsx3
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False
    pyttsx3 = None


class TTSEngine:
    """Offline Text-to-Speech engine using pyttsx3."""
    
    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or MEMORY_DIR / "speech_config.json"
        self.config = self._load_config()
        
        self.engine = None
        self.is_speaking = False
        self._lock = threading.Lock()
        
        if TTS_AVAILABLE:
            self._init_engine()
    
    def _load_config(self) -> dict:
        """Load TTS configuration from file."""
        default_config = {
            "enabled": True,
            "voice": "auto",
            "rate": 150,
            "volume": 0.8,
            "language": "en"
        }
        
        try:
            if self.config_path.exists():
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    default_config.update(loaded)
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        
        # Ensure config directory exists
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self._save_config(default_config)
        
        return default_config
    
    def _save_config(self, config: dict):
        """Save TTS configuration to file."""
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2)
        except Exception:
            pass
    
    def _init_engine(self):
        """Initialize the TTS engine."""
        if not TTS_AVAILABLE:
            return
        
        try:
            self.engine = pyttsx3.init()
            
            # Set properties from config
            self.engine.setProperty('rate', self.config.get('rate', 150))
            self.engine.setProperty('volume', self.config.get('volume', 0.8))
            
            # Set voice
            voice = self.config.get('voice', 'auto')
            if voice != 'auto' and self._set_voice_by_name(voice):
                pass
            else:
                # Try to find a suitable voice
                self._set_voice_by_language(self.config.get('language', 'en'))
                
        except Exception as e:
            print(f"TTS engine initialization failed: {e}")
            self.engine = None
    
    def _set_voice_by_name(self, voice_name: str) -> bool:
        """Set voice by name."""
        if not self.engine:
            return False
        
        try:
            voices = self.engine.getProperty('voices')
            for voice in voices:
                if voice.name == voice_name:
                    self.engine.setProperty('voice', voice.id)
                    return True
        except Exception:
            pass
        return False
    
    def _set_voice_by_language(self, language: str):
        """Set voice by language preference."""
        if not self.engine:
            return
        
        try:
            voices = self.engine.getProperty('voices')
            preferred_voices = []
            
            for voice in voices:
                # Check if voice supports the language
                if language in voice.languages or language.lower() in voice.name.lower():
                    preferred_voices.append(voice)
            
            if preferred_voices:
                self.engine.setProperty('voice', preferred_voices[0].id)
            elif voices:
                # Fallback to first available voice
                self.engine.setProperty('voice', voices[0].id)
                
        except Exception:
            pass
    
    def speak(self, text: str, blocking: bool = False):
        """
        Speak text using TTS.
        
        Args:
            text: Text to speak
            blocking: If True, wait for speech to complete
        """
        if not self.config.get('enabled', True) or not TTS_AVAILABLE or not self.engine:
            return
        
        if not text or not text.strip():
            return
        
        # Clean up text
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
                # Non-blocking speech in background thread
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
                except Exception:
                    pass
    
    def is_available(self) -> bool:
        """Check if TTS is available."""
        return TTS_AVAILABLE and self.engine is not None
    
    def get_status(self) -> dict:
        """Get TTS status and configuration."""
        return {
            "available": self.is_available(),
            "speaking": self.is_speaking,
            "config": self.config,
            "voices": self._get_available_voices() if self.engine else []
        }
    
    def _get_available_voices(self) -> list:
        """Get list of available voices."""
        if not self.engine:
            return []
        
        try:
            voices = self.engine.getProperty('voices')
            return [
                {
                    "id": voice.id,
                    "name": voice.name,
                    "languages": voice.languages
                }
                for voice in voices
            ]
        except Exception:
            return []
    
    def _clean_text(self, text: str) -> str:
        """Clean text for TTS."""
        # Remove markdown formatting
        text = text.replace('**', '').replace('*', '')
        text = text.replace('__', '').replace('_', '')
        text = text.replace('```', '').replace('`', '')
        
        # Remove excessive whitespace
        text = ' '.join(text.split())
        
        # Limit length to prevent long speeches
        if len(text) > 2000:
            text = text[:2000] + "... (text truncated)"
        
        return text
    
    def update_config(self, **kwargs):
        """Update TTS configuration."""
        self.config.update(kwargs)
        self._save_config(self.config)
        
        if self.engine:
            # Apply new settings
            self.engine.setProperty('rate', self.config.get('rate', 150))
            self.engine.setProperty('volume', self.config.get('volume', 0.8))
            
            # Re-set voice if changed
            if 'voice' in kwargs:
                self._set_voice_by_name(kwargs['voice'])
            elif 'language' in kwargs:
                self._set_voice_by_language(kwargs['language'])


# Global TTS instance
_tts_engine = None


def get_tts_engine() -> TTSEngine:
    """Get global TTS engine instance."""
    global _tts_engine
    if _tts_engine is None:
        _tts_engine = TTSEngine()
    return _tts_engine


def speak(text: str, blocking: bool = False):
    """Speak text using global TTS engine."""
    engine = get_tts_engine()
    engine.speak(text, blocking)


def stop_speaking():
    """Stop current speech."""
    engine = get_tts_engine()
    engine.stop()


def is_tts_available() -> bool:
    """Check if TTS is available."""
    engine = get_tts_engine()
    return engine.is_available()
