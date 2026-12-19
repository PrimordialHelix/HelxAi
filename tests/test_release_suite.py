import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from helxai.brain.knowledge_agent import KnowledgeAgent
from helxai.brain.model_router import ModelRouter
from helxai.brain.orchestrator.master_orchestrator import HelxMasterOrchestrator
from helxai.brain.planner_agent import PlannerAgent
from helxai.server.app import HelxHTTPRequestHandler
from helxai.storage.memory.conversation_store import ConversationStore
from helxai.storage.memory.identity_memory import IdentityMemory


class _MockRouter:
    def generate(self, **kwargs):
        return "Mock provider response", "mock", 5


class _StubUsageTracker:
    def get_status(self):
        return {"total": {}}

    def get_usage_stats(self):
        return {"total": {}}


class _StubLongTermMemory:
    def get_memory(self):
        return {}


class _OfflineBrain:
    def __init__(self):
        self.last_provider = "local"
        self.last_emotion = {"emotion": "neutral", "intensity": 1}
        self.session_identity = "User"
        self.session_mode = "normal"
        self.preferred_response_style = "short"
        self.long_term_memory = _StubLongTermMemory()
        self._knowledge = KnowledgeAgent(_MockRouter(), lambda: "")

    def respond(self, user_input, conversation_history=None, private_mode=False, force_web_search=False):
        return self._knowledge._local_reasoning_fallback(user_input) or "Offline test reply."

    def get_provider_status(self):
        return {
            "current_provider": "local",
            "available_providers": [("local", True)],
        }


@pytest.fixture()
def api_server(tmp_path):
    store = ConversationStore(
        tmp_path / "conversations.json",
        private_path=tmp_path / "private_conversations.json",
    )
    brain = _OfflineBrain()
    orchestrator = HelxMasterOrchestrator(tmp_path)
    usage_tracker = _StubUsageTracker()

    class OfflineReleaseHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = orchestrator
        response_cache = {}

        def __init__(self, *args, **kwargs):
            self.usage_tracker = usage_tracker
            self.brain = brain
            self.conversation_store = store
            super(HelxHTTPRequestHandler, self).__init__(*args, **kwargs)

        @classmethod
        def _get_brain(cls, session_key="global"):
            return brain

        def log_message(self, format, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), OfflineReleaseHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_memory_store_recall(tmp_path):
    shared_path = tmp_path / "conversations.json"
    private_path = tmp_path / "private_conversations.json"
    store = ConversationStore(shared_path, private_path=private_path)
    conversation = store.create_conversation("Test", is_private=True)
    user, ai = store.append_turn(conversation["id"], "private note", "private reply")
    assert user["content"] == "private note"
    assert ai["content"] == "private reply"
    assert store.get_conversation(conversation["id"])["is_private"] is True
    assert store.list_conversations() == []
    assert not shared_path.exists() or "private note" not in shared_path.read_text(encoding="utf-8")
    assert "private note" in private_path.read_text(encoding="utf-8")


def test_private_mode_isolation():
    original = IdentityMemory._session.copy()
    IdentityMemory._session = {"identity": "User", "mode": "normal", "style": "helpful"}
    try:
        identity = IdentityMemory()
        identity.set_session_identity("PrimordialHelx", "developer", "short")
        assert identity.get_profile()["user_profile"]["user_tone"] == "neutral"
    finally:
        IdentityMemory._session = original


def test_math_fallback():
    agent = KnowledgeAgent(_MockRouter(), lambda: "")
    result = agent._local_reasoning_fallback("What is 2 plus 2?")
    assert result == "The answer is 4."


def test_planner_time_boxing_overrides_active_goal():
    planner = PlannerAgent()
    result = planner.run(
        "Make a plan for the exam in the next 2 hours",
        {"emotion": "stressed"},
        {
            "analysis": {"secondary_intent": None},
            "goal_context": {"active_goal": {"goal_text": "Career plan"}},
            "goal_guidance": {"current_step_text": "Continue career plan", "progress": 50},
        },
    )
    assert "Minutes 0-30" in result["response"]
    assert "Career plan" not in result["response"]


def test_model_router_failover(monkeypatch):
    router = ModelRouter()

    class Missing:
        @staticmethod
        def is_available():
            return False

    monkeypatch.setattr(router, "_candidate_providers", lambda force_provider=None: [("missing", Missing())])
    monkeypatch.setattr(Missing, "generate_response", lambda **kwargs: (None, 0), raising=False)

    response, provider, _ = router.generate("test", log_response=False)
    assert provider == "failsafe"
    assert response


def test_api_status_and_chat(api_server):
    with urllib.request.urlopen(f"{api_server}/api/status", timeout=5) as response:
        status = json.loads(response.read().decode("utf-8"))
        assert status["status"] == "ok"

    request = urllib.request.Request(
        f"{api_server}/api/chat",
        data=json.dumps({"message": "What is 2 plus 2?", "private_chat": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        chat = json.loads(response.read().decode("utf-8"))
        assert chat["status"] == "success"
        assert chat["response"] == "The answer is 4."
