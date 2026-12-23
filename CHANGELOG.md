# Changelog

## 0.3.0

- Added incremental token-by-token streaming across local (`llama-server`, Ollama) and hosted providers, with live `<think>` parsing and streaming telemetry (`tok/s`, TTFT, elapsed reasoning timer)
- Added a 1-click Windows `llama-server` runtime installer (CUDA, Vulkan, and CPU builds from `ggml-org/llama.cpp`) with download progress and cancel support
- Added an adaptive prompt and thinking-level router (`off`, `low`, `medium`, `high`) with optional automatic model switching
- Added a bounded multi-step tool loop for `Agent` and `Code` modes with `Ask`/`Auto` approval controls and step cards
- Expanded the Model Hub catalog to 32 GGUF models split into `Mainstream` and `Unfiltered` tiers, including LiquidAI `LFM2.5-VL 1.6B`, `Qwen3` (`4B`, `8B`, `14B`), `Devstral Small 24B`, and community uncensored variants
- Added conversation backup export (`GET /api/conversations?include_messages=1`) and non-destructive JSON import (`POST /api/conversations/import`) in `Settings -> General`
- Added keyboard-navigable composer slash commands (`/plan`, `/review`, `/debug`, `/explain`, `/summarize`, `/clear`)
- Fixed dark-mode form controls and scrollbars, relative conversation timestamps, hardware meter bindings, top-bar navigation state, theme toggle icons, local GGUF import bar layout, and the slide-over `Docs` drawer

## 0.2.0

- Reorganized the Python package into domain modules (`helxai/core/`, `helxai/brain/`, `helxai/providers/`, `helxai/features/`, `helxai/server/`, `helxai/evaluator/`) with a single `helxai.cli` entrypoint and flattened frontend assets under `ui/`
- Migrated dependency management and CI to `uv` (`pyproject.toml` `[dependency-groups]` for `dev`, `desktop`, and `optional` groups)
- Redesigned the web studio UI with a retractable inspector (`Ctrl+I`), `F5`/`Ctrl+R` live refresh, dark and light themes, Cloud API Keys settings, DOM-safe markdown rendering, and SSE streaming with stop control
- Added an open-source Model Hub with curated GGUF models across `tiny`, `small`, `medium`, and `big` tiers, hardware fit badges, `Coding` and `Reasoning` capability filters, and a silent local `llama-server` auto-launcher with GPU/CPU resource auto-tuning
- Added multi-level Thinking mode (`off`, `auto`, `low`, `medium`, `high`), separate `event: thinking` SSE frames with a collapsible reasoning accordion, and per-reply speed and compute telemetry (`tok/s`, TTFT, GPU/CPU/Cloud)
- Added an MCP server client and persistent store supporting stdio and HTTP JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`) with `Ask`/`Auto` approval controls and Settings UI
- Added the local Coding Agent (`Ask`/`Auto` diff preview and atomic apply), side-by-side Model Compare, local Benchmark runner, PIN-paired Remote LAN access, and opt-in GitHub Releases update checker (`/api/updates/check`)
- Hardened local server security (loopback `127.0.0.1` default bind, localhost-only CORS, path traversal blocking, and strict JSON validation) and added a portable Windows `.exe` build script (`scripts/build_exe.ps1`) and automated GitHub Release workflow

## 0.1.0

- Local-first web server and browser UI (`ui/reconstructed/`) with SSE streaming chat, conversation management, private chat isolation, web search toggle, and voice endpoints
- Multi-provider model routing across Groq, OpenRouter, Cloudflare, and local Ollama with automatic failover
- Decomposed brain router (`app/brain/router.py`, `identity_controls.py`, `context_builder.py`, `command_handlers.py`) with planning, knowledge, and emotion agents
- Decomposed HTTP server (`app/helx_server.py`, `app/server_routes.py`, `app/server_helpers.py`)
- Local JSON and SQLite conversation, memory, and profile storage
- Installable `helxai` CLI entrypoint via `pyproject.toml`
- Automated offline pytest suite and Ruff CI workflow for Windows and Ubuntu
- MIT license and contributor documentation
