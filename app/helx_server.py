#!/usr/bin/env python3
"""\nHelx AI Server - Web Server for Helx AI Assistant\nIntegrates the web UI with the backend AI system.\n"""

import json
import logging
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
UI_DIR = PROJECT_DIR / "ui" / "reconstructed"
UI_FILE = UI_DIR / "index.html"
UI_STYLES_FILE = UI_DIR / "styles.css"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from brain import BrainRouter
from memory.conversation_store import ConversationStore
from orchestrator import AlfredMasterOrchestrator
from speech.speech_to_text import transcribe_speech
from speech.text_to_speech import speak_text
from app.tools.google_search import search_google
from usage_tracker import UsageTracker


class HelxHTTPRequestHandler(SimpleHTTPRequestHandler):
    """Serve the local UI and Helx JSON API endpoints."""

    brain_instances = {}
    conversation_store_instance = None
    orchestrator_instance = None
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

    def __init__(self, *args, **kwargs):
        self.usage_tracker = UsageTracker()
        self.brain = self._get_brain()
        self.conversation_store = self._get_conversation_store()
        super().__init__(*args, **kwargs)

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
            cls.orchestrator_instance = AlfredMasterOrchestrator(PROJECT_DIR.parent)
        return cls.orchestrator_instance

    def _apply_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _is_client_disconnect(self, error):
        if isinstance(error, (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)):
            return True
        if isinstance(error, OSError):
            return getattr(error, "winerror", None) in {10053, 10054}
        return False

    def _safe_write_bytes(self, data):
        try:
            self.wfile.write(data)
            return True
        except OSError as error:
            if self._is_client_disconnect(error):
                logging.debug("Client disconnected while Alfred was writing a response.")
                self.close_connection = True
                return False
            raise

    def _send_json(self, payload, status=200):
        try:
            self.send_response(status)
            self.send_header("Content-type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self._apply_cors_headers()
            self.end_headers()
            json_data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            self._safe_write_bytes(json_data.encode("utf-8"))
        except (ValueError, TypeError) as error:
            # If JSON serialization fails, truncate the response
            if "response" in payload:
                payload["response"] = (
                    payload["response"][:2000] + "..."
                    if len(payload["response"]) > 2000
                    else payload["response"]
                )
                payload["error"] = f"Response truncated due to size: {error}"
                json_data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
                self._safe_write_bytes(json_data.encode("utf-8"))
            else:
                fallback = {
                    "error": "Something went wrong while packaging the response, so I sent a smaller safe reply instead."
                }
                self._safe_write_bytes(json.dumps(fallback).encode("utf-8"))
        except OSError as error:
            if not self._is_client_disconnect(error):
                raise

    def _send_sse_headers(self):
        try:
            self.send_response(200)
            self.send_header("Content-type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self._apply_cors_headers()
            self.end_headers()
        except OSError as error:
            if not self._is_client_disconnect(error):
                raise

    def _write_sse_event(self, event_type, payload):
        try:
            if not getattr(self, "_sse_headers_sent", False):
                self._send_sse_headers()
                self._sse_headers_sent = True
            data = json.dumps(payload, ensure_ascii=False)
            if not self._safe_write_bytes(f"event: {event_type}\n".encode("utf-8")):
                return
            if not self._safe_write_bytes(f"data: {data}\n\n".encode("utf-8")):
                return
            try:
                self.wfile.flush()
            except OSError as flush_error:
                if self._is_client_disconnect(flush_error):
                    logging.debug("Client disconnected during flush.")
                    self.close_connection = True
                    return
                raise
        except OSError as error:
            if not self._is_client_disconnect(error):
                raise

    def _conversation_summary(self, conversation):
        return {
            "id": conversation["id"],
            "title": conversation["title"],
            "created_at": conversation.get("created_at"),
            "updated_at": conversation.get("updated_at"),
            "message_count": len(conversation.get("messages", [])),
            "is_private": conversation.get("is_private", False),
        }

    def _compact_provider_status(self, provider_status):
        if not isinstance(provider_status, dict):
            return {}
        available_providers = []
        for item in provider_status.get("available_providers", []):
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                available_providers.append({"provider": item[0], "available": bool(item[1])})
        return {
            "current_provider": provider_status.get("current_provider"),
            "available_providers": available_providers,
        }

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
        from memory.identity_memory import IdentityMemory

        global_sess = IdentityMemory.get_global_session()
        brain.session_identity = global_sess["identity"]
        brain.session_mode = global_sess["mode"]
        brain.preferred_response_style = global_sess["style"]
        return brain

    def _is_model_failure_response(self, response_text):
        lowered = (response_text or "").lower()
        failure_markers = [
            "i cannot reach the main knowledge model",
            "system fallback engaged",
            "provider or internal execution path failure",
            "please contact primordialhelx",
            "i could not use the main model cleanly",
        ]
        return any(marker in lowered for marker in failure_markers)

    def _fallback_search_response(self, user_message, results):
        if not results:
            return ""
        intro = f"Here are the top web results I found for: {user_message}"
        lines = [intro]
        for item in results[:5]:
            snippet = (item or "").strip()
            if snippet:
                lines.append(f"- {snippet}")
        return "\n".join(lines)

    def _profile_payload(self, brain):
        runtime_brain = brain or self.brain
        user_label = "HelxAI User"
        mode_label = "HELX"
        if runtime_brain:
            try:
                memory = runtime_brain.long_term_memory.get_memory()
                remembered_name = (memory or {}).get("user_name", "").strip()
                session_identity = getattr(runtime_brain, "session_identity", "") or ""
                session_mode = getattr(runtime_brain, "session_mode", "") or ""
                if remembered_name:
                    user_label = remembered_name
                elif session_identity:
                    user_label = session_identity
                if session_mode == "developer":
                    mode_label = "PrimordialHelx"
                elif session_mode == "normal":
                    mode_label = "Priti Mode" if session_identity == "Priti" else "HELX"
            except Exception as error:
                logging.warning("Failed to build profile payload: %s", error)
        return {
            "user_label": user_label,
            "mode_label": mode_label,
        }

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
        """Generate cached AI response for performance optimization."""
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

    def _seed_opening_message(self, conversation):
        return conversation

    def _read_json_body(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            raise ValueError("Invalid Content-Length")
        if content_length == 0:
            raise ValueError("JSON body is required")
        if content_length > 64 * 1024:
            raise ValueError("JSON body exceeds 64 KB")
        post_data = self.rfile.read(content_length)
        try:
            payload = json.loads(post_data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Request body must contain valid UTF-8 JSON") from error
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def do_OPTIONS(self):
        self.send_response(204)
        self._apply_cors_headers()
        self.end_headers()

    def do_GET(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if parsed_path.path == "/":
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self._apply_cors_headers()
            self.end_headers()
            with open(UI_FILE, "rb") as file:
                self.wfile.write(file.read())
            return

        if parsed_path.path == "/styles.css":
            self.send_response(200)
            self.send_header("Content-type", "text/css")
            self._apply_cors_headers()
            self.end_headers()
            with open(UI_STYLES_FILE, "rb") as file:
                self.wfile.write(file.read())
            return

        if parsed_path.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        if parsed_path.path == "/api/status":
            model = "HELX-ready"
            provider_status = {}
            usage_status = self.usage_tracker.get_status()
            total_tokens = sum(
                int(value or 0) for value in (usage_status.get("total", {}) or {}).values()
            )
            orchestrator = self._get_orchestrator()
            if self.brain:
                try:
                    provider_status = self.brain.get_provider_status()
                    model = (
                        self.brain.last_provider
                        or provider_status.get("current_provider")
                        or "HELX-ready"
                    )
                except Exception as error:
                    logging.warning("Failed to fetch provider status: %s", error)
                    model = self.brain.last_provider or "HELX-ready"
            self._send_json(
                {
                    "status": "ok",
                    "model": model,
                    "tokens": total_tokens,
                    "provider_status": self._compact_provider_status(provider_status),
                    "route": orchestrator.last_trace.get("route", []),
                    "avatar_state": orchestrator.last_trace.get("avatar_state", {}),
                }
            )
            return

        if parsed_path.path == "/api/usage":
            self._send_json(self.get_usage_stats())
            return

        if parsed_path.path == "/api/voice/status":
            self._send_json({"voice_input": True, "voice_output": True})
            return

        if parsed_path.path == "/api/orchestrator/status":
            orchestrator = self._get_orchestrator()
            self._send_json(
                {
                    "status": "ok",
                    "last_trace": orchestrator.last_trace,
                }
            )
            return

        if parsed_path.path == "/api/avatar/state":
            orchestrator = self._get_orchestrator()
            self._send_json(orchestrator.last_trace.get("avatar_state", {}))
            return

        if parsed_path.path == "/api/conversations":
            if self.conversation_store:
                conversations = [
                    self._conversation_summary(item)
                    for item in self.conversation_store.list_conversations()
                ]
            else:
                conversations = []
            self._send_json({"conversations": conversations})
            return

        if len(path_parts) == 3 and path_parts[:2] == ["api", "conversations"]:
            conversation = None
            if self.conversation_store:
                try:
                    conversation = self.conversation_store.get_conversation(int(path_parts[2]))
                except (TypeError, ValueError) as error:
                    logging.warning("Invalid conversation_id in GET %r: %s", path_parts[2], error)
            if not conversation or conversation.get("is_private"):
                self._send_json({"error": "Conversation not found"}, status=404)
                return
            self._send_json({"conversation": conversation})
            return

        super().do_GET()

    def do_POST(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if parsed_path.path == "/api/chat":
            try:
                data = self._read_json_body()
                user_message = data.get("message", "").strip()
                conversation_id = data.get("conversation_id")
                requested_private = bool(data.get("private_chat", False))
                web_search = bool(data.get("web_search", False))

                logging.info(
                    "chat_post_received conv=%s message_length=%s",
                    conversation_id,
                    len(user_message),
                )

                result = self.handle_chat(
                    user_message,
                    conversation_id=conversation_id,
                    private_mode=requested_private,
                    web_search=web_search,
                )

                if "error" in result:
                    self._send_json(result, status=result.get("status", 400))
                    return

                self._send_json(result)
            except Exception as error:
                logging.exception("chat_endpoint_error error=%s", error)
                traceback.print_exc()
                self._send_json(
                    {
                        "error": "I hit a temporary issue while processing that message. Please try again."
                    },
                    status=500,
                )
            return

        if parsed_path.path == "/api/chat/stream":
            try:
                data = self._read_json_body()
                user_message = data.get("message", "").strip()
                conversation_id = data.get("conversation_id")
                requested_private = bool(data.get("private_chat", False))
                web_search = bool(data.get("web_search", False))

                logging.info(
                    "chat_stream_received conv=%s message_length=%s",
                    conversation_id,
                    len(user_message),
                )

                result = self.handle_chat(
                    user_message,
                    conversation_id=conversation_id,
                    private_mode=requested_private,
                    web_search=web_search,
                    stream=True,
                )

                if "error" in result:
                    self._send_json(result, status=result.get("status", 400))
                    return

                self._write_sse_event("chunk", "Helx is thinking...")
                response_text = result["response"]
                chunk_size = 32
                for index in range(0, len(response_text), chunk_size):
                    self._write_sse_event("chunk", response_text[index : index + chunk_size])
                    time.sleep(0.01)
                self._write_sse_event("done", result)
                self.close_connection = True
            except Exception as error:
                try:
                    self._write_sse_event(
                        "error", {"message": "Streaming response failed. Please try again."}
                    )
                except Exception as sse_error:
                    logging.debug("Failed to send SSE error event: %s", sse_error)
                logging.exception("streaming_error error=%s", error)
                traceback.print_exc()
            return

        if parsed_path.path == "/api/conversations":
            if not self.conversation_store:
                self._send_json({"error": "Conversation store unavailable"}, status=503)
                return
            data = self._read_json_body()
            title = data.get("title")
            conversation = self.conversation_store.create_conversation(
                title=title, is_private=bool(data.get("is_private", False))
            )
            conversation = self._seed_opening_message(conversation)
            self._send_json({"conversation": conversation}, status=201)
            return

        if parsed_path.path == "/api/tts":
            data = self._read_json_body()
            payload = speak_text(data.get("text", ""), blocking=bool(data.get("blocking", False)))
            self._send_json(payload)
            return

        if parsed_path.path == "/api/stt":
            data = self._read_json_body()
            payload = transcribe_speech(data.get("transcript"))
            self._send_json(payload)
            return

        if parsed_path.path == "/api/tools/google-search":
            data = self._read_json_body()
            query = data.get("query", "")
            try:
                results = search_google(query)
                self._send_json({"query": query, "results": results})
            except Exception as error:
                logging.exception("google_search_error error=%s", error)
                self._send_json({"query": query, "results": [], "error": str(error)}, status=500)
            return

        if parsed_path.path == "/api/tools/local-action":
            data = self._read_json_body()
            query = data.get("query", "")
            orchestrator = self._get_orchestrator()
            result = orchestrator.local_actions.execute(query)
            if not result:
                self._send_json({"query": query, "matched": False, "response": ""})
                return
            self._send_json({"query": query, "matched": True, **result})
            return

        if (
            len(path_parts) == 4
            and path_parts[:2] == ["api", "conversations"]
            and path_parts[3] == "rename"
        ):
            if not self.conversation_store:
                self._send_json({"error": "Conversation store unavailable"}, status=503)
                return
            data = self._read_json_body()
            renamed = self.conversation_store.rename_conversation(
                int(path_parts[2]), data.get("title", "")
            )
            if not renamed:
                self._send_json({"error": "Conversation not found or invalid title"}, status=400)
                return
            self._send_json({"conversation": renamed})
            return

        self._send_json({"error": "Not Found"}, status=404)

    def do_PUT(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if (
            len(path_parts) == 4
            and path_parts[:2] == ["api", "conversations"]
            and path_parts[3] == "rename"
        ):
            if not self.conversation_store:
                self._send_json({"error": "Conversation store unavailable"}, status=503)
                return
            data = self._read_json_body()
            renamed = self.conversation_store.rename_conversation(
                int(path_parts[2]), data.get("title", "")
            )
            if not renamed:
                self._send_json({"error": "Conversation not found or invalid title"}, status=400)
                return
            self._send_json({"conversation": renamed})
            return

        self._send_json({"error": "Not Found"}, status=404)

    def do_DELETE(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if len(path_parts) == 3 and path_parts[:2] == ["api", "conversations"]:
            deleted = (
                self.conversation_store.delete_conversation(int(path_parts[2]))
                if self.conversation_store
                else False
            )
            if not deleted:
                self._send_json({"error": "Conversation not found"}, status=404)
                return
            self._send_json({"status": "deleted"})
            return

        self._send_json({"error": "Not Found"}, status=404)

    def _normalize_model(self, provider_name):
        lower = str(provider_name or "").lower()
        if "ollama" in lower or "offline" in lower:
            return "offline"
        if "limited" in lower:
            return "limited"
        return "online"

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

    def handle_chat(
        self, user_message, conversation_id=None, private_mode=False, web_search=False, stream=False
    ):
        """\n        Unified core chat handler used by both normal and streaming endpoints\n        Single logic path for all chat operations\n"""
        if not user_message:
            return {"error": "Message is required", "status": 400}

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

        response_text = self._cached_response(
            user_message,
            prior_messages,
            private_mode=is_private,
            brain=brain,
            cache_scope=f"conversation:{conversation_id}",
            web_search=web_search,
            request_id=request_id,
        )

        provider_name = (brain.last_provider if brain else None) or "normal"

        # Store messages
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
            "tokens_used": self.estimate_tokens(user_message + response_text),
            "status": "success",
            "web_search": web_search,
            "request_id": request_id,
            "profile": self._profile_payload(brain),
            "conversation": response_conversation,
            "messages": [user_entry, ai_entry],
        }

    def estimate_tokens(self, text):
        return max(1, len(text) // 4)

    def get_usage_stats(self):
        try:
            return self.usage_tracker.get_usage_stats()
        except Exception as error:
            logging.warning("Failed to get usage stats: %s", error)
            return {"error": "Usage stats are temporarily unavailable."}


def run_server(port=8080):
    print(f"Starting Helx AI Server on port {port}")
    print(f"Serving UI from: {UI_FILE}")

    server_address = ("0.0.0.0", port)
    httpd = ThreadingHTTPServer(server_address, HelxHTTPRequestHandler)

    print(f"Server running at: http://localhost:{port}")
    print("Press Ctrl+C to stop the server")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\\nStopping server...")
        httpd.shutdown()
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

    server_thread = threading.Thread(target=run_server, args=(port,), daemon=True)
    server_thread.start()

    open_browser(port)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\\nGoodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
