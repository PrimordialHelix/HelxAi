"""Scoped project workspace with strict path-confinement and unified diff staging."""

from __future__ import annotations

import difflib
import os
import re
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

IGNORED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "dist",
        "build",
        ".idea",
        ".vscode",
    }
)

MAX_SEARCH_FILE_BYTES = 512 * 1024
MAX_READ_FILE_BYTES = 200 * 1024

_EDIT_BLOCK_RE = re.compile(
    r"```(?:edit|file):([^\n\r`]+)\r?\n([\s\S]*?)```",
    re.MULTILINE,
)


def extract_proposed_edits(response_text: str) -> list[tuple[str, str]]:
    """Extract (relative_path, new_content) tuples from fenced edit blocks."""
    if not isinstance(response_text, str) or not response_text:
        return []
    edits: list[tuple[str, str]] = []
    for match in _EDIT_BLOCK_RE.finditer(response_text):
        rel_path = match.group(1).strip().strip('"').strip("'")
        content = match.group(2)
        if rel_path:
            edits.append((rel_path, content))
    return edits


def _is_binary_bytes(sample: bytes) -> bool:
    return b"\x00" in sample


def _tokenize_query(query: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9_./-]{2,}", query.lower())
    seen: set[str] = set()
    ordered: list[str] = []
    for token in tokens:
        if token not in seen:
            seen.add(token)
            ordered.append(token)
    return ordered


class CodeWorkspace:
    """Manage a single user-selected project folder with strict root confinement."""

    def __init__(self, root: str | Path | None = None):
        self._lock = threading.RLock()
        self._root: Path | None = None
        self._pending_edits: dict[str, dict[str, Any]] = {}
        if root is not None:
            self.set_workspace(root)

    @property
    def root(self) -> Path | None:
        with self._lock:
            return self._root

    def _require_root(self) -> Path:
        root = self._root
        if root is None:
            raise ValueError("No workspace folder is selected.")
        return root

    def _resolve_safe(self, rel_path: str | Path, *, allow_root: bool = False) -> Path:
        """Resolve a path strictly inside workspace root, blocking traversal and symlinks."""
        root = self._require_root()
        if not isinstance(rel_path, (str, Path)):
            raise ValueError("Path must be a string.")
        raw = str(rel_path).strip()
        if "\x00" in raw:
            raise PermissionError("Invalid path.")
        if not raw:
            if allow_root:
                return root
            raise ValueError("Relative file path is required.")

        candidate_input = Path(raw)
        if candidate_input.is_absolute():
            raise PermissionError("Absolute paths are not allowed outside the workspace.")

        joined = root / candidate_input
        # Check every existing ancestor component for symlink escapes before resolving.
        resolved = joined.resolve(strict=False)
        if not resolved.is_relative_to(root):
            raise PermissionError(f"Path escapes workspace root: {raw}")

        parent_resolved = joined.parent.resolve(strict=False)
        if not parent_resolved.is_relative_to(root):
            raise PermissionError(f"Parent path escapes workspace root: {raw}")

        if not allow_root and resolved == root:
            raise ValueError("Path must reference a file inside the workspace.")
        return resolved

    def _to_rel_posix(self, target: Path) -> str:
        root = self._require_root()
        return target.relative_to(root).as_posix()

    def set_workspace(self, root_path: str | Path) -> dict[str, Any]:
        """Bind the workspace to an existing local directory."""
        if not isinstance(root_path, (str, Path)):
            raise ValueError("Workspace path must be a string.")
        raw = str(root_path).strip()
        if not raw or "\x00" in raw:
            raise ValueError("Workspace path is required.")
        candidate = Path(raw).expanduser()
        if not candidate.exists():
            raise ValueError(f"Folder does not exist: {raw}")
        if not candidate.is_dir():
            raise ValueError(f"Path is not a directory: {raw}")
        resolved = candidate.resolve(strict=True)
        with self._lock:
            self._root = resolved
            self._pending_edits.clear()
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            if self._root is None:
                return {
                    "root": None,
                    "name": "",
                    "tree": [],
                    "pending_edits": [],
                }
            tree = self.list_tree()
            return {
                "root": str(self._root),
                "name": self._root.name or str(self._root),
                "tree": tree,
                "pending_edits": self.list_pending_edits(),
            }

    def list_tree(self, max_depth: int = 4, max_entries: int = 300) -> list[dict[str, Any]]:
        """List files and directories strictly within the workspace root."""
        with self._lock:
            root = self._require_root()
            entries: list[dict[str, Any]] = []

            def _walk(current: Path, depth: int) -> None:
                if depth > max_depth or len(entries) >= max_entries:
                    return
                try:
                    children = sorted(
                        current.iterdir(),
                        key=lambda p: (not p.is_dir(), p.name.lower()),
                    )
                except OSError:
                    return

                for child in children:
                    if len(entries) >= max_entries:
                        return
                    if child.name in IGNORED_DIRS:
                        continue
                    try:
                        resolved_child = child.resolve(strict=True)
                    except OSError:
                        continue
                    if not resolved_child.is_relative_to(root):
                        continue

                    rel_posix = resolved_child.relative_to(root).as_posix()
                    if resolved_child.is_dir():
                        entries.append(
                            {
                                "path": rel_posix,
                                "name": child.name,
                                "type": "dir",
                                "depth": depth,
                            }
                        )
                        _walk(resolved_child, depth + 1)
                    elif resolved_child.is_file():
                        try:
                            size = resolved_child.stat().st_size
                        except OSError:
                            size = 0
                        entries.append(
                            {
                                "path": rel_posix,
                                "name": child.name,
                                "type": "file",
                                "depth": depth,
                                "size": size,
                            }
                        )

            _walk(root, 0)
            return entries

    def read_file(self, rel_path: str, max_bytes: int = MAX_READ_FILE_BYTES) -> dict[str, Any]:
        """Read a UTF-8 text file strictly within the workspace root."""
        with self._lock:
            target = self._resolve_safe(rel_path)
            if not target.exists():
                raise FileNotFoundError(f"File not found: {rel_path}")
            if not target.is_file():
                raise ValueError(f"Not a regular file: {rel_path}")

            size = target.stat().st_size
            with target.open("rb") as handle:
                raw = handle.read(max_bytes + 1)

            if _is_binary_bytes(raw[:4096]):
                raise ValueError(f"Binary files are not supported: {rel_path}")

            truncated = len(raw) > max_bytes
            if truncated:
                raw = raw[:max_bytes]
            content = raw.decode("utf-8", errors="replace")
            return {
                "path": self._to_rel_posix(target),
                "content": content,
                "size": size,
                "lines": content.count("\n") + (1 if content else 0),
                "truncated": truncated,
            }

    def search_files(
        self,
        query: str,
        max_results: int = 12,
        snippet_radius: int = 2,
    ) -> list[dict[str, Any]]:
        """Search workspace text files for query terms and return ranked snippets."""
        with self._lock:
            root = self._require_root()
            tokens = _tokenize_query(query or "")
            if not tokens:
                return []

            matches: list[dict[str, Any]] = []
            for entry in self.list_tree(max_depth=5, max_entries=500):
                if entry["type"] != "file":
                    continue
                if entry.get("size", 0) > MAX_SEARCH_FILE_BYTES:
                    continue
                try:
                    target = self._resolve_safe(entry["path"])
                    raw = target.read_bytes()
                except (OSError, PermissionError, ValueError):
                    continue
                if not target.is_relative_to(root) or _is_binary_bytes(raw[:4096]):
                    continue

                text = raw.decode("utf-8", errors="replace")
                lines = text.splitlines()
                lower_path = entry["path"].lower()
                path_bonus = sum(2 for tok in tokens if tok in lower_path)

                best_line_idx = -1
                best_score = 0
                for idx, line in enumerate(lines):
                    lower_line = line.lower()
                    score = sum(1 for tok in tokens if tok in lower_line)
                    if score > best_score:
                        best_score = score
                        best_line_idx = idx

                total_score = best_score + path_bonus
                if total_score <= 0:
                    continue

                if best_line_idx < 0:
                    best_line_idx = 0
                start = max(0, best_line_idx - snippet_radius)
                end = min(len(lines), best_line_idx + snippet_radius + 1)
                snippet = "\n".join(
                    f"{line_no + 1}: {lines[line_no]}" for line_no in range(start, end)
                )
                matches.append(
                    {
                        "path": entry["path"],
                        "line": best_line_idx + 1,
                        "score": total_score,
                        "snippet": snippet,
                    }
                )

            matches.sort(key=lambda item: (-item["score"], item["path"]))
            return matches[:max_results]

    def build_context(
        self,
        query: str,
        *,
        active_file: str | None = None,
        small_model: bool = False,
    ) -> dict[str, Any]:
        """Build workspace context, trimmed tightly when small_model=True."""
        with self._lock:
            root = self._require_root()
            max_chars = 1600 if small_model else 7500
            max_snippets = 3 if small_model else 8
            max_tree_paths = 12 if small_model else 50
            active_limit = 600 if small_model else 3500
            snippet_radius = 1 if small_model else 3

            snippets = self.search_files(
                query,
                max_results=max_snippets,
                snippet_radius=snippet_radius,
            )

            parts: list[str] = [f"Workspace: {root.name}"]

            if not small_model:
                tree_files = [
                    item["path"]
                    for item in self.list_tree(max_depth=3, max_entries=max_tree_paths)
                    if item["type"] == "file"
                ][:max_tree_paths]
                if tree_files:
                    parts.append("Files:\n" + "\n".join(f"- {path}" for path in tree_files))

            if active_file:
                try:
                    file_data = self.read_file(active_file, max_bytes=active_limit * 2)
                    excerpt = file_data["content"][:active_limit]
                    parts.append(f"Active file ({file_data['path']}):\n{excerpt}")
                except (FileNotFoundError, PermissionError, ValueError):
                    pass

            if snippets:
                snippet_blocks = [
                    f"Match {item['path']}:{item['line']}:\n{item['snippet']}"
                    for item in snippets
                ]
                parts.append("Top snippets:\n" + "\n\n".join(snippet_blocks))

            context_text = "\n\n".join(parts)
            if len(context_text) > max_chars:
                context_text = context_text[: max_chars - 15].rstrip() + "\n...[trimmed]"

            return {
                "context_text": context_text,
                "snippets": snippets,
                "small_model": bool(small_model),
                "char_count": len(context_text),
            }

    def propose_edit(
        self,
        rel_path: str,
        new_content: str,
        summary: str = "",
    ) -> dict[str, Any]:
        """Stage a proposed file edit and return its unified diff without writing disk."""
        if not isinstance(new_content, str):
            raise ValueError("new_content must be a string.")
        with self._lock:
            target = self._resolve_safe(rel_path)
            rel_posix = self._to_rel_posix(target)

            old_content = ""
            if target.exists():
                if not target.is_file():
                    raise ValueError(f"Cannot edit non-file path: {rel_posix}")
                raw = target.read_bytes()
                if _is_binary_bytes(raw[:4096]):
                    raise ValueError(f"Cannot edit binary file: {rel_posix}")
                old_content = raw.decode("utf-8", errors="replace")

            old_lines = old_content.splitlines()
            new_lines = new_content.splitlines()
            diff_lines = list(
                difflib.unified_diff(
                    old_lines,
                    new_lines,
                    fromfile=f"a/{rel_posix}",
                    tofile=f"b/{rel_posix}",
                    lineterm="",
                )
            )
            diff_text = "\n".join(diff_lines)
            additions = sum(
                1 for line in diff_lines if line.startswith("+") and not line.startswith("+++")
            )
            deletions = sum(
                1 for line in diff_lines if line.startswith("-") and not line.startswith("---")
            )

            edit_id = uuid.uuid4().hex[:12]
            record = {
                "id": edit_id,
                "path": rel_posix,
                "summary": summary.strip() if isinstance(summary, str) else "",
                "diff": diff_text,
                "new_content": new_content,
                "additions": additions,
                "deletions": deletions,
                "status": "pending",
                "created_at": time.time(),
            }
            self._pending_edits[edit_id] = record
            return self._public_edit(record)

    def apply_edit(self, edit_id: str) -> dict[str, Any]:
        """Atomically write a staged edit to disk after re-verifying workspace confinement."""
        with self._lock:
            record = self._pending_edits.get(str(edit_id))
            if not record:
                raise KeyError(f"Unknown edit_id: {edit_id}")
            if record["status"] != "pending":
                raise ValueError(f"Edit {edit_id} is already {record['status']}.")

            target = self._resolve_safe(record["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            # Re-verify after ensuring parent directory exists.
            target = self._resolve_safe(record["path"])

            tmp_name = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    newline="",
                    dir=str(target.parent),
                    prefix=".helxai_edit_",
                    suffix=".tmp",
                    delete=False,
                ) as tmp_file:
                    tmp_file.write(record["new_content"])
                    tmp_file.flush()
                    os.fsync(tmp_file.fileno())
                    tmp_name = tmp_file.name
                os.replace(tmp_name, target)
                tmp_name = None
            finally:
                if tmp_name and os.path.exists(tmp_name):
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass

            record["status"] = "applied"
            return self._public_edit(record)

    def reject_edit(self, edit_id: str) -> dict[str, Any]:
        """Mark a staged edit as rejected without touching disk."""
        with self._lock:
            record = self._pending_edits.get(str(edit_id))
            if not record:
                raise KeyError(f"Unknown edit_id: {edit_id}")
            if record["status"] != "pending":
                raise ValueError(f"Edit {edit_id} is already {record['status']}.")
            record["status"] = "rejected"
            return self._public_edit(record)

    def list_pending_edits(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                self._public_edit(item)
                for item in self._pending_edits.values()
                if item["status"] == "pending"
            ]

    @staticmethod
    def _public_edit(record: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": record["id"],
            "path": record["path"],
            "summary": record["summary"],
            "diff": record["diff"],
            "additions": record["additions"],
            "deletions": record["deletions"],
            "status": record["status"],
        }
