class IntentDetector:
    def detect(self, user_input: str) -> str:
        text = (user_input or "").strip().lower()
        if not text:
            return "question"

        if text.startswith("/debug") or "debug my project" in text or "check my project code" in text:
            return "debug_request"

        if text.startswith("/system"):
            return "command"

        if any(marker in text for marker in ["what did we talk about", "find the conversation", "search past conversation", "earlier conversation"]):
            return "conversation_search"

        if any(marker in text for marker in ["give shorter answers", "be more detailed", "my name is", "call me", "never talk about", "do not talk about", "don't use my name", "use my name"]):
            return "memory_update"

        if text.startswith("/"):
            return "command"

        if any(text.startswith(prefix) for prefix in ["set ", "create ", "open ", "rename ", "delete "]):
            return "command"

        return "question"
