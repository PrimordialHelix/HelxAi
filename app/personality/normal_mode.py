import re


class NormalMode:
    def __init__(self):
        self.last_response = ""
        self.conversation_context = []

    def respond(self, user_input: str, model_router=None) -> str:
        """Generate a response via ModelRouter, falling back to local templates."""
        if self._is_invalid_input(user_input):
            return "I'm sorry, I didn't understand that. Could you please rephrase your question?"

        if self._is_unanswerable_question(user_input):
            return "I don't have enough information to answer that question accurately. Could you provide more context or ask something more specific?"

        if model_router:
            try:
                context = self._build_context(user_input)
                system_prompt = self._get_system_prompt()
                reply, provider, tokens_used = model_router.generate(
                    prompt=user_input,
                    conversation_history=context,
                    system_prompt=system_prompt,
                    log_response=False,
                )
                if reply:
                    return reply.strip()
            except Exception as error:
                print(f"Error using AI in NormalMode: {error}")

        return self._minimal_fallback_response(user_input)

    def _build_context(self, user_input: str):
        return []

    def _get_system_prompt(self) -> str:
        return "You are a helpful AI assistant. Provide concise, accurate responses."

    def _minimal_fallback_response(self, user_input: str) -> str:
        """Keyword-based fallback when no AI provider is available."""
        text = user_input.lower()

        if any(topic in text for topic in ["hello", "hi", "hey"]):
            return "Hello! How can I help you today?"

        if any(topic in text for topic in ["thank", "thanks"]):
            return "You're welcome! Is there anything else I can help you with?"

        if any(topic in text for topic in ["help", "assist", "support"]):
            return "I'd be happy to help! Could you tell me more specifically what you need assistance with?"

        if any(topic in text for topic in ["what", "how", "why", "when", "where", "who"]):
            return "I'd love to help answer that question. Could you provide a bit more detail about what you're looking for?"

        if any(topic in text for topic in ["problem", "issue", "trouble", "difficulty"]):
            return "I understand you're dealing with a problem. Can you tell me more about what's happening so I can better assist you?"

        if any(topic in text for topic in ["task", "todo", "remember", "plan", "organize"]):
            return "I can help you with that! What specific task or plan would you like to work on?"

        if any(topic in text for topic in ["learn", "teach", "explain", "understand"]):
            return "I'd be happy to help you learn about that topic. What aspect are you most interested in exploring?"

        return "I'm here to help! Could you tell me a bit more about what you're looking for? I want to make sure I give you the best possible assistance."

    def _is_invalid_input(self, user_input):
        text = (user_input or "").strip().lower()
        symbol_ratio = len(re.findall(r'[^a-zA-Z0-9\s]', text)) / max(1, len(text))
        if symbol_ratio > 0.3:
            return True
        if len(text) < 3 and not any(c.isalpha() for c in text):
            return True
        if re.search(r'(.)\1{3,}', text):
            return True
        return False

    def _is_unanswerable_question(self, user_input):
        text = (user_input or "").strip().lower()
        if any(phrase in text for phrase in [
            "capital of mars", "life on mars", "martian", "alien", "ufo", "extraterrestrial"
        ]):
            return True
        if any(phrase in text for phrase in [
            "tell me about nothing", "explain everything", "what is", "who is"
        ]) and len(text.split()) < 5:
            return True
        return False
