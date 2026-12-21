import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import MagicMock

import pytest
import requests

from helxai.core.updates import (
    ALLOWED_RELEASE_PREFIX,
    check_for_updates,
    is_newer_version,
    parse_semver,
)
from helxai.server.app import HelxHTTPRequestHandler


def test_semver_parsing_and_comparison():
    assert parse_semver("0.2.0") == (0, 2, 0)
    assert parse_semver("v1.4.2") == (1, 4, 2)
    assert is_newer_version("0.2.0", "0.2.0") is False
    assert is_newer_version("0.2.0", "0.3.0") is True
    assert is_newer_version("0.2.0", "0.1.9") is False
    with pytest.raises(ValueError):
        parse_semver("not-a-version")


def test_check_for_updates_up_to_date_and_available(monkeypatch):
    def _make_resp(tag, status=200):
        resp = MagicMock()
        resp.status_code = status
        resp.json.return_value = {
            "tag_name": tag,
            "html_url": f"{ALLOWED_RELEASE_PREFIX}/releases/tag/{tag}",
            "published_at": "2026-12-21T00:00:00Z",
        }
        return resp

    monkeypatch.setattr("helxai.core.updates.requests.get", lambda *a, **kw: _make_resp("v0.2.0"))
    same = check_for_updates(current_version="0.2.0")
    assert same["update_available"] is False
    assert same["latest_version"] == "0.2.0"
    assert same["error"] is None

    monkeypatch.setattr("helxai.core.updates.requests.get", lambda *a, **kw: _make_resp("v0.3.0"))
    newer = check_for_updates(current_version="0.2.0")
    assert newer["update_available"] is True
    assert newer["latest_version"] == "0.3.0"
    assert newer["release_url"].startswith(ALLOWED_RELEASE_PREFIX)
    assert newer["error"] is None


def test_check_for_updates_handles_404_and_timeout(monkeypatch):
    resp_404 = MagicMock()
    resp_404.status_code = 404
    monkeypatch.setattr("helxai.core.updates.requests.get", lambda *a, **kw: resp_404)
    not_found = check_for_updates(current_version="0.2.0")
    assert not_found["update_available"] is False
    assert not_found["latest_version"] is None
    assert not_found["error"] == "No published releases yet."

    def _raise_timeout(*args, **kwargs):
        raise requests.exceptions.Timeout("timed out")

    monkeypatch.setattr("helxai.core.updates.requests.get", _raise_timeout)
    timed_out = check_for_updates(current_version="0.2.0")
    assert timed_out["update_available"] is False
    assert "timed out" in (timed_out["error"] or "").lower()


def test_updates_check_route_returns_json(monkeypatch):
    monkeypatch.setattr(
        "helxai.server.routes.check_for_updates",
        lambda: {
            "current_version": "0.2.0",
            "latest_version": "0.3.0",
            "update_available": True,
            "release_url": f"{ALLOWED_RELEASE_PREFIX}/releases/tag/v0.3.0",
            "published_at": "2026-12-21T00:00:00Z",
            "error": None,
        },
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), HelxHTTPRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = "http" + f"://127.0.0.1:{port}/api/updates/check"
        with urllib.request.urlopen(url, timeout=5) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
    finally:
        server.shutdown()
        server.server_close()

    assert payload["current_version"] == "0.2.0"
    assert payload["latest_version"] == "0.3.0"
    assert payload["update_available"] is True
