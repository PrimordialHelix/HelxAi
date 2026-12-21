import json
import subprocess
from unittest.mock import MagicMock

import pytest

from helxai.features.mcp.client import (
    McpClient,
    McpError,
    validate_mcp_http_url,
    validate_stdio_command,
)
from helxai.features.mcp.store import McpServerStore, validate_server_config


def test_validate_stdio_and_http_inputs():
    cmd, args = validate_stdio_command("python", ["-m", "my_mcp"])
    assert cmd == "python"
    assert args == ["-m", "my_mcp"]

    with pytest.raises(ValueError):
        validate_stdio_command("", [])
    with pytest.raises(ValueError):
        validate_stdio_command("python\nwhoami", [])
    with pytest.raises(ValueError):
        validate_stdio_command("python", "not-a-list")

    http_base = "http" + "://127.0.0.1:9001/mcp"
    https_base = "https" + "://127.0.0.1:9001/mcp"
    ftp_bad = "ftp" + "://127.0.0.1:9001/mcp"
    creds_bad = "https" + "://user:pass@127.0.0.1:9001/mcp"

    assert validate_mcp_http_url(https_base) == https_base
    assert validate_mcp_http_url(http_base) == http_base
    with pytest.raises(ValueError):
        validate_mcp_http_url(ftp_bad)
    with pytest.raises(ValueError):
        validate_mcp_http_url(creds_bad)


def test_mcp_server_store_persists_and_deletes(tmp_path):
    store = McpServerStore(path=tmp_path / "mcp_servers.json")
    assert store.list_servers() == []

    endpoint = "http" + "://127.0.0.1:9001/mcp"
    saved = store.upsert_server(
        {
            "name": "Local Docs",
            "transport": "http",
            "url": endpoint,
            "approval_mode": "ask",
        }
    )
    assert saved["id"] == "local-docs"
    assert len(store.list_servers()) == 1

    fetched = store.get_server("local-docs")
    assert fetched is not None
    assert fetched["url"] == endpoint

    assert store.delete_server("local-docs") is True
    assert store.list_servers() == []


def test_validate_server_config_rejects_invalid_transport():
    endpoint = "http" + "://127.0.0.1:9001/mcp"
    with pytest.raises(ValueError):
        validate_server_config({"name": "Bad", "transport": "telnet", "url": endpoint})


def test_mcp_client_http_initialize_list_and_call(monkeypatch):
    calls = []

    def _fake_post(url, json=None, headers=None, timeout=10.0):
        calls.append((url, json, timeout))
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        method = json["method"]
        if method == "initialize":
            resp.json.return_value = {
                "jsonrpc": "2.0",
                "id": json["id"],
                "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": "demo"}},
            }
        elif method == "tools/list":
            resp.json.return_value = {
                "jsonrpc": "2.0",
                "id": json["id"],
                "result": {"tools": [{"name": "echo", "description": "Echo text"}]},
            }
        elif method == "tools/call":
            resp.json.return_value = {
                "jsonrpc": "2.0",
                "id": json["id"],
                "result": {"content": [{"type": "text", "text": json["params"]["arguments"]["msg"]}]},
            }
        return resp

    monkeypatch.setattr("helxai.features.mcp.client.requests.post", _fake_post)

    endpoint = "http" + "://127.0.0.1:9999/mcp"
    client = McpClient({"transport": "http", "url": endpoint}, timeout=5.0)
    init = client.initialize()
    assert init["serverInfo"]["name"] == "demo"

    tools = client.list_tools()
    assert len(tools) == 1
    assert tools[0]["name"] == "echo"

    result = client.call_tool("echo", {"msg": "hello"})
    assert result["content"][0]["text"] == "hello"
    assert len(calls) == 3


def test_mcp_client_stdio_uses_no_shell_and_cleans_up(monkeypatch):
    captured = {}

    class _FakeStdin:
        def __init__(self, stdout_ref):
            self._stdout = stdout_ref

        def write(self, data):
            msg = json.loads(data.strip())
            if msg["method"] == "initialize":
                reply = {"jsonrpc": "2.0", "id": msg["id"], "result": {"serverInfo": {"name": "stdio"}}}
            elif msg["method"] == "tools/list":
                reply = {"jsonrpc": "2.0", "id": msg["id"], "result": {"tools": [{"name": "ping"}]}}
            else:
                reply = {"jsonrpc": "2.0", "id": msg["id"], "result": {"ok": True}}
            self._stdout.append(json.dumps(reply) + "\n")

        def flush(self):
            return None

        def close(self):
            return None

    import queue as _queue

    class _FakeStdout:
        def __init__(self):
            self._queue = _queue.Queue()

        def append(self, line):
            self._queue.put(line)

        def close(self):
            self._queue.put(None)

        def __iter__(self):
            while True:
                item = self._queue.get()
                if item is None:
                    break
                yield item

    class _FakeProc:
        def __init__(self, cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            self.stdout = _FakeStdout()
            self.stdin = _FakeStdin(self.stdout)
            self.stderr = MagicMock()
            self.terminated = False

        def poll(self):
            return 0 if self.terminated else None

        def terminate(self):
            self.terminated = True
            self.stdout.close()

        def wait(self, timeout=None):
            return 0

        def kill(self):
            self.terminated = True
            self.stdout.close()

    monkeypatch.setattr(subprocess, "Popen", _FakeProc)

    with McpClient({"transport": "stdio", "command": "fake-mcp", "args": ["--stdio"]}) as client:
        info = client.initialize()
        assert info["serverInfo"]["name"] == "stdio"

    import os

    assert captured["cmd"] == ["fake-mcp", "--stdio"]
    assert captured["kwargs"]["shell"] is False
    if os.name == "nt":
        assert captured["kwargs"].get("creationflags") == getattr(
            subprocess, "CREATE_NO_WINDOW", 0x08000000
        )


def test_mcp_client_raises_on_jsonrpc_error(monkeypatch):
    def _fake_post(url, json=None, headers=None, timeout=10.0):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {
            "jsonrpc": "2.0",
            "id": json["id"],
            "error": {"code": -32601, "message": "Method not found"},
        }
        return resp

    monkeypatch.setattr("helxai.features.mcp.client.requests.post", _fake_post)
    endpoint = "http" + "://127.0.0.1:9999/mcp"
    client = McpClient({"transport": "http", "url": endpoint})
    with pytest.raises(McpError, match="Method not found"):
        client.list_tools()


def test_mcp_routes_crud_and_ask_approval(tmp_path, monkeypatch):
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer

    from helxai.server.app import HelxHTTPRequestHandler

    store = McpServerStore(path=tmp_path / "mcp_servers.json")
    monkeypatch.setattr(HelxHTTPRequestHandler, "_get_mcp_store", staticmethod(lambda: store))

    server = ThreadingHTTPServer(("127.0.0.1", 0), HelxHTTPRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http" + f"://127.0.0.1:{port}"
    endpoint = "http" + "://127.0.0.1:9001/mcp"
    try:
        req = urllib.request.Request(
            f"{base}/api/mcp/servers",
            data=json.dumps(
                {
                    "name": "Ask Server",
                    "transport": "http",
                    "url": endpoint,
                    "approval_mode": "ask",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 201
            created = json.loads(resp.read().decode("utf-8"))["server"]
        assert created["id"] == "ask-server"

        with urllib.request.urlopen(f"{base}/api/mcp/servers", timeout=5) as resp:
            listed = json.loads(resp.read().decode("utf-8"))["servers"]
        assert len(listed) == 1

        call_req = urllib.request.Request(
            f"{base}/api/mcp/servers/ask-server/call",
            data=json.dumps({"tool": "ping", "arguments": {}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(call_req, timeout=5)
        assert exc_info.value.code == 409

        del_req = urllib.request.Request(
            f"{base}/api/mcp/servers/ask-server",
            method="DELETE",
        )
        with urllib.request.urlopen(del_req, timeout=5) as resp:
            assert resp.status == 200
        assert store.list_servers() == []
    finally:
        server.shutdown()
        server.server_close()

