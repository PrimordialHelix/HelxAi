"""
Configuration module for Helx AI Assistant.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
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
