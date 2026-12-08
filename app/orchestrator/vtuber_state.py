from __future__ import annotations

from typing import Dict


def build_avatar_state(*, user_input: str, response: str, provider: str, emotion_state: Dict[str, object] | None = None) -> Dict[str, object]:
    """Map Alfred response context to a lightweight VTuber/avatar state."""
    emotion_state = emotion_state or {}
    lowered_input = (user_input or "").lower()
    lowered_response = (response or "").lower()
    detected_emotion = str(emotion_state.get("emotion", "neutral") or "neutral")
    intensity = float(emotion_state.get("intensity", 1) or 1)

    state = "speaking"
    emotion = detected_emotion

    if any(token in lowered_input for token in ["sad", "stressed", "anxious", "overwhelmed", "hurt"]):
        state = "concerned"
        emotion = "concerned"
    elif any(token in lowered_input for token in ["plan", "strategy", "next step", "todo"]):
        state = "thinking"
        emotion = "focused"
    elif provider in {"jarvis-local", "memory", "identity"}:
        state = "listening"
        emotion = "calm"
    elif "great" in lowered_response or "nice" in lowered_response:
        state = "delighted"
        emotion = "positive"

    return {
        "state": state,
        "emotion": emotion,
        "speaking": bool(response),
        "intensity": max(0.2, min(intensity / 5.0, 1.0)),
        "text": (response or "")[:280],
        "provider": provider,
    }
