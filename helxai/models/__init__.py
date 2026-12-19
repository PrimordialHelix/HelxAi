"""Curated local model catalog and background downloader."""

from .manager import (
    MODEL_CATALOG,
    ModelManager,
    detect_host_ram_gb,
    get_models_dir,
    recommend_model_id,
)

__all__ = [
    "MODEL_CATALOG",
    "ModelManager",
    "detect_host_ram_gb",
    "get_models_dir",
    "recommend_model_id",
]
