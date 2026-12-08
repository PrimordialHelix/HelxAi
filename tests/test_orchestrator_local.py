#!/usr/bin/env python3
"""Unit tests for Alfred's new orchestration layer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app.orchestrator.local_actions import AlfredLocalActions
from app.orchestrator.master_orchestrator import AlfredMasterOrchestrator


class FakeBrain:
    def __init__(self) -> None:
        self.last_provider = "groq"
        self.last_emotion = {"emotion": "neutral", "intensity": 1}

    def respond(self, user_input, conversation_history=None, private_mode=False):
        return f"Brain reply to: {user_input}"

    def get_provider_status(self):
        return {"available_providers": [("groq", True)]}


class LocalActionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.actions = AlfredLocalActions(PROJECT_DIR.parent)

    def test_detect_list_projects(self) -> None:
        result = self.actions.execute("list ai projects")
        self.assertIsNotNone(result)
        self.assertEqual(result["provider"], "jarvis-local")
        self.assertEqual(result["action"], "list_projects")
        self.assertIn("Projects inside the AI workspace", result["response"])

    def test_detect_read_todo(self) -> None:
        result = self.actions.execute("show worklog")
        self.assertIsNotNone(result)
        self.assertEqual(result["action"], "read_todo")
        self.assertIn("Latest Alfred worklog", result["response"])


class MasterOrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.orchestrator = AlfredMasterOrchestrator(PROJECT_DIR.parent)
        self.brain = FakeBrain()

    def test_local_action_short_circuits_brain(self) -> None:
        result = self.orchestrator.handle(user_input="what is the time", brain=self.brain)
        self.assertEqual(result["provider"], "jarvis-local")
        self.assertEqual(result["route"], ["master_orchestrator", "jarvis_adapter"])

    def test_brain_route_builds_core_trace(self) -> None:
        result = self.orchestrator.handle(user_input="explain neural networks", brain=self.brain)
        self.assertEqual(result["provider"], "groq")
        self.assertIn("alfred_core", result["route"])
        self.assertIn("provider_router", result["route"])


if __name__ == "__main__":
    unittest.main()
