from types import SimpleNamespace

import helxai.features.speech.speech_to_text as stt_module
from helxai.features.speech.speech_to_text import SpeechToText
from helxai.features.speech.text_to_speech import TextToSpeech


class _FakeTTSEngine:
    def __init__(self, available: bool = True):
        self._available = available
        self.spoken_calls = []

    def is_available(self) -> bool:
        return self._available

    def speak(self, text: str, blocking: bool = False) -> None:
        self.spoken_calls.append((text, blocking))


def test_tts_rejects_empty_text(monkeypatch):
    monkeypatch.setattr("helxai.features.speech.text_to_speech.get_tts_engine", lambda: _FakeTTSEngine(True))
    tts = TextToSpeech()
    assert tts.speak("   ") == {"spoken": False, "reason": "empty_text"}


def test_tts_handles_unavailable_engine(monkeypatch):
    monkeypatch.setattr("helxai.features.speech.text_to_speech.get_tts_engine", lambda: _FakeTTSEngine(False))
    tts = TextToSpeech()
    result = tts.speak("Hello world")
    assert result == {"spoken": False, "reason": "tts_unavailable", "text": "Hello world"}


def test_tts_speaks_when_engine_available(monkeypatch):
    fake_engine = _FakeTTSEngine(True)
    monkeypatch.setattr("helxai.features.speech.text_to_speech.get_tts_engine", lambda: fake_engine)
    tts = TextToSpeech()
    result = tts.speak("  Hello Helx  ", blocking=True)
    assert result == {"spoken": True, "text": "Hello Helx"}
    assert fake_engine.spoken_calls == [("Hello Helx", True)]


def test_stt_returns_direct_transcript():
    stt = SpeechToText()
    result = stt.transcribe("  check status  ")
    assert result == {"text": "check status", "source": "direct_input", "success": True}


def test_stt_handles_missing_backend(monkeypatch):
    monkeypatch.setattr(stt_module, "sr", None)
    stt = SpeechToText()
    assert stt.transcribe() == {"text": "", "source": "unavailable", "success": False}


def test_stt_microphone_success_and_error(monkeypatch):
    class _FakeMic:
        def __enter__(self):
            return "mic-source"

        def __exit__(self, exc_type, exc, tb):
            return False

    class _FakeRecognizer:
        def listen(self, source, timeout=5, phrase_time_limit=12):
            return "fake-audio"

        def recognize_google(self, audio):
            return "  open calendar  "

    monkeypatch.setattr(
        stt_module,
        "sr",
        SimpleNamespace(Microphone=_FakeMic, Recognizer=_FakeRecognizer),
    )
    stt = SpeechToText()
    assert stt.transcribe() == {"text": "open calendar", "source": "microphone", "success": True}

    class _FailingRecognizer(_FakeRecognizer):
        def recognize_google(self, audio):
            raise RuntimeError("recognition failed")

    monkeypatch.setattr(
        stt_module,
        "sr",
        SimpleNamespace(Microphone=_FakeMic, Recognizer=_FailingRecognizer),
    )
    assert stt.transcribe() == {"text": "", "source": "microphone", "success": False}
