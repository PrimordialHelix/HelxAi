import logging
import os
import time
import traceback
from urllib.parse import parse_qs, urlparse

from helxai.config import load_user_settings, save_user_settings
from helxai.speech.speech_to_text import transcribe_speech
from helxai.speech.text_to_speech import speak_text
from helxai.system.hardware import get_hardware_profile
from helxai.tools.google_search import search_google


class ServerRoutesMixin:
    """HTTP route dispatchers for the Helx web UI and JSON API."""

    def do_OPTIONS(self):
        self.send_response(204)
        self._apply_cors_headers()
        self.end_headers()

    def _parse_conversation_id(self, raw_id):
        try:
            return int(raw_id)
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid conversation ID") from error

    def _handle_rename_conversation(self, raw_id):
        if not self.conversation_store:
            self._send_json({"error": "Conversation store unavailable"}, status=503)
            return
        try:
            conversation_id = self._parse_conversation_id(raw_id)
            data = self._read_json_body()
        except ValueError as error:
            self._send_json({"error": str(error)}, status=400)
            return

        title = data.get("title", "")
        if not isinstance(title, str):
            self._send_json({"error": "Title must be a string"}, status=400)
            return

        renamed = self.conversation_store.rename_conversation(conversation_id, title)
        if not renamed:
            self._send_json({"error": "Conversation not found or invalid title"}, status=400)
            return
        self._send_json({"conversation": renamed})

    def do_GET(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if parsed_path.path == "/":
            self._serve_static_file(self.UI_FILE, "text/html")
            return

        if parsed_path.path == "/styles.css":
            self._serve_static_file(self.UI_STYLES_FILE, "text/css")
            return

        if parsed_path.path == "/app.js":
            self._serve_static_file(self.UI_SCRIPT_FILE, "application/javascript")
            return

        if parsed_path.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        if parsed_path.path == "/api/health":
            self._send_json({"status": "ok"})
            return

        if parsed_path.path == "/api/status":
            model = "HELX-ready"
            provider_status = {}
            usage_status = self.usage_tracker.get_status()
            total_tokens = sum(
                int(value or 0) for value in (usage_status.get("total", {}) or {}).values()
            )
            orchestrator = self._get_orchestrator()
            last_trace = getattr(orchestrator, "last_trace", None) or {}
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
                    "route": last_trace.get("route", []),
                    "latency_ms": last_trace.get("latency_ms", 0),
                    "avatar_state": last_trace.get("avatar_state", {}),
                    "profile": self._profile_payload(self.brain),
                }
            )
            return

        if parsed_path.path == "/api/usage":
            self._send_json(self.get_usage_stats())
            return

        if parsed_path.path == "/api/voice/status":
            self._send_json({"voice_input": True, "voice_output": True})
            return

        if parsed_path.path == "/api/hardware":
            self._send_json(get_hardware_profile(self._get_model_manager().models_dir))
            return

        if parsed_path.path == "/api/settings":
            self._send_json(load_user_settings())
            return

        if parsed_path.path == "/api/models":
            payload = self._get_model_manager().get_status()
            has_hosted_key = any(
                bool(os.getenv(key, "").strip())
                for key in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "CLOUDFLARE_API_TOKEN")
            )
            payload["has_hosted_provider"] = has_hosted_key
            self._send_json(payload)
            return

        if parsed_path.path == "/api/models/search":
            params = parse_qs(parsed_path.query)
            query = (params.get("q") or [""])[0]
            source = (params.get("source") or ["huggingface"])[0]
            repo = (params.get("repo") or [""])[0].strip()
            try:
                if repo:
                    payload = self._get_model_manager().list_repo_gguf_files(repo)
                else:
                    payload = self._get_model_manager().search_models(query=query, source=source)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            except Exception as error:
                logging.warning("model_search_error error=%s", error)
                self._send_json({"error": "Model search failed", "results": []}, status=502)
                return
            self._send_json(payload)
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
                    conversation = self.conversation_store.get_conversation(
                        self._parse_conversation_id(path_parts[2])
                    )
                except ValueError as error:
                    logging.warning("Invalid conversation_id in GET %r: %s", path_parts[2], error)
            if not conversation or conversation.get("is_private"):
                self._send_json({"error": "Conversation not found"}, status=404)
                return
            self._send_json({"conversation": conversation})
            return

        self._send_json({"error": "Not Found"}, status=404)

    def do_POST(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if parsed_path.path == "/api/chat":
            try:
                data = self._read_json_body()
                raw_message = data.get("message", "")
                if not isinstance(raw_message, str):
                    raise ValueError("Message must be a string")
                user_message = raw_message.strip()
                conversation_id = data.get("conversation_id")
                requested_private = bool(data.get("private_chat", False))
                web_search = bool(data.get("web_search", False))
                mode = data.get("mode", "normal")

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
                    mode=mode,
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
                raw_message = data.get("message", "")
                if not isinstance(raw_message, str):
                    raise ValueError("Message must be a string")
                user_message = raw_message.strip()
                conversation_id = data.get("conversation_id")
                requested_private = bool(data.get("private_chat", False))
                web_search = bool(data.get("web_search", False))
                mode = data.get("mode", "normal")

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
                    mode=mode,
                )

                if "error" in result:
                    self._send_json(result, status=result.get("status", 400))
                    return

                if not self._write_sse_event("status", {"message": "Streaming response..."}):
                    return
                response_text = result["response"]
                chunk_size = 32
                for index in range(0, len(response_text), chunk_size):
                    if not self._write_sse_event("chunk", response_text[index : index + chunk_size]):
                        return
                    time.sleep(0.005)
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
            if title is not None and not isinstance(title, str):
                self._send_json({"error": "Title must be a string"}, status=400)
                return
            conversation = self.conversation_store.create_conversation(
                title=title, is_private=bool(data.get("is_private", False))
            )
            conversation = self._seed_opening_message(conversation)
            self._send_json({"conversation": conversation}, status=201)
            return

        if parsed_path.path == "/api/settings":
            try:
                data = self._read_json_body()
                payload = save_user_settings(data)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(payload)
            return

        if parsed_path.path == "/api/models/download":
            try:
                data = self._read_json_body()
                model_id = data.get("model_id")
                repo = data.get("repo")
                filename = data.get("filename")
                progress = self._get_model_manager().start_download(
                    model_id=model_id,
                    repo=repo,
                    filename=filename,
                )
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            except RuntimeError as error:
                self._send_json({"error": str(error)}, status=409)
                return
            self._send_json({"download": progress}, status=202)
            return

        if parsed_path.path == "/api/models/cancel":
            progress = self._get_model_manager().cancel_download()
            self._send_json({"download": progress})
            return

        if parsed_path.path == "/api/models/select":
            try:
                data = self._read_json_body()
                model_id = data.get("model_id")
                status = self._get_model_manager().select_model(model_id)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(status)
            return

        if parsed_path.path == "/api/models/unload":
            status = self._get_model_manager().unload_model()
            self._send_json(status)
            return

        if parsed_path.path == "/api/tts":
            try:
                data = self._read_json_body()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            payload = speak_text(
                str(data.get("text", "")), blocking=bool(data.get("blocking", False))
            )
            self._send_json(payload)
            return

        if parsed_path.path == "/api/stt":
            try:
                data = self._read_json_body()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            payload = transcribe_speech(data.get("transcript"))
            self._send_json(payload)
            return

        if parsed_path.path == "/api/tools/google-search":
            try:
                data = self._read_json_body()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            query = str(data.get("query", ""))
            try:
                results = search_google(query)
                self._send_json({"query": query, "results": results})
            except Exception as error:
                logging.exception("google_search_error error=%s", error)
                self._send_json({"query": query, "results": [], "error": str(error)}, status=500)
            return

        if parsed_path.path == "/api/tools/local-action":
            try:
                data = self._read_json_body()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            query = str(data.get("query", ""))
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
            self._handle_rename_conversation(path_parts[2])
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
            self._handle_rename_conversation(path_parts[2])
            return

        self._send_json({"error": "Not Found"}, status=404)

    def do_DELETE(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]

        if len(path_parts) == 3 and path_parts[:2] == ["api", "conversations"]:
            try:
                conversation_id = self._parse_conversation_id(path_parts[2])
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            deleted = (
                self.conversation_store.delete_conversation(conversation_id)
                if self.conversation_store
                else False
            )
            if not deleted:
                self._send_json({"error": "Conversation not found"}, status=404)
                return
            self._send_json({"status": "deleted"})
            return

        self._send_json({"error": "Not Found"}, status=404)
