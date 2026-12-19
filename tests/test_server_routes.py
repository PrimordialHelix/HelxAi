import json
import threading
from http.server import ThreadingHTTPServer

import pytest
import requests

from helxai.memory.conversation_store import ConversationStore
from helxai.orchestrator.master_orchestrator import HelxMasterOrchestrator
from helxai.server.server import HelxHTTPRequestHandler


class _StubUsageTracker:
    def get_status(self):
        return {"total": {}}

    def get_usage_stats(self):
        return {"total": {}}


class _StubLongTermMemory:
    def get_memory(self):
        return {}


class _StubBrain:
    def __init__(self):
        self.last_provider = "local"
        self.last_emotion = {"emotion": "neutral", "intensity": 1}
        self.session_identity = "User"
        self.session_mode = "normal"
        self.preferred_response_style = "short"
        self.long_term_memory = _StubLongTermMemory()

    def respond(self, user_input, conversation_history=None, private_mode=False, force_web_search=False):
        return f"Streamed reply for: {user_input}"

    def get_provider_status(self):
        return {"current_provider": "local", "available_providers": [("local", True)]}


@pytest.fixture()
def route_server(tmp_path):
    store = ConversationStore(
        tmp_path / "conversations.json",
        private_path=tmp_path / "private_conversations.json",
    )
    brain = _StubBrain()
    orchestrator = HelxMasterOrchestrator(tmp_path)
    usage = _StubUsageTracker()

    class RouteTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = orchestrator
        response_cache = {}

        def __init__(self, *args, **kwargs):
            self.usage_tracker = usage
            self.brain = brain
            self.conversation_store = store
            super(HelxHTTPRequestHandler, self).__init__(*args, **kwargs)

        @classmethod
        def _get_brain(cls, session_key="global"):
            return brain

        def log_message(self, format, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), RouteTestHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_chat_stream_emits_chunk_and_done_events(route_server):
    response = requests.post(
        f"{route_server}/api/chat/stream",
        json={"message": "hello stream"},
        timeout=5,
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["Content-Type"]

    events = []
    current_event = None
    for line in response.text.splitlines():
        if line.startswith("event: "):
            current_event = line.split("event: ", 1)[1].strip()
        elif line.startswith("data: ") and current_event:
            events.append((current_event, json.loads(line.split("data: ", 1)[1])))
            current_event = None

    event_types = [event_type for event_type, _ in events]
    assert "chunk" in event_types
    assert event_types[-1] == "done"
    done_payload = events[-1][1]
    assert done_payload["status"] == "success"
    assert "Streamed reply for: hello stream" in done_payload["response"]


def test_conversation_rename_and_delete(route_server):
    created = requests.post(
        f"{route_server}/api/conversations",
        json={"title": "Initial Title", "is_private": False},
        timeout=5,
    )
    assert created.status_code == 201
    conv_id = created.json()["conversation"]["id"]

    renamed_post = requests.post(
        f"{route_server}/api/conversations/{conv_id}/rename",
        json={"title": "Renamed via POST"},
        timeout=5,
    )
    assert renamed_post.status_code == 200
    assert renamed_post.json()["conversation"]["title"] == "Renamed via POST"

    renamed_put = requests.put(
        f"{route_server}/api/conversations/{conv_id}/rename",
        json={"title": "Renamed via PUT"},
        timeout=5,
    )
    assert renamed_put.status_code == 200
    assert renamed_put.json()["conversation"]["title"] == "Renamed via PUT"

    deleted = requests.delete(f"{route_server}/api/conversations/{conv_id}", timeout=5)
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "deleted"

    missing = requests.get(f"{route_server}/api/conversations/{conv_id}", timeout=5)
    assert missing.status_code == 404


def test_malformed_json_and_unknown_routes(route_server):
    bad_chat = requests.post(
        f"{route_server}/api/chat",
        data="{invalid-json",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert bad_chat.status_code == 400
    assert "valid UTF-8 JSON" in bad_chat.json()["error"]

    bad_stream = requests.post(
        f"{route_server}/api/chat/stream",
        data="[]",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert bad_stream.status_code == 400
    assert "JSON body must be an object" in bad_stream.json()["error"]

    bad_conv = requests.post(
        f"{route_server}/api/conversations",
        data="{broken",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert bad_conv.status_code == 400

    unknown = requests.post(f"{route_server}/api/does-not-exist", json={}, timeout=5)
    assert unknown.status_code == 404
