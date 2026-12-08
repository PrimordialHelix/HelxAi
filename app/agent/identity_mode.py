import re
from typing import Dict, Optional


IDENTITY_PROMPT = "Who is using HELX?\n1. Priti\n2. PrimordialHelx"
INVALID_IDENTITY_PROMPT = "Invalid identity. Choose: Priti or PrimordialHelx."


def detect_identity(user_input: str, session: Dict[str, str]) -> Optional[str]:
    existing_identity = (session or {}).get("identity")
    if existing_identity:
        return existing_identity

    lowered = (user_input or "").strip().lower()
    if "i am priti" in lowered:
        return "Priti"
    if "i am primordialhelx" in lowered:
        return "PrimordialHelx"
    return None


def is_invalid_identity_input(user_input: str) -> bool:
    lowered = (user_input or "").strip().lower()
    if not lowered.startswith("i am "):
        return False
    if "i am priti" in lowered or "i am primordialhelx" in lowered:
        return False
    return bool(re.match(r"^i am [a-z0-9_\- ]+$", lowered))


def get_system_prompt(identity: str) -> str:
    if identity == "Priti":
        return (
            "You are HELX.\n\n"
            "User is Priti.\n\n"
            "Rules:\n"
            "- Keep responses short (1-3 sentences)\n"
            "- Be helpful and natural\n"
            "- Do NOT include technical/system details\n"
            "- Do NOT expose internal logic"
        )

    if identity == "PrimordialHelx":
        return (
            "You are HELX (developer mode).\n\n"
            "User is PrimordialHelx.\n\n"
            "Rules:\n"
            "- Provide technical explanations when needed\n"
            "- Allow system-level reasoning\n"
            "- Be direct and precise"
        )

    return ""


def truncate_to_3_sentences(response: str) -> str:
    text = (response or "").strip()
    if not text:
        return text

    parts = re.split(r"(?<=[.!?])\s+", text)
    kept = [part.strip() for part in parts if part.strip()]
    return " ".join(kept[:3]).strip()


def enforce_mode(identity: Optional[str], response: str) -> str:
    text = (response or "").strip()
    if identity != "Priti":
        return text

    forbidden_patterns = [
        r"\bagent[s]?\b",
        r"\brouting\b",
        r"\bmemory\b",
        r"\bdebug\b",
        r"\bsystem prompt\b",
        r"\bcontext builder\b",
        r"\barchitecture\b",
    ]
    lowered = text.lower()
    if any(re.search(pattern, lowered) for pattern in forbidden_patterns):
        return "I can help with that in a simple way. Tell me what you want to do next."

    return truncate_to_3_sentences(text)

