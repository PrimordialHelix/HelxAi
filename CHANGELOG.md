# Changelog

## 0.2.0

- Reorganized the Python package into domain modules (`helxai/core/`, `helxai/brain/`, `helxai/providers/`, `helxai/features/`, `helxai/server/`, `helxai/evaluator/`) with a single `helxai.cli` entrypoint and flattened frontend assets under `ui/`
- Migrated dependency management and CI to `uv` (`pyproject.toml` `[dependency-groups]` for `dev`, `desktop`, and `optional` groups)
- Redesigned the web studio UI with a retractable inspector (`Ctrl+I`), `F5`/`Ctrl+R` live refresh, dark and light themes, Cloud API Keys settings, safe DOM markdown rendering (zero `innerHTML` sinks), and SSE streaming with stop control
- Added an open-source Model Hub with 20 curated GGUF models across `tiny`, `small`, `medium`, and `big` tiers, hardware fit badges, `Coding` and `Reasoning` capability filters, and a silent local `llama-server` auto-launcher with GPU/CPU resource auto-tuning
- Added multi-level Thinking mode (`off`, `auto`, `low`, `medium`, `high`), separate `event: thinking` SSE frames with a collapsible reasoning accordion, and per-reply speed and compute telemetry (`tok/s`, TTFT, GPU/CPU/Cloud)
- Added an MCP server client and persistent store supporting stdio (`shell=False`, `CREATE_NO_WINDOW` on Windows) and HTTP JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`) with `Ask`/`Auto` approval controls and Settings UI
- Added the local Coding Agent (`Ask`/`Auto` diff preview and atomic apply), side-by-side Model Compare, local Benchmark runner, PIN-paired Remote LAN access, and opt-in GitHub Releases update checker (`/api/updates/check`)
- Hardened local server security (loopback `127.0.0.1` default bind, localhost-only CORS, path traversal blocking, strict JSON validation, and zero `shell=True` subprocess calls) and added a portable Windows `.exe` build script (`scripts/build_exe.ps1`) and automated GitHub Release workflow

## 0.1.0

- Local-first web server and browser UI (`ui/reconstructed/`) with SSE streaming chat, conversation management, private chat isolation, web search toggle, and voice endpoints
- Multi-provider model routing across Groq, OpenRouter, Cloudflare, and local Ollama with automatic failover
- Decomposed brain router (`app/brain/router.py`, `identity_controls.py`, `context_builder.py`, `command_handlers.py`) with planning, knowledge, and emotion agents
- Decomposed HTTP server (`app/helx_server.py`, `app/server_routes.py`, `app/server_helpers.py`)
- Local JSON and SQLite conversation, memory, and profile storage
- Installable `helxai` CLI entrypoint via `pyproject.toml`
- Automated offline pytest suite and Ruff CI workflow for Windows and Ubuntu
- MIT license and contributor documentation
