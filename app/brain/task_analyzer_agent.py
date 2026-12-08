import re
from typing import Dict, List, Optional


class TaskAnalyzerAgent:
    """Detects a locked primary intent plus optional secondary influence."""

    INFO_AGENT = ["knowledge"]
    EMOTIONAL_AGENT = ["emotion"]
    PLANNING_AGENT = ["planner"]

    def _contains_phrase(self, text: str, phrase: str) -> bool:
        if " " in phrase:
            return phrase in text
        return re.search(rf"\b{re.escape(phrase)}\b", text) is not None

    def _detect_flags(self, lower: str, emotion_state: Dict) -> Dict[str, bool]:
        math_tokens = [
            "km", "calculate", "solve", "distance", "speed", "time", "train",
            "equation", "percentage", "sum", "velocity", "rate", "product",
            "divide", "multiply", "plus", "minus",
        ]
        emotional_tokens = [
            "feel", "stressed", "sad", "lonely", "overwhelmed", "confused",
            "anxious", "hurt", "afraid", "down",
        ]
        planning_tokens = [
            "plan", "schedule", "what should i do", "help me prepare",
            "steps", "strategy", "roadmap", "prepare", "next step", "todo",
        ]
        info_tokens = [
            "what is", "what are", "who is", "why is", "how does", "how do",
            "explain", "define", "tell me about", "when does", "where is",
        ]

        has_math = any(self._contains_phrase(lower, token) for token in math_tokens)
        has_emotional = any(self._contains_phrase(lower, token) for token in emotional_tokens)
        has_planning = any(self._contains_phrase(lower, token) for token in planning_tokens)
        has_info = any(self._contains_phrase(lower, token) for token in info_tokens) or lower.endswith("?")
        detector_emotional = (
            emotion_state.get("emotion", "neutral") in {"sad", "lonely", "stressed", "anxious", "confused", "hurt"}
            and any(token in lower for token in ["i ", "i'm", "i am", "my "])
        )
        return {
            "math": has_math,
            "info": has_info,
            "emotional": has_emotional or detector_emotional,
            "planning": has_planning,
        }

    def _detect_intent(self, lower: str, emotion_state: Dict) -> tuple[str, Optional[str], Optional[str], str]:
        flags = self._detect_flags(lower, emotion_state)

        if flags["math"]:
            secondary = "planning" if flags["planning"] else "emotional" if flags["emotional"] else None
            return "info", "math", secondary, "math override"

        if flags["planning"]:
            secondary = "info" if flags["info"] else "emotional" if flags["emotional"] else None
            return "planning", None, secondary, "planning keywords detected"

        if flags["info"]:
            secondary = "emotional" if flags["emotional"] else None
            return "info", None, secondary, "explicit informational query detected"

        if flags["emotional"]:
            secondary = "planning" if flags["planning"] else None
            return "emotional", None, secondary, "emotional keywords detected"

        return "info", None, None, "default info routing"

    def _allowed_agents(self, intent: str, subtype: Optional[str], secondary_intent: Optional[str]) -> List[str]:
        if subtype == "math":
            agents = ["knowledge"]
        elif intent == "emotional":
            agents = self.EMOTIONAL_AGENT.copy()
        elif intent == "planning":
            agents = self.PLANNING_AGENT.copy()
        else:
            agents = self.INFO_AGENT.copy()

        secondary_map = {
            "info": self.INFO_AGENT,
            "emotional": self.EMOTIONAL_AGENT,
            "planning": self.PLANNING_AGENT,
        }
        for agent in secondary_map.get(secondary_intent or "", []):
            if agent not in agents:
                agents.append(agent)
        return agents

    def analyze(self, user_input: str, emotion_state: Dict, identity_profile: Dict) -> Dict:
        text = (user_input or "").strip()
        lower = text.lower()
        intent, subtype, secondary_intent, routing_reason = self._detect_intent(lower, emotion_state)
        allowed_agents = self._allowed_agents(intent, subtype, secondary_intent)

        return {
            "intent": intent,
            "secondary_intent": secondary_intent,
            "subtype": subtype,
            "question_type": subtype or intent,
            "emotional_state": emotion_state,
            "user_style": (identity_profile or {}).get("user_profile", {}).get("conversation_style", "balanced"),
            "priorities": allowed_agents.copy(),
            "allowed_agents": allowed_agents,
            "locked_agent": allowed_agents[0] if allowed_agents else "knowledge",
            "routing_reason": routing_reason,
            "simulate_parallel": False,
        }
