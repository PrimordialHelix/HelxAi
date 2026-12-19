import re
from typing import Dict, List

from helxai.core.perf import score_governor_candidate_fast


class AgentGovernor:
    """Strict routing, penalties, and validation for multi-agent outputs."""

    INTENT_AGENT_ORDER = {
        "info": ["knowledge", "planner"],
        "emotional": ["emotion", "planner"],
        "planning": ["planner", "knowledge"],
    }

    EMOTIONAL_PHRASES = [
        "i'm here for you",
        "i am here for you",
        "you are not alone",
        "you do not have to carry",
        "i can stay with you",
        "that sounds heavy",
        "with you here",
    ]

    GENERIC_PHRASES = [
        "tell me more",
        "go on",
        "processing",
        "i can help with that",
        "let us keep going",
    ]

    def select_agents(self, intent: str) -> List[str]:
        return list(self.INTENT_AGENT_ORDER.get(intent, ["knowledge", "planner"]))

    def _correctness_score(self, intent: str, agent_name: str, text: str) -> int:
        if not text:
            return 0
        if intent == "info":
            if re.search(r"\b(is|means|refers to|because|therefore|equals|meet after)\b", text.lower()):
                return 28
            return 20
        if intent == "planning":
            if re.search(r"\b1\.\b|\b2\.\b|\b3\.\b|\bnext action\b|\bprioritize\b", text.lower()):
                return 28
            return 20
        if intent == "emotional":
            if any(phrase in text.lower() for phrase in ["that sounds", "you do not have to", "i can stay", "it makes sense"]):
                return 28
            return 20
        return 18

    def score_candidate(self, candidate: Dict, analysis: Dict, recent_ai: List[str]) -> Dict:
        text = (candidate.get("response") or "").strip()
        intent = analysis.get("intent", "info")
        agent_name = candidate.get("agent", "unknown")
        relevance = 0
        clarity = 0
        correctness = 0
        penalties: List[Dict] = []

        if text:
            correctness = self._correctness_score(intent, agent_name, text)

        lowered = text.lower()
        emotional_leakage = intent == "info" and any(phrase in lowered for phrase in self.EMOTIONAL_PHRASES)
        generic_reply = any(phrase in lowered for phrase in self.GENERIC_PHRASES)
        repetition = any(lowered == previous.strip().lower() for previous in recent_ai if previous.strip())

        if emotional_leakage:
            penalties.append({"reason": "emotional response in factual query", "value": -50})
        if generic_reply:
            penalties.append({"reason": "generic reply", "value": -30})
        if repetition:
            penalties.append({"reason": "repetition", "value": -20})

        primary_agent, secondary_agent = self.select_agents(intent)
        score, base_score, penalty_total, clarity = score_governor_candidate_fast(
            is_primary=agent_name == primary_agent,
            is_secondary=agent_name == secondary_agent,
            word_count=len(text.split()),
            correctness=correctness,
            emotional_leakage=emotional_leakage,
            generic_reply=generic_reply,
            repetition=repetition,
        )
        if agent_name == primary_agent:
            relevance = 40
        elif agent_name == secondary_agent:
            relevance = 28
        else:
            relevance = 8
        return {
            "agent": agent_name,
            "response": text,
            "provider": candidate.get("provider", ""),
            "score": score,
            "confidence": float(candidate.get("confidence", 0.0)),
            "base_score": base_score,
            "penalty_total": penalty_total,
            "relevance": relevance,
            "clarity": clarity,
            "correctness": correctness,
            "penalties": penalties,
        }

    def validate_response(self, intent: str, response: str) -> Dict:
        text = (response or "").strip()
        lowered = text.lower()
        rejected = False
        reasons: List[str] = []

        if not text or len(text.split()) < 4:
            rejected = True
            reasons.append("too short or empty")
        if intent == "info" and any(phrase in lowered for phrase in self.EMOTIONAL_PHRASES):
            rejected = True
            reasons.append("emotional leakage into info response")
        if any(phrase in lowered for phrase in self.GENERIC_PHRASES):
            rejected = True
            reasons.append("generic response")
        if lowered in {"i can help with that", "tell me more"}:
            rejected = True
            reasons.append("vague reply")

        return {
            "rejected": rejected,
            "reasons": reasons,
        }
