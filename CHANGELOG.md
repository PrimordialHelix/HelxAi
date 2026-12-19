# Changelog

## 0.1.0

- Local-first web server and browser UI (`ui/reconstructed/`) with SSE streaming chat, conversation management, private chat isolation, web search toggle, and voice endpoints
- Multi-provider model routing across Groq, OpenRouter, Cloudflare, and local Ollama with automatic failover
- Decomposed brain router (`app/brain/router.py`, `identity_controls.py`, `context_builder.py`, `command_handlers.py`) with planning, knowledge, and emotion agents
- Decomposed HTTP server (`app/helx_server.py`, `app/server_routes.py`, `app/server_helpers.py`)
- Local JSON and SQLite conversation, memory, and profile storage
- Installable `helxai` CLI entrypoint via `pyproject.toml`
- Automated offline pytest suite and Ruff CI workflow for Windows and Ubuntu
- MIT license and contributor documentation
