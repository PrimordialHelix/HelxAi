import sys
import time
from pathlib import Path

from dotenv import load_dotenv

if getattr(sys, "frozen", False):
    base_dir = Path(sys.executable).parent
else:
    base_dir = Path(__file__).resolve().parent.parent

if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

load_dotenv(base_dir.parent / ".env")

from personality.engine import HelxHubbyEngine
from personality.feedback_handler import FeedbackHandler
from personality.knowledge_engine import KnowledgeEngine
from personality.normal_mode import NormalMode
from personality.personality_config import PersonalityConfig
from personality.personality_engine import PersonalityEngine
from personality.planner_mode import PlannerMode

from app.config import DATA_DIR, PROJECT_DIR
from memory.conversation_search import ConversationSearch
from memory.identity_memory import IdentityMemory
from memory.long_term_memory import LongTermMemoryStore
from memory.memory_manager import MemoryManager
from memory.restriction_store import RestrictionStore
from memory.user_profile import UserProfileStore
from tools.project_debugger import ProjectDebugger

from .agent_manager import AgentManager
from .command_handlers import CommandHandlersMixin
from .context_builder import ContextBuilderMixin
from .emotion_detector import EmotionDetector
from .identity_controls import IdentityControlsMixin
from .intent_detector import IntentDetector
from .model_router import ModelRouter
from .reflection_engine import ReflectionEngine


class BrainRouter(IdentityControlsMixin, ContextBuilderMixin, CommandHandlersMixin):
    """Select agents and synthesize responses for a Helx conversation."""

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
            self._safe_console_log(f"[HELX DEBUG] stored_memory={stored_memory}")
        return reply

    def respond(
        self,
        user_input,
        conversation_history=None,
        private_mode: bool = False,
        force_web_search: bool = False,
    ):
        self.last_intent = self.intent_detector.detect(user_input)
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

        if not private_mode and (force_web_search or self.needs_web_search(user_input)):
            self._safe_console_log(
                f"[HELX ROUTER] Automatically routing to web search: '{user_input[:60]}...'"
            )
            search_reply = self.web_search_handler(user_input)
            return self._finalize_response(user_input, search_reply, "web_search", should_log=True)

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
            if self._is_task_command(user_input):
                reply = self.planner.respond(user_input) or "What would you like to plan?"
                return self._finalize_response(
                    user_input, reply, "planner", should_log=not private_mode
                )

            reply, _ = self._run_agent_pipeline(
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
