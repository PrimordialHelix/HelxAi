#!/usr/bin/env python3
import json
import math
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from helxai.brain.agent_governor import AgentGovernor
from helxai.core.perf import (
    HAS_COMPILED_ACCELERATOR,
    score_governor_candidate_fast,
    score_memory_entry_fast,
)
from helxai.storage.memory.memory_manager import MemoryManager


def baseline_memory_score(query_keywords, entry_keywords, emotion, entry_emotion, age_hours, importance, is_summary):
    if not emotion or emotion == "neutral":
        emotion_similarity = 1.0 if entry_emotion != "neutral" else 0.5
    elif emotion == entry_emotion:
        emotion_similarity = 5.0
    elif {emotion, entry_emotion} <= {"sad", "lonely"}:
        emotion_similarity = 4.0
    elif {emotion, entry_emotion} <= {"stressed", "anxious", "angry"}:
        emotion_similarity = 2.5
    else:
        emotion_similarity = 0.5

    keyword_overlap = len(set(query_keywords) & set(entry_keywords))
    recency_score = max(0.0, 12.0 - math.log1p(max(age_hours, 0.0)))
    decay_multiplier = max(0.2, 1.0 - min(age_hours / (24.0 * 14.0), 0.8))
    score = (
        emotion_similarity * 5.0
        + keyword_overlap * 2.5
        + recency_score
        + importance * 3.5
        + (1.5 if is_summary else 0.0)
        + (2.0 if entry_emotion != "neutral" else 0.0)
    ) * decay_multiplier
    return score


def baseline_governor_score(is_primary, is_secondary, word_count, correctness, emotional_leakage, generic_reply, repetition):
    relevance = 40 if is_primary else 28 if is_secondary else 8
    clarity = 20 if 8 <= word_count <= 120 else 10
    penalties = (50 if emotional_leakage else 0) + (30 if generic_reply else 0) + (20 if repetition else 0)
    return max(0, relevance + clarity + correctness - penalties)


def benchmark_memory(iterations=20000):
    query_keywords = ["exam", "lonely", "tomorrow", "study"]
    entry_keywords = ["exam", "tomorrow", "pressure", "study", "focus"]

    started = time.perf_counter()
    for _ in range(iterations):
        baseline_memory_score(query_keywords, entry_keywords, "stressed", "stressed", 6.0, 5, False)
    baseline_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    for _ in range(iterations):
        score_memory_entry_fast(query_keywords, entry_keywords, "stressed", "stressed", 6.0, 5, False)
    accelerated_ms = (time.perf_counter() - started) * 1000

    return {
        "baseline_ms": round(baseline_ms, 2),
        "accelerated_ms": round(accelerated_ms, 2),
        "speedup_x": round((baseline_ms / accelerated_ms), 2) if accelerated_ms else None,
    }


def benchmark_governor(iterations=30000):
    started = time.perf_counter()
    for _ in range(iterations):
        baseline_governor_score(True, False, 24, 28, False, False, False)
    baseline_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    for _ in range(iterations):
        score_governor_candidate_fast(
            is_primary=True,
            is_secondary=False,
            word_count=24,
            correctness=28,
            emotional_leakage=False,
            generic_reply=False,
            repetition=False,
        )
    accelerated_ms = (time.perf_counter() - started) * 1000

    return {
        "baseline_ms": round(baseline_ms, 2),
        "accelerated_ms": round(accelerated_ms, 2),
        "speedup_x": round((baseline_ms / accelerated_ms), 2) if accelerated_ms else None,
    }


def behavior_check():
    memory_manager = MemoryManager()
    governor = AgentGovernor()
    memory_results = memory_manager.search_memory("i have exam tomorrow", emotion="stressed", limit=3)
    candidate = governor.score_candidate(
        {
            "agent": "planner",
            "response": "1. Start with the chapter most likely to appear. 2. Study in one focused block. 3. End with a quick recap.",
            "confidence": 0.88,
        },
        {"intent": "planning"},
        [],
    )
    return {
        "memory_results": len(memory_results),
        "planner_score": candidate.get("score"),
        "accelerator_compiled": HAS_COMPILED_ACCELERATOR,
    }


def main():
    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "memory_scoring": benchmark_memory(),
        "governor_scoring": benchmark_governor(),
        "behavior_check": behavior_check(),
    }
    output_path = PROJECT_ROOT / "logs" / "hybrid_performance_report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
