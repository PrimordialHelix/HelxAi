import logging
import time
import traceback
from urllib.parse import urlparse

from helxai.speech.speech_to_text import transcribe_speech
from helxai.speech.text_to_speech import speak_text
from helxai.tools.google_search import search_google


class ServerRoutesMixin:
    """HTTP route dispatchers for the Helx web UI and JSON API."""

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
            with open(self.UI_FILE, "rb") as file:
                self.wfile.write(file.read())
            return

        if parsed_path.path == "/styles.css":
            self.send_response(200)
            self.send_header("Content-type", "text/css")
            self._apply_cors_headers()
            self.end_headers()
            with open(self.UI_STYLES_FILE, "rb") as file:
                self.wfile.write(file.read())
            return

        if parsed_path.path == "/app.js":
            self.send_response(200)
            self.send_header("Content-type", "application/javascript")
            self._apply_cors_headers()
            self.end_headers()
            with open(self.UI_SCRIPT_FILE, "rb") as file:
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
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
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
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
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
            try:
                data = self._read_json_body()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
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
