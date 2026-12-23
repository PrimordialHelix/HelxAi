"""Incremental <think>...</think> stream parser and telemetry helpers."""

from __future__ import annotations

from typing import List, Tuple

_OPEN_TAG = "<think>"
_CLOSE_TAG = "</think>"


def estimate_stream_tokens(text: str) -> int:
    """Return a fast, dependency-free token estimate for streaming telemetry."""
    cleaned = (text or "").strip()
    if not cleaned:
        return 0
    words = len(cleaned.split())
    char_est = max(1, len(cleaned) // 4)
    return max(words, char_est)


def _trailing_partial_tag_len(text: str, tag: str) -> int:
    """Return length of the longest suffix of text that is a prefix of tag."""
    lower = text.lower()
    max_check = min(len(lower), len(tag) - 1)
    for length in range(max_check, 0, -1):
        if lower.endswith(tag[:length]):
            return length
    return 0


class IncrementalThinkParser:
    """Split streaming deltas into ('thinking' | 'chunk', text) events on the fly."""

    def __init__(self, *, suppress_thinking: bool = False) -> None:
        self.suppress_thinking = bool(suppress_thinking)
        self._in_think = False
        self._pending = ""

    def feed(self, delta: str) -> List[Tuple[str, str]]:
        if not delta:
            return []
        buf = self._pending + str(delta)
        self._pending = ""
        events: List[Tuple[str, str]] = []

        while buf:
            lower = buf.lower()
            if not self._in_think:
                idx = lower.find(_OPEN_TAG)
                if idx != -1:
                    before = buf[:idx]
                    if before:
                        events.append(("chunk", before))
                    buf = buf[idx + len(_OPEN_TAG) :]
                    self._in_think = True
                    continue

                partial = _trailing_partial_tag_len(buf, _OPEN_TAG)
                if partial:
                    emit = buf[:-partial]
                    if emit:
                        events.append(("chunk", emit))
                    self._pending = buf[-partial:]
                else:
                    events.append(("chunk", buf))
                buf = ""
            else:
                idx = lower.find(_CLOSE_TAG)
                if idx != -1:
                    thought = buf[:idx]
                    if thought and not self.suppress_thinking:
                        events.append(("thinking", thought))
                    buf = buf[idx + len(_CLOSE_TAG) :]
                    self._in_think = False
                    continue

                partial = _trailing_partial_tag_len(buf, _CLOSE_TAG)
                if partial:
                    emit = buf[:-partial]
                    if emit and not self.suppress_thinking:
                        events.append(("thinking", emit))
                    self._pending = buf[-partial:]
                else:
                    if not self.suppress_thinking:
                        events.append(("thinking", buf))
                buf = ""

        return events

    def flush(self) -> List[Tuple[str, str]]:
        if not self._pending:
            return []
        leftover = self._pending
        self._pending = ""
        if self._in_think:
            if self.suppress_thinking:
                return []
            return [("thinking", leftover)]
        return [("chunk", leftover)]
