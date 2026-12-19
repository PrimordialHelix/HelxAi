import re
import time
from collections import Counter

from helxai.features.tools.google_search import search_google


class CommandHandlersMixin:
    """Local commands, topic updates, classification helpers, and web search routing."""

    def _extract_search_query(self, user_input: str) -> str:
        text = (user_input or "").strip()
        lower = text.lower()
        for marker in ["about", "regarding", "on"]:
            if f" {marker} " in lower:
                index = lower.rfind(f" {marker} ")
                return text[index + len(marker) + 2 :].strip(" .!?")
        return ""

    def _extract_topic_labels(self, text: str):
        lowered = (text or "").lower()
        topic_aliases = {
            "exam": {"exam", "exams", "test", "tests", "study", "revision"},
            "interview": {"interview", "interviews"},
            "deadline": {"deadline", "assignment", "assignments", "project", "projects"},
            "career": {"career", "job", "jobs", "work"},
            "stress": {"stress", "stressed", "anxious", "anxiety", "pressure", "overwhelmed"},
        }
        found = []
        for topic, aliases in topic_aliases.items():
            if any(alias in lowered for alias in aliases):
                found.append(topic)
        return found

    def _handle_topic_state_update(self, user_input: str):
        lower = (user_input or "").lower().strip()
        deactivation_markers = [
            "is over",
            "are over",
            "is done",
            "are done",
            "no need for now",
            "no need right now",
            "no need rn",
            "not now",
            "not right now",
            "done with",
            "finished with",
        ]
        if not any(marker in lower for marker in deactivation_markers):
            return None
        topics = self._extract_topic_labels(lower)
        if topics:
            if len(topics) == 1:
                return f"Understood. I won't treat {topics[0]} as active right now unless you ask about it again."
            return "Understood. I won't treat those topics as active right now unless you ask about them again."
        return "Understood. I won't keep pushing that topic right now unless you bring it back up."

    def _handle_explicit_old_context_question(self, user_input: str):
        lower = (user_input or "").lower()
        if not self._allow_old_context(user_input):
            return None
        if "what was i stressed about" in lower or "what was i worried about" in lower:
            matches = self.model_router.search_conversations(
                user_input, scope="full", allow_restore=True
            )
            if matches:
                topics = []
                for item in matches[-4:]:
                    topics.extend(item.get("topics", []))
                topic_counts = Counter(topic for topic in topics if topic)
                if topic_counts:
                    preferred = [
                        topic
                        for topic, _ in topic_counts.most_common()
                        if topic not in {"stress", "lonely"}
                    ]
                    top_topic = preferred[0] if preferred else topic_counts.most_common(1)[0][0]
                    return f"From earlier, the main thing you were stressed about was {top_topic}."
                previous = matches[-1].get("user", "")
                if previous:
                    return f"From earlier, this seems most connected to: {previous}"
        return None

    def _format_system_dashboard(self) -> str:
        uptime_seconds = int(time.time() - self.start_time)
        provider_status = self.model_router.get_status()
        available_tools = [
            "conversation_search",
            "project_debug",
            "long_term_memory",
            "restrictions",
            "intent_detection",
            "reflection",
        ]
        return "\n".join(
            [
                "HelxAI system dashboard:",
                f"- Current mode: {self.current_mode}",
                f"- Current model/provider: {self.last_provider or provider_status.get('current_provider') or 'unknown'}",
                f"- Last intent: {self.last_intent}",
                f"- Stored conversations: {self.conversation_search.conversation_count()}",
                f"- Memory file loaded: {'yes' if self.long_term_memory.get_memory() else 'no'}",
                f"- Restriction rules: {len(self.restrictions.get_restrictions().get('banned_topics', []))}",
                f"- Uptime: {uptime_seconds} seconds",
                f"- Active tools: {', '.join(available_tools)}",
                f"- Logged exchanges: {len(self.conversation_logger.conversations)}",
            ]
        )

    def _handle_learning_acknowledgement(self, user_input: str):
        text = (user_input or "").strip()
        lower = text.lower()
        complex_context_markers = [
            " and ",
            " but ",
            " because ",
            "help",
            "stressed",
            "anxious",
            "lonely",
            "sad",
            "confused",
            "plan",
            "career",
            "interview",
            "exam",
            "tomorrow",
            "next week",
        ]

        if (
            "don't use my name" in lower
            or "do not use my name" in lower
            or "dont use my name" in lower
        ):
            return "Understood. I will not address you by name."

        if "use my name" in lower or "call me by my name" in lower:
            user_name = self.long_term_memory.get_memory().get("user_name", "")
            if user_name:
                return f"Understood. I can address you as {user_name}."
            return "Understood. Tell me the name you want me to use."

        name_match = re.search(r"\b(?:my name is|call me)\s+([a-z][a-z0-9 _-]{1,40})\b", lower)
        if name_match and not any(marker in lower for marker in complex_context_markers):
            user_name = (
                self.long_term_memory.get_memory().get("user_name")
                or name_match.group(1).strip().title()
            )
            if lower.startswith("call me "):
                return f"Understood. I can call you {user_name}."
            return f"Noted. I'll remember your name as {user_name}, but I won't use it unless you ask me to."

        if any(
            marker in lower
            for marker in ["give shorter answers", "keep it short", "be concise", "short answers"]
        ):
            return "Understood. I'll keep responses shorter."

        if any(
            marker in lower
            for marker in ["be more detailed", "explain in detail", "more detail", "step by step"]
        ):
            return "Understood. I'll give more detailed answers when needed."

        if any(marker in lower for marker in ["be formal", "formal tone", "professional tone"]):
            return "Understood. I'll keep the tone more professional."

        if any(
            marker in lower
            for marker in ["be friendly", "be casual", "friendly tone", "casual tone"]
        ):
            return "Understood. I'll keep the tone friendly."

        return None

    def _is_feedback_command(self, user_input: str) -> bool:
        text = (user_input or "").strip()
        lower = text.lower()

        feedback_commands = [
            "give shorter answers",
            "keep it short",
            "be concise",
            "short answers",
            "be more detailed",
            "explain in detail",
            "more detail",
            "step by step",
            "set tone to caring",
            "be more caring",
            "be caring",
            "set tone to friendly",
            "be more friendly",
            "be friendly",
            "set tone to professional",
            "be more professional",
            "be professional",
            "set tone to direct",
            "be more direct",
            "be direct",
            "explain things step by step",
            "please explain step by step",
            "can you explain step by step",
            "explain clearly",
            "clear explanation",
            "detailed explanation",
            "be less verbose",
            "less verbose",
            "be more verbose",
            "more verbose",
            "be more supportive",
            "be supportive",
            "be more practical",
            "be practical",
        ]

        if any(cmd in lower for cmd in feedback_commands):
            if not lower.endswith("?") and not any(
                q_word in lower for q_word in ["what", "how", "why", "when", "where", "who"]
            ):
                return True

        return False

    def _handle_local_commands(self, user_input: str):
        text = (user_input or "").strip()
        lower = text.lower()
        greeting_inputs = {
            "hello",
            "hi",
            "hey",
            "hello again",
            "hi again",
            "hey again",
        }
        developer_only = {
            "/system",
            "/debug project",
        }
        if lower in developer_only and self.session_mode != "developer":
            return "Please contact PrimordialHelx.", "system"

        if lower in greeting_inputs:
            if self.session_mode == "developer":
                return "Hello PrimordialHelx. What do you want to inspect or fix next?", "greeting"
            return "What are we doing today?", "greeting"

        if lower == "/system":
            return self._format_system_dashboard(), "system"

        if lower == "/debug project":
            return self.project_debugger.format_report(), "debug"

        if self.last_intent == "conversation_search":
            query = self._extract_search_query(text)
            return self.conversation_search.summarize_results(query), "search"

        if (
            "check my project code" in lower or "debug my project" in lower
        ) and self.session_mode == "developer":
            return self.project_debugger.format_report(), "debug"

        if (
            "explain this system" in lower
            or "explain the project" in lower
            or "check my project" in lower
        ) and self.session_mode == "developer":
            return self.project_debugger.explain_project(), "project"

        return None, None

    def _is_emotional_query(self, user_input):
        text = (user_input or "").strip().lower()

        emotional_keywords = [
            "lonely",
            "sad",
            "happy",
            "angry",
            "frustrated",
            "stressed",
            "anxious",
            "worried",
            "excited",
            "nervous",
            "overwhelmed",
            "tired",
            "bored",
            "confused",
            "lost",
            "scared",
            "afraid",
            "depressed",
            "down",
            "mad",
            "upset",
        ]

        if any(keyword in text for keyword in emotional_keywords):
            return True

        emotional_phrases = [
            "i feel",
            "i'm feeling",
            "i am feeling",
            "i feel like",
            "i'm sad",
            "i'm happy",
            "i'm angry",
            "i'm frustrated",
            "i feel lonely",
            "i feel sad",
            "i feel happy",
            "i'm stressed",
            "i'm overwhelmed",
            "i'm anxious",
            "i'm worried",
            "i'm scared",
        ]

        return any(phrase in text for phrase in emotional_phrases)

    def _is_recent_message(self, message):
        try:
            timestamp = message.get("timestamp")
            if timestamp:
                age_hours = self.memory_manager._age_hours(timestamp)
                return age_hours <= 72
            return True
        except Exception:
            return True

    def _is_task_command(self, user_input):
        text = (user_input or "").strip().lower()

        task_command_patterns = [
            r"\badd task\b",
            r"\bcreate task\b",
            r"\bshow tasks\b",
            r"\bremove task\b",
            r"\blist tasks\b",
            r"\bmy todo\b",
            r"\bmy to-do\b",
            r"\bremind me\b",
            r"\bremember that\b",
        ]

        return any(re.search(pattern, text) for pattern in task_command_patterns)

    def needs_web_search(self, user_input: str) -> bool:
        """Check if a query requires live or external web information."""
        text = (user_input or "").strip().lower()
        keywords = [
            "today",
            "latest",
            "news",
            "weather",
            "price",
            "current",
            "live",
            "score",
            "update",
            "stock",
            "time now",
            "temperature",
            "now",
            "right now",
            "todays",
            "tonight",
            "tomorrow",
            "this week",
            "this month",
            "yesterday",
            "recent",
            "just now",
            "latest news",
            "breaking",
            "rate",
            "rates",
            "price of",
            "value of",
            "cost of",
        ]

        if not text:
            return False

        question_starters = (
            "what",
            "how",
            "when",
            "where",
            "who",
            "is",
            "are",
            "will",
            "does",
            "do",
            "can",
            "could",
            "should",
            "tell me",
            "give me",
        )
        looks_like_question = text.endswith("?") or any(
            text.startswith(starter + " ") for starter in question_starters
        )
        if not looks_like_question:
            return False

        return any(keyword in text for keyword in keywords)

    def web_search_handler(self, query: str) -> str:
        """Answer a query using web search results augmented by the model router."""
        try:
            results = search_google(query)

            if not results:
                return (
                    "Couldn't fetch live data at the moment, but I'll do my best with what I know. "
                    "For the most accurate real-time information, you might want to check a dedicated search engine."
                )

            context = "\n".join([f"- {result}" for result in results[:5]])

            system_prompt = (
                "Answer the user's question using ONLY the following search results. "
                "Do not add information outside of what is provided. "
                "If the results don't contain the answer, state that clearly. "
                "Keep the answer natural, concise, and direct."
            )

            prompt = f"{system_prompt}\n\nSearch Results:\n{context}\n\nUser Question: {query}"

            response, _, _ = self.model_router.generate(
                prompt=prompt, system_prompt=system_prompt, log_response=True
            )

            clean_response = (response or "").strip()

            if not clean_response or clean_response.lower().startswith("i'm sorry"):
                return "Here's what I found:\n" + "\n".join(
                    [f"- {result}" for result in results[:5]]
                )

            return clean_response

        except Exception as search_err:
            self._safe_console_log(f"[HELX WARNING] Web search failed: {search_err}")
            return (
                "Couldn't fetch live data right now. "
                "I'll answer based on my existing knowledge, but keep in mind this information might not be up to date."
            )
