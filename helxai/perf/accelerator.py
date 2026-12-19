try:
    from ._accelerator_c import score_governor_candidate_fast, score_memory_entry_fast

    HAS_COMPILED_ACCELERATOR = True
except ImportError:
    try:
        from ._accelerator import score_governor_candidate_fast, score_memory_entry_fast

        HAS_COMPILED_ACCELERATOR = True
    except ImportError:
        from ._accelerator_fallback import score_governor_candidate_fast, score_memory_entry_fast

        HAS_COMPILED_ACCELERATOR = False

__all__ = [
    "HAS_COMPILED_ACCELERATOR",
    "score_governor_candidate_fast",
    "score_memory_entry_fast",
]
