import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from app.brain.knowledge_agent import KnowledgeAgent
from app.brain.planner_agent import PlannerAgent
from app.brain.model_router import ModelRouter
from memory.conversation_store import ConversationStore
from memory.identity_memory import IdentityMemory


class _MockRouter:
    def generate(self, **kwargs):
        return "Mock provider response", "mock", 5


def _wait_for_server(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


@pytest.fixture(scope="module")
def api_server():
    process = subprocess.Popen(
        [sys.executable, "-B", "main.py", "8087"],
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_for_server(8087)
        yield "http://127.0.0.1:8087"
    finally:
        process.terminate()
        process.wait(timeout=10)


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
    with urllib.request.urlopen(f"{api_server}/api/status", timeout=10) as response:
        status = json.loads(response.read().decode("utf-8"))
        assert status["status"] == "ok"

    request = urllib.request.Request(
        f"{api_server}/api/chat",
        data=json.dumps({"message": "What is 2 plus 2?", "private_chat": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        chat = json.loads(response.read().decode("utf-8"))
        assert chat["status"] == "success"
        assert chat["response"]
