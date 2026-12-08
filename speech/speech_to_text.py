from typing import Dict, Optional

try:
    import speech_recognition as sr
except ImportError:
    sr = None


class SpeechToText:
    """Offline-friendly speech-to-text wrapper with transcript fallback."""

    def transcribe(self, transcript: Optional[str] = None) -> Dict[str, object]:
        if isinstance(transcript, str) and transcript.strip():
            return {"text": transcript.strip(), "source": "direct_input", "success": True}

        if sr is None:
            return {"text": "", "source": "unavailable", "success": False}

        recognizer = sr.Recognizer()
        try:
            with sr.Microphone() as source:
                audio = recognizer.listen(source, timeout=5, phrase_time_limit=12)
            text = recognizer.recognize_google(audio).strip()
            return {"text": text, "source": "microphone", "success": bool(text)}
        except Exception:
            return {"text": "", "source": "microphone", "success": False}


_stt = SpeechToText()


def transcribe_speech(transcript: Optional[str] = None) -> Dict[str, object]:
    return _stt.transcribe(transcript)
