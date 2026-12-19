try:
    import g4f
except ImportError:  # pragma: no cover - optional dependency
    g4f = None

from helxai.core.config import ONLINE_MODEL


class OnlineMode:
    def __init__(self, model=None):
        self.model = model or ONLINE_MODEL

    def respond(self, user_input):
        if g4f is None:
            return None

        try:
            response = g4f.ChatCompletion.create(
                model=self.model,
                messages=[{"role": "user", "content": user_input}],
                timeout=20,
            )
            if not response:
                return None
            return str(response).strip()
        except Exception:
            return None
