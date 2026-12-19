"""Document and knowledge storage helpers."""

from pathlib import Path

from helxai.core.config import KNOWLEDGE_DIR


def list_knowledge_files() -> list[Path]:
    """Return sorted knowledge files available in the bundled knowledge directory."""
    if not KNOWLEDGE_DIR.exists():
        return []
    return sorted(p for p in KNOWLEDGE_DIR.rglob("*") if p.is_file())


__all__ = ["list_knowledge_files"]
