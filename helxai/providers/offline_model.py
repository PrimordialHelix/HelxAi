import logging
import os
import re
from pathlib import Path
from typing import List, Optional, Tuple

import requests

_THINK_BLOCK_RE = re.compile(r"<think>([\s\S]*?)</think>", re.IGNORECASE)
_LAST_THINKING = ""
_LAST_THINKING_DURATION_MS = 0.0
_ACTIVE_THINKING_MODE = "auto"

THINKING_MODES = ("off", "auto", "low", "medium", "high")
THINKING_BUDGET_MAP = {
    "off": 0,
    "auto": -1,
    "low": 1024,
    "medium": 4096,
    "high": 8192,
}

LFM_DEFAULT_SAMPLING = {
    "temperature": 0.1,
    "top_k": 50,
    "repeat_penalty": 1.1,
}


def normalize_thinking_mode(mode: Optional[str]) -> str:
    raw = str(mode or "auto").strip().lower()
    if raw in THINKING_MODES:
        return raw
    return "auto"


def build_thinking_payload_fields(mode: Optional[str]) -> dict:
    normalized = normalize_thinking_mode(mode)
    if normalized == "off":
        return {
            "enable_thinking": False,
            "reasoning_effort": "none",
            "thinking_budget": 0,
        }
    if normalized == "auto":
        return {
            "enable_thinking": True,
            "reasoning_effort": "medium",
            "thinking_budget": -1,
        }
    return {
        "enable_thinking": True,
        "reasoning_effort": normalized,
        "thinking_budget": THINKING_BUDGET_MAP[normalized],
    }


def extract_thinking(text: Optional[str]) -> Tuple[str, str]:
    """Separate <think>...</think> reasoning blocks from visible reply text."""
    raw = str(text or "")
    if not raw:
        return "", ""

    thoughts = [match.group(1).strip() for match in _THINK_BLOCK_RE.finditer(raw) if match.group(1).strip()]
    cleaned = _THINK_BLOCK_RE.sub("", raw)

    open_tag_index = cleaned.lower().find("<think>")
    if open_tag_index != -1:
        trailing = cleaned[open_tag_index + len("<think>") :].strip()
        if trailing:
            thoughts.append(trailing)
        cleaned = cleaned[:open_tag_index]

    return cleaned.strip(), "\n\n".join(thoughts).strip()


def get_last_thinking() -> str:
    return _LAST_THINKING


def get_last_thinking_duration_ms() -> float:
    return _LAST_THINKING_DURATION_MS


def set_active_thinking_mode(mode: Optional[str]) -> str:
    global _ACTIVE_THINKING_MODE
    _ACTIVE_THINKING_MODE = normalize_thinking_mode(mode)
    return _ACTIVE_THINKING_MODE


def get_active_thinking_mode() -> str:
    return _ACTIVE_THINKING_MODE


def clear_last_thinking() -> None:
    global _LAST_THINKING, _LAST_THINKING_DURATION_MS
    _LAST_THINKING = ""
    _LAST_THINKING_DURATION_MS = 0.0


def _set_last_thinking(thinking: str, duration_ms: float = 0.0) -> None:
    global _LAST_THINKING, _LAST_THINKING_DURATION_MS
    _LAST_THINKING = thinking
    _LAST_THINKING_DURATION_MS = max(0.0, round(float(duration_ms), 1))


def _local_openai_base_url() -> str:
    try:
        from helxai.providers.local_runtime import get_local_runtime_manager

        manager = get_local_runtime_manager()
        if manager.running and manager.base_url:
            manager.touch_activity()
            return manager.base_url.rstrip("/")
    except Exception as error:
        logging.debug("Local runtime manager unavailable: %s", error)
    return os.getenv("LOCAL_LLM_BASE_URL", "").strip().rstrip("/")


def _normalize_model_name(model_name: Optional[str]) -> str:
    return (model_name or "qwen2.5").strip().replace(",", ".")


def _base_url(raw_url: Optional[str] = None) -> str:
    base = (raw_url or os.getenv("OLLAMA_URL", "http://localhost:11434")).strip().rstrip("/")
    for suffix in ("/api/chat", "/api/generate", "/api", "/"):
        if base.endswith(suffix):
            base = base[: -len(suffix)] if suffix != "/" else base
            break
    return base or "http://localhost:11434"


def _chat_url(raw_url: Optional[str] = None) -> str:
    return f"{_base_url(raw_url)}/api/chat"


def _generate_url(raw_url: Optional[str] = None) -> str:
    return f"{_base_url(raw_url)}/api/generate"


def _tags_url(raw_url: Optional[str] = None) -> str:
    return f"{_base_url(raw_url)}/api/tags"


def _installed_models(raw_url: Optional[str] = None) -> List[str]:
    response = requests.get(_tags_url(raw_url), timeout=2)
    response.raise_for_status()
    data = response.json()
    models = data.get("models", [])
    installed = []
    for model in models:
        name = model.get("name")
        if name:
            installed.append(str(name))
    return installed


def inspect_model_availability(raw_url: Optional[str] = None, model_name: Optional[str] = None) -> dict:
    local_base = _local_openai_base_url()
    if local_base:
        local_model = os.getenv("LOCAL_LLM_MODEL", "local-model").strip() or "local-model"
        try:
            response = requests.get(f"{local_base}/models", timeout=2)
            if response.status_code == 200:
                return {
                    "available": True,
                    "reason": "local OpenAI-compatible runtime ready",
                    "model": local_model,
                    "base_url": local_base,
                }
        except requests.exceptions.RequestException as error:
            return {
                "available": False,
                "reason": "Local OpenAI-compatible server is not reachable",
                "model": local_model,
                "error": str(error),
            }

    ollama_model = _normalize_model_name(model_name or os.getenv("OLLAMA_MODEL", "qwen2.5"))
    try:
        installed = _installed_models(raw_url)
    except requests.exceptions.RequestException as error:
        return {
            "available": False,
            "reason": "Ollama server is not reachable",
            "model": ollama_model,
            "suggestion": "Start Ollama and make sure OLLAMA_URL points to the running service.",
            "error": str(error),
        }

    if ollama_model in installed:
        return {
            "available": True,
            "reason": "model ready",
            "model": ollama_model,
            "installed_models": installed[:10],
        }

    model_path = _model_on_disk(ollama_model)
    if model_path:
        return {
            "available": False,
            "reason": "model files exist but Ollama cannot see them",
            "model": ollama_model,
            "installed_models": installed[:10],
            "model_path": str(model_path),
            "suggestion": "Restart Ollama so it uses the expected models directory.",
        }

    return {
        "available": False,
        "reason": "model missing",
        "model": ollama_model,
        "installed_models": installed[:10],
        "suggestion": f"Run: ollama pull {ollama_model}",
    }


def _model_storage_candidates() -> List[Path]:
    candidates: List[Path] = []
    configured = os.getenv("OLLAMA_MODELS", "").strip()
    if configured:
        candidates.append(Path(configured))

    project_dir = Path(__file__).resolve().parents[2]
    candidates.append(project_dir / "Helx" / "Ollama" / "models")
    candidates.append(project_dir / ".ollama" / "models")

    home_models = Path.home() / ".ollama" / "models"
    candidates.append(home_models)

    if os.name == "nt":
        current_drive = project_dir.drive
        if current_drive:
            candidates.append(Path(f"{current_drive}\\.ollama\\models"))
        for drive in ["D:", "E:", "F:", "C:"]:
            if drive != current_drive:
                candidates.append(Path(f"{drive}\\.ollama\\models"))

    unique: List[Path] = []
    seen = set()
    for path in candidates:
        normalized = str(path).lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        unique.append(path)
    return unique


def _model_on_disk(model_name: str) -> Optional[Path]:
    normalized = _normalize_model_name(model_name)
    manifest_suffix = Path("manifests") / "registry.ollama.ai" / "library" / normalized
    for base_dir in _model_storage_candidates():
        manifest_dir = base_dir / manifest_suffix
        if manifest_dir.exists():
            return manifest_dir
    return None


def _build_messages(
    prompt: str,
    conversation_history: Optional[List[dict]] = None,
    system_prompt: Optional[str] = None,
) -> List[dict]:
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if conversation_history:
        for message in conversation_history[-5:]:
            role = message.get("role", "user")
            content = message.get("content", "")
            if content:
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": prompt})
    return messages


def _generate_local_openai(
    base_url: str,
    prompt: str,
    messages: List[dict],
    thinking_mode: Optional[str] = None,
) -> Tuple[Optional[str], int]:
    import time as _time

    model_name = os.getenv("LOCAL_LLM_MODEL", "").strip() or "local-model"
    effective_thinking = normalize_thinking_mode(thinking_mode or _ACTIVE_THINKING_MODE)
    payload = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        "temperature": LFM_DEFAULT_SAMPLING["temperature"],
        "top_k": LFM_DEFAULT_SAMPLING["top_k"],
        "repeat_penalty": LFM_DEFAULT_SAMPLING["repeat_penalty"],
        **build_thinking_payload_fields(effective_thinking),
    }
    started = _time.perf_counter()
    try:
        response = requests.post(f"{base_url}/chat/completions", json=payload, timeout=30)
        response.raise_for_status()
        elapsed_ms = (_time.perf_counter() - started) * 1000.0
        data = response.json()
        choices = data.get("choices") or []
        raw_content = ""
        reasoning_field = ""
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            raw_content = str(msg.get("content", "")).strip()
            reasoning_field = str(msg.get("reasoning_content", "")).strip()
        clean_text, thinking = extract_thinking(raw_content)
        combined_thinking = reasoning_field if (reasoning_field and not thinking) else thinking
        if effective_thinking == "off":
            combined_thinking = ""
        _set_last_thinking(combined_thinking, elapsed_ms if combined_thinking else 0.0)
        usage = data.get("usage") or {}
        tokens_used = int(usage.get("total_tokens") or (len(prompt.split()) + len(clean_text.split()) + 50))
        return clean_text, tokens_used
    except requests.exceptions.RequestException as error:
        print(f"Local OpenAI-compatible runtime error: {error}")
        return None, 0


def generate_response(
    prompt: str,
    conversation_history: Optional[List[dict]] = None,
    system_prompt: Optional[str] = None,
    thinking_mode: Optional[str] = None,
) -> Tuple[Optional[str], int]:
    clear_last_thinking()
    effective_thinking = normalize_thinking_mode(thinking_mode or _ACTIVE_THINKING_MODE)
    messages = _build_messages(prompt, conversation_history=conversation_history, system_prompt=system_prompt)

    local_base = _local_openai_base_url()
    if local_base:
        return _generate_local_openai(local_base, prompt, messages, thinking_mode=effective_thinking)

    ollama_chat_url = _chat_url()
    ollama_generate_url = _generate_url()
    ollama_model = _normalize_model_name(os.getenv("OLLAMA_MODEL", "qwen2.5"))

    model_status = inspect_model_availability(model_name=ollama_model)
    if not model_status.get("available"):
        suggestion = model_status.get("suggestion", f"Run: ollama pull {ollama_model}")
        return (
            f"Ollama is not ready for '{ollama_model}'. {model_status.get('reason', 'Model unavailable')}. {suggestion}",
            0,
        )

    chat_payload = {
        "model": ollama_model,
        "messages": messages,
        "stream": False,
        "options": dict(LFM_DEFAULT_SAMPLING),
        "think": effective_thinking != "off",
    }
    try:
        try:
            response = requests.post(ollama_chat_url, json=chat_payload, timeout=15)
            response.raise_for_status()
            data = response.json()
            text = str(data.get("message", {}).get("content", "")).strip()
        except requests.exceptions.HTTPError as error:
            if error.response is None or error.response.status_code != 404:
                raise

            context = ""
            if system_prompt:
                context += f"System: {system_prompt}\n\n"
            for message in messages:
                role = message.get("role", "user").capitalize()
                content = message.get("content", "")
                context += f"{role}: {content}\n"
            generate_payload = {
                "model": ollama_model,
                "prompt": f"{context}Assistant:",
                "stream": False,
                "options": dict(LFM_DEFAULT_SAMPLING),
            }
            response = requests.post(ollama_generate_url, json=generate_payload, timeout=15)
            response.raise_for_status()
            data = response.json()
            text = str(data.get("response", "")).strip()
            if text.startswith("Assistant:"):
                text = text[len("Assistant:") :].strip()

        clean_text, thinking = extract_thinking(text)
        _set_last_thinking(thinking)
        tokens_used = len(prompt.split()) + len(clean_text.split()) + 50
        return clean_text, tokens_used
    except requests.exceptions.RequestException as error:
        print(f"Ollama error: {error}")
        try:
            installed = _installed_models()
        except requests.exceptions.RequestException:
            return (
                "Ollama is configured as the offline provider, but the local Ollama server is not reachable. "
                "Start Ollama and make sure it is available at the configured OLLAMA_URL.",
                0,
            )

        if ollama_model not in installed:
            model_path = _model_on_disk(ollama_model)
            configured_dir = os.getenv("OLLAMA_MODELS", "").strip()
            if model_path and configured_dir:
                return (
                    f"Ollama is running, but it cannot see '{ollama_model}'. "
                    f"The model files exist at '{model_path}', while OLLAMA_MODELS is set to '{configured_dir}'. "
                    "Restart the Ollama service with the same OLLAMA_MODELS value or remove the override so both point to the same models directory.",
                    0,
                )
            if model_path:
                return (
                    f"Ollama is running, but it cannot see '{ollama_model}' even though the model files exist at "
                    f"'{model_path}'. Restart Ollama so it uses that models directory and try again.",
                    0,
                )
            available = ", ".join(installed[:5]) if installed else "no models installed"
            return (
                f"Ollama is running, but the model '{ollama_model}' is not installed. "
                f"Run `ollama pull {ollama_model}` and try again. Available: {available}.",
                0,
            )
        return None, 0


def _stream_local_openai(
    base_url: str,
    messages: List[dict],
    *,
    thinking_mode: str,
    cancel_event=None,
):
    import json as _json
    import time as _time

    from helxai.providers.streaming import IncrementalThinkParser, estimate_stream_tokens

    model_name = os.getenv("LOCAL_LLM_MODEL", "").strip() or "local-model"
    suppress_thinking = thinking_mode == "off"
    parser = IncrementalThinkParser(suppress_thinking=suppress_thinking)
    payload = {
        "model": model_name,
        "messages": messages,
        "stream": True,
        "temperature": LFM_DEFAULT_SAMPLING["temperature"],
        "top_k": LFM_DEFAULT_SAMPLING["top_k"],
        "repeat_penalty": LFM_DEFAULT_SAMPLING["repeat_penalty"],
        **build_thinking_payload_fields(thinking_mode),
    }

    started = _time.perf_counter()
    first_token_at: Optional[float] = None
    first_think_at: Optional[float] = None
    last_think_at: Optional[float] = None
    answer_parts: List[str] = []
    thinking_parts: List[str] = []
    reported_tokens_out = 0

    response = requests.post(
        f"{base_url}/chat/completions",
        json=payload,
        timeout=60,
        stream=True,
    )
    try:
        response.raise_for_status()
        for raw_line in response.iter_lines(decode_unicode=True):
            if cancel_event is not None and cancel_event.is_set():
                return
            if not raw_line:
                continue
            line = raw_line.decode("utf-8", errors="ignore") if isinstance(raw_line, bytes) else str(raw_line)
            line = line.strip()
            if not line or line.startswith(":") or not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if not data_str or data_str == "[DONE]":
                break
            try:
                frame = _json.loads(data_str)
            except _json.JSONDecodeError:
                continue
            if not isinstance(frame, dict):
                continue

            usage = frame.get("usage")
            if isinstance(usage, dict) and usage.get("completion_tokens"):
                reported_tokens_out = int(usage["completion_tokens"])

            choices = frame.get("choices") or []
            if not choices or not isinstance(choices[0], dict):
                continue
            delta = choices[0].get("delta") or {}
            if not isinstance(delta, dict):
                continue

            reasoning_delta = delta.get("reasoning_content") or delta.get("reasoning") or ""
            if reasoning_delta and not suppress_thinking:
                now = _time.perf_counter()
                if first_token_at is None:
                    first_token_at = now
                if first_think_at is None:
                    first_think_at = now
                last_think_at = now
                text = str(reasoning_delta)
                thinking_parts.append(text)
                yield {"type": "thinking", "text": text}

            content_delta = delta.get("content")
            if content_delta:
                for evt_type, evt_text in parser.feed(str(content_delta)):
                    if not evt_text:
                        continue
                    now = _time.perf_counter()
                    if first_token_at is None:
                        first_token_at = now
                    if evt_type == "thinking":
                        if first_think_at is None:
                            first_think_at = now
                        last_think_at = now
                        thinking_parts.append(evt_text)
                    else:
                        answer_parts.append(evt_text)
                    yield {"type": evt_type, "text": evt_text}

        if cancel_event is not None and cancel_event.is_set():
            return

        for evt_type, evt_text in parser.flush():
            if not evt_text:
                continue
            now = _time.perf_counter()
            if first_token_at is None:
                first_token_at = now
            if evt_type == "thinking":
                if first_think_at is None:
                    first_think_at = now
                last_think_at = now
                thinking_parts.append(evt_text)
            else:
                answer_parts.append(evt_text)
            yield {"type": evt_type, "text": evt_text}

        finished = _time.perf_counter()
        full_answer = "".join(answer_parts).strip()
        full_thinking = "".join(thinking_parts).strip()
        total_sec = max(finished - started, 0.001)
        ttft_ms = round(((first_token_at or finished) - started) * 1000.0, 1)
        thinking_duration_ms = (
            round(((last_think_at or finished) - first_think_at) * 1000.0, 1)
            if first_think_at is not None
            else 0.0
        )
        _set_last_thinking(full_thinking, thinking_duration_ms if full_thinking else 0.0)
        tokens_out = reported_tokens_out or estimate_stream_tokens(full_answer + " " + full_thinking)
        tokens_per_sec = round(tokens_out / total_sec, 1) if tokens_out > 0 else 0.0
        yield {
            "type": "done",
            "text": full_answer,
            "thinking": full_thinking,
            "thinking_duration_ms": thinking_duration_ms,
            "tokens_out": tokens_out,
            "ttft_ms": ttft_ms,
            "tokens_per_sec": tokens_per_sec,
        }
    finally:
        response.close()


def _stream_ollama(
    messages: List[dict],
    *,
    thinking_mode: str,
    cancel_event=None,
):
    import json as _json
    import time as _time

    from helxai.providers.streaming import IncrementalThinkParser, estimate_stream_tokens

    ollama_chat_url = _chat_url()
    ollama_model = _normalize_model_name(os.getenv("OLLAMA_MODEL", "qwen2.5"))
    suppress_thinking = thinking_mode == "off"
    parser = IncrementalThinkParser(suppress_thinking=suppress_thinking)
    chat_payload = {
        "model": ollama_model,
        "messages": messages,
        "stream": True,
        "options": dict(LFM_DEFAULT_SAMPLING),
        "think": not suppress_thinking,
    }

    started = _time.perf_counter()
    first_token_at: Optional[float] = None
    first_think_at: Optional[float] = None
    last_think_at: Optional[float] = None
    answer_parts: List[str] = []
    thinking_parts: List[str] = []
    reported_tokens_out = 0

    response = requests.post(
        ollama_chat_url,
        json=chat_payload,
        timeout=60,
        stream=True,
    )
    try:
        response.raise_for_status()
        for raw_line in response.iter_lines(decode_unicode=True):
            if cancel_event is not None and cancel_event.is_set():
                return
            if not raw_line:
                continue
            line = raw_line.decode("utf-8", errors="ignore") if isinstance(raw_line, bytes) else str(raw_line)
            line = line.strip()
            if not line:
                continue
            try:
                frame = _json.loads(line)
            except _json.JSONDecodeError:
                continue
            if not isinstance(frame, dict):
                continue

            msg = frame.get("message") or {}
            if isinstance(msg, dict):
                reasoning_delta = msg.get("thinking") or ""
                if reasoning_delta and not suppress_thinking:
                    now = _time.perf_counter()
                    if first_token_at is None:
                        first_token_at = now
                    if first_think_at is None:
                        first_think_at = now
                    last_think_at = now
                    text = str(reasoning_delta)
                    thinking_parts.append(text)
                    yield {"type": "thinking", "text": text}

                content_delta = msg.get("content") or ""
                if content_delta:
                    for evt_type, evt_text in parser.feed(str(content_delta)):
                        if not evt_text:
                            continue
                        now = _time.perf_counter()
                        if first_token_at is None:
                            first_token_at = now
                        if evt_type == "thinking":
                            if first_think_at is None:
                                first_think_at = now
                            last_think_at = now
                            thinking_parts.append(evt_text)
                        else:
                            answer_parts.append(evt_text)
                        yield {"type": evt_type, "text": evt_text}

            if frame.get("eval_count"):
                reported_tokens_out = int(frame["eval_count"])
            if frame.get("done"):
                break

        if cancel_event is not None and cancel_event.is_set():
            return

        for evt_type, evt_text in parser.flush():
            if not evt_text:
                continue
            now = _time.perf_counter()
            if first_token_at is None:
                first_token_at = now
            if evt_type == "thinking":
                if first_think_at is None:
                    first_think_at = now
                last_think_at = now
                thinking_parts.append(evt_text)
            else:
                answer_parts.append(evt_text)
            yield {"type": evt_type, "text": evt_text}

        finished = _time.perf_counter()
        full_answer = "".join(answer_parts).strip()
        full_thinking = "".join(thinking_parts).strip()
        total_sec = max(finished - started, 0.001)
        ttft_ms = round(((first_token_at or finished) - started) * 1000.0, 1)
        thinking_duration_ms = (
            round(((last_think_at or finished) - first_think_at) * 1000.0, 1)
            if first_think_at is not None
            else 0.0
        )
        _set_last_thinking(full_thinking, thinking_duration_ms if full_thinking else 0.0)
        tokens_out = reported_tokens_out or estimate_stream_tokens(full_answer + " " + full_thinking)
        tokens_per_sec = round(tokens_out / total_sec, 1) if tokens_out > 0 else 0.0
        yield {
            "type": "done",
            "text": full_answer,
            "thinking": full_thinking,
            "thinking_duration_ms": thinking_duration_ms,
            "tokens_out": tokens_out,
            "ttft_ms": ttft_ms,
            "tokens_per_sec": tokens_per_sec,
        }
    finally:
        response.close()


def generate_stream(
    prompt: str,
    conversation_history: Optional[List[dict]] = None,
    system_prompt: Optional[str] = None,
    thinking_mode: Optional[str] = None,
    cancel_event=None,
):
    """Stream tokens incrementally from llama-server (SSE) or Ollama (NDJSON)."""
    clear_last_thinking()
    effective_thinking = normalize_thinking_mode(thinking_mode or _ACTIVE_THINKING_MODE)
    messages = _build_messages(
        prompt,
        conversation_history=conversation_history,
        system_prompt=system_prompt,
    )
    local_base = _local_openai_base_url()
    if local_base:
        yield from _stream_local_openai(
            local_base,
            messages,
            thinking_mode=effective_thinking,
            cancel_event=cancel_event,
        )
        return
    yield from _stream_ollama(
        messages,
        thinking_mode=effective_thinking,
        cancel_event=cancel_event,
    )


def is_available() -> bool:
    local_base = _local_openai_base_url()
    if local_base:
        try:
            response = requests.get(f"{local_base}/models", timeout=2)
            if response.status_code == 200:
                return True
        except requests.exceptions.RequestException:
            return False

    try:
        response = requests.get(_tags_url(), timeout=2)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False
