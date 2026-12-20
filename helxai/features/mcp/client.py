"""JSON-RPC 2.0 client for stdio and HTTP MCP servers."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests

DEFAULT_MCP_TIMEOUT = 10.0
_ALLOWED_HTTP_SCHEMES = {"http", "https"}
_PROTOCOL_VERSION = "2024-11-05"


class McpError(RuntimeError):
    """Raised when an MCP transport or JSON-RPC call fails."""


def validate_stdio_command(command: Any, args: Any = None) -> Tuple[str, List[str]]:
    """Validate stdio executable name/path and argument list."""
    if not isinstance(command, str) or not command.strip():
        raise ValueError("stdio command must be a non-empty string")
    clean_cmd = command.strip()
    if any(ch in clean_cmd for ch in ("\x00", "\r", "\n")):
        raise ValueError("stdio command contains invalid control characters")

    if args is None:
        raw_args: List[Any] = []
    elif isinstance(args, list):
        raw_args = args
    else:
        raise ValueError("stdio args must be a list of strings")

    clean_args: List[str] = []
    for item in raw_args:
        if not isinstance(item, str):
            raise ValueError("stdio args must contain only strings")
        if any(ch in item for ch in ("\x00", "\r", "\n")):
            raise ValueError("stdio arg contains invalid control characters")
        clean_args.append(item)

    return clean_cmd, clean_args


def validate_mcp_http_url(url: Any) -> str:
    """Validate an MCP HTTP/JSON-RPC endpoint URL."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("HTTP MCP URL must be a non-empty string")
    cleaned = url.strip()
    if any(ch in cleaned for ch in ("\x00", "\r", "\n", " ")):
        raise ValueError("HTTP MCP URL contains invalid characters")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in _ALLOWED_HTTP_SCHEMES:
        raise ValueError("HTTP MCP URL must use http or https")
    if not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("HTTP MCP URL must have a valid host without credentials")
    return cleaned


class McpClient:
    """Minimal JSON-RPC 2.0 client supporting stdio and HTTP MCP servers."""

    def __init__(self, server_config: Dict[str, Any], timeout: float = DEFAULT_MCP_TIMEOUT) -> None:
        self.config = dict(server_config)
        self.transport = str(self.config.get("transport", "stdio")).strip().lower()
        self.timeout = max(0.5, float(timeout))
        self._next_id = 1
        self._proc: Optional[subprocess.Popen[str]] = None
        self._stdout_queue: Optional[queue.Queue[Optional[str]]] = None
        self._reader_thread: Optional[threading.Thread] = None

    def __enter__(self) -> "McpClient":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _allocate_id(self) -> int:
        req_id = self._next_id
        self._next_id += 1
        return req_id

    def _ensure_stdio_process(self) -> subprocess.Popen[str]:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc

        command, args = validate_stdio_command(
            self.config.get("command"),
            self.config.get("args", []),
        )
        env = os.environ.copy()
        extra_env = self.config.get("env")
        if isinstance(extra_env, dict):
            for key, value in extra_env.items():
                if isinstance(key, str) and isinstance(value, str):
                    env[key] = value

        popen_kwargs: Dict[str, Any] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "shell": False,
            "env": env,
            "bufsize": 1,
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

        try:
            proc = subprocess.Popen([command, *args], **popen_kwargs)
        except OSError as error:
            raise McpError(f"Failed to start MCP stdio server '{command}': {error}") from error

        msg_queue: queue.Queue[Optional[str]] = queue.Queue()

        def _reader() -> None:
            stdout = proc.stdout
            if stdout is None:
                msg_queue.put(None)
                return
            try:
                for line in stdout:
                    msg_queue.put(line)
            finally:
                msg_queue.put(None)

        thread = threading.Thread(target=_reader, daemon=True)
        thread.start()

        self._proc = proc
        self._stdout_queue = msg_queue
        self._reader_thread = thread
        return proc

    def _request_stdio(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        proc = self._ensure_stdio_process()
        req_id = self._allocate_id()
        message: Dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
        }
        if params is not None:
            message["params"] = params

        if proc.stdin is None or self._stdout_queue is None:
            raise McpError("MCP stdio pipes are unavailable")

        try:
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()
        except OSError as error:
            raise McpError(f"Failed writing to MCP server stdin: {error}") from error

        while True:
            try:
                raw_line = self._stdout_queue.get(timeout=self.timeout)
            except queue.Empty as error:
                raise McpError(f"MCP stdio request '{method}' timed out") from error
            if raw_line is None:
                raise McpError("MCP stdio server closed stdout unexpectedly")
            line = raw_line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(payload, dict):
                continue
            if payload.get("id") != req_id:
                continue
            if "error" in payload and payload["error"] is not None:
                err_obj = payload["error"]
                err_msg = err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj)
                raise McpError(f"MCP error in '{method}': {err_msg}")
            result = payload.get("result")
            return result if isinstance(result, dict) else {"value": result}

    def _request_http(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = validate_mcp_http_url(self.config.get("url"))
        req_id = self._allocate_id()
        message: Dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
        }
        if params is not None:
            message["params"] = params

        try:
            response = requests.post(
                url,
                json=message,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.exceptions.RequestException as error:
            raise McpError(f"MCP HTTP request '{method}' failed: {error}") from error
        except ValueError as error:
            raise McpError(f"MCP HTTP server returned invalid JSON: {error}") from error

        if not isinstance(payload, dict):
            raise McpError("MCP HTTP server returned a non-object JSON-RPC response")
        if "error" in payload and payload["error"] is not None:
            err_obj = payload["error"]
            err_msg = err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj)
            raise McpError(f"MCP error in '{method}': {err_msg}")
        result = payload.get("result")
        return result if isinstance(result, dict) else {"value": result}

    def _request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self.transport == "stdio":
            return self._request_stdio(method, params)
        if self.transport == "http":
            return self._request_http(method, params)
        raise McpError(f"Unsupported MCP transport: {self.transport}")

    def initialize(self) -> Dict[str, Any]:
        return self._request(
            "initialize",
            {
                "protocolVersion": _PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "HelxAI", "version": "0.2.0"},
            },
        )

    def list_tools(self) -> List[Dict[str, Any]]:
        result = self._request("tools/list", {})
        tools = result.get("tools")
        if not isinstance(tools, list):
            return []
        return [item for item in tools if isinstance(item, dict) and item.get("name")]

    def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Tool name must be a non-empty string")
        args_obj = arguments if isinstance(arguments, dict) else {}
        return self._request(
            "tools/call",
            {
                "name": name.strip(),
                "arguments": args_obj,
            },
        )

    def test_connection(self) -> Dict[str, Any]:
        init_info = self.initialize()
        tools = self.list_tools()
        return {
            "status": "connected",
            "server_info": init_info.get("serverInfo") if isinstance(init_info, dict) else {},
            "protocol_version": init_info.get("protocolVersion", _PROTOCOL_VERSION)
            if isinstance(init_info, dict)
            else _PROTOCOL_VERSION,
            "tools": tools,
            "tool_count": len(tools),
        }

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    pass
            except OSError:
                pass
