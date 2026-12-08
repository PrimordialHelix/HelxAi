from typing import Dict, List


class ResponseAggregator:
    """Returns the best locked-agent response without cross-agent blending."""

    def _should_compose(self, analysis: Dict, ranked: List[Dict], threshold: int) -> bool:
        if analysis.get("intent") != "planning" or len(ranked) < 2:
            return False
        top, second = ranked[0], ranked[1]
        agents = {top.get("agent"), second.get("agent")}
        if agents != {"planner", "knowledge"}:
            return False
        if top.get("score", 0) < threshold + 5 or second.get("score", 0) < threshold + 5:
            return False
        return abs(top.get("score", 0) - second.get("score", 0)) <= 8

    def _compose(self, ranked: List[Dict]) -> Dict:
        top, second = ranked[0], ranked[1]
        first = (top.get("response") or "").strip()
        second_text = (second.get("response") or "").strip()
        combined = first
        if second_text and second_text.lower() not in first.lower():
            combined = f"{first}\n\nWhy this fits:\n{second_text}"
        return {
            "response": combined,
            "selected_agent": "planner+knowledge",
            "scores": ranked,
            "provider": "composite",
            "rejected": False,
            "rejection_reason": "",
        }

    def aggregate(self, governed_candidates: List[Dict], analysis: Dict, threshold: int = 40) -> Dict:
        valid = [candidate for candidate in governed_candidates if candidate.get("response")]
        if not valid:
            return {
                "response": "",
                "selected_agent": "none",
                "scores": [],
                "provider": "failsafe",
                "rejected": True,
                "rejection_reason": "no valid candidates",
            }

        allowed_agents = set(analysis.get("allowed_agents", []))
        if allowed_agents:
            valid = [candidate for candidate in valid if candidate.get("agent") in allowed_agents]

        if not valid:
            return {
                "response": "",
                "selected_agent": "none",
                "scores": [],
                "provider": "failsafe",
                "rejected": True,
                "rejection_reason": "no valid locked-agent candidates",
            }

        valid.sort(key=lambda item: item.get("score", 0), reverse=True)
        if self._should_compose(analysis, valid, threshold):
            return self._compose(valid)

        winner = valid[0]
        rejected = winner.get("score", 0) < threshold

        return {
            "response": "" if rejected else winner.get("response", ""),
            "selected_agent": winner.get("agent", "none"),
            "scores": valid,
            "provider": winner.get("provider") or "composite",
            "rejected": rejected,
            "rejection_reason": "all scores below threshold" if rejected else "",
        }
