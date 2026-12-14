# HELX Brain and Planning System

The current assistant pipeline lives in `app/brain/`. It routes each request
to the knowledge, emotion, or planning agent and uses the model router for
provider selection.

## Core components

- `task_analyzer_agent.py` classifies requests and selects the normal route.
- `agent_manager.py` coordinates agents, memory context, and goal tracking.
- `planner_agent.py` creates standalone plans and focused time-boxed schedules.
- `goal_engine.py` stores and advances an explicitly requested long-term goal.
- `model_router.py` handles hosted-provider failover and the local Ollama route.

Conversation and user memory are stored by the top-level `memory/` package.
Standalone duration- or window-based plans stay focused on the request instead
of inheriting unrelated active-goal steps, unless the user refers to that goal.

## Verification

Run the unit suite and linter from the repository root:

```sh
python -m pytest -q
ruff check app memory tests
```
