import math
from typing import Iterable, Sequence


def _emotion_similarity(current_emotion: str, entry_emotion: str) -> float:
    if not current_emotion or current_emotion == "neutral":
        return 1.0 if entry_emotion != "neutral" else 0.5
    if current_emotion == entry_emotion:
        return 5.0
    if {current_emotion, entry_emotion} <= {"sad", "lonely"}:
        return 4.0
    if {current_emotion, entry_emotion} <= {"stressed", "anxious", "angry"}:
        return 2.5
    return 0.5


def score_memory_entry_fast(
    query_keywords: Sequence[str],
    entry_keywords: Sequence[str],
    emotion: str,
    entry_emotion: str,
    age_hours: float,
    importance: int,
    is_summary: bool,
) -> tuple[float, int, float]:
    query_set = query_keywords if isinstance(query_keywords, (set, frozenset)) else set(query_keywords)
    keyword_overlap = 0
    for keyword in entry_keywords:
        if keyword in query_set:
            keyword_overlap += 1
    emotion_score = _emotion_similarity(emotion, entry_emotion) * 5.0
    keyword_score = keyword_overlap * 2.5
    recency_score = max(0.0, 12.0 - math.log1p(max(age_hours, 0.0)))
    decay_multiplier = max(0.2, 1.0 - min(age_hours / (24.0 * 14.0), 0.8))
    importance_score = importance * 3.5
    summary_bonus = 1.5 if is_summary else 0.0
    emotional_priority_bonus = 2.0 if entry_emotion != "neutral" else 0.0
    score = (emotion_score + keyword_score + recency_score + importance_score + summary_bonus + emotional_priority_bonus) * decay_multiplier
    return score, keyword_overlap, recency_score


def score_governor_candidate_fast(
    *,
    is_primary: bool,
    is_secondary: bool,
    word_count: int,
    correctness: int,
    emotional_leakage: bool,
    generic_reply: bool,
    repetition: bool,
) -> tuple[int, int, int, int]:
    if is_primary:
        relevance = 40
    elif is_secondary:
        relevance = 28
    else:
        relevance = 8

    clarity = 20 if 8 <= word_count <= 120 else 10
    penalty_total = 0
    if emotional_leakage:
        penalty_total += 50
    if generic_reply:
        penalty_total += 30
    if repetition:
        penalty_total += 20

    base_score = relevance + clarity + correctness
    score = max(0, base_score - penalty_total)
    return score, base_score, penalty_total, clarity
