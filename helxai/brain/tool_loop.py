"""Bounded multi-step tool-calling loop with Ask-mode approval gating."""

from __future__ import annotations

import json
import re
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from helxai.features.mcp.client import McpClient
from helxai.features.mcp.store import McpServerStore
from helxai.features.tools.google_search import search_google
from helxai.features.tools.safe_calculator import calculate_expression

MAX_TOOL_STEPS = 5

_TOOL_FENCE_RE = re.compile(
    r"```(?:tool_call|tool|json)\s*\n?([\s\S]*?)```",
    re.IGNORECASE,
)
_MUTATING_NAME_HINTS = (
    "write",
    "edit",
    "delete",
    "remove",
    "create",
    "update",
    "patch",
    "exec",
    "run_command",
    "shell",
    "push",
    "commit",
    "post",
    "send",
    "propose_edit",
)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    mutating: bool = False
    source: str = "builtin"
    server_id: str = ""
    mcp_tool_name: str = ""
    handler: Optional[Callable[[Dict[str, Any]], Any]] = None

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "mutating": self.mutating,
            "source": self.source,
            "server_id": self.server_id,
        }


def _looks_mutating(tool_name: str, explicit_flag: Any = None) -> bool:
    if explicit_flag is not None:
        return bool(explicit_flag)
    lower = str(tool_name or "").strip().lower()
    return any(hint in lower for hint in _MUTATING_NAME_HINTS)


def _preview_text(value: Any, limit: int = 240) -> str:
    if isinstance(value, str):
        raw = value.strip()
    else:
        try:
            raw = json.dumps(value, ensure_ascii=False)
        except TypeError:
            raw = str(value)
    if len(raw) <= limit:
        return raw
    return raw[: limit - 3] + "..."


def parse_tool_call(text: str) -> Optional[Dict[str, Any]]:
    """Extract a structured {'tool': str, 'arguments': dict} call from model output."""
    raw = str(text or "").strip()
    if not raw:
        return None

    candidates: List[str] = []
    for match in _TOOL_FENCE_RE.finditer(raw):
        block = match.group(1).strip()
        if block:
            candidates.append(block)
    if raw.startswith("{") and raw.endswith("}"):
        candidates.append(raw)

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            continue
        tool_name = str(parsed.get("tool") or parsed.get("name") or "").strip()
        if not tool_name:
            continue
        args = parsed.get("arguments")
        if args is None:
            args = parsed.get("args")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            continue
        return {"tool": tool_name, "arguments": args}
    return None


def build_tool_catalog(
    mode: str = "agent",
    *,
    workspace: Any = None,
    mcp_store: Optional[McpServerStore] = None,
    mcp_caller: Optional[Callable[[Dict[str, Any], str, Dict[str, Any]], Any]] = None,
) -> Dict[str, ToolSpec]:
    """Assemble safe read-only built-ins, optional Code workspace tools, and enabled MCP tools."""
    norm_mode = str(mode or "agent").strip().lower()
    catalog: Dict[str, ToolSpec] = {
        "safe_calculator": ToolSpec(
            name="safe_calculator",
            description="Evaluate a mathematical expression safely.",
            mutating=False,
            source="builtin",
            handler=lambda args: {
                "result": calculate_expression(str(args.get("expression") or ""))
            },
        ),
        "web_search": ToolSpec(
            name="web_search",
            description="Search the web for up-to-date information.",
            mutating=False,
            source="builtin",
            handler=lambda args: {
                "results": search_google(str(args.get("query") or ""))[:5]
            },
        ),
    }

    if norm_mode == "code" and workspace is not None:
        catalog["workspace_list"] = ToolSpec(
            name="workspace_list",
            description="List files in the connected workspace directory.",
            mutating=False,
            source="workspace",
            handler=lambda args: workspace.list_tree(
                max_depth=int(args.get("max_depth", 3)),
                max_entries=int(args.get("max_entries", 120)),
            ),
        )
        catalog["workspace_search"] = ToolSpec(
            name="workspace_search",
            description="Search text across workspace files.",
            mutating=False,
            source="workspace",
            handler=lambda args: workspace.search_files(
                str(args.get("query") or ""),
                max_matches=int(args.get("max_matches", 20)),
            ),
        )
        catalog["workspace_read"] = ToolSpec(
            name="workspace_read",
            description="Read a file inside the connected workspace.",
            mutating=False,
            source="workspace",
            handler=lambda args: workspace.read_file(str(args.get("path") or args.get("rel_path") or "")),
        )
        catalog["workspace_propose_edit"] = ToolSpec(
            name="workspace_propose_edit",
            description="Propose a file edit inside the connected workspace.",
            mutating=True,
            source="workspace",
            handler=lambda args: workspace.propose_edit(
                str(args.get("path") or args.get("rel_path") or ""),
                str(args.get("content") or args.get("new_content") or ""),
            ),
        )

    store = mcp_store
    if store is not None:
        for server in store.list_servers():
            if not server.get("enabled", True):
                continue
            server_id = str(server.get("id") or "").strip()
            if not server_id:
                continue
            for tool in server.get("tools") or []:
                if not isinstance(tool, dict):
                    continue
                tname = str(tool.get("name") or "").strip()
                if not tname:
                    continue
                full_name = f"mcp:{server_id}:{tname}"
                is_mutating = _looks_mutating(tname, tool.get("mutating"))

                def _make_mcp_handler(srv: Dict[str, Any], raw_tool_name: str):
                    def _call(arguments: Dict[str, Any]) -> Any:
                        if mcp_caller is not None:
                            return mcp_caller(srv, raw_tool_name, arguments)
                        client = McpClient(srv)
                        return client.call_tool(raw_tool_name, arguments)

                    return _call

                catalog[full_name] = ToolSpec(
                    name=full_name,
                    description=str(tool.get("description") or f"MCP tool {tname} on {server_id}"),
                    mutating=is_mutating,
                    source="mcp",
                    server_id=server_id,
                    mcp_tool_name=tname,
                    handler=_make_mcp_handler(dict(server), tname),
                )

    return catalog


class ToolLoopManager:
    """Execute bounded multi-step tool loops and hold pending Ask-mode approvals."""

    def __init__(self, max_steps: int = MAX_TOOL_STEPS) -> None:
        self.max_steps = max(1, min(MAX_TOOL_STEPS, int(max_steps)))
        self._lock = threading.RLock()
        self._pending: Dict[str, Dict[str, Any]] = {}

    def _execute_spec(self, spec: ToolSpec, arguments: Dict[str, Any], step_index: int) -> Dict[str, Any]:
        started = time.perf_counter()
        try:
            if spec.handler is None:
                raise ValueError(f"Tool '{spec.name}' has no executable handler")
            output = spec.handler(arguments)
            duration_ms = round((time.perf_counter() - started) * 1000.0, 1)
            return {
                "step": step_index,
                "tool": spec.name,
                "source": spec.source,
                "mutating": spec.mutating,
                "ok": True,
                "duration_ms": duration_ms,
                "preview": _preview_text(output),
                "output": output,
            }
        except Exception as error:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 1)
            return {
                "step": step_index,
                "tool": spec.name,
                "source": spec.source,
                "mutating": spec.mutating,
                "ok": False,
                "duration_ms": duration_ms,
                "preview": _preview_text(str(error)),
                "output": {"error": str(error)},
            }

    def run(
        self,
        prompt: str,
        *,
        generate_fn: Callable[[str, List[Dict[str, str]]], str],
        catalog: Dict[str, ToolSpec],
        approval_mode: str = "ask",
        max_steps: Optional[int] = None,
        on_event: Optional[Callable[[str, Dict[str, Any]], Any]] = None,
    ) -> Dict[str, Any]:
        """Run up to max_steps tool iterations, gating mutating tools in Ask mode."""
        limit = max(1, min(MAX_TOOL_STEPS, int(max_steps or self.max_steps)))
        norm_approval = str(approval_mode or "ask").strip().lower()
        if norm_approval not in {"ask", "auto"}:
            norm_approval = "ask"

        tool_lines = [
            f"- {spec.name} ({'mutating' if spec.mutating else 'read-only'}): {spec.description}"
            for spec in catalog.values()
        ]
        tool_instruction = (
            "Available tools:\n"
            + "\n".join(tool_lines)
            + '\nTo call a tool, respond with a fenced ```tool_call JSON block: {"tool": "<name>", "arguments": {...}}. '
            "Otherwise respond directly with your final answer."
        )

        scratch_history: List[Dict[str, str]] = [
            {"role": "system", "content": tool_instruction},
            {"role": "user", "content": prompt},
        ]
        steps: List[Dict[str, Any]] = []
        last_reply = ""

        for step_num in range(1, limit + 1):
            model_reply = str(generate_fn(prompt, list(scratch_history)) or "").strip()
            last_reply = model_reply
            call = parse_tool_call(model_reply)
            if call is None:
                return {
                    "status": "completed",
                    "response": model_reply,
                    "steps": steps,
                    "step_count": len(steps),
                    "pending_approval": None,
                }

            tool_name = call["tool"]
            arguments = call["arguments"]
            spec = catalog.get(tool_name)
            if spec is None:
                obs_step = {
                    "step": step_num,
                    "tool": tool_name,
                    "source": "unknown",
                    "mutating": False,
                    "ok": False,
                    "duration_ms": 0.0,
                    "preview": f"Unknown tool: {tool_name}",
                    "output": {"error": f"Unknown tool: {tool_name}"},
                }
                steps.append({k: v for k, v in obs_step.items() if k != "output"})
                if on_event is not None:
                    on_event("tool_step", steps[-1])
                scratch_history.append({"role": "assistant", "content": model_reply})
                scratch_history.append(
                    {"role": "user", "content": f"Tool error: unknown tool '{tool_name}'."}
                )
                continue

            if spec.mutating and norm_approval == "ask":
                approval_id = str(uuid.uuid4())
                pending_payload = {
                    "approval_id": approval_id,
                    "tool": spec.name,
                    "source": spec.source,
                    "server_id": spec.server_id,
                    "description": spec.description,
                    "arguments": arguments,
                    "step": step_num,
                }
                with self._lock:
                    self._pending[approval_id] = {
                        "payload": pending_payload,
                        "spec": spec,
                        "arguments": arguments,
                        "step": step_num,
                        "created_at": time.time(),
                    }
                if on_event is not None:
                    on_event("tool_approval_required", pending_payload)
                return {
                    "status": "approval_required",
                    "response": f"Approval required before running mutating tool '{spec.name}'.",
                    "steps": steps,
                    "step_count": len(steps),
                    "pending_approval": pending_payload,
                }

            executed = self._execute_spec(spec, arguments, step_num)
            public_step = {k: v for k, v in executed.items() if k != "output"}
            steps.append(public_step)
            if on_event is not None:
                on_event("tool_step", public_step)

            scratch_history.append({"role": "assistant", "content": model_reply})
            scratch_history.append(
                {
                    "role": "user",
                    "content": f"Tool result ({spec.name}): {_preview_text(executed['output'], limit=1200)}",
                }
            )

        final_reply = str(
            generate_fn(
                "Provide the final concise answer based on the tool observations above without calling more tools.",
                list(scratch_history),
            )
            or last_reply
        ).strip()
        if parse_tool_call(final_reply) is not None:
            final_reply = f"Stopped after reaching the {limit}-step tool limit."
        return {
            "status": "max_steps_reached",
            "response": final_reply,
            "steps": steps,
            "step_count": len(steps),
            "pending_approval": None,
        }

    def list_pending_approvals(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(item["payload"]) for item in self._pending.values()]

    def resolve_approval(self, approval_id: str, *, approved: bool) -> Dict[str, Any]:
        clean_id = str(approval_id or "").strip()
        if not clean_id:
            raise ValueError("approval_id is required")
        with self._lock:
            record = self._pending.pop(clean_id, None)
        if record is None:
            raise KeyError(f"Unknown or expired approval_id: {clean_id}")

        payload = record["payload"]
        if not approved:
            return {
                "approval_id": clean_id,
                "tool": payload["tool"],
                "approved": False,
                "executed": False,
                "status": "rejected",
                "message": f"Rejected tool call '{payload['tool']}'.",
            }

        executed = self._execute_spec(record["spec"], record["arguments"], int(record["step"]))
        public_step = {k: v for k, v in executed.items() if k != "output"}
        return {
            "approval_id": clean_id,
            "tool": payload["tool"],
            "approved": True,
            "executed": True,
            "status": "executed" if executed["ok"] else "error",
            "step": public_step,
            "result": executed["output"],
        }


_MANAGER: Optional[ToolLoopManager] = None
_MANAGER_LOCK = threading.Lock()


def get_tool_loop_manager() -> ToolLoopManager:
    global _MANAGER
    with _MANAGER_LOCK:
        if _MANAGER is None:
            _MANAGER = ToolLoopManager()
        return _MANAGER
