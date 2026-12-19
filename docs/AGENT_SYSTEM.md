# HELX Brain and Planning System

The assistant pipeline lives in `app/brain/`. It routes each request to the
knowledge, emotion, or planning agent and uses the model router for provider
selection.

## Core components

- `router.py` implements `BrainRouter` and coordinates the agent pipeline and
  response finalization.
- `identity_controls.py` handles identity selection, mode gating, and response
  validation.
- `context_builder.py` assembles conversation history, memory snippets, tone
  instructions, and response naturalization.
- `command_handlers.py` handles local slash commands, topic state updates,
  feedback commands, and web search routing.
- `task_analyzer_agent.py` classifies requests and selects the normal route.
- `agent_manager.py` coordinates agents, memory context, and goal tracking.
- `planner_agent.py` creates standalone plans and focused time-boxed schedules.
- `goal_engine.py` stores and advances an explicitly requested long-term goal.
- `model_router.py` handles hosted-provider failover and the local Ollama route.

`app/brain/__init__.py` re-exports `BrainRouter` for callers. Conversation and
user memory are stored by the top-level `memory/` package. Standalone duration-
or window-based plans stay focused on the request instead of inheriting
unrelated active-goal steps, unless the user refers to that goal.

## Verification

Run the offline unit suite and linter from the repository root:

```sh
python -m pytest -v
ruff check app memory tests speech evaluator main.py launcher.py
```
