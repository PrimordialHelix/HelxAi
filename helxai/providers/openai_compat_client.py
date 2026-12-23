"""Unified HTTP clients for OpenAI-compatible and Anthropic Messages endpoints."""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Iterator

import requests

from helxai.providers.streaming import IncrementalThinkParser, estimate_stream_tokens

DEFAULT_TIMEOUT_SECONDS = 30.0
ANTHROPIC_VERSION = "2023-06-01"


def _build_chat_messages(
    prompt: str,
    conversation_history: list[dict[str, Any]] | None = None,
    system_prompt: str | None = None,
    *,
    include_system: bool = True,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    if include_system and system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if conversation_history:
        for item in conversation_history[-10:]:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role", "user")).strip().lower()
            if role not in {"user", "assistant"}:
                continue
            content = str(item.get("content", "")).strip()
            if content:
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": prompt})
    return messages


class OpenAICompatClient:
    """Minimal OpenAI-compatible /chat/completions client."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        default_model: str,
        extra_headers: dict[str, str] | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.default_model = default_model
        self.extra_headers = dict(extra_headers or {})
        self.timeout = float(timeout)

    def _build_request(
        self,
        prompt: str,
        *,
        conversation_history: list[dict[str, Any]] | None = None,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
        stream: bool = False,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        messages = _build_chat_messages(
            prompt,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
            include_system=True,
        )
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            **self.extra_headers,
        }
        payload: dict[str, Any] = {
            "model": (model or self.default_model).strip(),
            "messages": messages,
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
        }
        if stream:
            payload["stream"] = True
        if thinking_mode in {"low", "medium", "high"}:
            payload["reasoning_effort"] = thinking_mode
        elif thinking_mode == "off":
            payload["enable_thinking"] = False
        url = f"{self.base_url}/chat/completions"
        return url, headers, payload

    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
    ) -> str:
        url, headers, payload = self._build_request(
            prompt,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
            stream=False,
        )
        response = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("Provider returned no completion choices")
        message = choices[0].get("message") or {}
        content = message.get("content", "")
        if isinstance(content, list):
            parts = [
                str(block.get("text", ""))
                for block in content
                if isinstance(block, dict) and block.get("text")
            ]
            return "".join(parts).strip()
        return str(content).strip()

    def generate_stream(
        self,
        prompt: str,
        *,
        conversation_history: list[dict[str, Any]] | None = None,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Stream OpenAI-compatible SSE chunks with incremental <think> parsing."""
        url, headers, payload = self._build_request(
            prompt,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
            stream=True,
        )
        suppress_thinking = (thinking_mode or "").strip().lower() == "off"
        parser = IncrementalThinkParser(suppress_thinking=suppress_thinking)
        started = time.perf_counter()
        first_token_at: float | None = None
        first_think_at: float | None = None
        last_think_at: float | None = None
        answer_parts: list[str] = []
        thinking_parts: list[str] = []
        reported_tokens_out = 0

        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=self.timeout,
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
                if not line or line.startswith(":"):
                    continue
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    break
                try:
                    frame = json.loads(data_str)
                except json.JSONDecodeError:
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
                    now = time.perf_counter()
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
                        now = time.perf_counter()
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
                now = time.perf_counter()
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

            finished = time.perf_counter()
            full_answer = "".join(answer_parts).strip()
            full_thinking = "".join(thinking_parts).strip()
            total_sec = max(finished - started, 0.001)
            ttft_ms = round(((first_token_at or finished) - started) * 1000.0, 1)
            thinking_duration_ms = (
                round(((last_think_at or finished) - first_think_at) * 1000.0, 1)
                if first_think_at is not None
                else 0.0
            )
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


class AnthropicClient:
    """Minimal Anthropic Messages API client."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        api_key: str,
        default_model: str,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ):
        self.endpoint_url = endpoint_url.rstrip("/")
        self.api_key = api_key
        self.default_model = default_model
        self.timeout = float(timeout)

    def _build_request(
        self,
        prompt: str,
        *,
        conversation_history: list[dict[str, Any]] | None = None,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
        stream: bool = False,
    ) -> tuple[dict[str, str], dict[str, Any]]:
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }
        messages = _build_chat_messages(
            prompt,
            conversation_history=conversation_history,
            system_prompt=None,
            include_system=False,
        )
        payload: dict[str, Any] = {
            "model": (model or self.default_model).strip(),
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
            "messages": messages,
        }
        if stream:
            payload["stream"] = True
        if system_prompt:
            payload["system"] = system_prompt
        budget_map = {"low": 1024, "medium": 4096, "high": 8192}
        if thinking_mode in budget_map:
            payload["thinking"] = {"type": "enabled", "budget_tokens": budget_map[thinking_mode]}
        return headers, payload

    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
    ) -> str:
        headers, payload = self._build_request(
            prompt,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
            stream=False,
        )
        response = requests.post(
            self.endpoint_url,
            headers=headers,
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        data = response.json()
        blocks = data.get("content") or []
        texts = [
            str(block.get("text", ""))
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if not texts:
            raise ValueError("Anthropic returned no text content blocks")
        return "\n".join(texts).strip()

    def generate_stream(
        self,
        prompt: str,
        *,
        conversation_history: list[dict[str, Any]] | None = None,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        thinking_mode: str | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Stream Anthropic Messages SSE chunks with thinking_delta and text_delta support."""
        headers, payload = self._build_request(
            prompt,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
            stream=True,
        )
        suppress_thinking = (thinking_mode or "").strip().lower() == "off"
        parser = IncrementalThinkParser(suppress_thinking=suppress_thinking)
        started = time.perf_counter()
        first_token_at: float | None = None
        first_think_at: float | None = None
        last_think_at: float | None = None
        answer_parts: list[str] = []
        thinking_parts: list[str] = []
        reported_tokens_out = 0

        response = requests.post(
            self.endpoint_url,
            headers=headers,
            json=payload,
            timeout=self.timeout,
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
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    break
                try:
                    frame = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                if not isinstance(frame, dict):
                    continue

                frame_type = str(frame.get("type") or "")
                if frame_type == "message_stop":
                    break
                if frame_type == "message_delta":
                    usage = frame.get("usage")
                    if isinstance(usage, dict) and usage.get("output_tokens"):
                        reported_tokens_out = int(usage["output_tokens"])
                    continue
                if frame_type != "content_block_delta":
                    continue

                delta = frame.get("delta") or {}
                if not isinstance(delta, dict):
                    continue
                delta_type = str(delta.get("type") or "")
                if delta_type == "thinking_delta":
                    thought = str(delta.get("thinking") or "")
                    if thought and not suppress_thinking:
                        now = time.perf_counter()
                        if first_token_at is None:
                            first_token_at = now
                        if first_think_at is None:
                            first_think_at = now
                        last_think_at = now
                        thinking_parts.append(thought)
                        yield {"type": "thinking", "text": thought}
                elif delta_type == "text_delta":
                    text = str(delta.get("text") or "")
                    if text:
                        for evt_type, evt_text in parser.feed(text):
                            if not evt_text:
                                continue
                            now = time.perf_counter()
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
                now = time.perf_counter()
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

            finished = time.perf_counter()
            full_answer = "".join(answer_parts).strip()
            full_thinking = "".join(thinking_parts).strip()
            total_sec = max(finished - started, 0.001)
            ttft_ms = round(((first_token_at or finished) - started) * 1000.0, 1)
            thinking_duration_ms = (
                round(((last_think_at or finished) - first_think_at) * 1000.0, 1)
                if first_think_at is not None
                else 0.0
            )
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
