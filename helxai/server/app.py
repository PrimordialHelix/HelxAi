#!/usr/bin/env python3
"""Web server integrating the Helx AI UI with the backend assistant."""

import json
import logging
import os
import sys
import threading
import time
import uuid
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from helxai.brain import BrainRouter
from helxai.brain.orchestrator import HelxMasterOrchestrator
from helxai.core.config import PROJECT_DIR, UI_DIR, load_user_settings
from helxai.core.usage import UsageTracker
from helxai.features.models import ModelManager
from helxai.providers import offline_model
from helxai.providers.local_runtime import shutdown_local_runtime
from helxai.server.helpers import ServerHelpersMixin
from helxai.server.routes import ServerRoutesMixin
from helxai.storage.memory.conversation_store import ConversationStore

UI_FILE = UI_DIR / "index.html"
UI_STYLES_FILE = UI_DIR / "styles.css"
UI_SCRIPT_FILE = UI_DIR / "app.js"


class HelxHTTPRequestHandler(ServerRoutesMixin, ServerHelpersMixin, SimpleHTTPRequestHandler):
    """Serve the local UI and Helx JSON API endpoints."""

    UI_FILE = UI_FILE
    UI_STYLES_FILE = UI_STYLES_FILE
    UI_SCRIPT_FILE = UI_SCRIPT_FILE

    brain_instances = {}
    conversation_store_instance = None
    orchestrator_instance = None
    model_manager_instance = None
    response_cache = {}
    response_cache_lock = threading.RLock()

    OPENING_LINES = [
        "What can I help you with today?",
        "I'm ready to assist you. What do you need help with?",
        "What would you like to work on?",
        "How can I help you today?",
        "What can we build or fix together?",
        "I'm here to help. What do you need?",
        "What's on your mind today?",
        "Let's get started. What do you need assistance with?",
    ]

    _usage_tracker = None
    _brain = None
    _conversation_store = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    @property
    def usage_tracker(self):
        if self._usage_tracker is None:
            self._usage_tracker = UsageTracker()
        return self._usage_tracker

    @usage_tracker.setter
    def usage_tracker(self, value):
        self._usage_tracker = value

    @property
    def brain(self):
        if self._brain is None:
            self._brain = self._get_brain()
        return self._brain

    @brain.setter
    def brain(self, value):
        self._brain = value

    @property
    def conversation_store(self):
        if self._conversation_store is None:
            self._conversation_store = self._get_conversation_store()
        return self._conversation_store

    @conversation_store.setter
    def conversation_store(self, value):
        self._conversation_store = value

    @classmethod
    def _get_brain(cls, session_key="global"):
        if session_key not in cls.brain_instances:
            cls.brain_instances[session_key] = BrainRouter()
        return cls.brain_instances[session_key]

    @classmethod
    def _get_conversation_store(cls):
        if cls.conversation_store_instance is None:
            cls.conversation_store_instance = ConversationStore()
        return cls.conversation_store_instance

    @classmethod
    def _get_orchestrator(cls):
        if cls.orchestrator_instance is None:
            cls.orchestrator_instance = HelxMasterOrchestrator(PROJECT_DIR.parent)
        return cls.orchestrator_instance

    @classmethod
    def _get_model_manager(cls):
        if cls.model_manager_instance is None:
            cls.model_manager_instance = ModelManager()
        return cls.model_manager_instance

    def _ensure_conversation(self, conversation_id=None, is_private=False):
        if self.conversation_store:
            existing = None
            if conversation_id:
                try:
                    existing = self.conversation_store.get_conversation(int(conversation_id))
                except (TypeError, ValueError) as error:
                    logging.warning("Invalid conversation_id %r: %s", conversation_id, error)
            if existing:
                existing.setdefault("messages", [])
                if existing.get("is_private"):
                    return existing
                if is_private:
                    return self.conversation_store.create_conversation(
                        title="New Conversation", is_private=True
                    )
                return existing
            return self.conversation_store.create_conversation(
                title="New Conversation", is_private=bool(is_private)
            )
        return {
            "id": int(time.time() * 1000),
            "title": "Conversation",
            "messages": [],
            "is_private": bool(is_private),
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    def _brain_for_conversation(self, conversation_id):
        brain = self._get_brain(f"conversation:{conversation_id}")
        from helxai.storage.memory.identity_memory import IdentityMemory

        global_sess = IdentityMemory.get_global_session()
        brain.session_identity = global_sess["identity"]
        brain.session_mode = global_sess["mode"]
        brain.preferred_response_style = global_sess["style"]
        return brain

    def _cached_response(
        self,
        user_message,
        conversation_history=None,
        private_mode=False,
        brain=None,
        cache_scope="global",
        web_search=False,
        request_id="",
    ):
        normalized_message = user_message.lower().strip()
        key = json.dumps(
            {
                "scope": cache_scope,
                "message": normalized_message,
                "history": conversation_history or [],
                "private": bool(private_mode),
                "web_search": bool(web_search),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        with self.response_cache_lock:
            cached = self.response_cache.get(key)
            if cached and time.time() - cached["timestamp"] < 45:
                return cached["response"]

        response = self.generate_ai_response(
            user_message,
            conversation_history=conversation_history or [],
            private_mode=private_mode,
            brain=brain,
            web_search=web_search,
            request_id=request_id,
        )
        with self.response_cache_lock:
            if len(self.response_cache) > 1024:
                expired = [
                    item_key
                    for item_key, item_value in self.response_cache.items()
                    if time.time() - item_value.get("timestamp", 0) >= 45
                ]
                for item_key in expired[:256]:
                    self.response_cache.pop(item_key, None)
            self.response_cache[key] = {"response": response, "timestamp": time.time()}
        return response

    def generate_ai_response(
        self,
        user_message,
        conversation_history=None,
        private_mode=False,
        brain=None,
        web_search=False,
        request_id="",
    ):
        runtime_brain = brain or self.brain
        if not runtime_brain:
            return "HELX backend is running, but the brain module is temporarily unavailable."
        orchestrator = self._get_orchestrator()
        logging.info("chat_request_start request_id=%s", request_id or "n/a")
        try:
            trace = orchestrator.handle(
                user_input=user_message,
                brain=runtime_brain,
                conversation_history=conversation_history or [],
                private_mode=private_mode,
                force_web_search=web_search,
                request_id=request_id,
            )
        except Exception as e:
            logging.exception(
                "chat_request_failed request_id=%s error=%s", request_id or "n/a", str(e)
            )
            result = "HELX ready. System bypass active for complex Qs."
        else:
            result = (
                str(trace.get("response", "")).strip()
                or "I processed that, but the reply came back empty."
            )
            logging.info(
                "chat_request_complete request_id=%s provider=%s latency_ms=%s",
                request_id or "n/a",
                trace.get("provider", "unknown"),
                trace.get("latency_ms", 0),
            )

        return result

    def _resolve_compute_mode(self, provider_name: str) -> str:
        lower = str(provider_name or "").strip().lower()
        cloud_names = {
            "groq",
            "openrouter",
            "openai",
            "anthropic",
            "gemini",
            "cloudflare",
            "deepseek",
            "mistral",
            "together",
            "fireworks",
            "cohere",
            "opencode",
        }
        if lower in cloud_names:
            return "Cloud"
        try:
            runtime = self._get_local_runtime()
            rt_status = runtime.get_status()
            flags = rt_status.get("flags") or {}
            if rt_status.get("running") and int(flags.get("gpu_layers") or 0) > 0:
                return "GPU"
        except Exception as error:
            logging.debug("Failed to inspect local runtime compute mode: %s", error)
        return "CPU"

    def handle_chat(
        self,
        user_message,
        conversation_id=None,
        private_mode=False,
        web_search=False,
        stream=False,
        mode="normal",
        thinking_mode=None,
    ):
        """Process a chat turn for both standard and streaming endpoints."""
        if not user_message:
            return {"error": "Message is required", "status": 400}

        normalized_mode = str(mode or "normal").strip().lower()
        if normalized_mode not in {"normal", "planner", "online"}:
            normalized_mode = "normal"
        effective_web_search = bool(web_search or normalized_mode == "online")

        if thinking_mode is None:
            saved = load_user_settings().get("settings", {})
            raw_thinking = saved.get("thinking_mode", "auto")
            if not saved.get("thinking_enabled", True):
                raw_thinking = "off"
        else:
            raw_thinking = thinking_mode
        effective_thinking = offline_model.normalize_thinking_mode(raw_thinking)
        offline_model.set_active_thinking_mode(effective_thinking)

        conversation = self._ensure_conversation(conversation_id, is_private=private_mode)
        conversation_id = conversation["id"]
        is_private = bool(private_mode or conversation.get("is_private", False))
        request_id = str(uuid.uuid4())
        brain = self._brain_for_conversation(conversation_id)

        prior_messages = (
            []
            if is_private
            else [
                {
                    "role": "user" if message.get("sender") == "user" else "assistant",
                    "content": message.get("content", ""),
                }
                for message in conversation.get("messages", [])[-10:]
            ]
        )

        turn_start = time.perf_counter()
        response_text = self._cached_response(
            user_message,
            prior_messages,
            private_mode=is_private,
            brain=brain,
            cache_scope=f"conversation:{conversation_id}:{normalized_mode}:{effective_thinking}",
            web_search=effective_web_search,
            request_id=request_id,
        )
        turn_elapsed_ms = max(1.0, (time.perf_counter() - turn_start) * 1000.0)

        provider_name = (brain.last_provider if brain else None) or "normal"
        orchestrator = self._get_orchestrator()
        last_trace = getattr(orchestrator, "last_trace", None) or {}
        route_steps = list(last_trace.get("route", []))
        latency_ms = last_trace.get("latency_ms", 0) or round(turn_elapsed_ms, 1)
        thinking = offline_model.get_last_thinking() if effective_thinking != "off" else ""
        thinking_duration_ms = (
            offline_model.get_last_thinking_duration_ms() if thinking else 0.0
        )
        offline_model.clear_last_thinking()

        tokens_out = self.estimate_tokens(response_text)
        total_sec = max(turn_elapsed_ms / 1000.0, 0.001)
        tokens_per_sec = round(tokens_out / total_sec, 1) if tokens_out > 0 else 0.0
        ttft_ms = round(
            min(turn_elapsed_ms, max(1.0, float(thinking_duration_ms or turn_elapsed_ms))), 1
        )
        compute_mode = self._resolve_compute_mode(provider_name)

        user_entry = None
        ai_entry = None
        response_conversation = None

        if self.conversation_store:
            entries = self.conversation_store.append_turn(
                conversation_id,
                user_content=user_message,
                ai_content=response_text,
                model=self._normalize_model(provider_name),
                provider=provider_name,
            )
            user_entry, ai_entry = entries if entries else (None, None)
            response_conversation = self.conversation_store.get_conversation(conversation_id)
        else:
            user_entry = {"id": 1, "sender": "user", "content": user_message}
            ai_entry = {"id": 2, "sender": "ai", "content": response_text}
            response_conversation = {
                "id": conversation_id,
                "title": conversation.get("title", "Conversation"),
                "messages": [user_entry, ai_entry],
                "is_private": is_private,
                "created_at": conversation.get("created_at", time.time()),
            }

        return {
            "response": response_text,
            "provider": provider_name,
            "model": provider_name,
            "mode": normalized_mode,
            "thinking_mode": effective_thinking,
            "thinking_duration_ms": thinking_duration_ms,
            "tokens_used": self.estimate_tokens(user_message + response_text),
            "tokens_out": tokens_out,
            "tokens_per_sec": tokens_per_sec,
            "ttft_ms": ttft_ms,
            "compute_mode": compute_mode,
            "status": "success",
            "web_search": effective_web_search,
            "request_id": request_id,
            "route": route_steps,
            "latency_ms": latency_ms,
            "thinking": thinking,
            "profile": self._profile_payload(brain),
            "conversation": response_conversation,
            "messages": [user_entry, ai_entry],
        }

    def _should_use_live_stream(
        self,
        user_message: str,
        *,
        mode: str = "normal",
        web_search: bool = False,
    ) -> bool:
        """Return True when /api/chat/stream should stream tokens directly from ModelRouter."""
        if not user_message:
            return False
        normalized_mode = str(mode or "normal").strip().lower()
        if normalized_mode != "normal" or web_search:
            return False
        if getattr(self.handle_chat, "__func__", self.handle_chat) is not _ORIGINAL_HANDLE_CHAT:
            return False
        if (
            getattr(self._cached_response, "__func__", self._cached_response)
            is not _ORIGINAL_CACHED_RESPONSE
        ):
            return False
        try:
            from helxai.features.actions.local_actions import LocalActions

            if LocalActions().detect(user_message) is not None:
                return False
        except Exception as error:
            logging.debug("Local action detection skipped before streaming: %s", error)
        return True

    def stream_chat(
        self,
        user_message,
        *,
        conversation_id=None,
        private_mode=False,
        thinking_mode=None,
        emit_event=None,
    ):
        """Stream live tokens from ModelRouter and persist the completed turn."""
        import threading as _threading

        if not user_message:
            return {"error": "Message is required", "status": 400}

        if thinking_mode is None:
            saved = load_user_settings().get("settings", {})
            raw_thinking = saved.get("thinking_mode", "auto")
            if not saved.get("thinking_enabled", True):
                raw_thinking = "off"
        else:
            raw_thinking = thinking_mode
        effective_thinking = offline_model.normalize_thinking_mode(raw_thinking)
        offline_model.set_active_thinking_mode(effective_thinking)

        conversation = self._ensure_conversation(conversation_id, is_private=private_mode)
        conversation_id = conversation["id"]
        is_private = bool(private_mode or conversation.get("is_private", False))
        request_id = str(uuid.uuid4())
        brain = self._brain_for_conversation(conversation_id)
        router = getattr(brain, "model_router", None) if brain is not None else None
        if router is None or not hasattr(router, "generate_stream"):
            return None

        prior_messages = (
            []
            if is_private
            else [
                {
                    "role": "user" if message.get("sender") == "user" else "assistant",
                    "content": message.get("content", ""),
                }
                for message in conversation.get("messages", [])[-10:]
            ]
        )

        cancel_event = _threading.Event()
        turn_start = time.perf_counter()
        first_token_at = None
        thinking_started_at = None
        thinking_parts = []
        answer_parts = []
        done_meta = {}

        if emit_event is not None and not emit_event("status", {"message": "Streaming response..."}):
            cancel_event.set()
            return {"aborted": True}

        stream = router.generate_stream(
            user_message,
            conversation_history=prior_messages,
            thinking_mode=effective_thinking,
            cancel_event=cancel_event,
            log_response=not is_private,
        )
        try:
            for event in stream:
                evt_type = event.get("type")
                if evt_type == "thinking":
                    text = str(event.get("text") or "")
                    if not text or effective_thinking == "off":
                        continue
                    now = time.perf_counter()
                    if first_token_at is None:
                        first_token_at = now
                    if thinking_started_at is None:
                        thinking_started_at = now
                    thinking_parts.append(text)
                    elapsed_think_ms = round((now - thinking_started_at) * 1000.0, 1)
                    if emit_event is not None and not emit_event(
                        "thinking",
                        {
                            "text": text,
                            "incremental": True,
                            "duration_ms": elapsed_think_ms,
                            "mode": effective_thinking,
                        },
                    ):
                        cancel_event.set()
                        return {"aborted": True}
                elif evt_type == "chunk":
                    text = str(event.get("text") or "")
                    if not text:
                        continue
                    if first_token_at is None:
                        first_token_at = time.perf_counter()
                    answer_parts.append(text)
                    if emit_event is not None and not emit_event("chunk", text):
                        cancel_event.set()
                        return {"aborted": True}
                elif evt_type == "done":
                    done_meta = dict(event)
                    break
        finally:
            cancel_event.set()
            if hasattr(stream, "close"):
                stream.close()

        turn_elapsed_ms = max(1.0, (time.perf_counter() - turn_start) * 1000.0)
        response_text = str(done_meta.get("text") or "".join(answer_parts)).strip()
        thinking_text = (
            str(done_meta.get("thinking") or "".join(thinking_parts)).strip()
            if effective_thinking != "off"
            else ""
        )
        thinking_duration_ms = float(done_meta.get("thinking_duration_ms") or 0.0)
        provider_name = str(done_meta.get("provider") or getattr(router, "current_provider", "") or "normal")
        if brain is not None:
            brain.last_provider = provider_name

        tokens_out = int(done_meta.get("tokens_out") or self.estimate_tokens(response_text))
        total_sec = max(turn_elapsed_ms / 1000.0, 0.001)
        tokens_per_sec = float(
            done_meta.get("tokens_per_sec")
            or (round(tokens_out / total_sec, 1) if tokens_out > 0 else 0.0)
        )
        measured_ttft = (
            round((first_token_at - turn_start) * 1000.0, 1)
            if first_token_at is not None
            else round(turn_elapsed_ms, 1)
        )
        ttft_ms = float(done_meta.get("ttft_ms") or measured_ttft)
        compute_mode = self._resolve_compute_mode(provider_name)
        offline_model.clear_last_thinking()

        user_entry = None
        ai_entry = None
        response_conversation = None
        if self.conversation_store:
            entries = self.conversation_store.append_turn(
                conversation_id,
                user_content=user_message,
                ai_content=response_text,
                model=self._normalize_model(provider_name),
                provider=provider_name,
            )
            user_entry, ai_entry = entries if entries else (None, None)
            response_conversation = self.conversation_store.get_conversation(conversation_id)
        else:
            user_entry = {"id": 1, "sender": "user", "content": user_message}
            ai_entry = {"id": 2, "sender": "ai", "content": response_text}
            response_conversation = {
                "id": conversation_id,
                "title": conversation.get("title", "Conversation"),
                "messages": [user_entry, ai_entry],
                "is_private": is_private,
                "created_at": conversation.get("created_at", time.time()),
            }

        return {
            "response": response_text,
            "provider": provider_name,
            "model": provider_name,
            "mode": "normal",
            "thinking_mode": effective_thinking,
            "thinking_duration_ms": thinking_duration_ms,
            "tokens_used": self.estimate_tokens(user_message + response_text),
            "tokens_out": tokens_out,
            "tokens_per_sec": tokens_per_sec,
            "ttft_ms": ttft_ms,
            "compute_mode": compute_mode,
            "status": "success",
            "web_search": False,
            "request_id": request_id,
            "route": [f"stream:{provider_name}"],
            "latency_ms": round(turn_elapsed_ms, 1),
            "thinking": thinking_text,
            "profile": self._profile_payload(brain),
            "conversation": response_conversation,
            "messages": [user_entry, ai_entry],
        }


_ORIGINAL_HANDLE_CHAT = HelxHTTPRequestHandler.handle_chat
_ORIGINAL_CACHED_RESPONSE = HelxHTTPRequestHandler._cached_response


DEFAULT_HOST = "127.0.0.1"


class HelxHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server for the local HelxAI web and desktop runtime."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address=(DEFAULT_HOST, 0), request_handler_class=HelxHTTPRequestHandler):
        super().__init__(server_address, request_handler_class)


def resolve_bind_host(host=None):
    candidate = host if host is not None else os.getenv("HELX_HOST", "")
    candidate = str(candidate or "").strip()
    return candidate or DEFAULT_HOST


def run_server(port=8080, host=None):
    bind_host = resolve_bind_host(host)
    print(f"Starting Helx AI Server on {bind_host}:{port}")
    print(f"Serving UI from: {UI_FILE}")

    server_address = (bind_host, port)
    httpd = HelxHTTPServer(server_address, HelxHTTPRequestHandler)
    bound_port = httpd.server_address[1]

    print(f"Server running at: http://{bind_host}:{bound_port}")
    print("Press Ctrl+C to stop the server")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        shutdown_local_runtime()
        httpd.shutdown()
        httpd.server_close()
        print("Server stopped")


def open_browser(port=8080):
    time.sleep(1)
    webbrowser.open(f"http://localhost:{port}")


def main():
    logging.basicConfig(level=logging.INFO)

    port = 8080
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print("Invalid port number, using default: 8080")

    bind_host = resolve_bind_host()
    server_thread = threading.Thread(target=run_server, args=(port, bind_host), daemon=True)
    server_thread.start()

    open_browser(port)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nGoodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
