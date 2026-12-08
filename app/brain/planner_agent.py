import re
from typing import Dict


class PlannerAgent:
    """Provides structured task, advice, and action-oriented support."""

    def run(self, user_input: str, emotion_state: Dict, shared_context: Dict) -> Dict:
        lower = user_input.lower()
        lines = []
        analysis = shared_context.get("analysis", {})
        secondary_intent = analysis.get("secondary_intent")
        goal_context = shared_context.get("goal_context", {})
        goal_guidance = shared_context.get("goal_guidance", {})
        active_goal = goal_context.get("active_goal")
        goal_events = set(shared_context.get("goal_events", []))
        supportive_prefix = "Let us keep this simple and manageable. " if secondary_intent == "emotional" else ""
        hour_match = re.search(r"next\s+(\d+)\s+hours?", lower)
        total_hours = int(hour_match.group(1)) if hour_match else 0
        if not total_hours:
            word_to_num = {
                "one": 1,
                "two": 2,
                "three": 3,
                "four": 4,
            }
            word_match = re.search(r"next\s+(one|two|three|four)\s+hours?", lower)
            if word_match:
                total_hours = word_to_num[word_match.group(1)]

        if "exam" in lower and total_hours:
            total_minutes = total_hours * 60
            focus_block = max(25, min(45, total_minutes // 4))
            break_block = 5
            lines = [
                f"Minutes 0-{focus_block}: review the highest-probability chapter and list only the formulas or concepts you still miss.",
                f"Minutes {focus_block}-{focus_block + break_block}: take a short reset and do not open any new material.",
                f"Minutes {focus_block + break_block}-{(focus_block * 2) + break_block}: solve 2 to 4 representative problems from that chapter under light time pressure.",
                f"Final {max(15, total_minutes - ((focus_block * 2) + break_block))} minutes: make a one-page recap of formulas, common mistakes, and last-minute revision points.",
            ]
            response = " ".join(f"{index + 1}. {line}" for index, line in enumerate(lines))
            return {
                "agent": "planner",
                "response": f"{supportive_prefix}{response}".strip(),
                "confidence": 0.95,
            }

        if active_goal and goal_guidance:
            prefix = []
            if emotion_state.get("emotion") in {"stressed", "anxious", "sad", "lonely", "confused"}:
                prefix.append("Let us take this step by step.")
            if "goal_created" in goal_events:
                prefix.append(f"Goal locked in: {active_goal.get('goal_text', '')}.")
            elif "goal_resumed" in goal_events:
                prefix.append(f"We can resume your goal: {active_goal.get('goal_text', '')}.")
            elif "step_completed" in goal_events:
                completion_update = shared_context.get("goal_completion", {}) or {}
                completed_step = completion_update.get("completed_step")
                if completed_step:
                    prefix.append(f"Nice work. You finished: {completed_step}.")

            intro = (
                f"Next step: {goal_guidance.get('current_step_text', '')}. "
                f"Why it matters: {goal_guidance.get('reason', '')} "
                f"Progress: {goal_guidance.get('progress', 0)}%."
            ).strip()
            if goal_guidance.get("adapted") and goal_guidance.get("smaller_tasks"):
                smaller = " ".join(
                    f"{index + 1}. {task}" for index, task in enumerate(goal_guidance.get("smaller_tasks", [])[:3])
                )
                response = " ".join(prefix + [intro, f"Let us make it smaller: {smaller}", "Does that feel doable, or should we shrink it one more level?"]).strip()
            else:
                response = " ".join(prefix + [intro, "Are you ready to do this step, or do you want me to break it down further?"]).strip()
            return {
                "agent": "planner",
                "response": f"{supportive_prefix}{response}".strip(),
                "confidence": 0.93,
            }

        if "exam" in lower:
            lines = [
                "Start with the one chapter or topic most likely to appear.",
                "Study for 25 focused minutes, then take a 5 minute reset.",
                "End with a quick recap so tomorrow feels less chaotic.",
            ]
        elif any(word in lower for word in ["plan", "task", "schedule", "todo", "advice"]):
            lines = [
                "Pick the single most important outcome first.",
                "Break it into the smallest next action you can finish soon.",
                "Only add another step after the first one is clear.",
            ]
        elif emotion_state.get("emotion") in {"stressed", "anxious"}:
            lines = [
                "Name the main pressure point.",
                "Choose one next action, not the whole solution.",
                "Ignore the less urgent pieces until that first step is done.",
            ]

        response = " ".join(f"{index + 1}. {line}" for index, line in enumerate(lines)) if lines else ""
        return {
            "agent": "planner",
            "response": f"{supportive_prefix}{response}".strip(),
            "confidence": 0.88 if response else 0.2,
        }
