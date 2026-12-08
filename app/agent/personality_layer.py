import re
from typing import Dict, Optional

from app.agent.identity_mode import truncate_to_3_sentences


class PersonalityEngine:
    """Post-generation tone shaping that respects identity and routing boundaries."""

    def _simplify(self, response: str) -> str:
        text = re.sub(r"\s+", " ", (response or "").strip())
        text = re.sub(r"\btherefore\b", "so", text, flags=re.IGNORECASE)
        text = re.sub(r"\butilize\b", "use", text, flags=re.IGNORECASE)
        return text.strip()

    def _add_supportive_tone(self, identity: str, response: str) -> str:
        text = (response or "").strip()
        if not text:
            return text
        prefix = "You’ve got this. " if identity == "Priti" else "Keeping it calm and direct: "
        if text.lower().startswith(prefix.lower()):
            return text
        return f"{prefix}{text}".strip()

    def _add_structure(self, response: str) -> str:
        text = (response or "").strip()
        if not text:
            return text
        if re.search(r"\b1\.", text):
            return text
        clauses = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
        if len(clauses) >= 3:
            return " ".join(f"{index + 1}. {part}" for index, part in enumerate(clauses[:3]))
        return text

    def apply_personality(
        self,
        identity: str,
        intent: str,
        response: str,
        secondary_intent: Optional[str] = None,
    ) -> str:
        text = (response or "").strip()
        if not text:
            return text

        if identity == "Priti":
            text = self._simplify(text)
            text = truncate_to_3_sentences(text)

        if identity == "PrimordialHelx":
            text = re.sub(r"\s+", " ", text).strip()

        if intent == "planning":
            text = self._add_structure(text)

        if intent == "emotional" or secondary_intent == "emotional":
            text = self._add_supportive_tone(identity, text)

        return text.strip()


def detect_intent_profile(user_input: str) -> Dict[str, Optional[str]]:
    lowered = (user_input or "").lower()

    math_tokens = ["km", "calculate", "solve", "distance", "speed", "time", "train", "equation", "percentage", "sum"]
    emotional_tokens = ["feel", "stressed", "sad", "lonely", "overwhelmed", "confused", "anxious"]
    planning_tokens = ["plan", "schedule", "what should i do", "help me prepare", "steps", "strategy"]

    has_math = any(token in lowered for token in math_tokens)
    has_emotional = any(token in lowered for token in emotional_tokens)
    has_planning = any(token in lowered for token in planning_tokens)

    if has_math:
        return {"primary_intent": "info", "secondary_intent": "emotional" if has_emotional else None, "subtype": "math"}
    if has_planning:
        return {"primary_intent": "planning", "secondary_intent": "emotional" if has_emotional else None, "subtype": None}
    if has_emotional:
        return {"primary_intent": "emotional", "secondary_intent": "planning" if has_planning else None, "subtype": None}
    return {"primary_intent": "info", "secondary_intent": None, "subtype": None}
