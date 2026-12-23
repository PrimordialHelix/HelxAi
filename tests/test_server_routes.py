import json
import threading
from http.server import ThreadingHTTPServer

import pytest
import requests

import helxai.server.routes as routes_module
from helxai.brain.orchestrator.master_orchestrator import HelxMasterOrchestrator
from helxai.features.models import ModelManager
from helxai.server.app import HelxHTTPRequestHandler
from helxai.storage.memory.conversation_store import ConversationStore


class _StubUsageTracker:
    def get_status(self):
        return {"total": {"local": 42}}

    def get_usage_stats(self):
        return {"total": {"local": 42}}


class _StubLongTermMemory:
    def get_memory(self):
        return {"user_name": "Studio Tester"}


class _StubBrain:
    def __init__(self):
        self.last_provider = "local"
        self.last_emotion = {"emotion": "neutral", "intensity": 1}
        self.session_identity = "User"
        self.session_mode = "normal"
        self.preferred_response_style = "short"
        self.long_term_memory = _StubLongTermMemory()

    def respond(
        self,
        user_input,
        conversation_history=None,
        private_mode=False,
        force_web_search=False,
    ):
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
    model_manager = ModelManager(models_dir=tmp_path / "models")

    class RouteTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = orchestrator
        model_manager_instance = model_manager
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


def test_static_ui_assets_served_with_expected_mime_types(route_server):
    index_res = requests.get(f"{route_server}/", timeout=5)
    assert index_res.status_code == 200
    assert "text/html" in index_res.headers["Content-Type"]
    assert '<script src="app.js"></script>' in index_res.text

    css_res = requests.get(f"{route_server}/styles.css", timeout=5)
    assert css_res.status_code == 200
    assert "text/css" in css_res.headers["Content-Type"]
    assert "--bg-canvas" in css_res.text

    js_res = requests.get(f"{route_server}/app.js", timeout=5)
    assert js_res.status_code == 200
    assert "application/javascript" in js_res.headers["Content-Type"]
    assert "/api/chat/stream" in js_res.text

    unknown_get = requests.get(f"{route_server}/pyproject.toml", timeout=5)
    assert unknown_get.status_code == 404


def test_studio_status_and_inspector_endpoints(route_server, monkeypatch):
    status_res = requests.get(f"{route_server}/api/status", timeout=5)
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["status"] == "ok"
    assert status_body["model"] == "local"
    assert status_body["tokens"] == 42
    assert status_body["provider_status"]["current_provider"] == "local"
    assert status_body["profile"]["user_label"] == "Studio Tester"
    assert isinstance(status_body["route"], list)

    voice_res = requests.get(f"{route_server}/api/voice/status", timeout=5)
    assert voice_res.status_code == 200
    voice_body = voice_res.json()
    assert "voice_input" in voice_body
    assert "voice_output" in voice_body

    orch_res = requests.get(f"{route_server}/api/orchestrator/status", timeout=5)
    assert orch_res.status_code == 200
    assert orch_res.json()["status"] == "ok"
    assert isinstance(orch_res.json()["last_trace"], dict)

    monkeypatch.setattr(
        routes_module,
        "speak_text",
        lambda text, blocking=False: {"spoken": True, "text": text, "blocking": blocking},
    )
    tts_res = requests.post(
        f"{route_server}/api/tts",
        json={"text": "hello", "blocking": False},
        timeout=5,
    )
    assert tts_res.status_code == 200
    assert tts_res.json() == {"spoken": True, "text": "hello", "blocking": False}


def test_chat_stream_emits_chunk_and_done_events(route_server):
    response = requests.post(
        f"{route_server}/api/chat/stream",
        json={"message": "hello stream", "mode": "planner"},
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

    streamed_text = "".join(payload for etype, payload in events if etype == "chunk")
    assert "Helx is thinking" not in streamed_text
    assert "Streamed reply for: hello stream" in streamed_text

    done_payload = events[-1][1]
    assert done_payload["status"] == "success"
    assert done_payload["mode"] == "planner"
    assert isinstance(done_payload["route"], list)
    assert isinstance(done_payload["latency_ms"], (int, float))
    assert "Streamed reply for: hello stream" in done_payload["response"]


def test_private_chat_is_isolated_from_conversation_history(route_server):
    stream_res = requests.post(
        f"{route_server}/api/chat/stream",
        json={"message": "secret prompt", "private_chat": True},
        timeout=5,
    )
    assert stream_res.status_code == 200

    done_payload = None
    current_event = None
    for line in stream_res.text.splitlines():
        if line.startswith("event: "):
            current_event = line.split("event: ", 1)[1].strip()
        elif line.startswith("data: ") and current_event == "done":
            done_payload = json.loads(line.split("data: ", 1)[1])

    assert done_payload is not None
    private_id = done_payload["conversation"]["id"]
    assert done_payload["conversation"]["is_private"] is True

    listing = requests.get(f"{route_server}/api/conversations", timeout=5)
    assert listing.status_code == 200
    listed_ids = [item["id"] for item in listing.json()["conversations"]]
    assert private_id not in listed_ids

    direct_get = requests.get(f"{route_server}/api/conversations/{private_id}", timeout=5)
    assert direct_get.status_code == 404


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


def test_malformed_json_invalid_ids_and_unknown_routes(route_server):
    bad_chat = requests.post(
        f"{route_server}/api/chat",
        data="{invalid-json",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert bad_chat.status_code == 400
    assert "valid UTF-8 JSON" in bad_chat.json()["error"]

    non_string_msg = requests.post(
        f"{route_server}/api/chat",
        json={"message": 12345},
        timeout=5,
    )
    assert non_string_msg.status_code == 400

    empty_msg = requests.post(
        f"{route_server}/api/chat/stream",
        json={"message": "   "},
        timeout=5,
    )
    assert empty_msg.status_code == 400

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

    bad_rename_id = requests.put(
        f"{route_server}/api/conversations/not-an-int/rename",
        json={"title": "Valid"},
        timeout=5,
    )
    assert bad_rename_id.status_code == 400

    bad_delete_id = requests.delete(
        f"{route_server}/api/conversations/not-an-int",
        timeout=5,
    )
    assert bad_delete_id.status_code == 400

    bad_tts = requests.post(
        f"{route_server}/api/tts",
        data="{broken",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert bad_tts.status_code == 400

    unknown = requests.post(f"{route_server}/api/does-not-exist", json={}, timeout=5)
    assert unknown.status_code == 404


def test_models_endpoints_allowlist_download_cancel_and_select(route_server, monkeypatch):
    listing = requests.get(f"{route_server}/api/models", timeout=5)
    assert listing.status_code == 200
    body = listing.json()
    assert body["recommended_model"] in {"lfm3-1.7b", "lfm2.5-2.6b"}
    assert len(body["models"]) >= 10
    assert body["active_model"] is None

    bad_dl = requests.post(
        f"{route_server}/api/models/download",
        json={"model_id": "unlisted-model"},
        timeout=5,
    )
    assert bad_dl.status_code == 400

    bad_select = requests.post(
        f"{route_server}/api/models/select",
        json={"model_id": "lfm3-1.7b"},
        timeout=5,
    )
    assert bad_select.status_code == 400

    class _FakeStream:
        headers = {"Content-Length": "512"}

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            yield b"Z" * 512

    real_get = requests.get

    def _fake_get(url, *args, **kwargs):
        if "huggingface.co" in str(url):
            return _FakeStream()
        return real_get(url, *args, **kwargs)

    monkeypatch.setattr("helxai.features.models.manager.requests.get", _fake_get)
    started = requests.post(
        f"{route_server}/api/models/download",
        json={"model_id": "lfm3-1.7b"},
        timeout=5,
    )
    assert started.status_code == 202

    for _ in range(40):
        poll = requests.get(f"{route_server}/api/models", timeout=5).json()
        if poll["download"]["status"] == "completed":
            break
    assert poll["download"]["status"] == "completed"

    selected = requests.post(
        f"{route_server}/api/models/select",
        json={"model_id": "lfm3-1.7b"},
        timeout=5,
    )
    assert selected.status_code == 200
    assert selected.json()["active_model"] == "lfm3-1.7b"

    cancelled = requests.post(f"{route_server}/api/models/cancel", timeout=5)
    assert cancelled.status_code == 200


def test_health_endpoint_returns_ok_immediately(route_server):
    response = requests.get(f"{route_server}/api/health", timeout=2.5)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ui_assets_have_zero_innerhtml_sinks_and_valid_api_routes(route_server):
    from pathlib import Path

    ui_root = Path(__file__).resolve().parent.parent / "ui"
    routes_src = (
        Path(__file__).resolve().parent.parent / "helxai" / "server" / "routes.py"
    ).read_text(encoding="utf-8")

    forbidden = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")
    for filename in ("index.html", "styles.css", "app.js"):
        content = (ui_root / filename).read_text(encoding="utf-8")
        for sink in forbidden:
            assert sink not in content, f"Forbidden DOM sink {sink} found in ui/{filename}"

    index_html = (ui_root / "index.html").read_text(encoding="utf-8")
    assert 'id="inspectorDrawer"' in index_html
    assert 'class="inspector-drawer is-collapsed"' in index_html
    assert 'id="toggleInspectorBtn"' in index_html
    assert 'id="refreshAppBtn"' in index_html
    assert 'id="modelsBackBtn"' not in index_html
    assert 'id="themeIconText"' not in index_html
    assert 'id="themeIconSun"' in index_html
    assert 'id="themeIconMoon"' in index_html
    assert 'aria-label="Toggle theme"' in index_html
    assert 'aria-current="page"' in index_html
    assert 'id="importGgufBar" hidden' in index_html
    assert 'id="docsDrawer"' in index_html
    assert 'class="docs-drawer is-collapsed"' in index_html
    toolbar_ids = [
        'id="voiceToggleBtn"',
        'id="thinkToggleBtn"',
        'id="docsToggleBtn"',
        'id="mcpBadgeBtn"',
        'id="personaBtn"',
    ]
    positions = [index_html.index(marker) for marker in toolbar_ids]
    assert positions == sorted(positions), "Composer toolbar order drifted"

    styles_css = (ui_root / "styles.css").read_text(encoding="utf-8")
    assert "@media (prefers-reduced-motion: reduce)" in styles_css
    assert "220ms cubic-bezier(0.2, 0.8, 0.2, 1)" in styles_css
    assert "color-scheme: dark;" in styles_css
    assert "color-scheme: light;" in styles_css
    assert "scrollbar-color:" in styles_css
    assert "::-webkit-scrollbar" in styles_css
    for token in ("#12151b", "#2a313c", "#e6edf3", "#6e7781", ".provider-key-row input", ".import-gguf-row"):
        assert token in styles_css, f"Expected CSS rule/token {token} in ui/styles.css"

    app_js = (ui_root / "app.js").read_text(encoding="utf-8")
    assert 'event.key === "F5"' in app_js
    assert 'helxai_inspector_open' in app_js
    assert 'modelsBackBtn' not in app_js
    assert 'themeIconText' not in app_js
    assert 'aria-current' in app_js
    assert 'tag.textContent = "Tools";' in app_js
    assert 'tag.textContent = "Vision";' in app_js
    for key_expr in ("storage.free_gb", "hw.fit_budget_gb", "gpu.vram_gb", "ram.total_gb"):
        assert key_expr in app_js, f"Expected hardware binding {key_expr} in ui/app.js"

    hw_res = requests.get(f"{route_server}/api/hardware", timeout=5)
    assert hw_res.status_code == 200
    hw_body = hw_res.json()
    for section in ("cpu", "ram", "gpu", "storage", "fit_budget_gb"):
        assert section in hw_body
    assert "total_gb" in hw_body["ram"]
    assert "available_gb" in hw_body["ram"]
    assert "vram_gb" in hw_body["gpu"]
    assert "free_gb" in hw_body["storage"]
    assert "total_gb" in hw_body["storage"]
    expected_routes = [
        "/api/health",
        "/api/status",
        "/api/hardware",
        "/api/settings",
        "/api/settings/api-keys",
        "/api/providers",
        "/api/runtime/status",
        "/api/updates/check",
        "/api/models",
        "/api/models/search",
        "/api/models/download",
        "/api/models/cancel",
        "/api/models/select",
        "/api/models/unload",
        "/api/models/import-local",
        "/api/models/pick-file",
        "/api/conversations",
        "/api/conversations/import",
        "/api/chat/stream",
        "/api/voice/status",
        "/api/tts",
        "/api/stt",
    ]
    for route in expected_routes:
        assert route in app_js, f"Expected UI call to {route}"
        assert route in routes_src, f"Expected backend handler for {route}"

    assert 'id="categoryFilterGroup"' in index_html
    assert 'data-category="mainstream"' in index_html
    assert 'data-category="unfiltered"' in index_html
    assert 'id="importBackupBtn"' in index_html
    assert 'id="importBackupInput" accept=".json" hidden' in index_html
    assert 'id="slashMenu"' in index_html
    assert 'id="toastBanner"' in index_html
    for cmd in ("/plan", "/review", "/debug", "/explain", "/summarize", "/clear"):
        assert f'cmd: "{cmd}"' in app_js
    assert "/api/conversations?include_messages=1" in app_js
    assert "state.categoryFilter" in app_js

    unloaded = requests.post(f"{route_server}/api/models/unload", timeout=5)
    assert unloaded.status_code == 200
    assert unloaded.json()["active_model"] is None

    assert requests.get(f"{route_server}/", timeout=5).status_code == 200
    assert requests.get(f"{route_server}/styles.css", timeout=5).status_code == 200
    assert requests.get(f"{route_server}/app.js", timeout=5).status_code == 200


def test_conversations_import_validation_and_non_destructive_merge(route_server):
    created = requests.post(
        f"{route_server}/api/conversations",
        json={"title": "Existing Chat", "is_private": False},
        timeout=5,
    )
    assert created.status_code == 201
    existing_id = created.json()["conversation"]["id"]

    full_export = requests.get(f"{route_server}/api/conversations?include_messages=1", timeout=5)
    assert full_export.status_code == 200
    assert isinstance(full_export.json()["conversations"][0]["messages"], list)

    bad_json = requests.post(
        f"{route_server}/api/conversations/import",
        data="{broken",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert bad_json.status_code == 400

    missing_list = requests.post(
        f"{route_server}/api/conversations/import",
        json={"not_conversations": []},
        timeout=5,
    )
    assert missing_list.status_code == 400

    bad_sender = requests.post(
        f"{route_server}/api/conversations/import",
        json={
            "conversations": [
                {
                    "title": "Bad Msg",
                    "messages": [{"sender": "system", "content": "nope"}],
                }
            ]
        },
        timeout=5,
    )
    assert bad_sender.status_code == 400

    bad_entry = requests.post(
        f"{route_server}/api/conversations/import",
        json={"conversations": ["not-an-object"]},
        timeout=5,
    )
    assert bad_entry.status_code == 400

    from io import BytesIO
    from types import SimpleNamespace

    oversized_req = SimpleNamespace(
        headers={"Content-Length": str(5 * 1024 * 1024 + 10)},
        rfile=BytesIO(b"{}"),
        close_connection=False,
    )
    with pytest.raises(ValueError, match="5 MB"):
        HelxHTTPRequestHandler._read_json_body_limited(oversized_req)
    assert oversized_req.close_connection is True

    merged = requests.post(
        f"{route_server}/api/conversations/import",
        json={
            "conversations": [
                {
                    "id": existing_id,
                    "title": "Attempted Overwrite",
                    "messages": [{"sender": "user", "content": "overwrite"}],
                },
                {
                    "id": 999000111,
                    "title": "Restored Thread",
                    "created_at": "2026-12-20T10:00:00Z",
                    "messages": [
                        {"sender": "user", "content": "hello"},
                        {"sender": "assistant", "content": "world", "provider": "local"},
                    ],
                },
                {
                    "title": "Auto-ID Thread",
                    "messages": [{"sender": "user", "content": "fresh"}],
                },
            ]
        },
        timeout=5,
    )
    assert merged.status_code == 200
    assert merged.json() == {"status": "ok", "imported": 2, "skipped": 1, "total": 3}

    existing_after = requests.get(f"{route_server}/api/conversations/{existing_id}", timeout=5)
    assert existing_after.status_code == 200
    assert existing_after.json()["conversation"]["title"] == "Existing Chat"

    restored = requests.get(f"{route_server}/api/conversations/999000111", timeout=5)
    assert restored.status_code == 200
    msgs = restored.json()["conversation"]["messages"]
    assert len(msgs) == 2
    assert msgs[1]["sender"] == "ai"
    assert msgs[1]["content"] == "world"


def test_version_bumped_to_0_3_0():
    from pathlib import Path

    import helxai

    root = Path(__file__).resolve().parent.parent
    assert helxai.__version__ == "0.3.0"
    assert 'version = "0.3.0"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert "## 0.3.0" in (root / "CHANGELOG.md").read_text(encoding="utf-8")
