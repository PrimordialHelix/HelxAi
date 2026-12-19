#!/usr/bin/env python3
"""Connectivity and basic endpoint test for the Helx HTTP server."""

import threading
from http.server import ThreadingHTTPServer

import requests

from helxai.server.app import HelxHTTPRequestHandler
from helxai.storage.memory.conversation_store import ConversationStore


class _StubBrain:
    last_provider = "local"

    def get_provider_status(self):
        return {
            "current_provider": "local",
            "available_providers": [("local", True)],
        }


class _StubOrchestrator:
    last_trace = {"route": [], "avatar_state": {}}


class _StubUsageTracker:
    def get_status(self):
        return {"total": {}}

    def get_usage_stats(self):
        return {"total": {}}


def test_server(tmp_path):
    store = ConversationStore(
        tmp_path / "conversations.json",
        private_path=tmp_path / "private_conversations.json",
    )
    stub_brain = _StubBrain()
    stub_orchestrator = _StubOrchestrator()
    stub_usage = _StubUsageTracker()

    class LocalTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = stub_orchestrator

        def __init__(self, *args, **kwargs):
            self.usage_tracker = stub_usage
            self.brain = stub_brain
            self.conversation_store = store
            super(HelxHTTPRequestHandler, self).__init__(*args, **kwargs)

        @classmethod
        def _get_brain(cls, session_key="global"):
            return stub_brain

        def log_message(self, format, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), LocalTestHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        status_response = requests.get(f"{base_url}/api/status", timeout=5)
        assert status_response.status_code == 200
        assert status_response.json()["status"] == "ok"

        response = requests.post(
            f"{base_url}/api/conversations",
            json={"is_private": False},
            timeout=5,
        )
        assert response.status_code == 201
        assert response.json()["conversation"]["id"]
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
