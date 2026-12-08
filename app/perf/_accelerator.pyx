# cython: language_level=3, boundscheck=False, wraparound=False, initializedcheck=False
from libc.math cimport log1p


cdef double _emotion_similarity(str current_emotion, str entry_emotion):
    if not current_emotion or current_emotion == "neutral":
        return 1.0 if entry_emotion != "neutral" else 0.5
    if current_emotion == entry_emotion:
        return 5.0
    if {current_emotion, entry_emotion} <= {"sad", "lonely"}:
        return 4.0
    if {current_emotion, entry_emotion} <= {"stressed", "anxious", "angry"}:
        return 2.5
    return 0.5


cpdef tuple score_memory_entry_fast(
    query_keywords,
    entry_keywords,
    str emotion,
    str entry_emotion,
    double age_hours,
    int importance,
    bint is_summary,
):
    cdef int keyword_overlap = len(set(query_keywords).intersection(set(entry_keywords)))
    cdef double emotion_score = _emotion_similarity(emotion, entry_emotion) * 5.0
    cdef double keyword_score = keyword_overlap * 2.5
    cdef double recency_score = max(0.0, 12.0 - log1p(age_hours if age_hours > 0.0 else 0.0))
    cdef double decay_multiplier = max(0.2, 1.0 - min(age_hours / (24.0 * 14.0), 0.8))
    cdef double importance_score = importance * 3.5
    cdef double summary_bonus = 1.5 if is_summary else 0.0
    cdef double emotional_priority_bonus = 2.0 if entry_emotion != "neutral" else 0.0
    cdef double score = (emotion_score + keyword_score + recency_score + importance_score + summary_bonus + emotional_priority_bonus) * decay_multiplier
    return score, keyword_overlap, recency_score


cpdef tuple score_governor_candidate_fast(
    bint is_primary,
    bint is_secondary,
    int word_count,
    int correctness,
    bint emotional_leakage,
    bint generic_reply,
    bint repetition,
):
    cdef int relevance
    cdef int clarity
    cdef int penalty_total = 0
    cdef int base_score
    cdef int score

    if is_primary:
        relevance = 40
    elif is_secondary:
        relevance = 28
    else:
        relevance = 8

    clarity = 20 if 8 <= word_count <= 120 else 10
    if emotional_leakage:
        penalty_total += 50
    if generic_reply:
        penalty_total += 30
    if repetition:
        penalty_total += 20

    base_score = relevance + clarity + correctness
    score = base_score - penalty_total
    if score < 0:
        score = 0
    return score, base_score, penalty_total, clarity
