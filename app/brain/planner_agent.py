import re
from typing import Dict, Optional


_DURATION_PATTERN = re.compile(
    r"\b(?:(?:next|for)\s+)?(?P<amount>\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"[\s-]*(?P<unit>minutes?|mins?|hours?|hrs?)\b"
)
_TIME_WINDOW_PATTERN = re.compile(
    r"\b(?:today|tonight|tomorrow|this\s+(?:morning|afternoon|evening|weekend|week)"
    r"|next\s+(?:morning|afternoon|evening|weekend|week)|my\s+(?:morning|afternoon|evening|weekend))\b"
)
_GOAL_REFERENCE_PATTERN = re.compile(
    r"\b(?:my goal|that goal|this goal|continue(?:\s+(?:my|the))?\s+(?:goal|plan)"
    r"|continue|resume|progress|next for the goal)\b"
)
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
_GENERIC_GOAL_WORDS = {
    "goal", "plan", "step", "steps", "task", "tasks", "schedule", "strategy",
    "roadmap", "next", "continue", "progress", "today", "tonight", "morning",
    "afternoon", "evening", "weekend", "week", "hour", "hours", "minute", "minutes",
}


def is_time_boxed_request(user_input: str) -> bool:
    lower = (user_input or "").lower()
    return bool(_DURATION_PATTERN.search(lower) or _TIME_WINDOW_PATTERN.search(lower))


def explicitly_references_goal(user_input: str, goal_title: str = "") -> bool:
    lower = (user_input or "").lower()
    if _GOAL_REFERENCE_PATTERN.search(lower):
        return True

    goal_keywords = {
        token
        for token in re.findall(r"\b[a-z0-9]{4,}\b", (goal_title or "").lower())
        if token not in _GENERIC_GOAL_WORDS
    }
    request_keywords = set(re.findall(r"\b[a-z0-9]{4,}\b", lower))
    return bool(goal_keywords & request_keywords)


def _timebox_minutes(user_input: str) -> Optional[int]:
    match = _DURATION_PATTERN.search((user_input or "").lower())
    if not match:
        return None

    amount_text = match.group("amount")
    amount = int(amount_text) if amount_text.isdigit() else _NUMBER_WORDS[amount_text]
    unit = match.group("unit")
    return amount * (60 if unit.startswith(("hour", "hr")) else 1)


def _timebox_activity(user_input: str) -> str:
    lower = (user_input or "").lower()
    for activity in ("exam", "study", "work", "project", "reading", "writing", "exercise", "revision"):
        if re.search(rf"\b{activity}\b", lower):
            return activity
    return "your main task"


def _focused_timebox_plan(user_input: str) -> str:
    total_minutes = _timebox_minutes(user_input)
    activity = _timebox_activity(user_input)
    if total_minutes is not None:
        if total_minutes <= 45:
            focus_minutes = total_minutes - 10
            lines = [
                f"Minutes 0-{focus_minutes}: Work on the single highest-priority part of {activity}.",
                f"Minutes {focus_minutes}-{focus_minutes + 5}: Take a short reset away from the task.",
                "Final 5 minutes: Check what you completed and note the next action.",
            ]
        else:
            setup = max(5, round(total_minutes * 0.05))
            pause = max(5, total_minutes // 12)
            wrap = max(5, total_minutes // 10)
            focus_total = total_minutes - setup - pause - wrap
            first_focus = focus_total // 2
            second_focus = focus_total - first_focus
            first_end = setup + first_focus
            pause_end = first_end + pause
            second_end = pause_end + second_focus
            lines = [
                f"Minutes 0-{setup}: Pick one outcome for {activity} and gather only what you need.",
                f"Minutes {setup}-{first_end}: Focus on the most important part of {activity}.",
                f"Minutes {first_end}-{pause_end}: Take a short break.",
                f"Minutes {pause_end}-{second_end}: Finish the next useful piece of {activity}.",
                f"Final {wrap} minutes: Review progress and write down the next action.",
            ]
        return " ".join(f"{index + 1}. {line}" for index, line in enumerate(lines))

    window_match = _TIME_WINDOW_PATTERN.search((user_input or "").lower())
    window = window_match.group(0) if window_match else "available time"
    lines = [
        f"At the start of {window}, choose one clear outcome for {activity}.",
        f"Use the first focused block to work on the highest-priority part of {activity}.",
        "Take a short break, then use a second focused block to finish one useful piece.",
        "At the end of the window, review what is done and choose the next action.",
    ]
    return " ".join(f"{index + 1}. {line}" for index, line in enumerate(lines))


class PlannerAgent:
    """Provides structured task, advice, and action-oriented support."""

    def run(self, user_input: str, emotion_state: Dict, shared_context: Dict) -> Dict:
        lower = (user_input or "").lower()
        lines = []
        analysis = shared_context.get("analysis", {})
        secondary_intent = analysis.get("secondary_intent")
        goal_context = shared_context.get("goal_context", {})
        goal_guidance = shared_context.get("goal_guidance", {})
        active_goal = goal_context.get("active_goal")
        goal_events = set(shared_context.get("goal_events", []))
        supportive_prefix = "Let us keep this simple and manageable. " if secondary_intent == "emotional" else ""
        goal_title = (active_goal or {}).get("goal_text", "")
        explicitly_goal_related = explicitly_references_goal(user_input, goal_title)
        total_minutes = _timebox_minutes(user_input)

        if "exam" in lower and total_minutes is not None and total_minutes >= 90:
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

        if is_time_boxed_request(user_input) and not explicitly_goal_related:
            response = _focused_timebox_plan(user_input)
            return {
                "agent": "planner",
                "response": f"{supportive_prefix}{response}".strip(),
                "confidence": 0.93,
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
