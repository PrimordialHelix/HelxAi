import logging
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse

from helxai.brain.adaptive_router import (
    evaluate_adaptive_route,
    load_adaptive_model_switch,
    save_adaptive_model_switch,
)
from helxai.brain.tool_loop import build_tool_catalog, get_tool_loop_manager
from helxai.core.config import load_user_settings, save_user_settings
from helxai.core.hardware import get_hardware_profile
from helxai.core.updates import check_for_updates
from helxai.features.benchmark import BenchmarkRunner
from helxai.features.coding_agent import CodeWorkspace, extract_proposed_edits
from helxai.features.mcp import McpClient, McpError, McpServerStore
from helxai.features.remote import RemotePairingManager
from helxai.features.speech.speech_to_text import transcribe_speech
from helxai.features.speech.text_to_speech import speak_text
from helxai.features.tools.google_search import search_google
from helxai.providers.local_runtime import get_local_runtime_manager
from helxai.providers.registry import ProviderRegistry
from helxai.providers.runtime_installer import get_runtime_installer


class ServerRoutesMixin:
    """HTTP route dispatchers for the Helx web UI and JSON API."""

    code_workspace_instance = None
    benchmark_runner_instance = None
    remote_manager_instance = None
    remote_auth_manager = None
    provider_registry_instance = None
    local_runtime_instance = None
    mcp_store_instance = None

    def _compute_adaptive_decision(self, user_message, *, mode="normal", thinking_mode=None):
        try:
            model_status = self._get_model_manager().get_status()
            installed_models = [m for m in model_status.get("models", []) if m.get("installed")]
            active_model_id = model_status.get("active_model")
        except Exception:
            installed_models = []
            active_model_id = None
        try:
            configured_providers = [
                p for p in self._get_provider_registry().list_providers() if p.get("configured")
            ]
        except Exception:
            configured_providers = []

        decision = evaluate_adaptive_route(
            user_message,
            thinking_mode=thinking_mode or "auto",
            mode=str(mode or "normal"),
            installed_models=installed_models,
            configured_providers=configured_providers,
            active_model_id=active_model_id,
        )
        switched = decision.get("switched_to")
        if isinstance(switched, dict) and switched.get("kind") == "local" and switched.get("id"):
            try:
                self._get_model_manager().select_model(switched["id"])
            except Exception:
                decision["switched_to"] = None
        return decision

    @classmethod
    def _get_code_workspace(cls):
        if cls.code_workspace_instance is None:
            cls.code_workspace_instance = CodeWorkspace()
        return cls.code_workspace_instance

    @classmethod
    def _get_benchmark_runner(cls):
        if cls.benchmark_runner_instance is None:
            cls.benchmark_runner_instance = BenchmarkRunner()
        return cls.benchmark_runner_instance

    @classmethod
    def _get_remote_manager(cls):
        if cls.remote_manager_instance is None:
            cls.remote_manager_instance = RemotePairingManager()
        return cls.remote_manager_instance

    @classmethod
    def _get_provider_registry(cls):
        if cls.provider_registry_instance is None:
            cls.provider_registry_instance = ProviderRegistry()
        return cls.provider_registry_instance

    @classmethod
    def _get_local_runtime(cls):
        if cls.local_runtime_instance is not None:
            return cls.local_runtime_instance
        return get_local_runtime_manager()

    @classmethod
    def _get_mcp_store(cls):
        if cls.mcp_store_instance is None:
            cls.mcp_store_instance = McpServerStore()
        return cls.mcp_store_instance

    def _enforce_remote_auth(self, path):
        remote_mgr = getattr(self, "remote_auth_manager", None)
        if remote_mgr is None:
            return True
        if path in {"/api/remote/start", "/api/remote/stop"}:
            self._send_json(
                {"error": "Remote access can only be started or stopped on the host device"},
                status=403,
            )
            return False
        if path.startswith("/api/") and path not in {"/api/health", "/api/remote/pair"}:
            if not remote_mgr.is_authorized(self.headers):
                self._send_json(
                    {"error": "Remote pairing PIN or session token required", "auth_required": True},
                    status=401,
                )
                return False
        return True

    def _read_optional_json_body(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            raise ValueError("Invalid Content-Length")
        if content_length == 0:
            return {}
        return self._read_json_body()

    def _read_json_body_limited(self, max_bytes=5 * 1024 * 1024):
        import json as _json

        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            raise ValueError("Invalid Content-Length")
        if content_length <= 0:
            raise ValueError("JSON body is required")
        if content_length > max_bytes:
            self.close_connection = True
            raise ValueError(f"JSON body exceeds {max_bytes // (1024 * 1024)} MB")
        raw = self.rfile.read(content_length)
        try:
            payload = _json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, _json.JSONDecodeError) as error:
            raise ValueError("Request body must contain valid UTF-8 JSON") from error
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def _run_compare_target(self, target, prompt):
        start = time.perf_counter()
        reply = ""
        error_text = None
        try:
            if hasattr(self.brain, "respond_for_target"):
                reply = self.brain.respond_for_target(prompt, target=target)
            else:
                reply = self.brain.respond(f"[Target: {target}]\n{prompt}", private_mode=True)
        except Exception as error:
            error_text = str(error)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 1)
        tokens = self.estimate_tokens(reply) if reply else 0
        tps = round(tokens / max(latency_ms / 1000.0, 0.001), 1) if tokens > 0 else 0.0
        return {
            "target": target,
            "response": reply,
            "latency_ms": latency_ms,
            "tokens": tokens,
            "tokens_per_sec": tps,
            "error": error_text,
        }

    @staticmethod
    def _build_coding_prompt(user_message, context_text, small_model=False):
        if small_model:
            return (
                "You are a local coding assistant. Be brief. "
                "To edit a file, output a fenced block starting with ```edit:relative/path "
                "containing the full updated file.\n\n"
                f"{context_text}\n\nRequest: {user_message}"
            )
        return (
            "You are HelxAI Coding Agent working strictly inside the selected workspace. "
            "Explain your plan briefly. Whenever you propose a file change, emit a fenced "
            "code block with header ```edit:<relative/path> containing the complete updated "
            "file content.\n\n"
            f"{context_text}\n\nUser request: {user_message}"
        )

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
            self._drain_request_body()
            self._send_json({"error": "Conversation store unavailable"}, status=503)
            return
        try:
            conversation_id = self._parse_conversation_id(raw_id)
        except ValueError as error:
            self._drain_request_body()
            self._send_json({"error": str(error)}, status=400)
            return
        try:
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
        if not self._enforce_remote_auth(parsed_path.path):
            return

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
            compact_status = self._compact_provider_status(provider_status)
            if isinstance(compact_status, dict) and provider_status.get("last_error"):
                compact_status["last_error"] = provider_status.get("last_error")
            configured_providers = [
                p for p in self._get_provider_registry().list_providers() if p.get("configured")
            ]
            self._send_json(
                {
                    "status": "ok",
                    "model": model,
                    "tokens": total_tokens,
                    "provider_status": compact_status,
                    "configured_providers": configured_providers,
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
            payload = load_user_settings()
            if isinstance(payload.get("settings"), dict):
                payload["settings"]["adaptive_model_switch"] = load_adaptive_model_switch()
            registry = self._get_provider_registry()
            masked = dict(payload.get("api_keys", {}))
            masked.update(registry.get_masked_secrets())
            payload["api_keys"] = masked
            self._send_json(payload)
            return

        if parsed_path.path == "/api/providers":
            self._send_json({"providers": self._get_provider_registry().list_providers()})
            return

        if parsed_path.path == "/api/runtime/status":
            self._send_json(self._get_local_runtime().get_status())
            return

        if parsed_path.path == "/api/runtime/install/status":
            self._send_json(get_runtime_installer().get_status())
            return

        if parsed_path.path == "/api/updates/check":
            self._send_json(check_for_updates())
            return

        if parsed_path.path == "/api/mcp/servers":
            servers = self._get_mcp_store().list_servers()
            total_tools = sum(
                int(s.get("tool_count") or len(s.get("tools") or []))
                for s in servers
                if s.get("enabled", True)
            )
            self._send_json({"servers": servers, "total_tools": total_tools})
            return

        if parsed_path.path == "/api/models":
            payload = self._get_model_manager().get_status()
            payload["has_hosted_provider"] = self._get_provider_registry().has_any_hosted_key()
            payload["runtime"] = self._get_local_runtime().get_status()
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
            params = parse_qs(parsed_path.query)
            include_messages = (params.get("include_messages") or [""])[0].strip().lower() in {
                "1",
                "true",
                "yes",
            }
            if self.conversation_store:
                items = self.conversation_store.list_conversations()
                conversations = (
                    items
                    if include_messages
                    else [self._conversation_summary(item) for item in items]
                )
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

        if parsed_path.path == "/api/code/tree":
            self._send_json(self._get_code_workspace().get_status())
            return

        if parsed_path.path == "/api/code/file":
            params = parse_qs(parsed_path.query)
            rel_path = (params.get("path") or [""])[0]
            try:
                payload = self._get_code_workspace().read_file(rel_path)
            except PermissionError as error:
                self._send_json({"error": str(error)}, status=403)
                return
            except FileNotFoundError as error:
                self._send_json({"error": str(error)}, status=404)
                return
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(payload)
            return

        if parsed_path.path == "/api/benchmark/history":
            runner = self._get_benchmark_runner()
            history = list(reversed(runner.load_history()))
            hardware = get_hardware_profile(self._get_model_manager().models_dir)
            self._send_json({"history": history, "hardware": hardware})
            return

        if parsed_path.path == "/api/remote/status":
            status = self._get_remote_manager().get_status()
            if getattr(self, "remote_auth_manager", None) is not None:
                status = {
                    "active": status["active"],
                    "url": status["url"],
                    "lan_ip": status["lan_ip"],
                    "port": status["port"],
                    "paired": True,
                }
            self._send_json(status)
            return

        self._send_json({"error": "Not Found"}, status=404)

    def do_POST(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]
        if not self._enforce_remote_auth(parsed_path.path):
            return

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
                thinking_mode = data.get("thinking_mode")
                if thinking_mode is not None and (
                    not isinstance(thinking_mode, str)
                    or thinking_mode.strip().lower() not in {"off", "auto", "low", "medium", "high"}
                ):
                    raise ValueError(
                        "thinking_mode must be 'off', 'auto', 'low', 'medium', or 'high'"
                    )

                logging.info(
                    "chat_post_received conv=%s message_length=%s",
                    conversation_id,
                    len(user_message),
                )

                adaptive_decision = self._compute_adaptive_decision(
                    user_message,
                    mode=mode,
                    thinking_mode=thinking_mode,
                )
                effective_thinking = (
                    adaptive_decision["thinking_mode"]
                    if (thinking_mode is None or str(thinking_mode).strip().lower() == "auto")
                    else thinking_mode
                )
                result = self.handle_chat(
                    user_message,
                    conversation_id=conversation_id,
                    private_mode=requested_private,
                    web_search=web_search,
                    mode=mode,
                    thinking_mode=effective_thinking,
                )

                if "error" in result:
                    self._send_json(result, status=result.get("status", 400))
                    return

                result["adaptive_decision"] = adaptive_decision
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
                thinking_mode = data.get("thinking_mode")
                if thinking_mode is not None and (
                    not isinstance(thinking_mode, str)
                    or thinking_mode.strip().lower() not in {"off", "auto", "low", "medium", "high"}
                ):
                    raise ValueError(
                        "thinking_mode must be 'off', 'auto', 'low', 'medium', or 'high'"
                    )

                logging.info(
                    "chat_stream_received conv=%s message_length=%s",
                    conversation_id,
                    len(user_message),
                )

                adaptive_decision = self._compute_adaptive_decision(
                    user_message,
                    mode=mode,
                    thinking_mode=thinking_mode,
                )
                effective_thinking = (
                    adaptive_decision["thinking_mode"]
                    if (thinking_mode is None or str(thinking_mode).strip().lower() == "auto")
                    else thinking_mode
                )
                norm_mode = str(mode or "normal").strip().lower()
                approval_mode = str(data.get("approval_mode") or "ask").strip().lower()

                if norm_mode in {"agent", "code"}:
                    if not self._write_sse_event("status", {"message": "Running agent tools..."}):
                        return
                    workspace = self._get_code_workspace() if norm_mode == "code" else None
                    catalog = build_tool_catalog(
                        norm_mode,
                        workspace=workspace,
                        mcp_store=self._get_mcp_store(),
                    )
                    brain = self._brain_for_conversation(conversation_id or "agent")
                    router = getattr(brain, "model_router", None) if brain is not None else None

                    def _loop_generate(_prompt, history):
                        if router is not None and hasattr(router, "generate"):
                            reply, _prov, _tok = router.generate(
                                _prompt,
                                conversation_history=history,
                                log_response=not requested_private,
                            )
                            return str(reply or "")
                        fallback = self.handle_chat(
                            _prompt,
                            conversation_id=conversation_id,
                            private_mode=requested_private,
                            mode="normal",
                            thinking_mode=effective_thinking,
                        )
                        return str(fallback.get("response") or "")

                    loop_res = get_tool_loop_manager().run(
                        user_message,
                        generate_fn=_loop_generate,
                        catalog=catalog,
                        approval_mode=approval_mode,
                        on_event=self._write_sse_event,
                    )
                    response_text = str(loop_res.get("response") or "")
                    if response_text:
                        if not self._write_sse_event("chunk", response_text):
                            return
                    done_payload = {
                        "response": response_text,
                        "status": "success",
                        "mode": norm_mode,
                        "thinking_mode": effective_thinking,
                        "adaptive_decision": adaptive_decision,
                        "tool_steps": loop_res.get("steps", []),
                        "pending_approval": loop_res.get("pending_approval"),
                        "provider": getattr(router, "current_provider", "agent") or "agent",
                        "route": [f"tool_loop:{norm_mode}"],
                    }
                    self._write_sse_event("done", done_payload)
                    self.close_connection = True
                    return

                if self._should_use_live_stream(
                    user_message,
                    mode=mode,
                    web_search=web_search,
                ):
                    live_result = self.stream_chat(
                        user_message,
                        conversation_id=conversation_id,
                        private_mode=requested_private,
                        thinking_mode=effective_thinking,
                        emit_event=self._write_sse_event,
                    )
                    if live_result is not None:
                        if live_result.get("aborted"):
                            self.close_connection = True
                            return
                        if "error" in live_result:
                            self._send_json(live_result, status=live_result.get("status", 400))
                            return
                        live_result["adaptive_decision"] = adaptive_decision
                        self._write_sse_event("done", live_result)
                        self.close_connection = True
                        return

                result = self.handle_chat(
                    user_message,
                    conversation_id=conversation_id,
                    private_mode=requested_private,
                    web_search=web_search,
                    stream=True,
                    mode=mode,
                    thinking_mode=effective_thinking,
                )

                if "error" in result:
                    self._send_json(result, status=result.get("status", 400))
                    return

                result["adaptive_decision"] = adaptive_decision
                if not self._write_sse_event("status", {"message": "Streaming response..."}):
                    return
                thinking_text = str(result.get("thinking") or "").strip()
                if thinking_text and result.get("thinking_mode") != "off":
                    if not self._write_sse_event(
                        "thinking",
                        {
                            "text": thinking_text,
                            "duration_ms": float(result.get("thinking_duration_ms") or 0.0),
                            "mode": result.get("thinking_mode", "auto"),
                        },
                    ):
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

        if parsed_path.path == "/api/conversations/import":
            if not self.conversation_store:
                self._send_json({"error": "Conversation store unavailable"}, status=503)
                return
            try:
                data = self._read_json_body_limited(max_bytes=5 * 1024 * 1024)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            raw_conversations = data.get("conversations")
            if not isinstance(raw_conversations, list):
                self._send_json(
                    {"error": "Backup payload must contain a 'conversations' list"},
                    status=400,
                )
                return
            try:
                result = self.conversation_store.import_conversations(raw_conversations)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json({"status": "ok", **result})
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
                if "adaptive_model_switch" in data:
                    adaptive_enabled = save_adaptive_model_switch(
                        bool(data.get("adaptive_model_switch"))
                    )
                else:
                    adaptive_enabled = load_adaptive_model_switch()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            if isinstance(payload.get("settings"), dict):
                payload["settings"]["adaptive_model_switch"] = adaptive_enabled
            registry = self._get_provider_registry()
            masked = dict(payload.get("api_keys", {}))
            masked.update(registry.get_masked_secrets())
            payload["api_keys"] = masked
            self._send_json(payload)
            return

        if parsed_path.path == "/api/agent/tool-approve":
            try:
                data = self._read_json_body()
                approval_id = str(data.get("approval_id") or "").strip()
                approved = bool(data.get("approved", False))
                outcome = get_tool_loop_manager().resolve_approval(
                    approval_id,
                    approved=approved,
                )
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            except KeyError as error:
                self._send_json({"error": str(error)}, status=404)
                return
            self._send_json(outcome)
            return

        if parsed_path.path == "/api/settings/api-keys":
            try:
                data = self._read_json_body()
                provider = data.get("provider", "")
                api_key = data.get("api_key", "")
                base_url = data.get("base_url")
                model = data.get("model")
                account_id = data.get("account_id")
                registry = self._get_provider_registry()
                updated = registry.set_api_key(
                    provider,
                    api_key,
                    base_url=base_url,
                    model=model,
                    account_id=account_id,
                )
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(
                {
                    "provider": updated,
                    "api_keys": registry.get_masked_secrets(),
                }
            )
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

        if parsed_path.path == "/api/models/import-local":
            try:
                data = self._read_json_body()
                file_path = data.get("path")
                display_name = data.get("name")
                status = self._get_model_manager().import_local_gguf(
                    file_path=file_path,
                    display_name=display_name,
                )
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(status, status=201)
            return

        if parsed_path.path == "/api/models/pick-file":
            self._drain_request_body()
            from helxai.desktop import pick_gguf_file

            picked = pick_gguf_file()
            if picked:
                self._send_json({"path": picked, "cancelled": False})
            else:
                self._send_json({"path": "", "cancelled": True})
            return

        if parsed_path.path == "/api/runtime/install":
            self._drain_request_body()
            status = get_runtime_installer().start_install()
            self._send_json(status, status=202)
            return

        if parsed_path.path == "/api/runtime/install/cancel":
            self._drain_request_body()
            self._send_json(get_runtime_installer().cancel_install())
            return

        if (
            len(path_parts) == 4
            and path_parts[:2] == ["api", "providers"]
            and path_parts[3] == "test"
        ):
            self._drain_request_body()
            provider_id = path_parts[2]
            try:
                result = self._get_provider_registry().test_provider(provider_id)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(result, status=200 if result.get("ok") else 502)
            return

        if parsed_path.path == "/api/models/select":
            try:
                data = self._read_json_body()
                model_id = data.get("model_id")
                manager = self._get_model_manager()
                status = manager.select_model(model_id)
                target_path = manager.model_path(model_id)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            runtime = self._get_local_runtime()
            user_settings = load_user_settings().get("settings", {})
            auto_start = bool(user_settings.get("auto_start_runtime", True))
            runtime_status = runtime.get_status()
            if auto_start and runtime_status.get("binary_found"):
                try:
                    runtime_status = runtime.start(
                        target_path,
                        settings=user_settings,
                        allowed_dir=target_path.parent,
                    )
                except (ValueError, FileNotFoundError, RuntimeError, OSError) as error:
                    status["runtime_error"] = str(error)
                    runtime_status = runtime.get_status()
            status["runtime"] = runtime_status
            self._send_json(status)
            return

        if parsed_path.path == "/api/models/unload":
            runtime_status = self._get_local_runtime().unload()
            status = self._get_model_manager().unload_model()
            status["runtime"] = runtime_status
            self._send_json(status)
            return

        if parsed_path.path == "/api/code/workspace":
            try:
                data = self._read_json_body()
                payload = self._get_code_workspace().set_workspace(data.get("path", ""))
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(payload)
            return

        if parsed_path.path == "/api/code/chat":
            try:
                data = self._read_json_body()
                raw_message = data.get("message", "")
                if not isinstance(raw_message, str) or not raw_message.strip():
                    raise ValueError("Message must be a non-empty string")
                user_message = raw_message.strip()
                permission_mode = str(data.get("permission_mode", "ask")).strip().lower()
                if permission_mode not in {"ask", "auto"}:
                    raise ValueError("permission_mode must be 'ask' or 'auto'")
                small_model = bool(data.get("small_model", False))
                active_file = data.get("active_file")
                if active_file is not None and not isinstance(active_file, str):
                    raise ValueError("active_file must be a string")
                workspace = self._get_code_workspace()
                ctx = workspace.build_context(
                    user_message,
                    active_file=active_file,
                    small_model=small_model,
                )
            except PermissionError as error:
                self._send_json({"error": str(error)}, status=403)
                return
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return

            prompt = self._build_coding_prompt(
                user_message,
                ctx["context_text"],
                small_model=small_model,
            )
            try:
                reply = self.brain.respond(prompt, private_mode=True)
            except Exception as error:
                logging.exception("code_chat_error error=%s", error)
                self._send_json(
                    {"error": "Coding agent failed to generate a response."},
                    status=500,
                )
                return

            edits = []
            blocked_edits = []
            for rel_path, new_content in extract_proposed_edits(reply):
                try:
                    staged = workspace.propose_edit(rel_path, new_content)
                    if permission_mode == "auto":
                        staged = workspace.apply_edit(staged["id"])
                    edits.append(staged)
                except (PermissionError, ValueError) as error:
                    blocked_edits.append({"path": rel_path, "error": str(error)})

            self._send_json(
                {
                    "response": reply,
                    "edits": edits,
                    "blocked_edits": blocked_edits,
                    "permission_mode": permission_mode,
                    "small_model": small_model,
                    "context_chars": ctx["char_count"],
                    "snippets": ctx["snippets"],
                    "provider": getattr(self.brain, "last_provider", "local")
                    if self.brain
                    else "local",
                }
            )
            return

        if parsed_path.path == "/api/code/apply":
            try:
                data = self._read_json_body()
                edit_id = data.get("edit_id", "")
                if not isinstance(edit_id, str) or not edit_id.strip():
                    raise ValueError("edit_id is required")
                applied = self._get_code_workspace().apply_edit(edit_id.strip())
            except KeyError as error:
                self._send_json({"error": str(error)}, status=404)
                return
            except PermissionError as error:
                self._send_json({"error": str(error)}, status=403)
                return
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json({"edit": applied, "status": "applied"})
            return

        if parsed_path.path == "/api/code/reject":
            try:
                data = self._read_json_body()
                edit_id = data.get("edit_id", "")
                if not isinstance(edit_id, str) or not edit_id.strip():
                    raise ValueError("edit_id is required")
                rejected = self._get_code_workspace().reject_edit(edit_id.strip())
            except KeyError as error:
                self._send_json({"error": str(error)}, status=404)
                return
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json({"edit": rejected, "status": "rejected"})
            return

        if parsed_path.path == "/api/compare":
            try:
                data = self._read_json_body()
                prompt = data.get("prompt", "")
                if not isinstance(prompt, str) or not prompt.strip():
                    raise ValueError("prompt must be a non-empty string")
                targets = data.get("targets")
                if (
                    not isinstance(targets, list)
                    or len(targets) != 2
                    or not all(isinstance(t, str) and t.strip() for t in targets)
                ):
                    raise ValueError("targets must be a list of 2 non-empty strings")
                cleaned_prompt = prompt.strip()
                cleaned_targets = [t.strip() for t in targets]
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return

            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [
                    pool.submit(self._run_compare_target, target, cleaned_prompt)
                    for target in cleaned_targets
                ]
                results = [future.result() for future in futures]
            self._send_json({"prompt": cleaned_prompt, "results": results})
            return

        if parsed_path.path == "/api/benchmark/run":
            try:
                data = self._read_optional_json_body()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            model_name = str(
                data.get("model")
                or self._get_model_manager().get_active_model()
                or (getattr(self.brain, "last_provider", None) if self.brain else None)
                or "local"
            )

            def _gen(prompt_text):
                return self.brain.respond(prompt_text, private_mode=True)

            payload = self._get_benchmark_runner().run(
                _gen,
                model_name=model_name,
                models_dir=self._get_model_manager().models_dir,
            )
            self._send_json(payload)
            return

        if parsed_path.path == "/api/remote/start":
            try:
                data = self._read_optional_json_body()
                req_port = int(data.get("port", 0))
                bind_host = data.get("bind_host")
                if bind_host is not None and not isinstance(bind_host, str):
                    raise ValueError("bind_host must be a string")
                status = self._get_remote_manager().start(
                    type(self),
                    port=req_port,
                    bind_host=bind_host,
                )
            except (ValueError, OSError) as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(status)
            return

        if parsed_path.path == "/api/remote/stop":
            status = self._get_remote_manager().stop()
            self._send_json(status)
            return

        if parsed_path.path == "/api/remote/pair":
            try:
                data = self._read_json_body()
                pin = str(data.get("pin", "")).strip()
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            mgr = getattr(self, "remote_auth_manager", None) or self._get_remote_manager()
            token = mgr.verify_pin(pin)
            if not token:
                self._send_json({"error": "Invalid pairing PIN"}, status=401)
                return
            cookie_val = (
                f"helx_remote_session={token}; HttpOnly; SameSite=Strict; Path=/"
            )
            self._send_json(
                {"paired": True, "token": token},
                status=200,
                extra_headers={"Set-Cookie": cookie_val},
            )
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

        if parsed_path.path == "/api/mcp/servers":
            try:
                data = self._read_json_body()
                server = self._get_mcp_store().upsert_server(data)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json({"server": server}, status=201)
            return

        if (
            len(path_parts) == 5
            and path_parts[:3] == ["api", "mcp", "servers"]
            and path_parts[4] == "test"
        ):
            server_id = path_parts[3]
            store = self._get_mcp_store()
            try:
                server = store.get_server(server_id)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            if not server:
                self._send_json({"error": "MCP server not found"}, status=404)
                return
            client = McpClient(server)
            try:
                info = client.test_connection()
                store.update_cache(server_id, status="connected", tools=info.get("tools", []))
            except (McpError, ValueError) as error:
                store.update_cache(server_id, status="error")
                self._send_json({"error": str(error), "status": "error"}, status=502)
                return
            finally:
                client.close()
            self._send_json({"server_id": server_id, **info})
            return

        if (
            len(path_parts) == 5
            and path_parts[:3] == ["api", "mcp", "servers"]
            and path_parts[4] == "call"
        ):
            server_id = path_parts[3]
            store = self._get_mcp_store()
            try:
                data = self._read_json_body()
                server = store.get_server(server_id)
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            if not server:
                self._send_json({"error": "MCP server not found"}, status=404)
                return
            if not server.get("enabled", True):
                self._send_json({"error": "MCP server is disabled"}, status=409)
                return
            tool_name = str(data.get("tool") or data.get("name") or "").strip()
            if not tool_name:
                self._send_json({"error": "tool name is required"}, status=400)
                return
            arguments = data.get("arguments", {})
            if not isinstance(arguments, dict):
                self._send_json({"error": "arguments must be a JSON object"}, status=400)
                return
            if server.get("approval_mode", "ask") == "ask" and not bool(data.get("approved", False)):
                self._send_json(
                    {
                        "error": "Approval required before running MCP tool",
                        "approval_required": True,
                        "server_id": server_id,
                        "tool": tool_name,
                    },
                    status=409,
                )
                return
            client = McpClient(server)
            try:
                client.initialize()
                result = client.call_tool(tool_name, arguments)
            except (McpError, ValueError) as error:
                self._send_json({"error": str(error)}, status=502)
                return
            finally:
                client.close()
            self._send_json({"server_id": server_id, "tool": tool_name, "result": result})
            return

        if (
            len(path_parts) == 4
            and path_parts[:2] == ["api", "conversations"]
            and path_parts[3] == "rename"
        ):
            self._handle_rename_conversation(path_parts[2])
            return

        self._drain_request_body()
        self._send_json({"error": "Not Found"}, status=404)

    def _drain_request_body(self, max_bytes: int = 65536) -> None:
        raw_len = self.headers.get("Content-Length")
        if not raw_len:
            return
        try:
            length = int(raw_len)
        except ValueError:
            return
        if 0 < length <= max_bytes:
            try:
                self.rfile.read(length)
            except OSError:
                return

    def do_PUT(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]
        if not self._enforce_remote_auth(parsed_path.path):
            return

        if (
            len(path_parts) == 4
            and path_parts[:2] == ["api", "conversations"]
            and path_parts[3] == "rename"
        ):
            self._handle_rename_conversation(path_parts[2])
            return

        self._drain_request_body()
        self._send_json({"error": "Not Found"}, status=404)

    def do_DELETE(self):
        parsed_path = urlparse(self.path)
        path_parts = [part for part in parsed_path.path.strip("/").split("/") if part]
        if not self._enforce_remote_auth(parsed_path.path):
            return

        if len(path_parts) == 4 and path_parts[:3] == ["api", "settings", "api-keys"]:
            try:
                registry = self._get_provider_registry()
                result = registry.delete_api_key(path_parts[3])
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            self._send_json(
                {
                    "provider": result,
                    "api_keys": registry.get_masked_secrets(),
                }
            )
            return

        if len(path_parts) == 4 and path_parts[:3] == ["api", "mcp", "servers"]:
            try:
                deleted = self._get_mcp_store().delete_server(path_parts[3])
            except ValueError as error:
                self._send_json({"error": str(error)}, status=400)
                return
            if not deleted:
                self._send_json({"error": "MCP server not found"}, status=404)
                return
            self._send_json({"status": "deleted", "id": path_parts[3]})
            return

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
