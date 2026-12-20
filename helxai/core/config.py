"""
Configuration module for Helx AI Assistant.
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = APP_DIR.parent


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller frozen bundle."""
    return bool(getattr(sys, "frozen", False))


def get_bundle_root() -> Path:
    """Resolve the read-only bundle root (sys._MEIPASS when frozen, else PROJECT_DIR)."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return PROJECT_DIR


def get_resource_path(*parts: str) -> Path:
    """Resolve a read-only bundled asset path."""
    return get_bundle_root().joinpath(*parts)


def get_bundled_asset_paths() -> dict[str, Path]:
    """Return read-only bundled asset directories."""
    root = get_bundle_root()
    return {
        "root": root,
        "ui": root / "ui",
        "knowledge": root / "knowledge",
        "assets": root / "assets",
    }


def get_writable_data_dir() -> Path:
    """Resolve the writable user data directory.

    Precedence:
    1. HELX_DATA_DIR environment variable if set.
    2. %LOCALAPPDATA%\\HelxAI (Windows) or ~/.local/share/helxai (POSIX) when frozen.
    3. Repo data/ directory in normal development runs.
    """
    env_data_dir = os.getenv("HELX_DATA_DIR", "").strip()
    if env_data_dir:
        return Path(env_data_dir).expanduser().resolve()
    if is_frozen():
        local_app_data = os.getenv("LOCALAPPDATA", "").strip()
        if local_app_data:
            return (Path(local_app_data).expanduser() / "HelxAI").resolve()
        if os.name == "nt":
            return (Path.home() / "AppData" / "Local" / "HelxAI").resolve()
        return (Path.home() / ".local" / "share" / "helxai").resolve()
    return (PROJECT_DIR / "data").resolve()


def get_user_data_paths() -> dict[str, Path]:
    """Return writable user data paths for conversations, memory, settings, and models."""
    base = get_writable_data_dir()
    return {
        "root": base,
        "conversations": base / "conversations",
        "memory": base / "memory",
        "settings": base / "settings.json",
        "models": base / "models",
    }


BUNDLE_ROOT = get_bundle_root()
UI_DIR = get_resource_path("ui")
KNOWLEDGE_DIR = get_resource_path("knowledge")
ASSETS_DIR = get_resource_path("assets")

DEFAULT_RUNTIME_ROOT = get_writable_data_dir() if is_frozen() else PROJECT_DIR
RUNTIME_ROOT = Path(os.getenv("HELX_RUNTIME_ROOT", DEFAULT_RUNTIME_ROOT)).resolve()
DATA_DIR = Path(os.getenv("DATA_DIR", get_writable_data_dir())).resolve()
CONVERSATIONS_DIR = Path(os.getenv("CONVERSATIONS_DIR", DATA_DIR / "conversations")).resolve()
SETTINGS_FILE = Path(os.getenv("SETTINGS_FILE", DATA_DIR / "settings.json")).resolve()
MODELS_DIR = Path(os.getenv("HELX_MODELS_DIR", DATA_DIR / "models")).resolve()
LOGCON_DIR = Path(os.getenv("LOGCON_DIR", RUNTIME_ROOT / "LogCon")).resolve()
CONFIG_DIR = Path(os.getenv("CONFIG_DIR", RUNTIME_ROOT / "config")).resolve()
MEMORY_DIR = Path(os.getenv("MEMORY_DIR", RUNTIME_ROOT / "memory")).resolve()
LOGS_DIR = Path(os.getenv("LOGS_DIR", RUNTIME_ROOT / "logs")).resolve()
HELX_DIR = Path(os.getenv("HELX_DIR", RUNTIME_ROOT / "Helx")).resolve()
HELXAI_DIR = Path(os.getenv("HELXAI_DIR", HELX_DIR / "HelxAi")).resolve()
OLLAMA_DIR = Path(os.getenv("OLLAMA_DIR", HELX_DIR / "Ollama")).resolve()
PRIVATE_LOGCON_DIR = Path(os.getenv("PRIVATE_LOGCON_DIR", HELXAI_DIR / "PrivateConversations")).resolve()
CACHE_DIR = Path(os.getenv("CACHE_DIR", RUNTIME_ROOT / "cache")).resolve()
UPDATES_DIR = Path(os.getenv("UPDATES_DIR", RUNTIME_ROOT / "updates")).resolve()
BINARIES_DIR = Path(os.getenv("BINARIES_DIR", RUNTIME_ROOT / "bin")).resolve()

for env_path in [RUNTIME_ROOT / ".env", PROJECT_DIR / ".env", BUNDLE_ROOT / ".env.example"]:
    if env_path.exists():
        load_dotenv(env_path, override=False)
        break

for path in [
    DATA_DIR,
    CONVERSATIONS_DIR,
    LOGCON_DIR,
    CONFIG_DIR,
    MEMORY_DIR,
    LOGS_DIR,
    HELX_DIR,
    HELXAI_DIR,
    OLLAMA_DIR,
    PRIVATE_LOGCON_DIR,
    CACHE_DIR,
    UPDATES_DIR,
    BINARIES_DIR,
]:
    path.mkdir(parents=True, exist_ok=True)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")

_DEFAULT_OLLAMA_SCHEME = "http"
_DEFAULT_OLLAMA_HOST = "localhost:11434"
OLLAMA_URL = os.getenv("OLLAMA_URL", f"{_DEFAULT_OLLAMA_SCHEME}://{_DEFAULT_OLLAMA_HOST}")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5")
OLLAMA_MODELS = os.getenv("OLLAMA_MODELS")

ONLINE_MODEL = os.getenv("ONLINE_MODEL", "gpt-3.5-turbo")

DEBUG = os.getenv("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

APP_NAME = "Helx AI Assistant"
VERSION = "0.2.0"

DEFAULT_USER_SETTINGS: Dict[str, object] = {
    "temperature": 0.1,
    "top_k": 50,
    "repeat_penalty": 1.1,
    "context_limit": 8192,
    "thinking_enabled": True,
    "thinking_mode": "auto",
    "preferred_backend": "auto",
    "local_llm_base_url": "",
    "ollama_base_url": OLLAMA_URL,
    "search_provider": "auto",
    "accent_theme": "studio-dark",
    "compact_mode": False,
    "voice_enabled": True,
    "default_private": False,
    "gpu_mode": "auto",
    "cpu_threads": 0,
    "ctx_size": 0,
    "idle_unload_minutes": 10,
    "auto_start_runtime": True,
}

_SEARCH_KEY_ENV_MAP: Dict[str, tuple[str, ...]] = {
    "serper": ("SERPER_API_KEY",),
    "brave": ("BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY"),
}


def get_settings_path() -> Path:
    """Return the active user settings.json path inside the writable data directory."""
    return get_writable_data_dir() / "settings.json"


def get_masked_api_keys() -> Dict[str, Dict[str, object]]:
    """Return configured flags and masked previews without ever exposing raw secrets."""
    from helxai.providers.registry import ProviderRegistry, mask_secret

    masked: Dict[str, Dict[str, object]] = ProviderRegistry().get_masked_secrets()
    for provider, env_names in _SEARCH_KEY_ENV_MAP.items():
        value = ""
        for name in env_names:
            candidate = os.getenv(name, "").strip()
            if candidate:
                value = candidate
                break
        masked[provider] = {
            "configured": bool(value),
            "masked": mask_secret(value),
        }
    return masked


def _coerce_setting_value(key: str, value: object) -> object:
    if key == "temperature":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("temperature must be a number")
        return round(max(0.0, min(2.0, float(value))), 3)
    if key == "top_k":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("top_k must be an integer")
        return max(1, min(500, int(value)))
    if key == "repeat_penalty":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("repeat_penalty must be a number")
        return round(max(0.5, min(2.5, float(value))), 3)
    if key == "context_limit":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("context_limit must be an integer")
        return max(512, min(262144, int(value)))
    if key == "thinking_mode":
        if not isinstance(value, str) or value.strip().lower() not in {"off", "auto", "low", "medium", "high"}:
            raise ValueError("thinking_mode must be 'off', 'auto', 'low', 'medium', or 'high'")
        return value.strip().lower()
    if key == "gpu_mode":
        if not isinstance(value, str) or value.strip().lower() not in {"auto", "gpu", "cpu"}:
            raise ValueError("gpu_mode must be 'auto', 'gpu', or 'cpu'")
        return value.strip().lower()
    if key == "cpu_threads":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("cpu_threads must be an integer")
        return max(0, min(128, int(value)))
    if key == "ctx_size":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("ctx_size must be an integer")
        if value == 0:
            return 0
        return max(512, min(262144, int(value)))
    if key == "idle_unload_minutes":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("idle_unload_minutes must be an integer")
        return max(0, min(240, int(value)))
    if key in {
        "thinking_enabled",
        "compact_mode",
        "voice_enabled",
        "default_private",
        "auto_start_runtime",
    }:
        if not isinstance(value, bool):
            raise ValueError(f"{key} must be a boolean")
        return value
    if key in {
        "preferred_backend",
        "local_llm_base_url",
        "ollama_base_url",
        "search_provider",
        "accent_theme",
    }:
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
        return value.strip()
    raise ValueError(f"Unsupported setting: {key}")


def _write_settings_atomic(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def load_user_settings() -> Dict[str, object]:
    """Load non-secret user settings, creating defaults cleanly if settings.json is absent."""
    path = get_settings_path()
    saved: Dict[str, object] = {}
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                saved = raw
        except (OSError, json.JSONDecodeError):
            saved = {}
    else:
        try:
            _write_settings_atomic(path, dict(DEFAULT_USER_SETTINGS))
        except OSError:
            pass

    merged = dict(DEFAULT_USER_SETTINGS)
    for key in DEFAULT_USER_SETTINGS:
        if key in saved:
            try:
                merged[key] = _coerce_setting_value(key, saved[key])
            except ValueError:
                pass

    return {
        "settings": merged,
        "api_keys": get_masked_api_keys(),
        "settings_path": str(path),
    }


def save_user_settings(updates: Dict[str, object]) -> Dict[str, object]:
    """Validate and persist allowed non-secret user settings to settings.json."""
    if not isinstance(updates, dict):
        raise ValueError("Settings payload must be a JSON object")

    current = load_user_settings()["settings"]
    updated = dict(current)

    for key, value in updates.items():
        if key not in DEFAULT_USER_SETTINGS:
            continue
        updated[key] = _coerce_setting_value(key, value)

    _write_settings_atomic(get_settings_path(), updated)
    return load_user_settings()
