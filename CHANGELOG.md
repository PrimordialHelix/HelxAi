# Changelog

## 0.2.0

- Consolidated all Python modules under the `helxai/` package with a single `helxai.cli` entrypoint (`helxai` / `python -m helxai.cli`) and flattened frontend assets into `ui/` (`index.html`, `styles.css`, `app.js`)
- Redesigned the web frontend into a dark-mode local studio interface with collapsible sidebar, conversation search/inline rename/delete, top provider and token status bar, safe DOM markdown and code rendering with copy buttons, SSE streaming with `AbortController` stop control, mode selector (Normal / Planner / Online), and right-side inspector drawer
- Hardened local server security: default `127.0.0.1` loopback bind with `--host` / `HELX_HOST` opt-in override, strict localhost-only CORS headers, path traversal checks on static assets, clean JSON 400/404 handling across all routes, and `shell=False` list-arg subprocess launch in `helxai/evaluator/core.py`
- Expanded offline pytest coverage and CI workflow with editable-install verification and static security checks

## 0.1.0

- Local-first web server and browser UI (`ui/reconstructed/`) with SSE streaming chat, conversation management, private chat isolation, web search toggle, and voice endpoints
- Multi-provider model routing across Groq, OpenRouter, Cloudflare, and local Ollama with automatic failover
- Decomposed brain router (`app/brain/router.py`, `identity_controls.py`, `context_builder.py`, `command_handlers.py`) with planning, knowledge, and emotion agents
- Decomposed HTTP server (`app/helx_server.py`, `app/server_routes.py`, `app/server_helpers.py`)
- Local JSON and SQLite conversation, memory, and profile storage
- Installable `helxai` CLI entrypoint via `pyproject.toml`
- Automated offline pytest suite and Ruff CI workflow for Windows and Ubuntu
- MIT license and contributor documentation
