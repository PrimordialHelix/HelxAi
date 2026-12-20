"""Persistent user-level store for configured MCP servers."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from helxai.core.config import get_writable_data_dir
from helxai.features.mcp.client import validate_mcp_http_url, validate_stdio_command

_SERVER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_VALID_TRANSPORTS = {"stdio", "http"}
_VALID_APPROVAL_MODES = {"ask", "auto"}


def validate_server_id(server_id: Any) -> str:
    if not isinstance(server_id, str):
        raise ValueError("Server id must be a string")
    cleaned = server_id.strip()
    if not _SERVER_ID_RE.match(cleaned):
        raise ValueError("Server id must match [A-Za-z0-9_-]{1,64}")
    return cleaned


def _slugify_name(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip().lower()).strip("-_")
    if not slug:
        slug = f"mcp-{int(time.time())}"
    return slug[:64]


def _validate_env(raw_env: Any) -> Dict[str, str]:
    if raw_env is None:
        return {}
    if not isinstance(raw_env, dict):
        raise ValueError("env must be an object mapping strings to strings")
    result: Dict[str, str] = {}
    for key, value in raw_env.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("env keys must be non-empty strings")
        if not isinstance(value, str):
            raise ValueError("env values must be strings")
        if "\x00" in key or "\x00" in value:
            raise ValueError("env entries must not contain null bytes")
        result[key.strip()] = value
    return result


def validate_server_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalize an MCP server configuration dict."""
    if not isinstance(payload, dict):
        raise ValueError("MCP server payload must be a JSON object")

    raw_name = payload.get("name", "")
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError("Server name must be a non-empty string")
    name = raw_name.strip()

    raw_id = payload.get("id")
    server_id = validate_server_id(raw_id) if raw_id else _slugify_name(name)

    transport = str(payload.get("transport", "stdio")).strip().lower()
    if transport not in _VALID_TRANSPORTS:
        raise ValueError("transport must be 'stdio' or 'http'")

    enabled = payload.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a boolean")

    approval_mode = str(payload.get("approval_mode", "ask")).strip().lower()
    if approval_mode not in _VALID_APPROVAL_MODES:
        raise ValueError("approval_mode must be 'ask' or 'auto'")

    entry: Dict[str, Any] = {
        "id": server_id,
        "name": name,
        "transport": transport,
        "enabled": enabled,
        "approval_mode": approval_mode,
        "command": "",
        "args": [],
        "env": {},
        "url": "",
        "tools": [],
        "tool_count": 0,
        "status": "untested",
        "last_checked": 0.0,
    }

    if transport == "stdio":
        command, args = validate_stdio_command(payload.get("command"), payload.get("args", []))
        entry["command"] = command
        entry["args"] = args
        entry["env"] = _validate_env(payload.get("env"))
    else:
        entry["url"] = validate_mcp_http_url(payload.get("url"))

    return entry


class McpServerStore:
    """Persist MCP servers in get_writable_data_dir() / 'mcp_servers.json'."""

    def __init__(self, path: Optional[Path | str] = None) -> None:
        self._explicit_path = Path(path).resolve() if path is not None else None

    @property
    def path(self) -> Path:
        if self._explicit_path is not None:
            return self._explicit_path
        return get_writable_data_dir() / "mcp_servers.json"

    def _read_all(self) -> List[Dict[str, Any]]:
        target = self.path
        if not target.is_file():
            return []
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        servers = raw.get("servers") if isinstance(raw, dict) else raw
        if not isinstance(servers, list):
            return []
        return [item for item in servers if isinstance(item, dict) and item.get("id")]

    def _write_all(self, servers: List[Dict[str, Any]]) -> None:
        target = self.path
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_name(target.name + ".tmp")
        tmp_path.write_text(json.dumps({"servers": servers}, indent=2), encoding="utf-8")
        os.replace(tmp_path, target)

    def list_servers(self) -> List[Dict[str, Any]]:
        return self._read_all()

    def get_server(self, server_id: str) -> Optional[Dict[str, Any]]:
        clean_id = validate_server_id(server_id)
        for item in self._read_all():
            if item.get("id") == clean_id:
                return dict(item)
        return None

    def upsert_server(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        entry = validate_server_config(payload)
        servers = self._read_all()
        updated = False
        for idx, existing in enumerate(servers):
            if existing.get("id") == entry["id"]:
                if "tools" not in payload and isinstance(existing.get("tools"), list):
                    entry["tools"] = existing["tools"]
                    entry["tool_count"] = len(existing["tools"])
                if "status" not in payload and existing.get("status"):
                    entry["status"] = existing["status"]
                if "last_checked" not in payload and existing.get("last_checked"):
                    entry["last_checked"] = existing["last_checked"]
                servers[idx] = entry
                updated = True
                break
        if not updated:
            servers.append(entry)
        self._write_all(servers)
        return dict(entry)

    def delete_server(self, server_id: str) -> bool:
        clean_id = validate_server_id(server_id)
        servers = self._read_all()
        remaining = [item for item in servers if item.get("id") != clean_id]
        if len(remaining) == len(servers):
            return False
        self._write_all(remaining)
        return True

    def update_cache(
        self,
        server_id: str,
        *,
        status: str,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[Dict[str, Any]]:
        clean_id = validate_server_id(server_id)
        servers = self._read_all()
        for idx, existing in enumerate(servers):
            if existing.get("id") == clean_id:
                entry = dict(existing)
                entry["status"] = str(status or "unknown")
                entry["last_checked"] = time.time()
                if tools is not None:
                    entry["tools"] = list(tools)
                    entry["tool_count"] = len(entry["tools"])
                servers[idx] = entry
                self._write_all(servers)
                return dict(entry)
        return None
