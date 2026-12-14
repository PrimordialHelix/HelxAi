from typing import Dict, Iterable, List, Optional

from .adaptive_agent_weights import AdaptiveAgentWeights
from .agent_governor import AgentGovernor
from .emotion_agent import EmotionAgent
from .knowledge_agent import KnowledgeAgent
from .memory_agent import MemoryAgent
from .planner_agent import (
    PlannerAgent,
    explicitly_references_goal,
    is_time_boxed_request,
)
from .meta_cognition_engine import MetaCognitionEngine
from .goal_engine import GoalEngine
from .response_aggregator import ResponseAggregator
from .task_analyzer_agent import TaskAnalyzerAgent


class AgentManager:
    """Coordinates specialized HELX agents with strict governance and routing control."""

    def __init__(self, model_router, memory_manager, identity_memory, emotion_detector, system_prompt_builder):
        self.model_router = model_router
        self.memory_manager = memory_manager
        self.identity_memory = identity_memory
        self.emotion_detector = emotion_detector
        self.task_analyzer = TaskAnalyzerAgent()
        self.memory_agent = MemoryAgent(memory_manager, identity_memory)
        self.emotion_agent = EmotionAgent()
        self.knowledge_agent = KnowledgeAgent(model_router, system_prompt_builder)
        self.planner_agent = PlannerAgent()
        self.governor = AgentGovernor()
        self.aggregator = ResponseAggregator()
        self.adaptive_weights = AdaptiveAgentWeights()
        self.meta_cognition = MetaCognitionEngine()
        self.goal_engine = GoalEngine()
        self.score_threshold = 40
        self.max_agent_attempts = 2

    def _should_force_goal_planner(self, user_input: str, analysis: Dict, goal_result: Dict) -> bool:
        goal_events = set(goal_result.get("events", []))
        goal_context = goal_result.get("goal_context", {})
        active_goal = (
            goal_context.get("active_goal")
            or goal_result.get("active_goal")
            or goal_result.get("paused_goal")
        )
        if not (goal_context.get("has_active_goal") or active_goal or goal_events):
            return False

        lower = (user_input or "").lower()
        goal_title = (active_goal or {}).get("goal_text", "")
        if explicitly_references_goal(user_input, goal_title):
            return True
        if is_time_boxed_request(user_input):
            return False

        subtype = analysis.get("subtype")
        intent = analysis.get("intent", "info")

        if subtype == "math" or intent == "info":
            return False

        planning_markers = [
            "plan", "schedule", "steps", "strategy", "roadmap", "next step",
            "what should i do", "help me prepare", "todo", "to do",
        ]
        return any(marker in lower for marker in planning_markers)

    def _memory_snippet(self, memories: List[Dict]) -> str:
        lines = []
        for memory in memories[:3]:
            text = memory.get("summary") or memory.get("user", "")
            lines.append(f"- {text[:140]}")
        return "\n".join(lines)

    def _run_agent(self, agent_name: str, user_input: str, emotion_state: Dict, shared_context: Dict, conversation_history: List[Dict]) -> Optional[Dict]:
        if agent_name == "knowledge":
            return self.knowledge_agent.run(user_input, emotion_state, shared_context, conversation_history)
        if agent_name == "planner":
            return self.planner_agent.run(user_input, emotion_state, shared_context)
        if agent_name == "emotion":
            return self.emotion_agent.run(user_input, emotion_state, shared_context)
        return None

    def _apply_learning_score(self, scored: Dict, intent: str) -> Dict:
        return self.adaptive_weights.apply_weight(intent, scored)

    def _contains_emotional_words(self, response: str) -> bool:
        lowered = (response or "").lower()
        emotional_words = [
            "i'm here for you", "i am here for you", "you are not alone", "that sounds heavy",
            "you do not have to carry", "i can stay with you", "that sounds like a lot",
        ]
        return any(word in lowered for word in emotional_words)

    def _too_structured(self, response: str) -> bool:
        lowered = (response or "").lower()
        return any(token in lowered for token in ["1.", "2.", "3.", "step 1", "step 2", "next action", "prioritize"])

    def _has_steps(self, response: str) -> bool:
        lowered = (response or "").lower()
        return any(token in lowered for token in ["1.", "2.", "step", "next action", "first,", "second,"])

    def _validate_locked_response(self, intent: str, response: str) -> Dict:
        reasons: List[str] = []
        text = (response or "").strip()
        if not text or len(text.split()) < 4:
            reasons.append("too short or empty")

        if intent == "info" and self._contains_emotional_words(text):
            reasons.append("emotional leakage into info response")

        if intent == "emotional" and self._too_structured(text):
            reasons.append("emotional response became too structured")

        if intent == "planning" and not self._has_steps(text):
            reasons.append("planning response missing clear steps")

        return {
            "rejected": bool(reasons),
            "reasons": reasons,
        }

    def _safe_fallback_response(self, intent: str, user_input: str) -> str:
        if intent == "planning":
            return "1. Pick the single most important next step. 2. Make it small enough to finish soon. 3. Do that step before planning the rest."
        if intent == "emotional":
            return "That sounds like a lot. Let us slow it down and focus on the part that feels heaviest first."
        return self.knowledge_agent._local_reasoning_fallback(user_input)

    def learn_from_outcome(self, result: Dict, user_input: str, reflection: Dict, response_accepted: bool) -> Dict:
        intent = result.get("analysis", {}).get("intent", "info")
        selected_agent = result.get("selected_agent", "none")
        learning = self.adaptive_weights.record_outcome(
            user_input=user_input,
            intent=intent,
            selected_agent=selected_agent,
            reflection=reflection,
            response_accepted=response_accepted,
            rejected_attempts=result.get("governor", {}).get("rejected_attempts", []),
            scores=result.get("scores", []),
        )
        result["learning"] = learning
        result["governor"]["current_weights"] = learning.get("current_weights", {})
        result["governor"]["weight_changes"] = learning.get("weight_changes", [])
        result["governor"]["learning_reason"] = learning.get("learning_reason", "")
        thinking_plan = result.get("meta_cognition", {}).get("thinking_plan", {})
        selected_candidate = next((item for item in result.get("scores", []) if item.get("agent") == selected_agent), {"agent": selected_agent, "response": result.get("response", "")})
        evaluation = self.meta_cognition.evaluate(thinking_plan, selected_candidate, reflection, response_accepted)
        error_analysis = self.meta_cognition.analyze_error(evaluation, thinking_plan, result)
        thought_entry = self.meta_cognition.record_thought(
            user_input=user_input,
            thinking_plan=thinking_plan,
            selected_candidate=selected_candidate,
            evaluation=evaluation,
            error_analysis=error_analysis,
        )
        meta_adjustments = []
        if not evaluation.get("was_correct_agent_used") and thinking_plan.get("best_agent") in {"knowledge", "emotion", "planner"}:
            meta_adjustments.extend(
                [
                    {"agent": selected_agent, "delta": -0.05, "reason": "meta predicted different better agent"},
                    {"agent": thinking_plan.get("best_agent"), "delta": 0.05, "reason": "meta predicted different better agent"},
                ]
            )
        meta_adjustments.extend(self.meta_cognition.repeated_mistake_adjustment(intent, selected_agent))
        adjustment_changes = self.adaptive_weights.apply_meta_adjustments(intent, meta_adjustments)
        if adjustment_changes:
            learning["weight_changes"].extend(adjustment_changes)
            learning["current_weights"] = self.adaptive_weights.current_weights(intent)
            result["governor"]["current_weights"] = learning.get("current_weights", {})
            result["governor"]["weight_changes"] = learning.get("weight_changes", [])
        result["meta_cognition"]["evaluation"] = evaluation
        result["meta_cognition"]["error_analysis"] = error_analysis
        result["meta_cognition"]["thought_entry"] = thought_entry
        result["meta_cognition"]["meta_adjustments"] = adjustment_changes
        return learning

    def process(self, user_input: str, conversation_history: Optional[List[Dict]] = None, private_mode: bool = False) -> Dict:
        emotion_state = self.emotion_detector.detect_emotion(user_input)
        memory_result = self.memory_agent.run(user_input, emotion_state, private_mode=private_mode)
        identity = memory_result.get("identity", {})
        analysis = self.task_analyzer.analyze(user_input, emotion_state, identity)
        intent = analysis.get("intent", "info")
        goal_result = self.goal_engine.handle_interaction(user_input, intent, emotion_state, identity) if not private_mode else {
            "goal_detection": {"is_goal": False, "goal_text": "", "goal_type": ""},
            "active_goal": None,
            "goal_context": {"has_active_goal": False, "active_goal": None, "pending_goals": []},
            "guidance": {},
            "events": [],
            "created_goal": None,
            "resumed_goal": None,
            "paused_goal": None,
            "completion_update": None,
            "failure_reason": "",
        }
        goal_events = set(goal_result.get("events", []))
        if self._should_force_goal_planner(user_input, analysis, goal_result) and goal_events & {
            "goal_created",
            "goal_resumed",
            "goal_reaffirmed",
            "step_completed",
            "goal_completed",
            "goal_adapted",
        }:
            previous_intent = analysis.get("intent")
            analysis["intent"] = "planning"
            analysis["question_type"] = "planning"
            analysis["subtype"] = None
            analysis["secondary_intent"] = "emotional" if previous_intent == "emotional" else analysis.get("secondary_intent")
            analysis["routing_reason"] = "active goal loop"
            analysis["priorities"] = ["planner"]
            analysis["allowed_agents"] = ["planner"]
            analysis["locked_agent"] = "planner"
            intent = "planning"
        subtype = analysis.get("subtype")
        planned_agents = list(analysis.get("allowed_agents", [])) or ["knowledge"]
        current_weights = self.adaptive_weights.current_weights(intent)
        thinking_plan = self.meta_cognition.build_thinking_plan(analysis, current_weights, planned_agents, goal_result.get("goal_context"))
        shared_context = {
            "emotion": emotion_state,
            "memories": memory_result.get("memories", []),
            "identity": identity,
            "identity_prompt": self.identity_memory.build_identity_prompt(),
            "memory_snippet": self._memory_snippet(memory_result.get("memories", [])),
            "private_mode": private_mode,
            "analysis": analysis,
            "goal_context": goal_result.get("goal_context", {}),
            "goal_guidance": goal_result.get("guidance", {}),
            "goal_events": goal_result.get("events", []),
            "goal_completion": goal_result.get("completion_update", {}),
        }

        candidates: List[Dict] = []
        used_agents = ["task_analyzer", "memory"]
        if goal_result.get("goal_context", {}).get("has_active_goal") or goal_result.get("events"):
            used_agents.append("goal_engine")
        used_agents += planned_agents
        recent_ai = [item.get("content", "") for item in (conversation_history or []) if item.get("role") == "assistant"]
        governed_candidates = []
        rejected_attempts = []
        selected_agent = planned_agents[0] if planned_agents else "knowledge"

        for attempt, agent_name in enumerate(planned_agents or ["knowledge"], start=1):
            candidate = self._run_agent(agent_name, user_input, emotion_state, shared_context, conversation_history or [])
            if not candidate or not (candidate.get("response") or "").strip():
                rejected_attempts.append(
                    {
                        "agent": agent_name,
                        "reason": ["empty agent response"],
                        "score": 0,
                        "attempt": attempt,
                    }
                )
                continue

            candidates.append(candidate)
            scored = self.governor.score_candidate(candidate, analysis, recent_ai)
            scored = self._apply_learning_score(scored, intent)
            scored = self.meta_cognition.apply_expectation_check(scored, thinking_plan)
            validation = self._validate_locked_response(intent, scored.get("response", ""))
            scored["validation"] = validation
            scored["attempt"] = attempt
            if validation.get("rejected"):
                rejected_attempts.append(
                    {
                        "agent": scored.get("agent"),
                        "reason": validation.get("reasons", []),
                        "score": scored.get("score", 0),
                        "attempt": attempt,
                    }
                )
                continue

            governed_candidates.append(scored)

        final = self.aggregator.aggregate(governed_candidates, analysis, threshold=self.score_threshold)

        if final.get("rejected"):
            fallback_response = self._safe_fallback_response(intent, user_input)
            fallback_validation = self._validate_locked_response(intent, fallback_response)
            final = {
                "response": fallback_response if not fallback_validation.get("rejected") else "",
                "selected_agent": selected_agent if governed_candidates else "failsafe",
                "scores": governed_candidates,
                "provider": "failsafe",
                "rejected": fallback_validation.get("rejected", False) and not fallback_response,
                "rejection_reason": ", ".join(fallback_validation.get("reasons", [])) if fallback_validation.get("rejected") else "",
                "correction_applied": True,
                "correction_reason": "multi-agent fallback",
            }

        correction_applied = bool(final.get("correction_applied"))
        correction_reason = final.get("correction_reason", "")
        if final.get("response"):
            selected_candidate = next((item for item in final.get("scores", []) if item.get("agent") == final.get("selected_agent")), None)
            if selected_candidate is None and final.get("selected_agent") == "planner+knowledge":
                selected_candidate = max(final.get("scores", []), key=lambda item: item.get("score", 0), default={})
            quick_check = self.meta_cognition.quick_validate(selected_candidate or {}, thinking_plan)
            if not quick_check.get("accepted"):
                final["response"] = self._safe_fallback_response(intent, user_input)
                final["provider"] = "failsafe"
                correction_applied = True
                correction_reason = ", ".join(quick_check.get("reasons", [])) or "meta double-check"

        provider = final.get("provider") or "failsafe"
        if provider == "composite":
            provider = "multi-agent"

        response = final.get("response", "")
        if not response and (
            not candidates
            or all(
                item.get("score", 0) < self.score_threshold
                for item in [
                    self.meta_cognition.apply_expectation_check(
                        self._apply_learning_score(self.governor.score_candidate(candidate, analysis, recent_ai), intent),
                        thinking_plan,
                    )
                    for candidate in candidates
                ]
            )
        ):
            provider = "failsafe"

        return {
            "response": response,
            "provider": provider,
            "emotion_state": emotion_state,
            "relevant_memory": memory_result.get("memories", []),
            "analysis": analysis,
            "scores": final.get("scores", []),
            "selected_agent": final.get("selected_agent", "none"),
            "used_agents": used_agents,
            "memory_debug": memory_result.get("debug", {}),
            "goal_debug": {
                "active_goal": goal_result.get("goal_context", {}).get("active_goal"),
                "current_step": goal_result.get("goal_context", {}).get("current_step_text", ""),
                "progress": goal_result.get("goal_context", {}).get("progress", 0),
                "goal_status": (goal_result.get("goal_context", {}).get("active_goal") or {}).get("status", "inactive"),
                "events": goal_result.get("events", []),
                "failure_reason": goal_result.get("failure_reason", ""),
                "pending_goals": goal_result.get("goal_context", {}).get("pending_goals", []),
            },
            "governor": {
                "detected_intent": intent,
                "secondary_intent": analysis.get("secondary_intent"),
                "detected_subtype": subtype,
                "agents_used": planned_agents,
                "allowed_agents": planned_agents,
                "selected_agent": final.get("selected_agent", selected_agent),
                "penalties": {
                    item.get("agent"): item.get("penalties", []) + item.get("meta_penalties", [])
                    for item in final.get("scores", [])
                },
                "rejected_attempts": rejected_attempts,
                "failsafe_allowed": not response,
                "current_weights": current_weights,
                "weight_changes": [],
                "learning_reason": "",
            },
            "meta_cognition": {
                "thinking_plan": thinking_plan,
                "predicted_agent": thinking_plan.get("best_agent"),
                "confidence_scores": {item.get("agent"): item.get("confidence", 0.0) for item in candidates},
                "evaluation": {},
                "error_analysis": [],
                "correction_applied": correction_applied,
                "correction_reason": correction_reason,
                "thought_entry": {},
                "meta_adjustments": [],
            },
        }

    def stream_process(self, user_input: str, conversation_history: Optional[List[Dict]] = None, private_mode: bool = False) -> Iterable[Dict]:
        result = self.process(user_input, conversation_history=conversation_history, private_mode=private_mode)
        yield {
            "type": "analysis",
            "data": {
                "intent": result.get("analysis", {}).get("intent"),
                "secondary_intent": result.get("analysis", {}).get("secondary_intent"),
                "subtype": result.get("analysis", {}).get("subtype"),
                "allowed_agents": result.get("analysis", {}).get("allowed_agents", []),
                "used_agents": result.get("used_agents", []),
                "selected_agent": result.get("selected_agent"),
            },
        }
        yield {"type": "emotion", "data": result.get("emotion_state", {})}
        yield {"type": "memory", "data": result.get("relevant_memory", [])}
        yield {"type": "scores", "data": result.get("scores", [])}
        yield {"type": "goal", "data": result.get("goal_debug", {})}
        yield {"type": "governor", "data": result.get("governor", {})}
        yield {"type": "meta_cognition", "data": result.get("meta_cognition", {})}

        text = result.get("response", "")
        chunk_size = 32
        for index in range(0, len(text), chunk_size):
            yield {"type": "chunk", "data": text[index:index + chunk_size]}
        yield {"type": "done", "data": result}
