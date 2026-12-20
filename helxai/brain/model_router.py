import json
import logging
import time
from typing import Dict, List, Optional, Tuple

from dotenv import load_dotenv

from helxai.core.config import DATA_DIR, PROJECT_DIR
from helxai.core.usage import UsageTracker
from helxai.providers import cloudflare_client, groq_client, offline_model, openrouter_client
from helxai.storage.memory.conversation_logger import ConversationLogger

load_dotenv(PROJECT_DIR / ".env")

logger = logging.getLogger(__name__)


class ModelRouter:
    """Route chat requests across configured providers with health tracking."""

    def __init__(self):
        self.usage_tracker = UsageTracker()
        self.conversation_logger = ConversationLogger()
        self.current_provider = None
        self.last_thinking = ""
        self.max_attempts = 3
        self.retry_base_delay = 0.35
        self.health_path = DATA_DIR / "provider_health.json"
        self.providers = [
            ("groq", groq_client),
            ("openrouter", openrouter_client),
            ("cloudflare", cloudflare_client),
            ("ollama", offline_model),
        ]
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
        health = self.provider_health[provider_name]
        success_rate = float(health.get("success_rate", 0.5) or 0.5)
        avg_latency_ms = float(health.get("avg_latency_ms", 0.0) or 0.0)
        consecutive_failures = int(health.get("consecutive_failures", 0) or 0)
        base_priority = len(self.providers) - self.provider_priority[provider_name]
        availability_bonus = 25.0 if available else -100.0
        latency_bonus = max(0.0, 20.0 - min(avg_latency_ms, 2000.0) / 100.0)
        reliability_bonus = success_rate * 60.0
        failure_penalty = consecutive_failures * 8.0
        ollama_bonus = 5.0 if provider_name == "ollama" else 0.0
        return (
            availability_bonus
            + reliability_bonus
            + latency_bonus
            + base_priority
            + ollama_bonus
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
        detail: Dict[str, object] = {
            "provider": provider_name,
            "available": False,
            "reason": "not configured",
            "latency_ms": 0.0,
            "success_rate": self.provider_health.get(provider_name, {}).get("success_rate", 0.5),
        }
        try:
            if provider_name == "ollama" and hasattr(offline_model, "inspect_model_availability"):
                ollama_state = offline_model.inspect_model_availability()
                detail["available"] = bool(ollama_state.get("available"))
                detail["reason"] = ollama_state.get("reason", "checked")
                detail["details"] = ollama_state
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
            detail["reason"] = str(error)
            detail["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
        score = self._provider_score(provider_name, bool(detail["available"]))
        detail["score"] = round(score, 2)
        return detail

    def check_providers(self) -> List[Dict[str, object]]:
        ranked = [self._check_single_provider(name, module) for name, module in self.providers]
        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked

    def _candidate_providers(
        self, force_provider: Optional[str] = None
    ) -> List[Tuple[str, object]]:
        if force_provider:
            for name, module in self.providers:
                if name == force_provider:
                    return [(name, module)]
            return []

        ranked = self.check_providers()
        ranked_names = [item["provider"] for item in ranked if item.get("available")]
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

    def generate(
        self,
        prompt: str,
        conversation_history: Optional[List[dict]] = None,
        system_prompt: Optional[str] = None,
        force_provider: Optional[str] = None,
        log_response: bool = True,
    ) -> Tuple[Optional[str], str, int]:
        attempted_providers = []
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
                    gen_fn = provider_module.generate_response
                    import inspect

                    params = inspect.signature(gen_fn).parameters
                    if "thinking_mode" in params:
                        from helxai.providers import offline_model as _om

                        response, tokens_used = gen_fn(
                            prompt=prompt,
                            conversation_history=conversation_history,
                            system_prompt=system_prompt,
                            thinking_mode=_om.get_active_thinking_mode(),
                        )
                    else:
                        response, tokens_used = gen_fn(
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
                    self._mark_provider_result(
                        provider_name, ok=False, latency_ms=latency_ms, error=reason
                    )
                    logger.warning("Provider failed provider=%s reason=%s", provider_name, reason)
                except Exception as error:
                    latency_ms = round((time.perf_counter() - started) * 1000, 2)
                    self._mark_provider_result(
                        provider_name, ok=False, latency_ms=latency_ms, error=str(error)
                    )
                    logger.exception("Provider exception provider=%s", provider_name)

                if attempt < self.max_attempts:
                    time.sleep(min(2.5, self.retry_base_delay * (2 ** (attempt - 1))))

        logger.warning("All providers failed attempted=%s", attempted_providers)
        fallback = self._failsafe_response(prompt)
        return fallback, "failsafe", max(1, len((prompt or "").split()) + len(fallback.split()))

    def get_status(self) -> dict:
        ranked = self.check_providers()
        return {
            "current_provider": self.current_provider,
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
