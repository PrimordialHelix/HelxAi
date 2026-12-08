# Alfred Unified Architecture

Timestamp baseline: 2026-04-19

This document records the Alfred upgrade direction that blends:

- Alfred's existing stable runtime and UI
- HelxUltimate's multimodal/orchestrator and VTuber direction
- UnifiedAI's master-orchestrated adapter model
- a safer Jarvis-like local action layer

## Current runtime shape

```text
User
  ->
Helx HTTP server
  ->
AlfredMasterOrchestrator
  -> Jarvis-style local actions adapter
  -> Alfred core brain router
       -> task analyzer
       -> memory agent
       -> emotion/planner/knowledge agents
       -> provider router + fallback
  ->
avatar state mapper
  ->
HTTP response + status endpoints
```

## Design rules

1. Alfred remains the only production runtime entrypoint.
2. New capability layers wrap Alfred instead of replacing its existing server.
3. Jarvis-like actions stay safe and workspace-scoped.
4. VTuber support is state-first: route/emotion/response produce avatar state even if no avatar client is connected.
5. UnifiedAI ideas are used as policy and adapter structure, not as a separate competing app.

## New Alfred modules

- `app/orchestrator/master_orchestrator.py`
  Unified entry router.
- `app/orchestrator/local_actions.py`
  Safe local skills pack inspired by Jarvis.
- `app/orchestrator/vtuber_state.py`
  Avatar state mapping for future VTuber transport.

## New HTTP visibility

- `/api/orchestrator/status`
  Returns last route trace.
- `/api/avatar/state`
  Returns latest Alfred avatar state.
- `/api/tools/local-action`
  Tests the local Jarvis-style action matcher.

## Next recommended upgrades

1. Add an actual VTuber websocket bridge behind the current avatar state mapper.
2. Expand local actions with more safe commands that remain inside `D:\AI`.
3. Promote explicit route scoring from hardcoded heuristics into config.
4. Add integration tests for the new endpoints and orchestration metadata.
