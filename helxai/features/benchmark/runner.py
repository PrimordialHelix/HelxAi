"""Deterministic local benchmark runner measuring TTFT, latency, and throughput."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from helxai.core.config import get_writable_data_dir
from helxai.core.hardware import get_hardware_profile

BENCHMARK_PROMPTS: tuple[dict[str, str], ...] = (
    {
        "id": "qa",
        "label": "Short Q&A",
        "prompt": "In one concise sentence, explain what a hash table is.",
    },
    {
        "id": "json",
        "label": "Structured JSON",
        "prompt": (
            'Return a compact JSON object with keys "status" (string) and '
            '"items" (array of 3 short strings).'
        ),
    },
    {
        "id": "reasoning",
        "label": "Reasoning",
        "prompt": (
            "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than "
            "the ball. How much does the ball cost? Give the answer in 2 short lines."
        ),
    },
)

MAX_HISTORY_ENTRIES = 50


def estimate_token_count(text: str) -> int:
    cleaned = (text or "").strip()
    if not cleaned:
        return 0
    return max(1, len(cleaned) // 4)


class BenchmarkRunner:
    """Run deterministic local model benchmarks and persist history to benchmarks.json."""

    def __init__(self, history_path: str | Path | None = None):
        self._lock = threading.RLock()
        self._history_path = (
            Path(history_path)
            if history_path is not None
            else get_writable_data_dir() / "benchmarks.json"
        )

    @property
    def history_path(self) -> Path:
        return self._history_path

    def load_history(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self._history_path.exists():
                return []
            try:
                raw = json.loads(self._history_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return []
            if not isinstance(raw, list):
                return []
            return [entry for entry in raw if isinstance(entry, dict)]

    def _save_history(self, entries: list[dict[str, Any]]) -> None:
        self._history_path.parent.mkdir(parents=True, exist_ok=True)
        trimmed = entries[-MAX_HISTORY_ENTRIES:]
        tmp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(self._history_path.parent),
                prefix=".benchmarks_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                json.dump(trimmed, tmp_file, indent=2)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
                tmp_name = tmp_file.name
            os.replace(tmp_name, self._history_path)
            tmp_name = None
        finally:
            if tmp_name and os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def run(
        self,
        generate_fn: Callable[[str], str | Iterable[str]],
        *,
        model_name: str = "local",
        models_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        """Execute the deterministic prompt set and persist the measured metrics."""
        results: list[dict[str, Any]] = []

        for case in BENCHMARK_PROMPTS:
            start = time.perf_counter()
            ttft_ms: float | None = None
            chunks: list[str] = []
            error_text: str | None = None

            try:
                output = generate_fn(case["prompt"])
                if isinstance(output, str):
                    ttft_ms = round((time.perf_counter() - start) * 1000.0, 1)
                    chunks.append(output)
                else:
                    for part in output:
                        piece = str(part or "")
                        if piece and ttft_ms is None:
                            ttft_ms = round((time.perf_counter() - start) * 1000.0, 1)
                        chunks.append(piece)
            except Exception as exc:
                error_text = str(exc)

            total_ms = round((time.perf_counter() - start) * 1000.0, 1)
            if ttft_ms is None:
                ttft_ms = total_ms
            response_text = "".join(chunks)
            tokens = estimate_token_count(response_text)
            tps = round(tokens / max(total_ms / 1000.0, 0.001), 1) if tokens > 0 else 0.0

            results.append(
                {
                    "id": case["id"],
                    "label": case["label"],
                    "ttft_ms": ttft_ms,
                    "latency_ms": total_ms,
                    "tokens": tokens,
                    "tokens_per_sec": tps,
                    "error": error_text,
                }
            )

        hardware = get_hardware_profile(models_dir)
        ram = hardware.get("ram", {}) or {}
        gpu = hardware.get("gpu", {}) or {}
        count = max(1, len(results))
        avg_ttft = round(sum(r["ttft_ms"] for r in results) / count, 1)
        avg_latency = round(sum(r["latency_ms"] for r in results) / count, 1)
        avg_tps = round(sum(r["tokens_per_sec"] for r in results) / count, 1)
        total_tokens = sum(r["tokens"] for r in results)

        record = {
            "id": f"bench-{int(time.time() * 1000)}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "model": str(model_name or "local"),
            "avg_ttft_ms": avg_ttft,
            "avg_latency_ms": avg_latency,
            "avg_tokens_per_sec": avg_tps,
            "total_tokens": total_tokens,
            "ram_available_gb": ram.get("available_gb", 0),
            "ram_total_gb": ram.get("total_gb", 0),
            "gpu_name": gpu.get("name", "CPU only"),
            "vram_gb": gpu.get("vram_gb", 0),
            "prompts": results,
        }

        with self._lock:
            history = self.load_history()
            history.append(record)
            self._save_history(history)
            saved_history = list(reversed(history[-MAX_HISTORY_ENTRIES:]))

        return {
            "run": record,
            "history": saved_history,
            "hardware": hardware,
        }
