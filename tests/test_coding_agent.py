import os
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
import requests

from helxai.brain.orchestrator.master_orchestrator import HelxMasterOrchestrator
from helxai.features.coding_agent import CodeWorkspace, extract_proposed_edits
from helxai.features.models import ModelManager
from helxai.server.app import HelxHTTPRequestHandler
from helxai.storage.memory.conversation_store import ConversationStore

_HTTP_SCHEME = "http"


class _StubUsageTracker:
    def get_status(self):
        return {"total": {"local": 0}}

    def get_usage_stats(self):
        return {"total": {"local": 0}}


class _StubCodingBrain:
    def __init__(self, reply_text=""):
        self.last_provider = "local"
        self.last_prompt = ""
        self.reply_text = reply_text

    def respond(
        self,
        user_input,
        conversation_history=None,
        private_mode=False,
        force_web_search=False,
    ):
        self.last_prompt = user_input
        return self.reply_text

    def get_provider_status(self):
        return {"current_provider": "local", "available_providers": [("local", True)]}


@pytest.fixture()
def sample_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text(
        "def greet(name):\n    return f'Hello, {name}!'\n",
        encoding="utf-8",
    )
    src = project / "src"
    src.mkdir()
    (src / "math_utils.py").write_text(
        "def add(a, b):\n    return a + b\n\n" + ("# filler line\n" * 120),
        encoding="utf-8",
    )
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("TOP_SECRET_VALUE", encoding="utf-8")
    return project, outside


@pytest.fixture()
def coding_server(tmp_path, sample_project):
    project, _outside = sample_project
    store = ConversationStore(
        tmp_path / "conversations.json",
        private_path=tmp_path / "private_conversations.json",
    )
    brain = _StubCodingBrain(
        reply_text=(
            "Updated greeting function.\n\n"
            "```edit:app.py\n"
            "def greet(name):\n"
            "    return f'Hi, {name}!'\n"
            "```\n"
        )
    )
    orchestrator = HelxMasterOrchestrator(tmp_path)
    usage = _StubUsageTracker()
    model_manager = ModelManager(models_dir=tmp_path / "models")
    workspace = CodeWorkspace()

    class CodeTestHandler(HelxHTTPRequestHandler):
        conversation_store_instance = store
        orchestrator_instance = orchestrator
        model_manager_instance = model_manager
        code_workspace_instance = workspace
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

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), CodeTestHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"{_HTTP_SCHEME}://127.0.0.1:{port}", project, brain, workspace
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_workspace_blocks_path_traversal_and_absolute_paths(sample_project):
    project, outside = sample_project
    ws = CodeWorkspace(project)

    with pytest.raises(PermissionError):
        ws.read_file("../outside_secret.txt")

    with pytest.raises(PermissionError):
        ws.read_file(str(outside))

    with pytest.raises(PermissionError):
        ws.propose_edit("../outside_secret.txt", "hacked")

    with pytest.raises(PermissionError):
        ws.propose_edit(str(outside), "hacked")

    assert outside.read_text(encoding="utf-8") == "TOP_SECRET_VALUE"


def test_workspace_blocks_symlink_escape(sample_project):
    project, outside = sample_project
    link_path = project / "escape_link.txt"
    try:
        os.symlink(outside, link_path)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation requires elevated privileges on this OS")

    ws = CodeWorkspace(project)
    listed_paths = [entry["path"] for entry in ws.list_tree()]
    assert "escape_link.txt" not in listed_paths

    with pytest.raises(PermissionError):
        ws.read_file("escape_link.txt")

    with pytest.raises(PermissionError):
        ws.propose_edit("escape_link.txt", "overwrite via symlink")

    assert outside.read_text(encoding="utf-8") == "TOP_SECRET_VALUE"


def test_propose_edit_returns_unified_diff_without_modifying_disk_and_applies_atomically(
    sample_project,
):
    project, _outside = sample_project
    ws = CodeWorkspace(project)
    original = (project / "app.py").read_text(encoding="utf-8")

    staged = ws.propose_edit(
        "app.py",
        "def greet(name):\n    return f'Welcome, {name}!'\n",
        summary="Update greeting wording",
    )
    assert staged["status"] == "pending"
    assert staged["path"] == "app.py"
    assert "--- a/app.py" in staged["diff"]
    assert "+++ b/app.py" in staged["diff"]
    assert "-    return f'Hello, {name}!'" in staged["diff"]
    assert "+    return f'Welcome, {name}!'" in staged["diff"]
    assert staged["additions"] == 1
    assert staged["deletions"] == 1

    # Disk must remain untouched before explicit approval.
    assert (project / "app.py").read_text(encoding="utf-8") == original

    applied = ws.apply_edit(staged["id"])
    assert applied["status"] == "applied"
    assert (project / "app.py").read_text(encoding="utf-8") == (
        "def greet(name):\n    return f'Welcome, {name}!'\n"
    )

    with pytest.raises(ValueError):
        ws.apply_edit(staged["id"])


def test_small_model_context_is_tightly_trimmed(sample_project):
    project, _outside = sample_project
    ws = CodeWorkspace(project)

    full_ctx = ws.build_context(
        "add math_utils filler",
        active_file="src/math_utils.py",
        small_model=False,
    )
    small_ctx = ws.build_context(
        "add math_utils filler",
        active_file="src/math_utils.py",
        small_model=True,
    )

    assert small_ctx["small_model"] is True
    assert small_ctx["char_count"] <= 1600
    assert small_ctx["char_count"] < full_ctx["char_count"]
    assert len(small_ctx["snippets"]) <= 3


def test_code_routes_ask_mode_never_writes_before_apply_and_reject_leaves_disk_unchanged(
    coding_server,
):
    base_url, project, _brain, _ws = coding_server

    initial_tree = requests.get(f"{base_url}/api/code/tree", timeout=5)
    assert initial_tree.status_code == 200
    assert initial_tree.json()["root"] is None

    set_res = requests.post(
        f"{base_url}/api/code/workspace",
        json={"path": str(project)},
        timeout=5,
    )
    assert set_res.status_code == 200
    assert set_res.json()["name"] == "project"

    file_res = requests.get(f"{base_url}/api/code/file", params={"path": "app.py"}, timeout=5)
    assert file_res.status_code == 200
    assert "Hello" in file_res.json()["content"]

    traversal_res = requests.get(
        f"{base_url}/api/code/file",
        params={"path": "../outside_secret.txt"},
        timeout=5,
    )
    assert traversal_res.status_code == 403

    original_text = (project / "app.py").read_text(encoding="utf-8")
    chat_res = requests.post(
        f"{base_url}/api/code/chat",
        json={
            "message": "Change Hello to Hi in app.py",
            "permission_mode": "ask",
            "small_model": True,
            "active_file": "app.py",
        },
        timeout=5,
    )
    assert chat_res.status_code == 200
    payload = chat_res.json()
    assert payload["small_model"] is True
    assert payload["context_chars"] <= 1600
    assert len(payload["edits"]) == 1
    edit = payload["edits"][0]
    assert edit["status"] == "pending"
    assert "+    return f'Hi, {name}!'" in edit["diff"]

    # Ask mode must not touch disk prior to /api/code/apply.
    assert (project / "app.py").read_text(encoding="utf-8") == original_text

    # Rejecting must keep disk untouched.
    reject_res = requests.post(
        f"{base_url}/api/code/reject",
        json={"edit_id": edit["id"]},
        timeout=5,
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "rejected"
    assert (project / "app.py").read_text(encoding="utf-8") == original_text

    # Re-propose and explicitly apply.
    chat_res_2 = requests.post(
        f"{base_url}/api/code/chat",
        json={"message": "Change Hello to Hi in app.py", "permission_mode": "ask"},
        timeout=5,
    )
    edit_2 = chat_res_2.json()["edits"][0]
    apply_res = requests.post(
        f"{base_url}/api/code/apply",
        json={"edit_id": edit_2["id"]},
        timeout=5,
    )
    assert apply_res.status_code == 200
    assert apply_res.json()["status"] == "applied"
    assert "Hi, {name}!" in (project / "app.py").read_text(encoding="utf-8")


def test_code_routes_auto_mode_applies_immediately_and_blocks_traversal_edits(coding_server):
    base_url, project, brain, _ws = coding_server
    requests.post(f"{base_url}/api/code/workspace", json={"path": str(project)}, timeout=5)

    brain.reply_text = (
        "Applying edits.\n"
        "```edit:../outside_secret.txt\n"
        "COMPROMISED\n"
        "```\n"
        "```edit:src/new_helper.py\n"
        "def double(x):\n"
        "    return x * 2\n"
        "```\n"
    )

    res = requests.post(
        f"{base_url}/api/code/chat",
        json={"message": "Add double helper", "permission_mode": "auto"},
        timeout=5,
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["blocked_edits"]) == 1
    assert body["blocked_edits"][0]["path"] == "../outside_secret.txt"
    assert len(body["edits"]) == 1
    assert body["edits"][0]["status"] == "applied"
    assert (project / "src" / "new_helper.py").read_text(encoding="utf-8") == (
        "def double(x):\n    return x * 2\n"
    )


def test_extract_proposed_edits_and_code_ui_safety():
    parsed = extract_proposed_edits("```edit:foo/bar.py\nprint(1)\n```")
    assert parsed == [("foo/bar.py", "print(1)\n")]

    ui_root = Path(__file__).resolve().parent.parent / "ui"
    app_js = (ui_root / "app.js").read_text(encoding="utf-8")
    index_html = (ui_root / "index.html").read_text(encoding="utf-8")

    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert sink not in app_js
        assert sink not in index_html

    for route in (
        "/api/code/workspace",
        "/api/code/tree",
        "/api/code/file",
        "/api/code/chat",
        "/api/code/apply",
        "/api/code/reject",
    ):
        assert route in app_js

    assert 'id="codeTreeDrawer"' in index_html
    assert 'id="codeTopBar"' in index_html
