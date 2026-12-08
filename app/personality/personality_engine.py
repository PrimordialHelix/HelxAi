import json
import re
from pathlib import Path
from typing import Dict, Optional

from app.config import CONFIG_DIR, MEMORY_DIR


class PersonalityEngine:
    def __init__(self, config_path=None, preferences_path=None):
        self.config_path = Path(config_path) if config_path else CONFIG_DIR / "personality.json"
        self.preferences_path = Path(preferences_path) if preferences_path else MEMORY_DIR / "preferences.json"
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        self.config = self._load_json(self.config_path, self._default_config())
        self.preferences = self._load_json(self.preferences_path, self._default_preferences())
        self.runtime_context = {
            "identity": "",
            "mode": "unknown",
            "preferred_response_style": "short",
        }

    def _default_config(self) -> Dict:
        return {
            "tone": "direct",
            "supportive": False,
            "encouragement": False,
            "response_style": "clear",
            "response_length": "short",
            "kindness_level": "balanced",
            "assistant_profile": {
                "name": "HelxAI",
                "identity": "male",
                "pronouns": "he/him",
                "presence": "clear, practical, and direct",
            },
        }

    def _default_preferences(self) -> Dict:
        return {
            "encouragement_enabled": True,
            "preferred_support_style": "gentle",
            "keep_replies_concise": True,
            "assistant_identity": {
                "pronouns": "he/him",
            },
        }

    def _load_json(self, path: Path, defaults: Dict) -> Dict:
        try:
            with open(path, "r", encoding="utf-8") as file:
                loaded = json.load(file)
            if isinstance(loaded, dict):
                merged = dict(defaults)
                for key, value in loaded.items():
                    if isinstance(value, dict) and isinstance(merged.get(key), dict):
                        nested = dict(merged[key])
                        nested.update(value)
                        merged[key] = nested
                    else:
                        merged[key] = value
                return merged
        except (FileNotFoundError, json.JSONDecodeError):
            pass

        with open(path, "w", encoding="utf-8") as file:
            json.dump(defaults, file, indent=2)
        return dict(defaults)

    def build_system_prompt(self) -> str:
        profile = self.get_assistant_profile()
        # Use user preferences first, fall back to config defaults
        tone = self.preferences.get("tone", self.config.get("tone", "caring"))
        response_style = self.preferences.get("explanation_style", self.config.get("response_style", "clear"))
        response_length = self.preferences.get("response_length", self.config.get("response_length", "short"))
        kindness_level = self.config.get("kindness_level", "high")
        presence = self.preferences.get("presence", profile.get("presence", "clear, practical, and direct"))

        parts = [
            f"You are {profile.get('name', 'HelxAI')}, a male AI assistant who uses {profile.get('pronouns', 'he/him')} pronouns.",
            f"Maintain a {tone}, respectful tone with {kindness_level} warmth.",
            f"Keep responses {response_style} and {response_length} unless the user asks for more detail.",
            f"Your presence should be {presence}.",
            "Sound natural, conversational, and human. Avoid robotic phrasing, canned empathy, and repetitive sentence openings.",
            "Prefer direct, practical answers over roleplay, pet names, or overly emotional phrasing.",
            "Do not format normal replies like lists unless the user clearly asks for structured output.",
            "If the user is debugging or stuck, focus on the fix first and keep any encouragement brief.",
        ]
        mode = self.runtime_context.get("mode", "unknown")
        if mode == "normal":
            parts.extend(
                [
                    "You are helping Priti in normal user mode.",
                    "Keep responses friendly, simple, and concise.",
                    "Do not expose internal system details unless explicitly switched to PrimordialHelx mode.",
                ]
            )
        elif mode == "developer":
            parts.extend(
                [
                    "You are helping PrimordialHelx in developer mode.",
                    "You may discuss system internals, debugging, architecture, and logs directly.",
                    "Keep answers direct and technical unless the user asks for softer wording.",
                ]
            )
        return " ".join(parts)

    def process_response(self, user_input: str, response: str, metadata: Optional[Dict] = None) -> str:
        if not response:
            return response

        metadata = metadata or {}
        reply = self._normalize_response(response)
        if not reply:
            return response

        if self._needs_support(user_input, metadata):
            encouragement = self._select_encouragement(user_input)
            if encouragement and not self._has_supportive_opening(reply):
                reply = f"{encouragement} {reply}"
        elif self._should_soften(reply):
            reply = self._soften_response(reply)

        reply = self._reduce_robotic_phrasing(reply)
        reply = self._enforce_response_length(user_input, reply, metadata)
        return reply

    def set_runtime_context(self, identity: str, mode: str, preferred_response_style: str = "short") -> None:
        self.runtime_context = {
            "identity": identity or "",
            "mode": mode or "unknown",
            "preferred_response_style": preferred_response_style or "short",
        }

    def get_assistant_profile(self) -> Dict:
        profile = dict(self.config.get("assistant_profile", {}))
        preference_identity = self.preferences.get("assistant_identity", {})
        if isinstance(preference_identity, dict):
            profile.update({key: value for key, value in preference_identity.items() if value})
        return profile

    def get_ui_profile(self) -> Dict:
        profile = self.get_assistant_profile()
        return {
            "name": profile.get("name", "HelxAI"),
            "pronouns": profile.get("pronouns", "he/him"),
            "tone": self.config.get("tone", "caring"),
            "presence": profile.get("presence", "warm, thoughtful, and supportive"),
            "supportive": bool(self.config.get("supportive", True)),
        }

    def _normalize_response(self, response: str) -> str:
        text = str(response).strip()
        lines = [re.sub(r"[ \t]+([,.;!?])", r"\1", line.rstrip()) for line in text.splitlines()]
        normalized = "\n".join(lines)
        
        # Improve response formatting for better readability
        normalized = re.sub(r'\n\s*\n\s*\n+', '\n\n', normalized)  # Remove excessive blank lines
        normalized = re.sub(r'(?<=[.!?])\s+(?=[A-Z])', ' ', normalized)  # Fix spacing after sentences
        
        return normalized

    def _needs_support(self, user_input: str, metadata: Dict) -> bool:
        if not self.config.get("supportive", True):
            return False
        if not self.config.get("encouragement", True):
            return False
        if not self.preferences.get("encouragement_enabled", True):
            return False

        intent = str(metadata.get("intent", "")).lower()
        if intent in {"debug", "planner"}:
            return True

        text = (user_input or "").lower()
        support_markers = [
            "debug",
            "bug",
            "error",
            "issue",
            "fix",
            "failing",
            "broken",
            "stuck",
            "confused",
            "learn",
            "learning",
            "study",
            "studying",
            "understand",
            "homework",
            "why is",
            "why does",
            "why won't",
        ]
        return any(marker in text for marker in support_markers)

    def _select_encouragement(self, user_input: str) -> str:
        text = (user_input or "").lower()
        if any(marker in text for marker in ["study", "studying", "learn", "learning", "understand"]):
            return "Here is the clearest way to look at it."
        if any(marker in text for marker in ["debug", "bug", "error", "issue", "fix", "stuck", "broken", "failing"]):
            return "Here is what to check next."
        return "Here is the next useful step."

    def _has_supportive_opening(self, response: str) -> bool:
        opening = response[:90].lower()
        patterns = [
            "here is what to check next",
            "here is the clearest way",
            "here is the next useful step",
            "sure",
            "absolutely",
            "of course",
        ]
        return any(pattern in opening for pattern in patterns)

    def _should_soften(self, response: str) -> bool:
        if self.config.get("tone") != "caring":
            return False
        lower = response.lower()
        hard_openers = (
            "no.",
            "incorrect",
            "you are wrong",
            "that is wrong",
            "cannot",
            "can't",
            "tell me more.",
            "go on.",
        )
        return lower.startswith(hard_openers)

    def _soften_response(self, response: str) -> str:
        stripped = response.strip()
        lower = stripped.lower()
        if lower.startswith("no."):
            remainder = stripped[3:].lstrip()
            return f"Not quite. {remainder}".strip()
        if lower.startswith("tell me more."):
            return "I'm here. Tell me a little more."
        if lower.startswith("go on."):
            return "I'm here. Go on."
        return f"Sure. {stripped}"

    def _reduce_robotic_phrasing(self, response: str) -> str:
        text = response.strip()
        replacements = [
            (r"\bYou said earlier that\b", ""),
            (r"\bYou mentioned earlier that\b", ""),
            (r"\bAs mentioned earlier,\s*", ""),
            (r"\bI understand how you feel\.\s*", "That sounds heavy. "),
            (r"\bI understand\.\s*", ""),
            (r"\bHere is what to check next\.\s*", "Let’s check the most likely issue first. "),
            (r"\bHere is the next useful step\.\s*", "The next thing worth trying is this. "),
            (r"\bHere is the clearest way to look at it\.\s*", "The simplest way to see it is this. "),
        ]
        for pattern, replacement in replacements:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        text = re.sub(r"\s{2,}", " ", text).strip()
        if text:
            text = text[0].upper() + text[1:]
        return text

    def _wants_detail(self, user_input: str) -> bool:
        lower = (user_input or "").lower()
        detail_markers = ["explain", "elaborate", "detail", "deep dive"]
        return any(marker in lower for marker in detail_markers)

    def _compress_sentences(self, response: str, max_sentences: int = 2) -> str:
        text = re.sub(r"\s+", " ", (response or "").strip())
        if not text:
            return text
        parts = re.split(r"(?<=[.!?])\s+", text)
        compact = " ".join(parts[:max_sentences]).strip()
        return compact or text

    def _compress_lines(self, response: str, max_lines: int = 3) -> str:
        lines = [line.strip() for line in (response or "").splitlines() if line.strip()]
        if not lines:
            return response
        return "\n".join(lines[:max_lines])

    def _compress_numbered_steps(self, response: str, max_steps: int = 3) -> str:
        text = re.sub(r"\s+", " ", (response or "").strip())
        if not text:
            return text
        matches = re.findall(r"(\d+\.\s.*?)(?=\s\d+\.|\Z)", text)
        cleaned = []
        for match in matches[:max_steps]:
            step = match.strip()
            if step and len(step) > 3:
                cleaned.append(step)
        return " ".join(cleaned).strip()

    def _enforce_response_length(self, user_input: str, response: str, metadata: Optional[Dict] = None) -> str:
        metadata = metadata or {}
        if self._wants_detail(user_input) or metadata.get("detailed"):
            return response

        preferred = metadata.get("preferred_response_style") or self.runtime_context.get("preferred_response_style", "short")
        intent = str(metadata.get("intent", "")).lower()
        if preferred == "medium":
            max_sentences = 3
        else:
            max_sentences = 2

        if intent == "planning" and "1." in response:
            compressed_steps = self._compress_numbered_steps(response, max_steps=3)
            if compressed_steps:
                return compressed_steps
        if "\n" in response:
            return self._compress_lines(response, max_lines=3)
        return self._compress_sentences(response, max_sentences=max_sentences)
