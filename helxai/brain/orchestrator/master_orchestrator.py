from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from pathlib import Path
from typing import Dict, List, Optional

from helxai.brain.orchestrator.local_actions import HelxLocalActions
from helxai.brain.orchestrator.vtuber_state import build_avatar_state

logger = logging.getLogger(__name__)


class HelxMasterOrchestrator:
    """Top-level request router for HelxAI."""

    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = workspace_root.resolve()
        self.local_actions = HelxLocalActions(self.workspace_root)
        self._executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="helx-brain")
        self.last_trace: Dict[str, object] = {
            "route": ["master_orchestrator"],
            "provider": "idle",
            "avatar_state": build_avatar_state(user_input="", response="", provider="idle"),
            "local_action": None,
            "request_id": "",
        }

    def handle(
        self,
        *,
        user_input: str,
        brain,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        private_mode: bool = False,
        force_web_search: bool = False,
        request_id: str = "",
    ) -> Dict[str, object]:
        import time
        total_start = time.time()

        from helxai.core.logger import log
        log.info(f"request_started request_id={request_id or 'n/a'} input_length={len(user_input)}")

        local_check_start = time.time()
        local_result = self.local_actions.execute(user_input)
        log.debug(f"local_actions_checked request_id={request_id or 'n/a'} latency_s={time.time() - local_check_start:.3f}")
        if local_result:
            avatar_state = build_avatar_state(
                user_input=user_input,
                response=str(local_result.get("response", "")),
                provider=str(local_result.get("provider", "jarvis-local")),
            )
            result = {
                "response": local_result["response"],
                "provider": local_result["provider"],
                "route": local_result["route"],
                "avatar_state": avatar_state,
                "local_action": local_result["action"],
                "fallback_used": False,
                "request_id": request_id,
            }
            self.last_trace = result
            return result

        try:
            future = self._executor.submit(
                brain.respond,
                user_input,
                conversation_history or [],
                private_mode,
                force_web_search,
            )
            response = future.result(timeout=15.0)
            
            provider = getattr(brain, "last_provider", None) or "normal"
            if isinstance(response, tuple):
                response = response[0]
            response_text = (response or "").strip()
            logger.info("orchestrator_provider_selected request_id=%s provider=%s", request_id or "n/a", provider)

        except FutureTimeoutError:
            logger.warning("orchestrator_timeout request_id=%s", request_id or "n/a")
            provider = "timeout-fallback"
            response_text = "I'm having trouble connecting right now. Try again in a moment."
        except Exception as e:
            logger.exception("orchestrator_failure request_id=%s error=%s", request_id or "n/a", str(e))
            provider = "hard-fallback"
            response_text = "I'm having trouble connecting right now. Try again in a moment."
        
        if not response_text:
            response_text = "I'm having trouble connecting right now. Try again in a moment."

        provider_status = {}
        try:
            provider_status = brain.get_provider_status()
        except Exception:
            provider_status = {}

        route = self._build_route(user_input=user_input, provider=provider, provider_status=provider_status)
        avatar_state = build_avatar_state(
            user_input=user_input,
            response=response_text,
            provider=provider,
            emotion_state=getattr(brain, "last_emotion", None),
        )
        result = {
            "response": response_text,
            "provider": provider,
            "route": route,
            "avatar_state": avatar_state,
            "local_action": None,
            "fallback_used": provider == "failsafe",
            "request_id": request_id,
        }
        total_time = time.time() - total_start
        log.success(f"request_completed request_id={request_id or 'n/a'} latency_s={total_time:.2f} provider={provider}")

        result["latency_ms"] = int(total_time * 1000)
        self.last_trace = result
        return result

    def _build_route(self, *, user_input: str, provider: str, provider_status: Dict[str, object]) -> List[str]:
        route = ["master_orchestrator"]
        lowered = (user_input or "").lower()
        if any(token in lowered for token in ["voice", "speak", "listen", "microphone"]):
            route.append("voice_adapter")
        if any(token in lowered for token in ["screen", "vision", "see", "look at"]):
            route.append("vision_adapter")

        route.append("helx_core")
        if provider == "failsafe":
            route.append("fallback_guard")

        available = provider_status.get("available_providers", []) if isinstance(provider_status, dict) else []
        if available:
            route.append("provider_router")
        return route
