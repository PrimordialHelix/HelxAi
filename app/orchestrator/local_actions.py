from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional


class AlfredLocalActions:
    """Safe Jarvis-style local actions restricted to the AI workspace."""

    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = workspace_root.resolve()
        self._handlers: Dict[str, Callable[[str], str]] = {
            "time": self._handle_time,
            "date": self._handle_date,
            "workspace_status": self._handle_workspace_status,
            "list_projects": self._handle_list_projects,
            "read_todo": self._handle_read_todo,
        }

    def execute(self, user_input: str) -> Optional[Dict[str, object]]:
        if not isinstance(user_input, str):
            return None
        user_input = user_input.strip()
        if not user_input or len(user_input) > 500:
            return None
        action = self.detect_action(user_input)
        if not action:
            return None

        handler = self._handlers[action]
        return {
            "action": action,
            "provider": "jarvis-local",
            "route": ["master_orchestrator", "jarvis_adapter"],
            "response": handler(user_input),
        }

    def detect_action(self, user_input: str) -> Optional[str]:
        lowered = (user_input or "").strip().lower()
        if not lowered:
            return None

        time_patterns = [
            r"\bwhat(?:'s| is)? the time\b",
            r"\bcurrent time\b",
            r"\btell me the time\b",
        ]
        date_patterns = [r"\bwhat(?:'s| is)? the date\b", r"\btoday'?s date\b", r"\bcurrent date\b"]
        workspace_patterns = [
            r"\bworkspace status\b",
            r"\bai folder status\b",
            r"\bstatus of the ai folder\b",
        ]
        list_patterns = [
            r"\blist (?:the )?(?:ai )?(?:projects|folders|directories)\b",
            r"\bshow (?:the )?(?:ai )?(?:projects|folders|directories)\b",
            r"\bwhat projects are in (?:the )?ai folder\b",
        ]
        todo_patterns = [
            r"\bread todo\b",
            r"\bshow todo\b",
            r"\bshow worklog\b",
            r"\bwhat are you doing\b",
        ]

        if any(re.search(pattern, lowered) for pattern in time_patterns):
            return "time"
        if any(re.search(pattern, lowered) for pattern in date_patterns):
            return "date"
        if any(re.search(pattern, lowered) for pattern in workspace_patterns):
            return "workspace_status"
        if any(re.search(pattern, lowered) for pattern in list_patterns):
            return "list_projects"
        if any(re.search(pattern, lowered) for pattern in todo_patterns):
            return "read_todo"
        return None

    def _handle_time(self, _: str) -> str:
        now = datetime.now().strftime("%I:%M %p")
        return f"The current local time is {now}."

    def _handle_date(self, _: str) -> str:
        today = datetime.now().strftime("%B %d, %Y")
        return f"Today's date is {today}."

    def _handle_workspace_status(self, _: str) -> str:
        projects = self._project_directories()
        todo_files = self._todo_files()
        return (
            f"AI workspace status: {len(projects)} top-level project folders are present in "
            f"{self.workspace_root}. Alfred worklog files found: {len(todo_files)}."
        )

    def _handle_list_projects(self, _: str) -> str:
        projects = self._project_directories()
        if not projects:
            return f"No project folders were found in {self.workspace_root}."
        joined = ", ".join(projects)
        return f"Projects inside the AI workspace: {joined}."

    def _handle_read_todo(self, _: str) -> str:
        todo_files = self._todo_files()
        if not todo_files:
            return "No Alfred TODO or worklog file was found yet."
        latest = todo_files[0]
        try:
            lines = latest.read_text(encoding="utf-8").splitlines()
        except OSError:
            return f"I found {latest.name}, but I could not read it cleanly."

        preview = [line.strip() for line in lines if line.strip()][:8]
        body = " ".join(preview)
        return f"Latest Alfred worklog is {latest.name}. Preview: {body[:700]}"

    def _project_directories(self) -> List[str]:
        items = []
        for child in self.workspace_root.iterdir():
            if child.is_dir():
                items.append(child.name)
        return sorted(items)

    def _todo_files(self) -> List[Path]:
        alfred_dir = self.workspace_root / "Alfred"
        if not alfred_dir.exists():
            return []
        files = [
            path
            for path in alfred_dir.iterdir()
            if path.is_file() and path.name.startswith("TODO_") and path.suffix == ".txt"
        ]
        return sorted(files, key=lambda path: path.stat().st_mtime, reverse=True)

    def ensure_workspace_path(self, candidate: Path) -> bool:
        try:
            candidate.resolve().relative_to(self.workspace_root)
            return True
        except ValueError:
            return False
