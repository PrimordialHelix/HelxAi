import json
import logging
from pathlib import Path
from urllib.parse import urlparse


class ServerHelpersMixin:
    """HTTP response, SSE streaming, payload parsing, and status formatting helpers."""

    def _is_allowed_origin(self, origin):
        if not origin or not isinstance(origin, str):
            return False
        parsed = urlparse(origin.strip())
        if parsed.scheme not in {"http", "https"}:
            return False
        allowed_hosts = {"localhost", "127.0.0.1"}
        remote_mgr = getattr(self, "remote_auth_manager", None)
        if remote_mgr is not None and remote_mgr.active and remote_mgr.lan_ip:
            allowed_hosts.add(remote_mgr.lan_ip)
        if parsed.hostname not in allowed_hosts:
            return False
        if parsed.path or parsed.params or parsed.query or parsed.fragment:
            return False
        if parsed.username or parsed.password:
            return False
        return True

    def _apply_cors_headers(self):
        origin = ""
        if getattr(self, "headers", None) is not None:
            origin = self.headers.get("Origin", "") or ""
        if self._is_allowed_origin(origin):
            self.send_header("Access-Control-Allow-Origin", origin.strip())
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Content-Type, Authorization, X-Helx-Remote-Token, X-Helx-Remote-Pin",
            )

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
                logging.debug("Client disconnected while HelxAI was writing a response.")
                self.close_connection = True
                return False
            raise

    def _serve_static_file(self, file_path, content_type):
        ui_root = Path(self.UI_FILE).resolve().parent
        try:
            resolved = Path(file_path).resolve()
        except OSError:
            self._send_json({"error": "Asset not found"}, status=404)
            return
        if not resolved.is_relative_to(ui_root):
            self._send_json({"error": "Forbidden"}, status=403)
            return
        try:
            payload = resolved.read_bytes()
        except OSError:
            self._send_json({"error": "Asset not found"}, status=404)
            return
        try:
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self._apply_cors_headers()
            self.end_headers()
            self._safe_write_bytes(payload)
        except OSError as error:
            if not self._is_client_disconnect(error):
                raise

    def _send_json(self, payload, status=200, extra_headers=None):
        try:
            self.send_response(status)
            self.send_header("Content-type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self._apply_cors_headers()
            if extra_headers:
                for key, value in extra_headers.items():
                    self.send_header(key, value)
            self.end_headers()
            json_data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            self._safe_write_bytes(json_data.encode("utf-8"))
        except (ValueError, TypeError) as error:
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
                return False
            if not self._safe_write_bytes(f"data: {data}\n\n".encode("utf-8")):
                return False
            try:
                self.wfile.flush()
            except OSError as flush_error:
                if self._is_client_disconnect(flush_error):
                    logging.debug("Client disconnected during flush.")
                    self.close_connection = True
                    return False
                raise
            return True
        except OSError as error:
            if self._is_client_disconnect(error):
                self.close_connection = True
                return False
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

    def _normalize_model(self, provider_name):
        lower = str(provider_name or "").lower()
        if "ollama" in lower or "offline" in lower:
            return "offline"
        if "limited" in lower:
            return "limited"
        return "online"

    def estimate_tokens(self, text):
        return max(1, len(text) // 4)

    def get_usage_stats(self):
        try:
            return self.usage_tracker.get_usage_stats()
        except Exception as error:
            logging.warning("Failed to get usage stats: %s", error)
            return {"error": "Usage stats are temporarily unavailable."}
