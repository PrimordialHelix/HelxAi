import os
from pathlib import Path
from typing import List, Optional, Tuple

import requests


def _normalize_model_name(model_name: Optional[str]) -> str:
    return (model_name or "qwen2.5").strip().replace(",", ".")


def _base_url(raw_url: Optional[str] = None) -> str:
    base = (raw_url or os.getenv("OLLAMA_URL", "http://localhost:11434")).strip().rstrip("/")
    for suffix in ("/api/chat", "/api/generate", "/api", "/"):
        if base.endswith(suffix):
            base = base[:-len(suffix)] if suffix != "/" else base
            break
    return base or "http://localhost:11434"


def _chat_url(raw_url: Optional[str] = None) -> str:
    return f"{_base_url(raw_url)}/api/chat"


def _generate_url(raw_url: Optional[str] = None) -> str:
    return f"{_base_url(raw_url)}/api/generate"


def _tags_url(raw_url: Optional[str] = None) -> str:
    return f"{_base_url(raw_url)}/api/tags"


def _installed_models(raw_url: Optional[str] = None) -> List[str]:
    response = requests.get(_tags_url(raw_url), timeout=2)
    response.raise_for_status()
    data = response.json()
    models = data.get("models", [])
    installed = []
    for model in models:
        name = model.get("name")
        if name:
            installed.append(str(name))
    return installed


def inspect_model_availability(raw_url: Optional[str] = None, model_name: Optional[str] = None) -> dict:
    ollama_model = _normalize_model_name(model_name or os.getenv("OLLAMA_MODEL", "qwen2.5"))
    try:
        installed = _installed_models(raw_url)
    except requests.exceptions.RequestException as error:
        return {
            "available": False,
            "reason": "Ollama server is not reachable",
            "model": ollama_model,
            "suggestion": "Start Ollama and make sure OLLAMA_URL points to the running service.",
            "error": str(error),
        }

    if ollama_model in installed:
        return {
            "available": True,
            "reason": "model ready",
            "model": ollama_model,
            "installed_models": installed[:10],
        }

    model_path = _model_on_disk(ollama_model)
    if model_path:
        return {
            "available": False,
            "reason": "model files exist but Ollama cannot see them",
            "model": ollama_model,
            "installed_models": installed[:10],
            "model_path": str(model_path),
            "suggestion": "Restart Ollama so it uses the expected models directory.",
        }

    return {
        "available": False,
        "reason": "model missing",
        "model": ollama_model,
        "installed_models": installed[:10],
        "suggestion": f"Run: ollama pull {ollama_model}",
    }


def _model_storage_candidates() -> List[Path]:
    candidates: List[Path] = []
    configured = os.getenv("OLLAMA_MODELS", "").strip()
    if configured:
        candidates.append(Path(configured))

    project_dir = Path(__file__).resolve().parents[2]
    candidates.append(project_dir / "Helx" / "Ollama" / "models")
    candidates.append(project_dir / ".ollama" / "models")

    home_models = Path.home() / ".ollama" / "models"
    candidates.append(home_models)

    if os.name == "nt":
        current_drive = project_dir.drive
        if current_drive:
            candidates.append(Path(f"{current_drive}\\.ollama\\models"))
        # Add common alternative drives
        for drive in ["D:", "E:", "F:", "C:"]:
            if drive != current_drive:
                candidates.append(Path(f"{drive}\\.ollama\\models"))

    unique: List[Path] = []
    seen = set()
    for path in candidates:
        normalized = str(path).lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        unique.append(path)
    return unique


def _model_on_disk(model_name: str) -> Optional[Path]:
    normalized = _normalize_model_name(model_name)
    manifest_suffix = Path("manifests") / "registry.ollama.ai" / "library" / normalized
    for base_dir in _model_storage_candidates():
        manifest_dir = base_dir / manifest_suffix
        if manifest_dir.exists():
            return manifest_dir
    return None


def generate_response(
    prompt: str,
    conversation_history: Optional[List[dict]] = None,
    system_prompt: Optional[str] = None,
) -> Tuple[Optional[str], int]:
    ollama_chat_url = _chat_url()
    ollama_generate_url = _generate_url()
    ollama_model = _normalize_model_name(os.getenv("OLLAMA_MODEL", "qwen2.5"))
    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if conversation_history:
        for message in conversation_history[-5:]:
            role = message.get("role", "user")
            content = message.get("content", "")
            if content:
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": prompt})

    model_status = inspect_model_availability(model_name=ollama_model)
    if not model_status.get("available"):
        suggestion = model_status.get("suggestion", f"Run: ollama pull {ollama_model}")
        return (
            f"Ollama is not ready for '{ollama_model}'. {model_status.get('reason', 'Model unavailable')}. {suggestion}",
            0,
        )

    chat_payload = {"model": ollama_model, "messages": messages, "stream": False, "options": {"temperature": 0.7}}
    try:
        try:
            response = requests.post(ollama_chat_url, json=chat_payload, timeout=15)
            response.raise_for_status()
            data = response.json()
            text = str(data.get("message", {}).get("content", "")).strip()
        except requests.exceptions.HTTPError as error:
            if error.response is None or error.response.status_code != 404:
                raise

            context = ""
            if system_prompt:
                context += f"System: {system_prompt}\n\n"
            for message in messages:
                role = message.get("role", "user").capitalize()
                content = message.get("content", "")
                context += f"{role}: {content}\n"
            generate_payload = {"model": ollama_model, "prompt": f"{context}Assistant:", "stream": False, "temperature": 0.7}
            response = requests.post(ollama_generate_url, json=generate_payload, timeout=15)
            response.raise_for_status()
            data = response.json()
            text = str(data.get("response", "")).strip()
            if text.startswith("Assistant:"):
                text = text[len("Assistant:"):].strip()
        tokens_used = len(prompt.split()) + len(text.split()) + 50
        return text.strip(), tokens_used
    except requests.exceptions.RequestException as error:
        print(f"Ollama error: {error}")
        try:
            installed = _installed_models()
        except requests.exceptions.RequestException:
            return (
                "Ollama is configured as the offline provider, but the local Ollama server is not reachable. "
                "Start Ollama and make sure it is available at the configured OLLAMA_URL.",
                0,
            )

        if ollama_model not in installed:
            model_path = _model_on_disk(ollama_model)
            configured_dir = os.getenv("OLLAMA_MODELS", "").strip()
            if model_path and configured_dir:
                return (
                    f"Ollama is running, but it cannot see '{ollama_model}'. "
                    f"The model files exist at '{model_path}', while OLLAMA_MODELS is set to '{configured_dir}'. "
                    "Restart the Ollama service with the same OLLAMA_MODELS value or remove the override so both point to the same models directory.",
                    0,
                )
            if model_path:
                return (
                    f"Ollama is running, but it cannot see '{ollama_model}' even though the model files exist at "
                    f"'{model_path}'. Restart Ollama so it uses that models directory and try again.",
                    0,
                )
            available = ", ".join(installed[:5]) if installed else "no models installed"
            return (
                f"Ollama is running, but the model '{ollama_model}' is not installed. "
                f"Run `ollama pull {ollama_model}` and try again. Available: {available}.",
                0,
            )
        return None, 0


def is_available() -> bool:
    try:
        response = requests.get(_tags_url(), timeout=2)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False

