import inspect
import json
import logging
import time
from typing import Dict, List, Optional, Tuple

from dotenv import load_dotenv

from helxai.brain.adaptive_router import evaluate_adaptive_route
from helxai.core.config import DATA_DIR, PROJECT_DIR, load_user_settings
from helxai.core.usage import UsageTracker
from helxai.providers import cloudflare_client, groq_client, offline_model, openrouter_client
from helxai.providers.registry import (
    HOSTED_PROVIDER_IDS,
    ProviderRegistry,
    format_provider_error,
)
from helxai.storage.memory.conversation_logger import ConversationLogger

load_dotenv(PROJECT_DIR / ".env")

logger = logging.getLogger(__name__)

_LEGACY_MODULE_PROVIDERS = {
    "groq": groq_client,
    "openrouter": openrouter_client,
    "cloudflare": cloudflare_client,
}


class _RegistryProviderAdapter:
    """Thin adapter exposing a ProviderRegistry hosted provider to ModelRouter."""

    def __init__(self, registry: ProviderRegistry, provider_id: str) -> None:
        self._registry = registry
        self.provider_id = provider_id

    def is_available(self) -> bool:
        creds = self._registry.resolve_credentials(self.provider_id)
        if not creds["api_key"]:
            return False
        spec = self._registry.get_spec(self.provider_id)
        if spec.requires_account_id and not (creds["account_id"] or creds["base_url"]):
            return False
        return True

    def generate_response(
        self,
        prompt: str,
        conversation_history: Optional[List[dict]] = None,
        system_prompt: Optional[str] = None,
        thinking_mode: Optional[str] = None,
    ) -> Tuple[str, int]:
        full_prompt = prompt
        if conversation_history:
            history_lines = []
            for item in conversation_history[-8:]:
                if isinstance(item, dict):
                    role = str(item.get("role", "user")).strip().capitalize()
                    content = str(item.get("content", "")).strip()
                    if content:
                        history_lines.append(f"{role}: {content}")
            if history_lines:
                full_prompt = "\n".join(history_lines) + f"\nUser: {prompt}"
        reply = self._registry.generate(
            self.provider_id,
            full_prompt,
            system_prompt=system_prompt,
            thinking_mode=thinking_mode,
        )
        tokens_est = max(1, len((full_prompt or "").split()) + len((reply or "").split()))
        return reply, tokens_est


class ModelRouter:
    """Route chat requests across configured providers with health tracking."""

    def __init__(self, registry: Optional[ProviderRegistry] = None):
        self.usage_tracker = UsageTracker()
        self.conversation_logger = ConversationLogger()
        self.registry = registry or ProviderRegistry()
        self.current_provider = None
        self.last_thinking = ""
        self.last_error = ""
        self.last_adaptive_decision = None
        self.max_attempts = 3
        self.retry_base_delay = 0.35
        self.health_path = DATA_DIR / "provider_health.json"
        # Keep groq first and ollama last for deterministic failover and test compatibility.
        ordered: List[Tuple[str, object]] = [
            ("groq", groq_client),
            ("openrouter", openrouter_client),
            ("cloudflare", cloudflare_client),
        ]
        for pid in HOSTED_PROVIDER_IDS:
            if pid not in _LEGACY_MODULE_PROVIDERS:
                ordered.append((pid, _RegistryProviderAdapter(self.registry, pid)))
        ordered.append(("ollama", offline_model))
        self.providers = ordered
        self.provider_priority = {name: index for index, (name, _) in enumerate(self.providers)}
        self.provider_health = self._load_health()

    def _load_health(self) -> Dict[str, Dict[str, object]]:
        default = {
            name: {
                "successes": 0,
                "failures": 0,
                "consecutive_failures": 0,
                "avg_latency_ms": 0.0,
                "attempts": 0,
                "last_check_ok": 0,
                "success_rate": 0.5,
                "last_error": "",
                "last_used": 0.0,
            }
            for name, _ in self.providers
        }
        try:
            with open(self.health_path, "r", encoding="utf-8") as file:
                loaded = json.load(file)
            if isinstance(loaded, dict):
                for name in default:
                    if isinstance(loaded.get(name), dict):
                        default[name].update(loaded[name])
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        return default

    def _save_health(self) -> None:
        self.health_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.health_path, "w", encoding="utf-8") as file:
            json.dump(self.provider_health, file, indent=2)

    @staticmethod
    def _looks_like_provider_error(response: Optional[str], tokens_used: int) -> bool:
        if not response:
            return True

        lower = response.strip().lower()
        error_markers = [
            "i'm sorry, i encountered an error",
            "i'm sorry, i cannot access",
            "provider unavailable",
            "ollama is configured as the offline provider",
            "ollama is not ready",
            "ollama is running, but it cannot see",
            "ollama is running, but the model",
        ]
        return tokens_used <= 0 and any(marker in lower for marker in error_markers)

    def _provider_score(self, provider_name: str, available: bool) -> float:
        health = self.provider_health.setdefault(
            provider_name,
            {
                "successes": 0,
                "failures": 0,
                "consecutive_failures": 0,
                "avg_latency_ms": 0.0,
                "attempts": 0,
                "last_check_ok": 0,
                "success_rate": 0.5,
                "last_error": "",
                "last_used": 0.0,
            },
        )
        success_rate = float(health.get("success_rate", 0.5) or 0.5)
        avg_latency_ms = float(health.get("avg_latency_ms", 0.0) or 0.0)
        consecutive_failures = int(health.get("consecutive_failures", 0) or 0)
        base_priority = len(self.providers) - self.provider_priority.get(provider_name, 0)
        availability_bonus = 25.0 if available else -100.0
        latency_bonus = max(0.0, 20.0 - min(avg_latency_ms, 2000.0) / 100.0)
        reliability_bonus = success_rate * 60.0
        failure_penalty = consecutive_failures * 8.0
        hosted_bonus = 8.0 if (available and provider_name in HOSTED_PROVIDER_IDS) else 0.0
        return (
            availability_bonus
            + reliability_bonus
            + latency_bonus
            + base_priority
            + hosted_bonus
            - failure_penalty
        )

    def _mark_provider_result(
        self, provider_name: str, ok: bool, latency_ms: float = 0.0, error: str = ""
    ) -> None:
        health = self.provider_health.setdefault(provider_name, {})
        successes = int(health.get("successes", 0) or 0)
        failures = int(health.get("failures", 0) or 0)
        if ok:
            successes += 1
            health["successes"] = successes
            health["consecutive_failures"] = 0
            health["last_check_ok"] = 1
            health["last_error"] = ""
            health["last_used"] = time.time()
        else:
            failures += 1
            health["failures"] = failures
            health["consecutive_failures"] = int(health.get("consecutive_failures", 0) or 0) + 1
            health["attempts"] = health.get("attempts", 0) + 1
            health["last_check_ok"] = 0
            health["last_error"] = str(error)[:300]

        total = successes + failures
        health["success_rate"] = round(successes / total, 3) if total else 0.5
        previous_latency = float(health.get("avg_latency_ms", 0.0) or 0.0)
        if latency_ms > 0:
            health["avg_latency_ms"] = round(
                (
                    latency_ms
                    if previous_latency <= 0
                    else ((previous_latency * 0.7) + (latency_ms * 0.3))
                ),
                2,
            )
        self._save_health()

    def _failsafe_response(self, prompt: str) -> str:
        text = (prompt or "").strip()
        lower = text.lower()
        if any(marker in lower for marker in ["lonely", "alone", "isolated"]):
            return "You do not have to carry that alone. I can stay with you for a minute and help you through what feels heaviest."
        if any(
            marker in lower for marker in ["exam", "deadline", "stressed", "pressure", "anxious"]
        ):
            return "Let us make this smaller and more manageable. Focus on one next step, and I can help you turn it into a simple plan."
        if "what is ai" in lower or lower.startswith("what is "):
            subject = text[8:].strip(" ?.!") if lower.startswith("what is ") else "that"
            return f"{subject.capitalize()} is something we can break down clearly. In simple terms, it means systems that use patterns and data to make useful decisions or generate outputs."
        return "I am still here, and I can help with this. If the main model is unavailable, I will fall back to a simpler answer and keep the conversation moving."

    def _check_single_provider(self, provider_name: str, provider_module) -> Dict[str, object]:
        started = time.perf_counter()
        health = self.provider_health.get(provider_name, {})
        detail: Dict[str, object] = {
            "provider": provider_name,
            "available": False,
            "reason": "not configured",
            "source": "none",
            "model": "",
            "last_error": str(health.get("last_error", "") or ""),
            "latency_ms": 0.0,
            "success_rate": health.get("success_rate", 0.5),
        }
        try:
            if provider_name == "ollama" and hasattr(offline_model, "inspect_model_availability"):
                ollama_state = offline_model.inspect_model_availability()
                detail["available"] = bool(ollama_state.get("available"))
                detail["reason"] = ollama_state.get("reason", "checked")
                detail["model"] = str(ollama_state.get("configured_model", ""))
                detail["source"] = "local" if detail["available"] else "none"
                detail["details"] = ollama_state
            elif provider_name in HOSTED_PROVIDER_IDS:
                creds = self.registry.resolve_credentials(provider_name)
                spec = self.registry.get_spec(provider_name)
                detail["source"] = creds["source"]
                detail["model"] = creds["model"]
                has_key = bool(creds["api_key"])
                has_endpoint = (
                    bool(creds["account_id"] or creds["base_url"])
                    if spec.requires_account_id
                    else True
                )
                available = has_key and has_endpoint and self.usage_tracker.can_use(provider_name)
                detail["available"] = available
                if available:
                    detail["reason"] = f"configured ({creds['source']})"
                elif not has_key:
                    detail["reason"] = "no API key configured"
                elif not has_endpoint:
                    detail["reason"] = "missing account_id or base_url"
                else:
                    detail["reason"] = "usage quota reached"
            else:
                available = bool(provider_module.is_available()) and self.usage_tracker.can_use(
                    provider_name
                )
                detail["available"] = available
                detail["reason"] = (
                    "ready" if available else "missing credentials, quota, or local service"
                )
            detail["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
        except Exception as error:
            detail["available"] = False
            detail["reason"] = format_provider_error(provider_name, error)
            detail["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
        score = self._provider_score(provider_name, bool(detail["available"]))
        detail["score"] = round(score, 2)
        return detail

    def check_providers(self) -> List[Dict[str, object]]:
        ranked = [self._check_single_provider(name, module) for name, module in self.providers]
        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def _preferred_provider_name(self) -> str:
        try:
            settings = load_user_settings().get("settings", {})
        except Exception:
            return ""
        preferred = str(settings.get("preferred_provider") or "").strip().lower()
        if preferred in {"local", "local_runtime"}:
            return "ollama"
        return preferred

    def _candidate_providers(
        self, force_provider: Optional[str] = None
    ) -> List[Tuple[str, object]]:
        if force_provider:
            target = force_provider.strip().lower()
            if target in {"local", "local_runtime"}:
                target = "ollama"
            for name, module in self.providers:
                if name == target:
                    return [(name, module)]
            return []

        ranked = self.check_providers()
        ranked_names = [str(item["provider"]) for item in ranked if item.get("available")]
        preferred = self._preferred_provider_name()
        if preferred and preferred in ranked_names:
            ranked_names.remove(preferred)
            ranked_names.insert(0, preferred)

        candidates: List[Tuple[str, object]] = []
        for name in ranked_names:
            health = self.provider_health.get(name, {})
            if health.get("success_rate", 0.5) < 0.1 and health.get("attempts", 0) > 5:
                logger.debug(
                    "Skipping %s: low success_rate=%s high_attempts=%s",
                    name,
                    health.get("success_rate"),
                    health.get("attempts"),
                )
                continue
            for provider_name, provider_module in self.providers:
                if provider_name == name:
                    candidates.append((provider_name, provider_module))
                    break
        if not candidates:
            for name, module in self.providers:
                if name == "ollama":
                    candidates.append((name, module))
                    break
        return candidates

    def _call_provider(
        self,
        provider_name: str,
        provider_module: object,
        *,
        prompt: str,
        conversation_history: Optional[List[dict]],
        system_prompt: Optional[str],
    ) -> Tuple[Optional[str], int]:
        thinking_mode = offline_model.get_active_thinking_mode()
        if provider_name in _LEGACY_MODULE_PROVIDERS:
            creds = self.registry.resolve_credentials(provider_name)
            if creds["source"] == "secrets":
                adapter = _RegistryProviderAdapter(self.registry, provider_name)
                return adapter.generate_response(
                    prompt=prompt,
                    conversation_history=conversation_history,
                    system_prompt=system_prompt,
                    thinking_mode=thinking_mode,
                )

        gen_fn = provider_module.generate_response
        params = inspect.signature(gen_fn).parameters
        if "thinking_mode" in params:
            return gen_fn(
                prompt=prompt,
                conversation_history=conversation_history,
                system_prompt=system_prompt,
                thinking_mode=thinking_mode,
            )
        return gen_fn(
            prompt=prompt,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
        )

    def generate(
        self,
        prompt: str,
        conversation_history: Optional[List[dict]] = None,
        system_prompt: Optional[str] = None,
        force_provider: Optional[str] = None,
        log_response: bool = True,
    ) -> Tuple[Optional[str], str, int]:
        attempted_providers = []
        self.last_error = ""
        candidates = self._candidate_providers(force_provider=force_provider)

        logger.debug(
            "Model router request prompt_chars=%s candidates=%s",
            len(prompt or ""),
            [name for name, _ in candidates],
        )

        for provider_name, provider_module in candidates:
            attempted_providers.append(provider_name)
            self.current_provider = provider_name

            for attempt in range(1, self.max_attempts + 1):
                started = time.perf_counter()
                try:
                    logger.debug(
                        "Provider attempt provider=%s attempt=%s/%s",
                        provider_name,
                        attempt,
                        self.max_attempts,
                    )
                    response, tokens_used = self._call_provider(
                        provider_name,
                        provider_module,
                        prompt=prompt,
                        conversation_history=conversation_history,
                        system_prompt=system_prompt,
                    )
                    latency_ms = round((time.perf_counter() - started) * 1000, 2)

                    if (
                        not self._looks_like_provider_error(response, tokens_used)
                        and len((response or "").strip()) > 10
                    ):
                        self._mark_provider_result(provider_name, ok=True, latency_ms=latency_ms)
                        self.last_error = ""
                        if log_response:
                            self.conversation_logger.log(
                                user_message=prompt,
                                assistant_response=response,
                                provider=provider_name,
                                tokens_used=tokens_used,
                            )
                        self.usage_tracker.record_request(provider_name, tokens_used)
                        return response, provider_name, tokens_used

                    reason = "provider returned weak or error-shaped content"
                    self.last_error = reason
                    self._mark_provider_result(
                        provider_name, ok=False, latency_ms=latency_ms, error=reason
                    )
                    logger.warning("Provider failed provider=%s reason=%s", provider_name, reason)
                except Exception as error:
                    latency_ms = round((time.perf_counter() - started) * 1000, 2)
                    safe_err = format_provider_error(provider_name, error)
                    self.last_error = safe_err
                    self._mark_provider_result(
                        provider_name, ok=False, latency_ms=latency_ms, error=safe_err
                    )
                    logger.warning("Provider exception provider=%s error=%s", provider_name, safe_err)
                    if "HTTP 401" in safe_err or "HTTP 403" in safe_err:
                        break

                if attempt < self.max_attempts:
                    time.sleep(min(2.5, self.retry_base_delay * (2 ** (attempt - 1))))

        logger.warning("All providers failed attempted=%s", attempted_providers)
        fallback = self._failsafe_response(prompt)
        return fallback, "failsafe", max(1, len((prompt or "").split()) + len(fallback.split()))

    def generate_stream(
        self,
        prompt: str,
        conversation_history: Optional[List[dict]] = None,
        system_prompt: Optional[str] = None,
        force_provider: Optional[str] = None,
        thinking_mode: Optional[str] = None,
        cancel_event=None,
        log_response: bool = True,
    ):
        """Stream structured thinking/chunk/done events from the highest-priority provider."""
        self.last_error = ""
        effective_thinking = offline_model.normalize_thinking_mode(
            thinking_mode or offline_model.get_active_thinking_mode()
        )
        candidates = self._candidate_providers(force_provider=force_provider)

        for provider_name, _provider_module in candidates:
            if cancel_event is not None and cancel_event.is_set():
                return
            self.current_provider = provider_name
            started = time.perf_counter()
            emitted_any = False
            try:
                if provider_name == "ollama":
                    if not offline_model.is_available():
                        continue
                    stream = offline_model.generate_stream(
                        prompt,
                        conversation_history=conversation_history,
                        system_prompt=system_prompt,
                        thinking_mode=effective_thinking,
                        cancel_event=cancel_event,
                    )
                elif provider_name in HOSTED_PROVIDER_IDS:
                    creds = self.registry.resolve_credentials(provider_name)
                    if not creds["api_key"]:
                        continue
                    stream = self.registry.generate_stream(
                        provider_name,
                        prompt,
                        conversation_history=conversation_history,
                        system_prompt=system_prompt,
                        thinking_mode=effective_thinking,
                        cancel_event=cancel_event,
                    )
                else:
                    continue

                try:
                    for event in stream:
                        if cancel_event is not None and cancel_event.is_set():
                            return
                        event_type = event.get("type")
                        if event_type in {"thinking", "chunk"}:
                            emitted_any = True
                            yield event
                        elif event_type == "done":
                            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                            reply_text = str(event.get("text") or "")
                            tokens_out = int(event.get("tokens_out") or 0)
                            self.last_thinking = str(event.get("thinking") or "")
                            self._mark_provider_result(
                                provider_name, ok=True, latency_ms=latency_ms
                            )
                            self.last_error = ""
                            if log_response and reply_text:
                                self.conversation_logger.log(
                                    user_message=prompt,
                                    assistant_response=reply_text,
                                    provider=provider_name,
                                    tokens_used=max(1, tokens_out),
                                )
                            self.usage_tracker.record_request(
                                provider_name, max(1, tokens_out)
                            )
                            done_event = dict(event)
                            done_event["provider"] = provider_name
                            done_event["latency_ms"] = latency_ms
                            yield done_event
                            return
                finally:
                    if hasattr(stream, "close"):
                        stream.close()
            except Exception as error:
                latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                safe_err = format_provider_error(provider_name, error)
                self.last_error = safe_err
                self._mark_provider_result(
                    provider_name, ok=False, latency_ms=latency_ms, error=safe_err
                )
                logger.warning(
                    "Streaming provider exception provider=%s error=%s", provider_name, safe_err
                )
                if emitted_any:
                    raise

        fallback = self._failsafe_response(prompt)
        yield {"type": "chunk", "text": fallback}
        tokens_est = max(1, len(fallback.split()))
        yield {
            "type": "done",
            "text": fallback,
            "thinking": "",
            "thinking_duration_ms": 0.0,
            "tokens_out": tokens_est,
            "ttft_ms": 1.0,
            "tokens_per_sec": float(tokens_est),
            "provider": "failsafe",
            "latency_ms": 1.0,
        }

    def plan_adaptive_route(
        self,
        prompt: str,
        *,
        thinking_mode: Optional[str] = "auto",
        mode: str = "normal",
        history_len: int = 0,
        installed_models: Optional[List[dict]] = None,
        active_model_id: Optional[str] = None,
        auto_switch: Optional[bool] = None,
    ) -> Dict[str, object]:
        """Evaluate adaptive thinking-level and model recommendation for a prompt."""
        configured_providers = [
            p for p in self.registry.list_providers() if p.get("configured")
        ]
        decision = evaluate_adaptive_route(
            prompt,
            thinking_mode=thinking_mode,
            mode=mode,
            history_len=history_len,
            installed_models=installed_models,
            configured_providers=configured_providers,
            active_model_id=active_model_id,
            active_provider=self.current_provider,
            auto_switch=auto_switch,
        )
        self.last_adaptive_decision = decision
        return decision

    def get_status(self) -> dict:
        ranked = self.check_providers()
        return {
            "current_provider": self.current_provider,
            "last_error": self.last_error,
            "usage": self.usage_tracker.get_status(),
            "available_providers": [(item["provider"], item["available"]) for item in ranked],
            "provider_health": self.provider_health,
            "ranked_providers": ranked,
        }

    def force_offline(self):
        self.current_provider = "ollama"

    def get_recent_conversations(self, count: int = 10) -> List[dict]:
        return self.conversation_logger.get_recent(count)

    def get_recent_messages(self, limit: int = 12, scope: str = "full") -> List[dict]:
        return self.conversation_logger.get_recent_messages(limit, scope=scope)

    def search_conversations(
        self, query: str, scope: str = "full", allow_restore: bool = False
    ) -> List[dict]:
        return self.conversation_logger.search(query, scope=scope, allow_restore=allow_restore)

    def get_relevant_messages(
        self, query: str, limit: int = 6, scope: str = "full", allow_restore: bool = False
    ) -> List[dict]:
        return self.conversation_logger.get_relevant_messages(
            query, limit=limit, scope=scope, allow_restore=allow_restore
        )
