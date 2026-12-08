from typing import Dict


class EmotionAgent:
    """Creates empathetic, human-sounding replies for emotional turns."""

    def run(self, user_input: str, emotion_state: Dict, shared_context: Dict) -> Dict:
        emotion = emotion_state.get("emotion", "neutral")
        analysis = shared_context.get("analysis", {})
        secondary_intent = analysis.get("secondary_intent")
        identity = shared_context.get("identity", {})
        memories = shared_context.get("memories", [])
        goal_guidance = shared_context.get("goal_guidance", {})
        memory_hint = ""
        if memories:
            memory_hint = (memories[0].get("summary") or memories[0].get("user", "")).strip()

        response = ""
        if emotion == "lonely":
            response = "You do not have to sit with that feeling by yourself. I can stay with you here and help make the moment feel a little lighter."
        elif emotion in {"sad", "hurt"}:
            response = "That sounds heavy, and it makes sense that it is affecting you. We can slow this down and deal with one part at a time."
        elif emotion in {"stressed", "anxious"}:
            response = "That sounds like a lot of pressure at once. Let us make it smaller so it feels more manageable."
        elif emotion == "angry":
            response = "You sound really frustrated. We can either unpack what triggered it or focus on calming the situation down first."
        elif emotion == "happy":
            response = "That sounds genuinely good. I am glad something is going right for you."

        if memory_hint and emotion in {"lonely", "sad", "stressed", "anxious"}:
            response = f"{response} This seems connected to {memory_hint[:100]}."

        if goal_guidance and emotion in {"stressed", "anxious", "sad", "lonely", "confused"}:
            response = (
                f"{response} Let us take it one step at a time. "
                f"The current step is {goal_guidance.get('current_step_text', '').lower()}."
            ).strip()

        if secondary_intent == "planning":
            response = f"{response} When you want, we can turn this into one small next step.".strip()

        if identity.get("name") and emotion in {"lonely", "sad"}:
            response = f"{identity.get('name')}, {response[:1].lower()}{response[1:]}"

        return {
            "agent": "emotion",
            "response": response.strip(),
            "confidence": 0.86 if response.strip() else 0.2,
        }
