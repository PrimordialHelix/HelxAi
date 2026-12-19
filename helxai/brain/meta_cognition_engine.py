import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from helxai.core.config import DATA_DIR


class MetaCognitionEngine:
    """Predicts, evaluates, and logs HELX thinking around agent selection."""

    RESPONSE_TYPES = {
        "info": "factual",
        "emotional": "emotional",
        "planning": "structured",
    }

    def __init__(self, thought_log_path: Path | None = None):
        self.thought_log_path = Path(thought_log_path) if thought_log_path else DATA_DIR / "thought_logs.json"
        self.thought_log_path.parent.mkdir(parents=True, exist_ok=True)
        self.thought_logs = self._load()

    def _load(self) -> List[Dict]:
        try:
            with open(self.thought_log_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save(self) -> None:
        with open(self.thought_log_path, "w", encoding="utf-8") as file:
            json.dump(self.thought_logs[-300:], file, indent=2)

    def build_thinking_plan(self, analysis: Dict, current_weights: Dict[str, float], planned_agents: List[str], goal_context: Dict | None = None) -> Dict:
        expected_type = self.RESPONSE_TYPES.get(analysis.get("intent", "info"), "factual")
        predicted_agent = planned_agents[0] if planned_agents else "knowledge"

        highest_weight = -1.0
        for agent in planned_agents:
            weight_key = f"{agent}_agent"
            weight = float(current_weights.get(weight_key, 1.0))
            if weight > highest_weight:
                highest_weight = weight
                predicted_agent = agent

        reason = (
            f"Predicted {predicted_agent} because intent={analysis.get('intent')} "
            f"and current weight bias favors it ({highest_weight:.2f})."
        )
        if goal_context and goal_context.get("has_active_goal"):
            reason += f" Active goal context is available for {goal_context.get('active_goal', {}).get('goal_text', 'current objective')}."
        return {
            "intent": analysis.get("intent", "info"),
            "best_agent": predicted_agent,
            "reason": reason,
            "expected_response_type": expected_type,
        }

    def expectation_match(self, expected_response_type: str, response: str) -> bool:
        text = (response or "").strip().lower()
        if not text:
            return False
        if expected_response_type == "factual":
            return bool(re.search(r"\b(is|means|refers to|because|usually|system|concept)\b", text))
        if expected_response_type == "emotional":
            return bool(re.search(r"\b(with you|help|makes sense|do not have to|stay with you|sounds)\b", text))
        if expected_response_type == "structured":
            return bool(re.search(r"(^|\s)1\.\s|(^|\s)2\.\s|(^|\s)3\.\s|\bfirst\b|\bnext\b|\bplan\b", text))
        return True

    def apply_expectation_check(self, scored: Dict, thinking_plan: Dict) -> Dict:
        expected_type = thinking_plan.get("expected_response_type", "factual")
        actual_match = self.expectation_match(expected_type, scored.get("response", ""))
        updated = dict(scored)
        meta_penalties = list(updated.get("meta_penalties", []))
        if not actual_match:
            meta_penalties.append({"reason": "expected/actual response mismatch", "value": -15})
            updated["score"] = max(0, round(float(updated.get("score", 0)) - 15, 2))
        updated["meta_penalties"] = meta_penalties
        updated["expected_response_type"] = expected_type
        updated["expectation_match"] = actual_match
        return updated

    def quick_validate(self, candidate: Dict, thinking_plan: Dict) -> Dict:
        response = (candidate.get("response") or "").strip()
        problems = []
        if not response:
            problems.append("empty response")
        if not self.expectation_match(thinking_plan.get("expected_response_type", "factual"), response):
            problems.append("response type mismatch")
        if candidate.get("confidence", 0.0) < 0.35:
            problems.append("low confidence")
        return {
            "accepted": not problems,
            "reasons": problems,
        }

    def evaluate(self, thinking_plan: Dict, selected_candidate: Dict, reflection: Dict, response_accepted: bool) -> Dict:
        response = selected_candidate.get("response", "")
        intent_match = self.expectation_match(thinking_plan.get("expected_response_type", "factual"), response)
        evaluation = {
            "was_correct_agent_used": selected_candidate.get("agent") == thinking_plan.get("best_agent"),
            "response_quality": int(reflection.get("quality_score", 1) or 1),
            "intent_match": intent_match,
            "response_accepted": response_accepted,
        }
        return evaluation

    def analyze_error(self, evaluation: Dict, thinking_plan: Dict, result: Dict) -> List[str]:
        reasons = []
        if not evaluation.get("was_correct_agent_used"):
            reasons.append("wrong agent")
        if not evaluation.get("intent_match"):
            reasons.append("expected vs actual mismatch")
        if result.get("governor", {}).get("rejected_attempts"):
            reasons.append("rejected candidate path")
        selected_memory = result.get("relevant_memory", [])
        if selected_memory and any("selection_reasons" not in memory for memory in selected_memory[:1]):
            reasons.append("bad memory")
        penalties = result.get("governor", {}).get("penalties", {})
        if any(penalty.get("reason") == "emotional response in factual query" for items in penalties.values() for penalty in items):
            reasons.append("emotional leakage")
        if not reasons and not evaluation.get("response_accepted"):
            reasons.append("response replaced during final validation")
        return reasons

    def repeated_mistake_adjustment(self, intent: str, selected_agent: str) -> List[Dict]:
        relevant = [item for item in self.thought_logs[-8:] if item.get("intent") == intent]
        if len(relevant) < 4:
            return []
        same_agent_failures = [item for item in relevant if item.get("actual_agent") == selected_agent and not item.get("success")]
        if len(same_agent_failures) < 3:
            return []
        alternatives = [agent for agent in ("knowledge", "emotion", "planner") if agent != selected_agent]
        return [
            {"agent": selected_agent, "delta": -0.05, "reason": "meta repeated mistake penalty"},
            {"agent": alternatives[0], "delta": 0.05, "reason": "meta repeated mistake recovery"},
        ]

    def record_thought(
        self,
        *,
        user_input: str,
        thinking_plan: Dict,
        selected_candidate: Dict,
        evaluation: Dict,
        error_analysis: List[str],
    ) -> Dict:
        entry = {
            "timestamp": datetime.now().isoformat(),
            "input": user_input,
            "intent": thinking_plan.get("intent"),
            "predicted_agent": thinking_plan.get("best_agent"),
            "actual_agent": selected_candidate.get("agent", "none"),
            "expected_response_type": thinking_plan.get("expected_response_type"),
            "confidence": selected_candidate.get("confidence", 0.0),
            "success": bool(
                evaluation.get("response_accepted")
                and evaluation.get("intent_match")
                and evaluation.get("response_quality", 1) >= 4
            ),
            "evaluation": evaluation,
            "error_analysis": error_analysis,
        }
        self.thought_logs.append(entry)
        self._save()
        return entry
