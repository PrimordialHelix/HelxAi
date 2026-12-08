import re
import sys
import time
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

if getattr(sys, "frozen", False):
    base_dir = Path(sys.executable).parent
else:
    base_dir = Path(__file__).resolve().parent.parent

if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

load_dotenv(base_dir.parent / ".env")

from .intent_detector import IntentDetector
from .model_router import ModelRouter
from .reflection_engine import ReflectionEngine
from .emotion_detector import EmotionDetector
from .agent_manager import AgentManager
from app.config import DATA_DIR, PROJECT_DIR
from memory.conversation_search import ConversationSearch
from memory.identity_memory import IdentityMemory
from memory.long_term_memory import LongTermMemoryStore
from memory.memory_manager import MemoryManager
from memory.restriction_store import RestrictionStore
from memory.user_profile import UserProfileStore
from personality.engine import HelxHubbyEngine
from personality.personality_engine import PersonalityEngine
from personality.feedback_handler import FeedbackHandler
from personality.knowledge_engine import KnowledgeEngine
from personality.normal_mode import NormalMode
from personality.personality_config import PersonalityConfig
from personality.planner_mode import PlannerMode
from tools.project_debugger import ProjectDebugger
from app.tools.google_search import search_google


class BrainRouter:
    """Select agents and synthesize responses for a Helx conversation."""

    ALLOWED_IDENTITIES = {
        "priti": {"identity": "Priti", "mode": "normal"},
        "primordialhelx": {"identity": "PrimordialHelx", "mode": "developer"},
    }

    def __init__(self):
        self.start_time = time.time()
        self.knowledge = KnowledgeEngine(data_dir=DATA_DIR)
        self.model_router = ModelRouter()
        self.conversation_logger = self.model_router.conversation_logger
        self.profile = UserProfileStore()
        self.long_term_memory = LongTermMemoryStore()
        self.restrictions = RestrictionStore()
        self.conversation_search = ConversationSearch()
        self.identity_memory = IdentityMemory()
        global_session = IdentityMemory.get_global_session()
        self.session_identity = global_session["identity"]
        self.session_mode = global_session["mode"]
        self.preferred_response_style = global_session["style"]
        self.identity_prompted = False
        self.personality = PersonalityConfig()
        self.personality_engine = PersonalityEngine()
        self.feedback_handler = FeedbackHandler()
        self.intent_detector = IntentDetector()
        self.reflection_engine = ReflectionEngine()
        self.emotion_detector = EmotionDetector()
        self.memory_manager = MemoryManager()
        self.agent_manager = AgentManager(
            model_router=self.model_router,
            memory_manager=self.memory_manager,
            identity_memory=self.identity_memory,
            emotion_detector=self.emotion_detector,
            system_prompt_builder=self._default_system_prompt,
        )
        self.project_debugger = ProjectDebugger(PROJECT_DIR)
        self.normal = NormalMode()
        self.planner = PlannerMode(data_dir=DATA_DIR)
        try:
            settings_file = DATA_DIR / "settings.json"
            self.hubby = HelxHubbyEngine(settings_path=settings_file)
        except Exception as error:
            self._safe_console_log(
                f"Warning: Hubby mode unavailable: {error}. Falling back to normal mode."
            )
            self.hubby = None
        self.current_mode = "normal"
        self.last_provider = None
        self.last_intent = "question"
        self.last_emotion = {"emotion": "neutral", "intensity": 1}
        self.last_reflection = {}
        session_identity = self.identity_memory.get_session_identity()
        self.session_identity = ""
        self.session_mode = "unknown"
        self.preferred_response_style = session_identity.get("preferred_response_style", "short")
        self.personality_engine.set_runtime_context(
            self.session_identity,
            self.session_mode,
            self.preferred_response_style,
        )

    def switch_mode(self, mode):
        self.current_mode = mode

    def _safe_console_log(self, message: str) -> None:
        text = str(message)
        print(text.encode("ascii", errors="backslashreplace").decode("ascii"))

    def _identity_prompt(self) -> str:
        return "Who is using HELX?\n1. Priti\n2. PrimordialHelx"

    def _invalid_identity_prompt(self) -> str:
        return "Invalid identity. Choose: Priti or PrimordialHelx."

    def _detail_requested(self, user_input: str) -> bool:
        lower = (user_input or "").lower()
        if self.session_mode == "developer" and (
            lower.startswith("/")
            or "system" in lower
            or "debug" in lower
            or "architecture" in lower
        ):
            return True
        return any(marker in lower for marker in ["explain", "elaborate", "detail", "deep dive"])

    def _set_identity_mode(self, identity: str, mode: str, response_style: str = "short") -> None:
        self.session_identity = identity
        self.session_mode = mode
        self.preferred_response_style = response_style
        self.identity_memory.set_session_identity(identity, mode, response_style)
        self.personality_engine.set_runtime_context(identity, mode, response_style)

    def _identity_reply(self, identity: str) -> str:
        if identity == "PrimordialHelx":
            return "Developer mode active. Full system access is available."
        return "User mode active. HELX is ready to help."

    def _handle_identity_selection(self, user_input: str):
        text = (user_input or "").strip()
        lower = text.lower()
        identity_required = not self.session_identity

        if lower in {"1", "user", "i am user", "i'm user", "this is user"}:
            self._set_identity_mode("User", "normal", "short")
            return self._identity_reply("Priti")
        if lower in {
            "2",
            "primordialhelx",
            "i am primordialhelx",
            "i'm primordialhelx",
            "this is primordialhelx",
        }:
            self._set_identity_mode("PrimordialHelx", "developer", "medium")
            return self._identity_reply("PrimordialHelx")

        invalid_name_match = re.search(
            r"\b(?:my name is|i am|i'm|call me)\s+([a-z][a-z0-9_-]{1,40})\b", lower
        )
        if identity_required and invalid_name_match:
            candidate = invalid_name_match.group(1).strip().lower()
            if candidate not in self.ALLOWED_IDENTITIES:
                return self._invalid_identity_prompt()
        return None

    def _ensure_identity(self, user_input: str):
        if self.session_identity:
            return None
        if self.identity_prompted:
            return "Identity noted. Let's continue."
        identity_reply = self._handle_identity_selection(user_input)
        if identity_reply:
            self.identity_prompted = True
            return identity_reply
        self.identity_prompted = True
        return self._identity_prompt()

    def _mode_error_response(self, error: Exception) -> str:
        if self.session_mode == "developer":
            return f"Detailed error: {type(error).__name__}: {error}. Probable cause: runtime or provider failure. Suggested fix: check logs, provider connectivity, and recent config changes."
        return "Please contact PrimordialHelx."

    def _mode_failure_response(self) -> str:
        if self.session_mode == "developer":
            return "System fallback engaged. Probable cause: provider or internal execution path failure. Suggested fix: inspect logs, verify provider health, and retry with a simpler prompt."
        return "Please contact PrimordialHelx."

    def _compress_context_summary(self, context):
        if len(context) <= 5:
            return context
        latest = context[-4:]
        older = context[:-4]
        summary_bits = []
        for item in older[-4:]:
            role = item.get("role", "user")
            content = (item.get("content", "") or "").strip()
            if content:
                summary_bits.append(f"{role}: {content[:80]}")
        if summary_bits:
            latest.insert(
                0, {"role": "system", "content": "Earlier summary: " + " | ".join(summary_bits)}
            )
        return latest[-5:]

    def _history_scope(self) -> str:
        return "full" if self.session_mode == "developer" else "active"

    def _response_mode_valid(self, reply: str) -> bool:
        lower = (reply or "").lower()
        if self.session_mode == "normal":
            forbidden = [
                "provider_health",
                "current_provider",
                "stack trace",
                "traceback",
                "exception type",
                "system dashboard",
            ]
            return not any(marker in lower for marker in forbidden)
        return True

    def _response_length_valid(self, user_input: str, reply: str) -> bool:
        if self._detail_requested(user_input):
            return True
        if re.search(r"\b1\.\s", reply or ""):
            step_count = len(re.findall(r"\b\d+\.\s", reply or ""))
            return step_count <= 3
        sentences = [
            part for part in re.split(r"(?<=[.!?])\s+", (reply or "").strip()) if part.strip()
        ]
        lines = [line for line in (reply or "").splitlines() if line.strip()]
        return len(sentences) <= 3 and len(lines) <= 3

    def _response_tone_valid(self, reply: str) -> bool:
        lower = (reply or "").lower()
        if self.session_mode == "normal":
            return (
                "detailed error:" not in lower
                and "probable cause:" not in lower
                and "suggested fix:" not in lower
            )
        return True

    def _compress_for_mode(self, reply: str) -> str:
        if re.search(r"\b1\.\s", reply or ""):
            steps = re.findall(r"(\d+\.\s.*?)(?=\s\d+\.|\Z)", (reply or "").strip())
            cleaned_steps = [step.strip() for step in steps[:3] if step.strip()]
            if cleaned_steps:
                return " ".join(cleaned_steps)
        lines = [line.strip() for line in (reply or "").splitlines() if line.strip()]
        if lines:
            reply = "\n".join(lines[:3])
        sentences = [part for part in re.split(r"(?<=[.!?])\s+", reply.strip()) if part.strip()]
        if len(sentences) > 3:
            reply = " ".join(sentences[:3]).strip()
        return reply

    def _sanitize_for_mode(self, reply: str) -> str:
        if self.session_mode != "normal":
            return reply
        cleaned = re.sub(r"\bDetailed error:[^.]*\.?\s*", "", reply, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bProbable cause:[^.]*\.?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bSuggested fix:[^.]*\.?\s*", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip() or "Please contact PrimordialHelx."

    def _validate_and_correct_response(self, user_input: str, reply: str, provider: str):
        corrected = (reply or "").strip()
        attempts = 0
        correction_notes = []
        while attempts < 2:
            attempts += 1
            mode_ok = self._response_mode_valid(corrected)
            length_ok = self._response_length_valid(user_input, corrected)
            tone_ok = self._response_tone_valid(corrected)
            if mode_ok and length_ok and tone_ok:
                return (
                    corrected,
                    provider,
                    {
                        "mode_ok": mode_ok,
                        "length_ok": length_ok,
                        "tone_ok": tone_ok,
                        "corrections": correction_notes,
                    },
                )
            if not mode_ok or not tone_ok:
                corrected = self._sanitize_for_mode(corrected)
                correction_notes.append("mode/tone correction")
            if not length_ok:
                corrected = self._compress_for_mode(corrected)
                correction_notes.append("length compression")
            if not corrected:
                corrected = self._mode_failure_response()
                provider = "failsafe"
                correction_notes.append("fallback replacement")
        return (
            corrected,
            provider,
            {
                "mode_ok": self._response_mode_valid(corrected),
                "length_ok": self._response_length_valid(user_input, corrected),
                "tone_ok": self._response_tone_valid(corrected),
                "corrections": correction_notes,
            },
        )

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
            return "Respond with warmth, reassurance, and calm support. Avoid generic sympathy. If relevant memory exists, reference it gently and specifically."
        if emotion == "lonely":
            return "Respond warmly and conversationally. Be engaging, human-like, and present. Avoid cold or clinical phrasing."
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

        # Priority 1: Memory match
        if relevant_memory:
            top_mem = relevant_memory[0]
            mem_user = top_mem.get("user", "")[:60]
            return f"This connects to your earlier note about {mem_user}. What's the next piece?"

        # Priority 2: Emotion-aware
        if emotion in {"sad", "lonely"}:
            return "That feeling can sit heavy. From what I remember, this might tie to recent stress. Want to unpack one part?"
        if "exam" in lower_input and "end" in lower_input:
            return "Exams done—big step. Now what feels heavy next?"
        if "weather" in lower_input or "wether" in lower_input:
            return "No live weather access now, but Delhi's usually warm—check an app. How's that connecting to your day?"

        # Priority 3: Recent context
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

    def _run_agent_pipeline(
        self, user_input: str, conversation_history=None, private_mode: bool = False
    ):
        context = (
            self._build_agent_context(user_input, conversation_history) if not private_mode else []
        )
        emotion_state = {"emotion": "neutral", "intensity": 1}
        relevant_memory = []

        try:
            result = self.agent_manager.process(
                user_input, conversation_history=context, private_mode=private_mode
            )
            emotion_state = result.get("emotion_state", emotion_state)
            relevant_memory = result.get("relevant_memory", relevant_memory)
            provider = result.get("provider", "failsafe")
            reply = result.get("response", "")
        except Exception as agent_err:
            self._safe_console_log(f"[HELX ERROR] Agent failed: {agent_err}")
            return (
                self._failsafe_response(user_input, emotion_state, relevant_memory),
                "agent_fallback",
            )
        self.last_intent = result.get("analysis", {}).get("intent", self.last_intent)

        self._safe_console_log(
            f"[HELX DEBUG] detected_emotion={emotion_state.get('emotion')} intensity={emotion_state.get('intensity')}"
        )
        if self.memory_manager.last_debug.get("memory_retrieval_ms") is not None:
            self._safe_console_log(
                f"[HELX DEBUG] memory_retrieval_ms={self.memory_manager.last_debug.get('memory_retrieval_ms')}"
            )
        self._safe_console_log(
            f"[HELX DEBUG] provider_ranking={self.model_router.check_providers()}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] detected_intent={result.get('analysis', {}).get('intent')}"
        )
        self._safe_console_log(f"[HELX DEBUG] used_agents={result.get('used_agents', [])}")
        self._safe_console_log(
            f"[HELX DEBUG] selected_agent={result.get('selected_agent', 'none')}"
        )
        self._safe_console_log(f"[HELX DEBUG] agent_scores={result.get('scores', [])}")
        self._safe_console_log(
            f"[HELX DEBUG] penalties={result.get('governor', {}).get('penalties', {})}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] rejected_attempts={result.get('governor', {}).get('rejected_attempts', [])}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] current_weights={result.get('governor', {}).get('current_weights', {})}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] thinking_plan={result.get('meta_cognition', {}).get('thinking_plan', {})}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] confidence_scores={result.get('meta_cognition', {}).get('confidence_scores', {})}"
        )
        self._safe_console_log(f"[HELX DEBUG] selected_provider={provider}")
        self._safe_console_log(f"[HELX DEBUG] selected_memory={relevant_memory[:3]}")
        self._safe_console_log(
            f"[HELX DEBUG] memory_selection_reason={[memory.get('selection_reasons', []) for memory in relevant_memory[:3]]}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] active_goal={result.get('goal_debug', {}).get('active_goal')}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] current_step={result.get('goal_debug', {}).get('current_step', '')}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] goal_progress={result.get('goal_debug', {}).get('progress', 0)}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] goal_status={result.get('goal_debug', {}).get('goal_status', 'inactive')}"
        )
        self._safe_console_log(
            f"[HELX DEBUG] goal_events={result.get('goal_debug', {}).get('events', [])}"
        )

        learning_applied = {}
        if reply:
            reply = self._naturalize_response(reply, emotion_state)
            reply = self._apply_follow_up_intelligence(reply, emotion_state, relevant_memory)
            response_accepted = True
            if self._is_low_quality_response(reply) or self._feels_repetitive(reply):
                reply = self._failsafe_response(user_input, emotion_state, relevant_memory)
                provider = "failsafe"
                response_accepted = False
            final_reply = self._finalize_response(
                user_input,
                reply,
                provider,
                should_log=not private_mode,
                store_memory=False,
            )
            final_reply, provider, validation = self._validate_and_correct_response(
                user_input, final_reply, provider
            )
            if not private_mode:
                learning_applied = self.agent_manager.learn_from_outcome(
                    result,
                    user_input=user_input,
                    reflection=self.last_reflection,
                    response_accepted=response_accepted,
                )
            stored_memory = (
                None
                if private_mode
                else self._store_agent_memory(user_input, final_reply, emotion_state)
            )
            self._safe_console_log(f"[HELX DEBUG] stored_memory={stored_memory}")
            self._safe_console_log(f"[HELX DEBUG] response_validation={validation}")
            if learning_applied:
                self._safe_console_log(
                    f"[HELX DEBUG] weight_changes={learning_applied.get('weight_changes', [])}"
                )
                self._safe_console_log(
                    f"[HELX DEBUG] learning_reason={learning_applied.get('learning_reason', '')}"
                )
                self._safe_console_log(
                    f"[HELX DEBUG] evaluation={result.get('meta_cognition', {}).get('evaluation', {})}"
                )
                self._safe_console_log(
                    f"[HELX DEBUG] error_analysis={result.get('meta_cognition', {}).get('error_analysis', [])}"
                )
                self._safe_console_log(
                    f"[HELX DEBUG] correction_applied={result.get('meta_cognition', {}).get('correction_applied', False)}"
                )
            if not private_mode:
                self.knowledge.add_entry(user_input, final_reply)
            return final_reply, provider

        fallback_reply = self._failsafe_response(user_input, emotion_state, relevant_memory)
        if self.session_mode == "normal":
            fallback_reply = self._mode_failure_response()
        final_reply = self._finalize_response(
            user_input,
            fallback_reply,
            "failsafe",
            should_log=not private_mode,
            store_memory=False,
        )
        final_reply, _, validation = self._validate_and_correct_response(
            user_input, final_reply, "failsafe"
        )
        if not private_mode:
            learning_applied = self.agent_manager.learn_from_outcome(
                result,
                user_input=user_input,
                reflection=self.last_reflection,
                response_accepted=False,
            )
        if not private_mode:
            self._store_agent_memory(user_input, final_reply, emotion_state)
            self._safe_console_log(f"[HELX DEBUG] response_validation={validation}")
            self._safe_console_log(
                f"[HELX DEBUG] weight_changes={learning_applied.get('weight_changes', [])}"
            )
            self._safe_console_log(
                f"[HELX DEBUG] learning_reason={learning_applied.get('learning_reason', '')}"
            )
            self._safe_console_log(
                f"[HELX DEBUG] evaluation={result.get('meta_cognition', {}).get('evaluation', {})}"
            )
            self._safe_console_log(
                f"[HELX DEBUG] error_analysis={result.get('meta_cognition', {}).get('error_analysis', [])}"
            )
            self._safe_console_log(
                f"[HELX DEBUG] correction_applied={result.get('meta_cognition', {}).get('correction_applied', False)}"
            )
        return final_reply, "failsafe"

    def _default_system_prompt(self):
        if self.session_mode == "developer":
            mode_prompt = "Current mode: PrimordialHelx developer mode. Technical explanations and system details are allowed."
        elif self.session_mode == "normal":
            mode_prompt = (
                "Current mode: Priti normal mode. Keep replies concise, helpful, and simple."
            )
        else:
            mode_prompt = (
                "Identity is unknown. Ask who is using HELX before doing normal conversation."
            )
        prompt_parts = [
            self.personality_engine.build_system_prompt(),
            mode_prompt,
            self.personality.build_prompt(),
            self.profile.build_system_prompt(),
            self.long_term_memory.build_system_prompt(),
        ]
        return " ".join(part for part in prompt_parts if part)

    def _log_local_response(self, user_input, reply, provider, tokens_used=0):
        self.conversation_logger.log(
            user_message=user_input,
            assistant_response=reply,
            provider=provider,
            tokens_used=tokens_used,
            metadata={
                "mode": self.session_mode,
                "identity": self.session_identity,
                "intent": self.last_intent,
            },
        )

    def _finalize_response(
        self,
        user_input: str,
        reply: str,
        provider: str,
        should_log: bool = True,
        store_memory: bool = True,
    ):
        current_emotion = self.emotion_detector.detect_emotion(user_input)
        self.last_emotion = current_emotion
        reply = self.personality_engine.process_response(
            user_input,
            reply,
            metadata={
                "intent": self.last_intent,
                "provider": provider,
                "mode": self.session_mode,
                "identity": self.session_identity,
                "preferred_response_style": (
                    "medium"
                    if self._detail_requested(user_input)
                    else self.preferred_response_style
                ),
                "detailed": self._detail_requested(user_input),
            },
        )
        self.last_provider = provider
        if should_log:
            self._log_local_response(user_input, reply, provider)
        reflection = self.reflection_engine.record(
            user_input=user_input,
            response=reply,
            intent=self.last_intent,
            restrictions_followed=not self.restrictions.is_blocked(reply),
            concise_target=self.long_term_memory.get_memory().get(
                "preferred_response_length", "short"
            )
            == "short",
            emotion=current_emotion,
            provider=provider,
        )
        self.last_reflection = reflection
        if should_log and store_memory:
            stored_memory = self._store_agent_memory(user_input, reply, current_emotion)
            debug_text = f"[HELX DEBUG] stored_memory={stored_memory}"
            self._safe_console_log(debug_text)
        return reply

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
        """Check if user input is a feedback command rather than a question."""
        text = (user_input or "").strip()
        lower = text.lower()

        # Direct feedback commands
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

        # Check if it's a direct command (not a question)
        if any(cmd in lower for cmd in feedback_commands):
            # Make sure it's not a question about the topic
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

    def respond(
        self,
        user_input,
        conversation_history=None,
        private_mode: bool = False,
        force_web_search: bool = False,
    ):
        # TEMP DISABLED IDENTITY GATE FOR DEBUG
        # identity_gate = self._ensure_identity(user_input)
        # if identity_gate:
        #     if identity_gate == self._identity_prompt():
        #         return identity_gate
        #     return self._finalize_response(user_input, identity_gate, "identity", should_log=not private_mode, store_memory=False)

        self.last_intent = self.intent_detector.detect(user_input)
        banned_topic = ""
        if not private_mode:
            self.profile.update_from_message(user_input)
            self.long_term_memory.update_from_message(user_input)
            banned_topic = self.restrictions.update_from_message(user_input)
            if banned_topic:
                self.long_term_memory.add_avoid_topic(banned_topic)
                return self._finalize_response(
                    user_input,
                    f"Understood. I will avoid {banned_topic} across future conversations.",
                    "restriction",
                    should_log=True,
                )

        learning_reply = None if private_mode else self._handle_learning_acknowledgement(user_input)
        if learning_reply:
            return self._finalize_response(user_input, learning_reply, "memory", should_log=True)

        topic_state_reply = None if private_mode else self._handle_topic_state_update(user_input)
        if topic_state_reply:
            return self._finalize_response(user_input, topic_state_reply, "memory", should_log=True)

        old_context_reply = (
            None if private_mode else self._handle_explicit_old_context_question(user_input)
        )
        if old_context_reply:
            return self._finalize_response(user_input, old_context_reply, "memory", should_log=True)

        # Automatic web search routing
        if not private_mode and (force_web_search or self.needs_web_search(user_input)):
            self._safe_console_log(
                f"[HELX ROUTER] Automatically routing to web search: '{user_input[:60]}...'"
            )
            search_reply = self.web_search_handler(user_input)
            return self._finalize_response(user_input, search_reply, "web_search", should_log=True)

        # Process user feedback for preference learning - only for actual feedback commands
        if not private_mode and self._is_feedback_command(user_input):
            feedback_reply = self.feedback_handler.process_feedback(user_input)
            if feedback_reply:
                return self._finalize_response(
                    user_input, feedback_reply, "feedback", should_log=True
                )

        local_reply, local_provider = self._handle_local_commands(user_input)
        if local_reply:
            return self._finalize_response(
                user_input, local_reply, local_provider or "local", should_log=not private_mode
            )

        if self.restrictions.is_blocked(user_input) or self.profile.is_topic_blocked(user_input):
            return self._finalize_response(
                user_input,
                "I'm not going to discuss that topic because you asked me to avoid it across conversations.",
                "restriction",
                should_log=not private_mode,
            )

        if self.current_mode == "hubby" and self.hubby:
            reply = self.hubby.respond(user_input) or "I'm here for you."
            return self._finalize_response(user_input, reply, "hubby", should_log=not private_mode)

        if self.current_mode == "planner":
            reply = self.planner.respond(user_input) or "What would you like to plan?"
            return self._finalize_response(
                user_input, reply, "planner", should_log=not private_mode
            )

        if self.current_mode == "normal":
            # Check for task management - route to PlannerMode
            if self._is_task_command(user_input):
                reply = self.planner.respond(user_input) or "What would you like to plan?"
                return self._finalize_response(
                    user_input, reply, "planner", should_log=not private_mode
                )

            # HELX agent pipeline:
            # User Input -> Emotion Detection -> Memory Retrieval -> Context Builder
            # -> AI Model -> Response Generator -> Memory Storage
            reply, provider = self._run_agent_pipeline(
                user_input, conversation_history, private_mode=private_mode
            )
            if reply:
                return reply

            stored = None if private_mode else self.knowledge.search(user_input)
            if stored:
                return self._finalize_response(user_input, stored, "knowledge", should_log=True)

            status = self.model_router.get_status()
            available = {
                name: is_available for name, is_available in status.get("available_providers", [])
            }
            if not any(available.values()):
                reply = self._failsafe_response(
                    user_input,
                    self.emotion_detector.detect_emotion(user_input),
                    self.memory_manager.search_memory(user_input, limit=3),
                )
                return self._finalize_response(
                    user_input, reply, "system", should_log=not private_mode
                )

            # Fallback to NormalMode with REAL AI usage
            try:
                reply = self.normal.respond(user_input, model_router=self.model_router)
                return self._finalize_response(
                    user_input, reply, "normal", should_log=not private_mode
                )
            except Exception as error:
                self._safe_console_log(f"Error in normal mode fallback: {error}")
                reply = self._mode_error_response(error)
                return self._finalize_response(
                    user_input, reply, "error", should_log=not private_mode
                )

        return self._finalize_response(
            user_input, "I'm listening.", "normal", should_log=not private_mode
        )

    def get_provider_status(self):
        status = self.model_router.get_status()
        status["profile"] = self.profile.get_profile()
        status["long_term_memory"] = self.long_term_memory.get_memory()
        status["restrictions"] = self.restrictions.get_restrictions()
        status["personality"] = self.personality.get_config()
        status["assistant_profile"] = self.personality_engine.get_ui_profile()
        status["last_intent"] = self.last_intent
        status["last_reflection"] = self.reflection_engine.latest()
        status["last_emotion"] = self.last_emotion
        status["memory_patterns"] = self.memory_manager.get_pattern_snapshot()
        status["identity_profile"] = self.identity_memory.get_profile()
        status["provider_ranking"] = self.model_router.check_providers()
        status["goal_state"] = self.agent_manager.goal_engine.get_goal_context()
        status["session_identity"] = self.session_identity
        status["session_mode"] = self.session_mode
        status["preferred_response_style"] = self.preferred_response_style
        return status

    def force_offline(self):
        self.model_router.force_offline()

    def get_conversation_history(self, count=10):
        return self.model_router.get_recent_conversations(count)

    def _is_emotional_query(self, user_input):
        """Check if user is expressing emotions"""
        text = (user_input or "").strip().lower()

        # Check for emotional keywords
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
            "anxious",
            "worried",
        ]

        if any(keyword in text for keyword in emotional_keywords):
            return True

        # Check for emotional phrases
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

        if any(phrase in text for phrase in emotional_phrases):
            return True

        return False

    def _is_recent_message(self, message):
        """Check if message is from recent time window (72 hours)"""
        try:
            # Check if message has timestamp and is within 72 hours
            timestamp = message.get("timestamp")
            if timestamp:
                age_hours = self.memory_manager._age_hours(timestamp)
                return age_hours <= 72
            return True  # If no timestamp, assume recent
        except Exception:
            return True  # If error, assume recent

    def _is_task_command(self, user_input):
        """Check if user is giving a task command"""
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

        if any(re.search(pattern, text) for pattern in task_command_patterns):
            return True

        return False

    def needs_web_search(self, user_input: str) -> bool:
        """Check if query requires real-time or external web information."""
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

        for keyword in keywords:
            if keyword in text:
                return True

        return False

    def web_search_handler(self, query: str) -> str:
        """Handle web search queries with model augmentation."""
        try:
            results = search_google(query)

            if not results:
                return (
                    "Couldn't fetch live data at the moment, but I'll do my best with what I know. "
                    "For the most accurate real-time information, you might want to check a dedicated search engine."
                )

            # Build augmented prompt with search results
            context = "\n".join([f"- {result}" for result in results[:5]])

            system_prompt = (
                "Answer the user's question using ONLY the following search results. "
                "Do not add information outside of what is provided. "
                "If the results don't contain the answer, state that clearly. "
                "Keep the answer natural, concise, and direct."
            )

            prompt = f"{system_prompt}\n\nSearch Results:\n{context}\n\nUser Question: {query}"

            # Use model router with search-augmented prompt
            response, provider, tokens_used = self.model_router.generate(
                prompt=prompt, system_prompt=system_prompt, log_response=True
            )

            clean_response = (response or "").strip()

            if not clean_response or clean_response.lower().startswith("i'm sorry"):
                # Fallback to direct results presentation
                fallback = "Here's what I found:\n" + "\n".join(
                    [f"- {result}" for result in results[:5]]
                )
                return fallback

            return clean_response

        except Exception as search_err:
            self._safe_console_log(f"[HELX WARNING] Web search failed: {search_err}")
            return (
                "Couldn't fetch live data right now. "
                "I'll answer based on my existing knowledge, but keep in mind this information might not be up to date."
            )


__all__ = ["BrainRouter"]
