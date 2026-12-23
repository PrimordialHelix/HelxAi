"""Offline tests for bounded multi-step tool loop and Ask-mode approval gating."""

from __future__ import annotations

import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlunparse

import requests

from helxai.brain.tool_loop import (
    MAX_TOOL_STEPS,
    ToolLoopManager,
    build_tool_catalog,
    parse_tool_call,
)
from helxai.features.coding_agent import CodeWorkspace
from helxai.features.mcp.store import McpServerStore
from helxai.server.app import HelxHTTPRequestHandler


def test_parse_tool_call_supports_fenced_and_inline_json():
    fenced = '```tool_call\n{"tool": "safe_calculator", "arguments": {"expression": "6 * 7"}}\n```'
    assert parse_tool_call(fenced) == {
        "tool": "safe_calculator",
        "arguments": {"expression": "6 * 7"},
    }
    inline = '{"tool": "workspace_list", "arguments": {"max_depth": 2}}'
    assert parse_tool_call(inline) == {
        "tool": "workspace_list",
        "arguments": {"max_depth": 2},
    }
    assert parse_tool_call("Just a normal assistant reply.") is None


def test_tool_loop_executes_read_only_tools_and_streams_steps():
    catalog = build_tool_catalog("agent")
    manager = ToolLoopManager()
    turns = iter(
        [
            '```tool_call\n{"tool": "safe_calculator", "arguments": {"expression": "19 * 23"}}\n```',
            "19 multiplied by 23 is 437.",
        ]
    )
    events = []
    result = manager.run(
        "What is 19 * 23?",
        generate_fn=lambda _prompt, _history: next(turns),
        catalog=catalog,
        approval_mode="ask",
        on_event=lambda name, payload: events.append((name, payload)),
    )

    assert result["status"] == "completed"
    assert result["response"] == "19 multiplied by 23 is 437."
    assert result["step_count"] == 1
    assert events[0][0] == "tool_step"
    assert events[0][1]["tool"] == "safe_calculator"
    assert events[0][1]["ok"] is True
    assert "437" in events[0][1]["preview"]


def test_tool_loop_enforces_max_five_step_bound():
    catalog = build_tool_catalog("agent")
    manager = ToolLoopManager(max_steps=99)
    calls = {"count": 0}

    def _always_call_tool(_prompt, _history):
        calls["count"] += 1
        return '```tool_call\n{"tool": "safe_calculator", "arguments": {"expression": "1 + 1"}}\n```'

    result = manager.run(
        "Loop forever",
        generate_fn=_always_call_tool,
        catalog=catalog,
        approval_mode="ask",
    )
    assert result["status"] == "max_steps_reached"
    assert result["step_count"] == MAX_TOOL_STEPS
    assert calls["count"] == MAX_TOOL_STEPS + 1


def test_ask_mode_blocks_mutating_tools_until_approved_via_api(tmp_path: Path, monkeypatch):
    sample = tmp_path / "hello.py"
    sample.write_text("print('old')\n", encoding="utf-8")
    workspace = CodeWorkspace(tmp_path)

    mcp_store = McpServerStore(tmp_path / "mcp_servers.json")
    mcp_store.upsert_server(
        {
            "id": "fs",
            "name": "FS",
            "transport": "stdio",
            "command": "npx",
            "args": [],
            "enabled": True,
        }
    )
    mcp_store.update_cache(
        "fs",
        status="ready",
        tools=[
            {"name": "read_note", "description": "Read note", "mutating": False},
            {"name": "delete_note", "description": "Delete note", "mutating": True},
        ],
    )

    mcp_called = {"count": 0}

    def _fake_mcp_caller(srv, tool_name, arguments):
        mcp_called["count"] += 1
        return {"deleted": tool_name, "args": arguments}

    catalog = build_tool_catalog(
        "code",
        workspace=workspace,
        mcp_store=mcp_store,
        mcp_caller=_fake_mcp_caller,
    )
    assert catalog["workspace_read"].mutating is False
    assert catalog["workspace_propose_edit"].mutating is True
    assert catalog["mcp:fs:read_note"].mutating is False
    assert catalog["mcp:fs:delete_note"].mutating is True

    manager = ToolLoopManager()
    events = []
    res = manager.run(
        "Update hello.py",
        generate_fn=lambda _p, _h: json.dumps(
            {
                "tool": "workspace_propose_edit",
                "arguments": {"path": "hello.py", "content": "print('new')\n"},
            }
        ),
        catalog=catalog,
        approval_mode="ask",
        on_event=lambda name, payload: events.append((name, payload)),
    )
    assert res["status"] == "approval_required"
    assert res["pending_approval"] is not None
    assert events[0][0] == "tool_approval_required"
    assert workspace.list_pending_edits() == []

    monkeypatch.setattr("helxai.server.routes.get_tool_loop_manager", lambda: manager)
    server = ThreadingHTTPServer(("127.0.0.1", 0), HelxHTTPRequestHandler)
    port = server.server_address[1]
    base_url = urlunparse(("http", f"127.0.0.1:{port}", "", "", "", ""))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        approve_resp = requests.post(
            f"{base_url}/api/agent/tool-approve",
            json={"approval_id": res["pending_approval"]["approval_id"], "approved": True},
            timeout=5,
        )
        assert approve_resp.status_code == 200
        body = approve_resp.json()
        assert body["approved"] is True
        assert body["executed"] is True
        assert len(workspace.list_pending_edits()) == 1
    finally:
        server.shutdown()
        server.server_close()

    res_mcp = manager.run(
        "Delete note",
        generate_fn=lambda _p, _h: json.dumps(
            {"tool": "mcp:fs:delete_note", "arguments": {"id": "n1"}}
        ),
        catalog=catalog,
        approval_mode="ask",
    )
    assert res_mcp["status"] == "approval_required"
    assert mcp_called["count"] == 0
    rejected = manager.resolve_approval(
        res_mcp["pending_approval"]["approval_id"],
        approved=False,
    )
    assert rejected["approved"] is False
    assert rejected["executed"] is False
    assert mcp_called["count"] == 0
