import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from helxai.core.config import DATA_DIR


class AdaptiveAgentWeights:
    """Stores per-intent agent weights and updates them from reflections over time."""

    INTENTS = ("info", "emotional", "planning")
    AGENTS = ("knowledge_agent", "emotion_agent", "planner_agent")
    AGENT_KEY_MAP = {
        "knowledge": "knowledge_agent",
        "emotion": "emotion_agent",
        "planner": "planner_agent",
    }

    def __init__(self, weights_path: Path | None = None, log_path: Path | None = None):
        self.weights_path = Path(weights_path) if weights_path else DATA_DIR / "agent_weights.json"
        self.log_path = Path(log_path) if log_path else DATA_DIR / "learning_log.json"
        self.weights_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.weights = self._load_weights()
        self.learning_log = self._load_log()

    def _default_weights(self) -> Dict[str, Dict[str, float]]:
        return {
            intent: {agent: 1.0 for agent in self.AGENTS}
            for intent in self.INTENTS
        }

    def _load_weights(self) -> Dict[str, Dict[str, float]]:
        default = self._default_weights()
        try:
            with open(self.weights_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict):
                raise ValueError("weights must be a dict")
            normalized = {}
            for intent in self.INTENTS:
                intent_values = data.get(intent, {})
                normalized[intent] = {}
                for agent in self.AGENTS:
                    value = intent_values.get(agent, 1.0)
                    normalized[intent][agent] = self._clamp_weight(value)
            self._save_weights(normalized)
            return normalized
        except (FileNotFoundError, json.JSONDecodeError, ValueError, TypeError):
            self._save_weights(default)
            return default

    def _load_log(self) -> List[Dict]:
        try:
            with open(self.log_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save_weights(self, weights: Dict[str, Dict[str, float]] | None = None) -> None:
        with open(self.weights_path, "w", encoding="utf-8") as file:
            json.dump(weights or self.weights, file, indent=2)

    def _save_log(self) -> None:
        with open(self.log_path, "w", encoding="utf-8") as file:
            json.dump(self.learning_log[-300:], file, indent=2)

    def _clamp_weight(self, value: float) -> float:
        return max(0.5, min(2.0, round(float(value), 2)))

    def _agent_storage_key(self, agent_name: str) -> str:
        return self.AGENT_KEY_MAP.get(agent_name, "")

    def current_weights(self, intent: str) -> Dict[str, float]:
        return dict(self.weights.get(intent, self._default_weights()["info"]))

    def apply_weight(self, intent: str, candidate: Dict) -> Dict:
        agent_key = self._agent_storage_key(candidate.get("agent", ""))
        base_score = int(candidate.get("base_score", 0))
        penalty_total = int(candidate.get("penalty_total", 0))
        weight = self.weights.get(intent, {}).get(agent_key, 1.0) if agent_key else 1.0
        weighted_base = round(base_score * weight, 2)
        final_score = max(0, round(weighted_base - penalty_total, 2))

        enriched = dict(candidate)
        enriched["agent_weight"] = weight
        enriched["weighted_base_score"] = weighted_base
        enriched["score"] = final_score
        return enriched

    def _adjust_weight(self, intent: str, agent_name: str, delta: float, reason: str) -> Dict | None:
        agent_key = self._agent_storage_key(agent_name)
        if not agent_key or intent not in self.weights:
            return None
        old_value = self.weights[intent][agent_key]
        new_value = self._clamp_weight(old_value + delta)
        if new_value == old_value:
            return None
        self.weights[intent][agent_key] = new_value
        return {
            "intent": intent,
            "agent": agent_name,
            "weight_key": agent_key,
            "old": old_value,
            "new": new_value,
            "delta": round(new_value - old_value, 2),
            "reason": reason,
        }

    def _success_from_reflection(self, reflection: Dict, response_accepted: bool) -> Tuple[bool, str]:
        if not response_accepted:
            return False, "response rejected or replaced"
        quality_score = int(reflection.get("quality_score", 1) or 1)
        if quality_score >= 4 and reflection.get("emotional_alignment") and reflection.get("relevance"):
            return True, "strong reflection"
        if quality_score <= 2 or not reflection.get("relevance"):
            return False, "weak reflection"
        if not reflection.get("emotional_alignment"):
            return False, "poor emotional alignment"
        return True, "acceptable reflection"

    def _rebalance_diversity(self, intent: str) -> List[Dict]:
        changes = []
        weights = self.weights.get(intent, {})
        if not weights:
            return changes
        highest_key = max(weights, key=weights.get)
        lowest_key = min(weights, key=weights.get)
        if weights[highest_key] >= 1.8 and weights[lowest_key] <= 0.7:
            lowered = self._clamp_weight(weights[highest_key] - 0.05)
            raised = self._clamp_weight(weights[lowest_key] + 0.05)
            if lowered != weights[highest_key]:
                changes.append({
                    "intent": intent,
                    "agent": highest_key.replace("_agent", ""),
                    "weight_key": highest_key,
                    "old": weights[highest_key],
                    "new": lowered,
                    "delta": round(lowered - weights[highest_key], 2),
                    "reason": "diversity rebalance",
                })
                weights[highest_key] = lowered
            if raised != weights[lowest_key]:
                changes.append({
                    "intent": intent,
                    "agent": lowest_key.replace("_agent", ""),
                    "weight_key": lowest_key,
                    "old": weights[lowest_key],
                    "new": raised,
                    "delta": round(raised - weights[lowest_key], 2),
                    "reason": "diversity rebalance",
                })
                weights[lowest_key] = raised
        return changes

    def _global_adjustment(self) -> List[Dict]:
        changes: List[Dict] = []
        if not self.learning_log or len(self.learning_log) % 10 != 0:
            return changes

        recent = self.learning_log[-10:]
        for intent in self.INTENTS:
            intent_logs = [item for item in recent if item.get("intent") == intent and item.get("chosen_agent")]
            if not intent_logs:
                continue
            for agent_name, agent_key in self.AGENT_KEY_MAP.items():
                agent_logs = [item for item in intent_logs if item.get("chosen_agent") == agent_name]
                if not agent_logs:
                    continue
                success_rate = sum(1 for item in agent_logs if item.get("success")) / len(agent_logs)
                if success_rate >= 0.75:
                    change = self._adjust_weight(intent, agent_name, 0.03, "global success trend")
                    if change:
                        changes.append(change)
                elif success_rate <= 0.35:
                    change = self._adjust_weight(intent, agent_name, -0.03, "global failure trend")
                    if change:
                        changes.append(change)
            changes.extend(self._rebalance_diversity(intent))
        return changes

    def record_outcome(
        self,
        *,
        user_input: str,
        intent: str,
        selected_agent: str,
        reflection: Dict,
        response_accepted: bool,
        rejected_attempts: List[Dict],
        scores: List[Dict],
    ) -> Dict:
        changes: List[Dict] = []
        success, reason = self._success_from_reflection(reflection, response_accepted)

        if selected_agent in self.AGENT_KEY_MAP:
            delta = 0.05 if success else -0.05
            selected_change = self._adjust_weight(intent, selected_agent, delta, reason)
            if selected_change:
                changes.append(selected_change)

        for rejected in rejected_attempts:
            rejected_agent = rejected.get("agent", "")
            change = self._adjust_weight(intent, rejected_agent, -0.1, "rejected output")
            if change:
                changes.append(change)

        if rejected_attempts and selected_agent in self.AGENT_KEY_MAP and response_accepted:
            recovery_change = self._adjust_weight(intent, selected_agent, 0.03, "recovered after rejected alternatives")
            if recovery_change:
                changes.append(recovery_change)

        changes.extend(self._rebalance_diversity(intent))
        self._save_weights()

        entry = {
            "timestamp": datetime.now().isoformat(),
            "input": user_input,
            "intent": intent,
            "chosen_agent": selected_agent,
            "success": success,
            "response_accepted": response_accepted,
            "reason": reason,
            "quality_score": int(reflection.get("quality_score", 1) or 1),
            "emotional_alignment": bool(reflection.get("emotional_alignment")),
            "relevance": bool(reflection.get("relevance")),
            "rejected_attempts": rejected_attempts,
            "scores": [
                {
                    "agent": item.get("agent"),
                    "score": item.get("score", 0),
                    "agent_weight": item.get("agent_weight", 1.0),
                }
                for item in scores
            ],
            "weight_changes": changes,
        }
        self.learning_log.append(entry)

        global_changes = self._global_adjustment()
        if global_changes:
            entry["weight_changes"].extend(global_changes)
            self._save_weights()

        self._save_log()
        return {
            "current_weights": self.current_weights(intent),
            "weight_changes": entry["weight_changes"],
            "learning_reason": reason,
            "success": success,
        }

    def apply_meta_adjustments(self, intent: str, adjustments: List[Dict]) -> List[Dict]:
        changes = []
        for adjustment in adjustments:
            change = self._adjust_weight(intent, adjustment.get("agent", ""), adjustment.get("delta", 0.0), adjustment.get("reason", "meta adjustment"))
            if change:
                changes.append(change)
        if changes:
            self._save_weights()
        return changes
