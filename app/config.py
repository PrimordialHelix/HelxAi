"""
Configuration module for Helx AI Assistant.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
DEFAULT_RUNTIME_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else PROJECT_DIR
RUNTIME_ROOT = Path(os.getenv("HELX_RUNTIME_ROOT", DEFAULT_RUNTIME_ROOT)).resolve()
DATA_DIR = Path(os.getenv("DATA_DIR", RUNTIME_ROOT / "data")).resolve()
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

for env_path in [RUNTIME_ROOT / ".env", PROJECT_DIR / ".env", RUNTIME_ROOT / ".env.example"]:
    if env_path.exists():
        load_dotenv(env_path, override=False)
        break

for path in [
    DATA_DIR,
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

# AI Provider settings
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")

# Ollama settings
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5")
OLLAMA_MODELS = os.getenv("OLLAMA_MODELS")

# Online mode settings
ONLINE_MODEL = os.getenv("ONLINE_MODEL", "gpt-3.5-turbo")

# Debug settings
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Application settings
APP_NAME = "Helx AI Assistant"
VERSION = "1.0.0"
