#!/usr/bin/env python3
"""Connectivity and basic endpoint test for the Helx HTTP server."""

import threading
from http.server import ThreadingHTTPServer

import requests

from app.helx_server import HelxHTTPRequestHandler
from memory.conversation_store import ConversationStore


def test_server(tmp_path):
    store = ConversationStore(tmp_path / "conversations.json")

    class LocalTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store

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
