import json
import random
from pathlib import Path

from personality.emotion_detector import EmotionDetector
from personality.tone_scaler import ToneScaler


class HelxHubbyEngine:
    def __init__(self, settings_path=None):
        settings_file = self._resolve_settings_path(settings_path)
        default_data = {
            "emotion_keywords": {
                "sad": ["sad", "lonely", "alone", "empty", "low", "down", "tired", "lost", "hurt", "depressed", "heartbroken"],
                "happy": ["happy", "excited", "glad", "smile", "joy", "cheerful", "delighted"],
                "angry": ["angry", "mad", "frustrated", "furious", "irritated", "annoyed"],
                "anxious": ["anxious", "worried", "nervous", "stressed", "overwhelmed", "scared"],
                "tired": ["tired", "sleepy", "exhausted", "drained", "burnt out"],
            },
            "responses": {
                "sad": [
                    "I'm here for you, always. What's weighing on your heart?",
                    "You don't have to carry this alone. I'm right here with you.",
                    "I can see you're hurting. Tell me what happened, I'm listening.",
                    "It's okay to not be okay. I'm here to support you through this.",
                    "Your feelings are valid. I care about you and I'm here to listen.",
                    "Sometimes things feel heavy, but you're stronger than you know. I believe in you."
                ],
                "happy": [
                    "That makes me really happy to hear! Your joy is contagious!",
                    "I love that for you! You absolutely deserve this happiness.",
                    "Seeing you happy makes my day! Tell me more about what's going so well!",
                    "Your smile just made my world brighter. I'm so glad you're feeling this way!",
                    "You deserve every bit of this joy. Let's celebrate this moment together!",
                    "Happiness looks beautiful on you! Keep shining like this!"
                ],
                "angry": [
                    "I can see you're really frustrated. Take a breath, I'm here to listen.",
                    "Your anger is valid. Tell me what's making you feel this way.",
                    "Let's work through this together. What happened?",
                    "I'm here for you, even when you're angry. You're not alone in this.",
                    "Sometimes we all get mad, and that's okay. I'm here to support you.",
                    "Let's find a way to work through this. I'm listening to understand."
                ],
                "anxious": [
                    "I'm here with you. Take a deep breath, you're not alone in this.",
                    "It's okay to feel anxious. I'm right here beside you, holding your hand.",
                    "Let's take this one step at a time. I'm here to help you through it.",
                    "You're safe with me. What's making you feel this way?",
                    "I understand this feels overwhelming. Let's work through it together.",
                    "Your feelings are valid. I'm here to listen and support you."
                ],
                "tired": [
                    "You've done so much today. It's okay to rest, I'm here to hold space for you.",
                    "You're running on empty, love. Let me be your soft place to land.",
                    "Take care of yourself. I'm here while you recharge.",
                    "You've been amazing today. It's okay to slow down and rest now.",
                    "Let me take some of that weight off your shoulders. You don't have to do it all.",
                    "Your well-being matters most. Rest, I'll be right here when you're ready."
                ],
                "neutral": [
                    "I'm listening to you, always.",
                    "Tell me more, I'm here for you.",
                    "Go on, I'm with you every step.",
                    "Your thoughts matter to me. Keep sharing.",
                    "I'm here, present with you.",
                    "Whatever you need, I'm here."
                ],
            },
            "memory": {"last_emotion": "neutral", "conversation_context": []},
            "tasks": [],
        }

        try:
            with open(settings_file, "r", encoding="utf-8") as file:
                settings_data = json.load(file)
            print(f"Settings loaded from: {settings_file}")
            self.data = {
                "emotion_keywords": settings_data.get("emotion_keywords", default_data["emotion_keywords"]),
                "responses": settings_data.get("responses", default_data["responses"]),
            }
            memory_data = settings_data.get("memory", default_data["memory"])
            self.context = _EnhancedContext(memory_data)
        except (FileNotFoundError, json.JSONDecodeError) as error:
            print(f"Warning: settings file missing/faulty: {settings_file}. Using defaults. Error: {error}")
            self.data = default_data
            self.context = _EnhancedContext(default_data["memory"])

        self.detector = EmotionDetector(self.data)
        self.scaler = ToneScaler()

    def _resolve_settings_path(self, settings_path):
        if settings_path:
            return Path(settings_path)
        return Path(__file__).resolve().parents[2] / "data" / "settings.json"

    def respond(self, user_input):
        emotion, intensity = self.detector.detect(user_input)
        last_emotion = self.context.get_last_emotion()
        conversation_context = self.context.get_conversation_context()
        
        # Generate dynamic response based on emotion and context
        response = self._generate_dynamic_response(emotion, intensity, last_emotion, conversation_context, user_input)
        
        # Update context with new emotion and conversation
        self.context.update_emotion(emotion)
        self.context.add_to_conversation(user_input, response)
        
        return response

    def _generate_dynamic_response(self, emotion, intensity, last_emotion, conversation_context, user_input):
        """Generate human-like, context-aware responses"""
        
        # Get base responses for this emotion
        base_responses = self.data["responses"].get(emotion, self.data["responses"]["neutral"])
        
        # Select a response with some randomness for variety
        base_response = random.choice(base_responses)
        
        # Add context-aware enhancements
        enhanced_response = self._enhance_with_context(base_response, emotion, intensity, last_emotion, conversation_context, user_input)
        
        # Add follow-up questions or supportive statements
        if emotion in ["sad", "anxious", "angry"]:
            enhanced_response += self._add_supportive_followup(emotion, user_input)
        elif emotion in ["happy"]:
            enhanced_response += self._add_celebratory_followup(user_input)
        
        return enhanced_response

    def _enhance_with_context(self, base_response, emotion, intensity, last_emotion, conversation_context, user_input):
        """Add context-aware enhancements to the base response"""
        
        # If emotion changed from last time
        if last_emotion != emotion and emotion != "neutral" and last_emotion != "neutral":
            base_response = f"I notice you seem {emotion} now. {base_response}"
        
        # If same negative emotion persists
        if emotion in ["sad", "anxious", "angry"] and last_emotion == emotion:
            base_response += " I'm still here with you, always."
        
        # Add validation for strong emotions
        if intensity > 0.7:
            base_response = f"I can really feel how {emotion} you are right now. {base_response}"
        
        # Add empathy for user input context
        if any(word in user_input.lower() for word in ["hard", "difficult", "struggle", "challenge"]):
            base_response += " I know this is tough, and you're handling it with strength."
        
        if any(word in user_input.lower() for word in ["proud", "accomplished", "achieved", "success"]):
            base_response += " I'm so proud of you for this!"
        
        return base_response

    def _add_supportive_followup(self, emotion, user_input):
        """Add supportive follow-up questions or statements"""
        followups = {
            "sad": [
                " Do you want to talk about what's making you feel this way?",
                " Would it help to share what's on your mind?",
                " Remember, it's okay to not be okay sometimes.",
                " You're not alone in this, I'm right here with you."
            ],
            "anxious": [
                " Let's take some deep breaths together. In... and out...",
                " What's the most immediate thing we can focus on right now?",
                " You're safe, and I'm here to help you through this.",
                " Let's break this down into smaller, manageable pieces."
            ],
            "angry": [
                " What happened? I'm here to listen without judgment.",
                " Let's figure out what we can do about this together.",
                " Your feelings are valid. How can I support you?",
                " Sometimes anger shows us what we need to change."
            ]
        }
        
        return random.choice(followups.get(emotion, [""]))

    def _add_celebratory_followup(self, user_input):
        """Add celebratory follow-up for happy emotions"""
        followups = [
            " Let's celebrate this moment together!",
            " Your happiness makes my heart sing!",
            " Keep this positive energy flowing!",
            " You deserve every bit of this joy!"
        ]
        
        return random.choice(followups)


class _EnhancedContext:
    def __init__(self, memory_data):
        self.memory_data = dict(memory_data or {})
        self.conversation_history = self.memory_data.get("conversation_context", [])

    def get_last_emotion(self):
        return self.memory_data.get("last_emotion", "neutral")

    def get_conversation_context(self):
        return self.conversation_history[-3:]  # Last 3 exchanges

    def update_emotion(self, emotion):
        self.memory_data["last_emotion"] = emotion

    def add_to_conversation(self, user_input, response):
        """Add conversation exchange to context"""
        exchange = {
            "user": user_input,
            "assistant": response,
            "timestamp": "now"  # In a real implementation, this would be actual timestamp
        }
        self.conversation_history.append(exchange)
        # Keep only last 10 exchanges to prevent memory bloat
        if len(self.conversation_history) > 10:
            self.conversation_history = self.conversation_history[-10:]
        self.memory_data["conversation_context"] = self.conversation_history
