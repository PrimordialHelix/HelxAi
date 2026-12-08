import json
import re
from pathlib import Path
from typing import Dict, Optional

from app.config import MEMORY_DIR


class FeedbackHandler:
    def __init__(self, preferences_path=None):
        self.preferences_path = Path(preferences_path) if preferences_path else MEMORY_DIR / "preferences.json"
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        self.preferences = self._load_preferences()

    def _load_preferences(self) -> Dict:
        try:
            with open(self.preferences_path, "r", encoding="utf-8") as file:
                return json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_preferences(self):
        with open(self.preferences_path, "w", encoding="utf-8") as file:
            json.dump(self.preferences, file, indent=2)

    def process_feedback(self, user_input: str) -> Optional[str]:
        """Process user feedback and update preferences accordingly."""
        text = (user_input or "").lower().strip()
        
        # Handle response length preferences
        if any(phrase in text for phrase in ["give shorter answers", "keep it short", "be concise", "short answers"]):
            self.preferences["response_length"] = "short"
            self._save_preferences()
            return "Understood. I'll keep responses shorter."
        
        # Only respond to direct commands, not questions containing these phrases
        if any(text.startswith(phrase) for phrase in ["be more detailed", "explain in detail", "more detail"]) or \
           any(text.startswith(phrase) for phrase in ["step by step", "please explain step by step", "can you explain step by step"]):
            self.preferences["response_length"] = "detailed"
            self._save_preferences()
            return "Understood. I'll give more detailed answers when needed."
        
        if any(phrase in text for phrase in ["medium length", "normal length", "regular answers"]):
            self.preferences["response_length"] = "medium"
            self._save_preferences()
            return "Understood. I'll keep responses at a normal length."
        
        # Handle tone preferences
        if "set tone to caring" in text or "be more caring" in text or "be caring" in text:
            self.preferences["tone"] = "caring"
            self._save_preferences()
            return "Understood. I'll use a more caring tone."
        
        if "set tone to friendly" in text or "be more friendly" in text or "be friendly" in text:
            self.preferences["tone"] = "friendly"
            self._save_preferences()
            return "Understood. I'll use a more friendly tone."
        
        if "set tone to professional" in text or "be more professional" in text or "be professional" in text:
            self.preferences["tone"] = "professional"
            self._save_preferences()
            return "Understood. I'll use a more professional tone."
        
        if "set tone to direct" in text or "be more direct" in text or "be direct" in text:
            self.preferences["tone"] = "direct"
            self._save_preferences()
            return "Understood. I'll use a more direct tone."
        
        # Handle explanation style preferences
        if text.startswith("explain things step by step") or text.startswith("please explain step by step") or text.startswith("can you explain step by step"):
            self.preferences["explanation_style"] = "step-by-step"
            self._save_preferences()
            return "Understood. I'll explain things step by step."
        
        if "explain clearly" in text or "clear explanation" in text:
            self.preferences["explanation_style"] = "clear"
            self._save_preferences()
            return "Understood. I'll provide clear explanations."
        
        if "explain in detail" in text or "detailed explanation" in text:
            self.preferences["explanation_style"] = "detailed"
            self._save_preferences()
            return "Understood. I'll provide detailed explanations."
        
        # Handle presence preferences
        if "be more supportive" in text or "be supportive" in text:
            self.preferences["presence"] = "supportive"
            self._save_preferences()
            return "Understood. I'll be more supportive."
        
        if "be more practical" in text or "be practical" in text:
            self.preferences["presence"] = "practical"
            self._save_preferences()
            return "Understood. I'll be more practical."
        
        # Handle verbosity preferences
        if "be less verbose" in text or "less verbose" in text:
            self.preferences["verbosity"] = 0.3
            self._save_preferences()
            return "Understood. I'll be less verbose."
        
        if "be more verbose" in text or "more verbose" in text:
            self.preferences["verbosity"] = 0.8
            self._save_preferences()
            return "Understood. I'll be more verbose."
        
        # Handle custom presence
        presence_match = re.search(r'be (.+?)(?:,?\s*and|$)', text)
        if presence_match and any(word in text for word in ["presence", "be", "act", "behave"]):
            custom_presence = presence_match.group(1).strip()
            if len(custom_presence) > 5:  # Avoid very short or incomplete matches
                self.preferences["presence"] = custom_presence
                self._save_preferences()
                return f"Understood. I'll adjust my presence to be {custom_presence}."
        
        return None

    def get_current_preferences(self) -> Dict:
        """Get current user preferences."""
        return dict(self.preferences)

    def reset_preferences(self):
        """Reset preferences to default."""
        self.preferences = {}
        self._save_preferences()
        return "Preferences have been reset to default."