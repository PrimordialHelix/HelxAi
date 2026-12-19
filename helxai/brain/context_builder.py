import re


class ContextBuilderMixin:
    """Conversation context assembly, prompt styling, and response naturalization."""

    def _build_conversation_context(self, user_input, external_history=None):
        recent_only = []
        for message in external_history or []:
            role = message.get("role")
            content = (message.get("content") or "").strip()
            if role in {"user", "assistant", "system"} and content:
                recent_only.append({"role": role, "content": content})

        recent_only = recent_only[-10:]
        if self._allow_old_context(user_input):
            seen = {(item.get("role"), item.get("content")) for item in recent_only}
            deeper_history = list(recent_only)
            for message in self.model_router.get_relevant_messages(
                user_input,
                limit=6,
                scope=self._history_scope(),
                allow_restore=self.session_mode == "normal",
            ):
                key = (message.get("role"), message.get("content"))
                if message.get("content") and key not in seen:
                    seen.add(key)
                    deeper_history.append(
                        {"role": message.get("role"), "content": message.get("content")}
                    )
            return deeper_history[-10:]
        if self._is_topic_reset(user_input, recent_only):
            return recent_only[-2:]
        return recent_only[-6:]

    def _format_memory_snippet(self, memories):
        if not memories:
            return "None"
        lines = []
        for memory in memories[:3]:
            reasons = ", ".join(memory.get("selection_reasons", []))
            memory_text = memory.get("summary") or memory.get("user", "")
            lines.append(
                f"- [{memory.get('timestamp', '')}] kind={memory.get('kind', 'memory')} "
                f"emotion={memory.get('emotion', 'neutral')} importance={memory.get('importance', 1)} "
                f"memory={memory_text[:120]} "
                f"ai={memory.get('ai', '')[:120]}"
                f"{' reasons=' + reasons if reasons else ''}"
            )
        return "\n".join(lines)

    def _build_short_term_messages(self):
        messages = []
        for item in self.memory_manager.get_short_term_context(limit=5):
            user_message = item.get("user", "").strip()
            assistant_message = item.get("ai", "").strip()
            if user_message:
                messages.append({"role": "user", "content": user_message})
            if assistant_message:
                messages.append({"role": "assistant", "content": assistant_message})
        return messages

    def _allow_old_context(self, user_input: str) -> bool:
        lower = (user_input or "").lower()
        markers = [
            "remember this",
            "use old chat",
            "from before",
            "from our old chat",
            "remember earlier",
            "use earlier context",
            "use old context",
        ]
        return any(marker in lower for marker in markers)

    def _topic_keywords(self, text: str):
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "if",
            "then",
            "i",
            "you",
            "me",
            "my",
            "we",
            "it",
            "is",
            "am",
            "are",
            "was",
            "were",
            "be",
            "to",
            "of",
            "for",
            "in",
            "on",
            "at",
            "this",
            "that",
            "with",
            "about",
            "what",
            "how",
            "when",
            "where",
            "why",
            "who",
            "can",
            "could",
            "would",
            "should",
            "do",
            "did",
            "does",
            "have",
            "has",
            "had",
            "will",
            "just",
            "from",
            "into",
            "your",
            "our",
        }
        tokens = re.findall(r"[a-z0-9']+", (text or "").lower())
        return {token for token in tokens if len(token) > 2 and token not in stop_words}

    def _is_topic_reset(self, user_input: str, recent_messages) -> bool:
        current_keywords = self._topic_keywords(user_input)
        if len(current_keywords) < 2:
            return False
        recent_user_messages = [
            message.get("content", "")
            for message in recent_messages[-6:]
            if message.get("role") == "user"
        ]
        if not recent_user_messages:
            return False
        previous_keywords = set()
        for text in recent_user_messages[-2:]:
            previous_keywords.update(self._topic_keywords(text))
        if not previous_keywords:
            return False
        overlap = current_keywords & previous_keywords
        return len(overlap) == 0

    def _emotional_style_instructions(self, emotion_state):
        emotion = emotion_state.get("emotion", "neutral")
        if emotion == "sad":
            return (
                "Respond with warmth, reassurance, and calm support. Avoid generic sympathy. "
                "If relevant memory exists, reference it gently and specifically."
            )
        if emotion == "lonely":
            return (
                "Respond warmly and conversationally. Be engaging, human-like, and present. "
                "Avoid cold or clinical phrasing."
            )
        if emotion in {"stressed", "anxious"}:
            return (
                "Respond calmly with practical, actionable, structured steps that reduce overwhelm."
            )
        if emotion == "happy":
            return "Match the user's positive energy while staying grounded and helpful."
        if emotion == "angry":
            return "Stay calm, validating, and de-escalating. Do not mirror hostility."
        if emotion == "confused":
            return "Respond clearly and simply. Reduce ambiguity and avoid jargon."
        return "Respond naturally with balanced empathy and clarity."

    def _build_reasoning_instructions(self, emotion_state: dict) -> str:
        mixed = emotion_state.get("mixed_emotions", [])
        if mixed:
            return (
                "Reason silently in a few internal steps before writing the answer. "
                f"The user may be feeling mixed emotions: {', '.join(mixed[:2])}. "
                "Acknowledge the dominant feeling first, then give the most useful response."
            )
        return (
            "Reason silently in a few internal steps before writing the answer. "
            "Prefer clear conclusions, practical help, and emotionally aligned wording over generic filler."
        )

    def _tone_style_instructions(self):
        user_profile = self.identity_memory.get_profile().get("user_profile", {})
        tone = user_profile.get("user_tone", "neutral")
        if tone == "tense":
            return "Keep the wording steady, grounded, and clear. Avoid sounding rushed."
        if tone == "vulnerable":
            return "Be especially gentle, reassuring, and emotionally safe."
        if tone == "positive":
            return "Keep the tone warm, upbeat, and encouraging."
        if tone == "polite":
            return "Respond with thoughtful courtesy while staying natural."
        return "Keep the speaking style consistent, calm, and human."

    def _behavior_adaptation_instructions(self):
        user_profile = self.identity_memory.get_profile().get("user_profile", {})
        mood_pattern = user_profile.get("mood_pattern", [])
        common_topics = user_profile.get("common_topics", [])
        stress_triggers = user_profile.get("stress_triggers", [])

        instructions = [
            "Keep the tone consistent so you feel like the same companion across turns."
        ]
        if mood_pattern.count("stressed") >= 3:
            instructions.append(
                "This user often feels stressed, so be a little more structured and grounding by default."
            )
        if mood_pattern.count("lonely") + mood_pattern.count("sad") >= 3:
            instructions.append(
                "This user often feels low or alone, so be a little more warm, engaging, and emotionally present."
            )
        if user_profile.get("user_tone") == "neutral":
            instructions.append("Match the user's calm tone without overdoing emotion.")
        if stress_triggers:
            instructions.append(
                "If one of the known stress triggers is relevant, weave it in naturally without sounding like a recap."
            )
        if common_topics:
            instructions.append(
                "When helpful, respond with continuity around the user's recurring life topics."
            )
        return " ".join(instructions)

    def _build_agent_prompt(self, user_input: str, emotion_state: dict, relevant_memory):
        memory_summary = self._format_memory_snippet(relevant_memory[:3])
        identity_summary = self.identity_memory.build_identity_prompt()
        conversation_lines = []
        for item in self.memory_manager.get_short_term_context(limit=5):
            if item.get("user"):
                conversation_lines.append(f"User: {item['user']}")
            if item.get("ai"):
                conversation_lines.append(f"HELX: {item['ai']}")
        return (
            f"User Profile:\n{identity_summary}\n\n"
            f"Emotional State:\n{emotion_state.get('emotion', 'neutral')} "
            f"(intensity: {emotion_state.get('intensity', 1)})\n"
            f"Mixed emotions: {', '.join(emotion_state.get('mixed_emotions', [])) or 'None'}\n\n"
            f"Relevant Memory:\n{memory_summary}\n\n"
            f"Recent Conversation:\n"
            + "\n".join(conversation_lines[-10:])
            + f"\n\nUser: {user_input}"
        )

    def _is_low_quality_response(self, reply: str) -> bool:
        text = (reply or "").strip().lower()
        weak_responses = {"go on", "tell me more", "processing", "i don't know", "i do not know"}
        normalized = text.rstrip(".!?")
        if normalized in weak_responses:
            return True
        if len(normalized.split()) <= 3:
            return True
        generic_phrases = [
            "i'm here for you",
            "tell me more about that",
            "could you provide more detail",
            "i understand",
            "processing",
            "cannot access",
            "encountered an error",
        ]
        if any(phrase in normalized for phrase in generic_phrases):
            return True
        return False

    def _feels_repetitive(self, reply: str) -> bool:
        normalized = re.sub(r"\s+", " ", (reply or "").strip().lower())
        if not normalized:
            return True
        recent_ai = [
            item.get("ai", "").strip().lower()
            for item in self.memory_manager.get_short_term_context(limit=3)
            if item.get("ai")
        ]
        return any(normalized == recent for recent in recent_ai)

    def _naturalize_response(self, reply: str, emotion_state: dict) -> str:
        text = (reply or "").strip()
        if not text:
            return text

        text = re.sub(r"\bYou said earlier that\b", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\bYou mentioned earlier that\b", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\bAs you mentioned earlier,\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(
            r"\bI understand how you feel\.\s*",
            "That kind of feeling can hit hard sometimes. ",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"\bI understand\.\s*", "", text, flags=re.IGNORECASE)

        emotion = emotion_state.get("emotion", "neutral")
        if emotion in {"sad", "lonely"} and text.startswith("I'm here for you."):
            text = text.replace("I'm here for you.", "I'm with you.")
        if emotion in {"stressed", "anxious"} and text.startswith("Take a deep breath."):
            text = text.replace("Take a deep breath.", "Let’s slow this down for a second.")

        text = re.sub(r"\s{2,}", " ", text).strip(" ,")
        text = re.sub(r"^\bthat\b", "That", text)
        text = re.sub(
            r"([.!?]\s+)([a-z])", lambda match: match.group(1) + match.group(2).upper(), text
        )
        return text

    def _natural_follow_up(self, emotion_state: dict, relevant_memory) -> str:
        emotion = emotion_state.get("emotion", "neutral")
        top_memory = relevant_memory[0] if relevant_memory else None
        memory_user = (top_memory or {}).get("user", "")
        if emotion == "sad":
            if "exam" in memory_user.lower():
                return "That exam tomorrow... is that the main thing weighing on you right now?"
            return "Do you want to talk a little more about what has been feeling heaviest?"
        if emotion == "lonely":
            return "Do you want to stay with this feeling for a bit and talk through what's been making it stronger lately?"
        if emotion in {"stressed", "anxious"}:
            if "exam" in memory_user.lower():
                return (
                    "Would it help if we break the exam pressure into one small plan for tonight?"
                )
            return "What feels most urgent right now: the pressure itself or the thing causing it?"
        if emotion == "angry":
            return "Do you want to unpack what set this off, or would it help more to focus on calming things down first?"
        if emotion == "happy":
            return "What part of this feels best to you right now?"
        return ""

    def _apply_follow_up_intelligence(
        self, reply: str, emotion_state: dict, relevant_memory
    ) -> str:
        if emotion_state.get("emotion", "neutral") == "neutral":
            return reply
        if "?" in (reply or ""):
            return reply
        follow_up = self._natural_follow_up(emotion_state, relevant_memory)
        if not follow_up:
            return reply
        return f"{reply.rstrip()} {follow_up}"

    def _failsafe_response(self, user_input: str, emotion_state: dict, relevant_memory) -> str:
        emotion = emotion_state.get("emotion", "neutral")
        recent_context = self._build_short_term_messages()[-2:] if relevant_memory else []
        lower_input = user_input.lower()

        if relevant_memory:
            top_mem = relevant_memory[0]
            mem_user = top_mem.get("user", "")[:60]
            return f"This connects to your earlier note about {mem_user}. What's the next piece?"

        if emotion in {"sad", "lonely"}:
            return "That feeling can sit heavy. From what I remember, this might tie to recent stress. Want to unpack one part?"
        if "exam" in lower_input and "end" in lower_input:
            return "Exams done, big step. Now what feels heavy next?"
        if "weather" in lower_input or "wether" in lower_input:
            return "No live weather access now, but Delhi is usually warm; check an app. How is that connecting to your day?"

        if recent_context:
            last_user = recent_context[-1].get("content", "")[:40]
            return f"Building on '{last_user}'... clear next step?"

        return "Stuck on providers, but I'm tracking context. Try rephrasing?"

    def _build_agent_context(self, user_input, external_history=None):
        context = []
        seen = set()
        conversation_context = self._build_conversation_context(user_input, external_history)
        short_term = [] if external_history else self._build_short_term_messages()
        if not self._allow_old_context(user_input) and self._is_topic_reset(
            user_input, conversation_context
        ):
            short_term = short_term[-2:]
        for message in short_term + conversation_context:
            key = (message.get("role"), message.get("content"))
            if message.get("content") and key not in seen:
                seen.add(key)
                context.append(message)
        return self._compress_context_summary(context[-6:])

    def _store_agent_memory(self, user_input: str, reply: str, emotion_state: dict):
        stored = self.memory_manager.save_memory(
            user_input=user_input,
            response=reply,
            emotion=emotion_state.get("emotion", "neutral"),
            intensity=int(emotion_state.get("intensity", 1)),
        )
        identity_updates = self.identity_memory.update_identity(
            user_input,
            emotion_state,
            memory_patterns=self.memory_manager.get_pattern_snapshot(),
        )
        self.memory_manager.add_short_term(
            user_input, reply, emotion_state.get("emotion", "neutral")
        )
        self.last_emotion = emotion_state
        return {"conversation_memory": stored, "identity_updates": identity_updates}
