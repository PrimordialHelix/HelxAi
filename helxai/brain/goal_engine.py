import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from helxai.core.config import DATA_DIR


class GoalEngine:
    """Persistent goal loop for HELX: detect, plan, track, adapt, and resume."""

    GOAL_PHRASES = [
        "help me prepare",
        "i want to improve",
        "i need a plan",
        "help me achieve",
        "help me build",
        "help me finish",
        "help me reach",
    ]

    EXPLICIT_GOAL_PATTERNS = [
        r"\bhelp me prepare\b",
        r"\bi want to improve\b",
        r"\bi need a plan\b",
        r"\bhelp me achieve\b",
        r"\bhelp me build\b",
        r"\bhelp me finish\b",
        r"\bhelp me reach\b",
        r"\bi want to\b",
        r"\bi need to\b",
        r"\bprepare for\b",
        r"\bplan for\b",
    ]

    COMPLETION_PATTERNS = [
        r"\bi did it\b",
        r"\bi finished\b",
        r"\bi completed\b",
        r"\bit is done\b",
        r"\bdone\b",
        r"\bcompleted\b",
        r"\bfinished\b",
        r"\bstep done\b",
        r"\bfinished that step\b",
    ]

    RESUME_PATTERNS = [
        r"\bcontinue\b",
        r"\bresume\b",
        r"\bback to\b",
        r"\bwhat next\b",
        r"\bnext step\b",
        r"\blet us continue\b",
    ]

    FAILURE_PATTERNS = [
        r"\bi failed\b",
        r"\bi could not\b",
        r"\bi couldn't\b",
        r"\bi am stuck\b",
        r"\bim stuck\b",
        r"\bconfused\b",
        r"\boverwhelmed\b",
        r"\btoo much\b",
        r"\bnot working\b",
    ]

    def __init__(self, goals_path: Optional[Path] = None, history_path: Optional[Path] = None):
        self.goals_path = Path(goals_path) if goals_path else DATA_DIR / "goals.json"
        self.history_path = Path(history_path) if history_path else DATA_DIR / "goal_history.json"
        self.goals_path.parent.mkdir(parents=True, exist_ok=True)
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self.state = self._load_goals()
        self.history = self._load_history()

    def _default_state(self) -> Dict:
        return {
            "active_goal_id": None,
            "goals": [],
        }

    def _load_goals(self) -> Dict:
        try:
            with open(self.goals_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data, dict):
                state = self._default_state()
                state["active_goal_id"] = data.get("active_goal_id")
                goals = data.get("goals", [])
                state["goals"] = goals if isinstance(goals, list) else []
                return state
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return self._default_state()

    def _load_history(self) -> List[Dict]:
        try:
            with open(self.history_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save_goals(self) -> None:
        with open(self.goals_path, "w", encoding="utf-8") as file:
            json.dump(self.state, file, indent=2)

    def _save_history(self) -> None:
        with open(self.history_path, "w", encoding="utf-8") as file:
            json.dump(self.history[-200:], file, indent=2)

    def detect_goal(self, user_input: str, intent: str) -> Dict:
        text = (user_input or "").strip()
        lower = text.lower()
        explicit_signal = any(re.search(pattern, lower) for pattern in self.EXPLICIT_GOAL_PATTERNS)
        should_check = explicit_signal or any(phrase in lower for phrase in self.GOAL_PHRASES)
        if not should_check:
            return {"is_goal": False, "goal_text": "", "goal_type": ""}

        goal_text = ""
        patterns = [
            r"\bhelp me prepare(?: for)?\s+(.+)$",
            r"\bi want to improve\s+(.+)$",
            r"\bi need a plan(?: for)?\s+(.+)$",
            r"\bhelp me achieve\s+(.+)$",
            r"\bi want to\s+(.+)$",
            r"\bi need to\s+(.+)$",
            r"\bhelp me\s+(.+)$",
            r"\bplan for\s+(.+)$",
            r"\bprepare for\s+(.+)$",
        ]
        for pattern in patterns:
            match = re.search(pattern, lower)
            if match:
                goal_text = match.group(1).strip(" .!?")
                break

        goal_type = "long_term" if re.search(r"\b(next week|this month|career|improve|habit|learn|build|project)\b", lower) else "short_term"
        return {
            "is_goal": bool(goal_text),
            "goal_text": goal_text,
            "goal_type": goal_type if goal_text else "",
        }

    def _has_explicit_goal_signal(self, text: str) -> bool:
        lower = (text or "").lower()
        return any(re.search(pattern, lower) for pattern in self.EXPLICIT_GOAL_PATTERNS)

    def _goal_step_templates(self, goal_text: str) -> List[str]:
        lower = goal_text.lower()
        if "exam" in lower or "test" in lower or "interview" in lower:
            return [
                "Review the exact topics or areas that matter most.",
                "Study or rehearse the highest-priority section first.",
                "Practice with questions or examples under light time pressure.",
                "Check weak spots and revise them once more.",
                "Prepare a simple final review for the day before.",
            ]
        if any(token in lower for token in ["career", "job", "improve", "skill", "learn"]):
            return [
                "Define the exact outcome you want from this goal.",
                "Identify the main skill or gap blocking progress.",
                "Choose one focused action you can repeat this week.",
                "Review what worked and adjust the next action.",
            ]
        return [
            "Clarify the exact result you want.",
            "Break the goal into the smallest useful first action.",
            "Complete one focused work block on that action.",
            "Review progress and choose the next step.",
        ]

    def generate_steps(self, goal_text: str) -> List[str]:
        cleaned = (goal_text or "").strip(" .!?")
        if not cleaned:
            return []
        steps = self._goal_step_templates(cleaned)
        return steps[:7]

    def _find_goal(self, goal_id: Optional[str]) -> Optional[Dict]:
        if not goal_id:
            return None
        for goal in self.state.get("goals", []):
            if goal.get("goal_id") == goal_id:
                return goal
        return None

    def get_active_goal(self) -> Optional[Dict]:
        active_id = self.state.get("active_goal_id")
        goal = self._find_goal(active_id)
        if goal and goal.get("status") == "active":
            return goal
        return None

    def _set_active_goal(self, goal_id: Optional[str]) -> None:
        self.state["active_goal_id"] = goal_id

    def _now(self) -> str:
        return datetime.now().isoformat()

    def _goal_progress(self, goal: Dict) -> int:
        total = max(len(goal.get("steps", [])), 1)
        completed = len(goal.get("completed_steps", []))
        return int(round((completed / total) * 100))

    def _current_step_text(self, goal: Dict) -> str:
        steps = goal.get("steps", [])
        current_index = int(goal.get("current_step", 0))
        if 0 <= current_index < len(steps):
            return steps[current_index]
        return ""

    def _build_goal(self, goal_text: str, goal_type: str) -> Dict:
        timestamp = self._now()
        steps = self.generate_steps(goal_text)
        return {
            "goal_id": f"goal-{uuid.uuid4().hex[:10]}",
            "goal_text": goal_text,
            "goal_type": goal_type,
            "steps": steps,
            "completed_steps": [],
            "current_step": 0,
            "progress": 0,
            "status": "active",
            "created_at": timestamp,
            "last_updated": timestamp,
            "adaptation_mode": "normal",
        }

    def _pause_active_goal(self) -> Optional[Dict]:
        goal = self.get_active_goal()
        if not goal:
            return None
        goal["status"] = "paused"
        goal["last_updated"] = self._now()
        self._set_active_goal(None)
        self._save_goals()
        return goal

    def _resume_goal(self, goal: Dict) -> Dict:
        current_active = self.get_active_goal()
        if current_active and current_active.get("goal_id") != goal.get("goal_id"):
            current_active["status"] = "paused"
            current_active["last_updated"] = self._now()
        goal["status"] = "active"
        goal["last_updated"] = self._now()
        self._set_active_goal(goal.get("goal_id"))
        self._save_goals()
        return goal

    def _complete_goal(self, goal: Dict) -> Dict:
        goal["status"] = "completed"
        goal["progress"] = 100
        goal["last_updated"] = self._now()
        summary = {
            "goal_id": goal.get("goal_id"),
            "goal_text": goal.get("goal_text"),
            "goal_type": goal.get("goal_type"),
            "completed_at": self._now(),
            "steps_completed": len(goal.get("completed_steps", [])),
            "summary": f"Completed goal '{goal.get('goal_text')}' in {len(goal.get('completed_steps', []))} steps.",
        }
        self.history.append(summary)
        self._save_history()
        self._set_active_goal(None)
        self._save_goals()
        return summary

    def _complete_current_step(self, goal: Dict) -> Dict:
        current_step = self._current_step_text(goal)
        if not current_step:
            return {"completed": False, "completed_goal": False, "goal": goal}
        completed_steps = list(goal.get("completed_steps", []))
        if current_step not in completed_steps:
            completed_steps.append(current_step)
        goal["completed_steps"] = completed_steps
        goal["current_step"] = int(goal.get("current_step", 0)) + 1
        goal["progress"] = self._goal_progress(goal)
        goal["last_updated"] = self._now()
        completed_goal = int(goal.get("current_step", 0)) >= len(goal.get("steps", []))
        if completed_goal:
            self._complete_goal(goal)
        else:
            self._save_goals()
        return {
            "completed": True,
            "completed_goal": completed_goal,
            "goal": goal,
            "completed_step": current_step,
        }

    def _goal_tokens(self, text: str) -> List[str]:
        return [token for token in re.findall(r"[a-z0-9']+", (text or "").lower()) if len(token) > 3]

    def _is_related_to_goal(self, user_input: str, goal: Dict) -> bool:
        lower = (user_input or "").lower()
        if any(re.search(pattern, lower) for pattern in self.RESUME_PATTERNS):
            return True
        goal_tokens = set(self._goal_tokens(goal.get("goal_text", "")))
        step_tokens = set(self._goal_tokens(self._current_step_text(goal)))
        user_tokens = set(self._goal_tokens(user_input))
        overlap = len((goal_tokens | step_tokens) & user_tokens)
        return overlap >= 1

    def _should_pause_for_topic_change(self, user_input: str, intent: str, goal: Dict) -> bool:
        if not goal or goal.get("status") != "active":
            return False
        if intent == "planning":
            return False
        lower = (user_input or "").lower()
        if any(re.search(pattern, lower) for pattern in self.COMPLETION_PATTERNS + self.RESUME_PATTERNS):
            return False
        return not self._is_related_to_goal(user_input, goal)

    def _detect_failure_or_stress(self, user_input: str, emotion_state: Dict) -> bool:
        lower = (user_input or "").lower()
        if emotion_state.get("emotion") in {"stressed", "anxious", "confused"}:
            return True
        return any(re.search(pattern, lower) for pattern in self.FAILURE_PATTERNS)

    def _step_reason(self, step: str, goal_text: str) -> str:
        lower = step.lower()
        if "review" in lower or "clarify" in lower:
            return f"This gives you a clearer base for the goal: {goal_text}."
        if "practice" in lower or "complete" in lower:
            return "This turns the plan into visible progress instead of just intention."
        if "check" in lower or "review progress" in lower:
            return "This helps you correct weak spots before they become blockers."
        return "This keeps the goal moving in a clear direction."

    def _simplify_step(self, step: str) -> List[str]:
        lower = step.lower()
        if "study" in lower or "review" in lower or "revise" in lower:
            return [
                "Choose one small section only.",
                "Work on it for 15 to 20 minutes.",
                "Stop and recap the main points in one minute.",
            ]
        if "practice" in lower:
            return [
                "Do one example first.",
                "Check what went wrong without rushing.",
                "Repeat with one more example only.",
            ]
        return [
            "Pick the easiest version of this step.",
            "Do only the first useful action.",
            "Pause and review before taking on more.",
        ]

    def create_goal(self, goal_text: str, goal_type: str) -> Dict:
        current_active = self.get_active_goal()
        if current_active:
            current_active["status"] = "paused"
            current_active["last_updated"] = self._now()
        goal = self._build_goal(goal_text, goal_type)
        self.state.setdefault("goals", []).append(goal)
        self._set_active_goal(goal.get("goal_id"))
        self._save_goals()
        return goal

    def get_goal_context(self) -> Dict:
        active_goal = self.get_active_goal()
        if not active_goal:
            return {
                "has_active_goal": False,
                "active_goal": None,
                "pending_goals": [goal for goal in self.state.get("goals", []) if goal.get("status") == "paused"][-3:],
            }
        return {
            "has_active_goal": True,
            "active_goal": active_goal,
            "current_step_text": self._current_step_text(active_goal),
            "progress": active_goal.get("progress", 0),
            "pending_goals": [goal for goal in self.state.get("goals", []) if goal.get("status") == "paused"][-3:],
        }

    def build_guidance(self, goal: Optional[Dict], emotion_state: Dict, identity_profile: Dict) -> Dict:
        if not goal or goal.get("status") != "active":
            return {}
        current_step = self._current_step_text(goal)
        if not current_step:
            return {}

        profile = (identity_profile or {}).get("user_profile", {})
        stress_triggers = [item.lower() for item in profile.get("stress_triggers", [])]
        goal_text = goal.get("goal_text", "")
        stressed_context = self._detect_failure_or_stress(goal_text, emotion_state) or any(
            trigger in goal_text.lower() for trigger in stress_triggers
        )
        smaller_tasks = self._simplify_step(current_step) if stressed_context else []

        return {
            "goal_text": goal_text,
            "current_step_text": current_step,
            "progress": goal.get("progress", 0),
            "reason": self._step_reason(current_step, goal_text),
            "ask_confirmation": True,
            "adapted": stressed_context,
            "smaller_tasks": smaller_tasks,
            "adaptation_mode": "slower" if stressed_context else "normal",
        }

    def handle_interaction(self, user_input: str, intent: str, emotion_state: Dict, identity_profile: Dict) -> Dict:
        text = (user_input or "").strip()
        lower = text.lower()
        active_goal = self.get_active_goal()
        events: List[str] = []
        failure_reason = ""
        created_goal = None
        resumed_goal = None
        paused_goal = None
        completion_update = None

        goal_detection = self.detect_goal(text, intent)
        explicit_goal_signal = self._has_explicit_goal_signal(text)

        if not active_goal:
            paused = [goal for goal in self.state.get("goals", []) if goal.get("status") == "paused"]
            for goal in reversed(paused):
                if self._is_related_to_goal(text, goal):
                    resumed_goal = self._resume_goal(goal)
                    active_goal = resumed_goal
                    events.append("goal_resumed")
                    break

        if goal_detection.get("is_goal"):
            if active_goal and not explicit_goal_signal and self._is_related_to_goal(text, active_goal):
                goal_detection = {"is_goal": False, "goal_text": "", "goal_type": ""}
            elif active_goal and active_goal.get("goal_text", "").lower() == goal_detection.get("goal_text", "").lower():
                resumed_goal = self._resume_goal(active_goal)
                events.append("goal_reaffirmed")
            else:
                created_goal = self.create_goal(goal_detection.get("goal_text", ""), goal_detection.get("goal_type", "short_term"))
                active_goal = created_goal
                events.append("goal_created")

        active_goal = self.get_active_goal()

        if active_goal and any(re.search(pattern, lower) for pattern in self.COMPLETION_PATTERNS):
            completion_update = self._complete_current_step(active_goal)
            active_goal = self.get_active_goal()
            events.append("step_completed")
            if completion_update.get("completed_goal"):
                events.append("goal_completed")

        if not created_goal and not completion_update and not resumed_goal:
            if active_goal and any(re.search(pattern, lower) for pattern in self.RESUME_PATTERNS):
                resumed_goal = self._resume_goal(active_goal)
                active_goal = resumed_goal
                events.append("goal_resumed")
        if active_goal and self._should_pause_for_topic_change(text, intent, active_goal):
            paused_goal = self._pause_active_goal()
            active_goal = None
            events.append("goal_paused")

        if active_goal and self._detect_failure_or_stress(text, emotion_state):
            active_goal["adaptation_mode"] = "slower"
            active_goal["last_updated"] = self._now()
            self._save_goals()
            failure_reason = "stress_or_confusion_detected"
            events.append("goal_adapted")
        elif active_goal and active_goal.get("adaptation_mode") != "normal" and emotion_state.get("emotion") == "neutral":
            active_goal["adaptation_mode"] = "normal"
            active_goal["last_updated"] = self._now()
            self._save_goals()

        context = self.get_goal_context()
        guidance = self.build_guidance(context.get("active_goal"), emotion_state, identity_profile)
        return {
            "goal_detection": goal_detection,
            "active_goal": context.get("active_goal"),
            "goal_context": context,
            "guidance": guidance,
            "events": events,
            "created_goal": created_goal,
            "resumed_goal": resumed_goal,
            "paused_goal": paused_goal,
            "completion_update": completion_update,
            "failure_reason": failure_reason,
        }
