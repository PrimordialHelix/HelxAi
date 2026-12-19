# Developer Guide

This guide describes the current Python application structure and the local
checks used during development.

## Setup

Use Python 3.11 or newer and `uv`. From the repository root, install the
development environment:

```sh
uv sync --group dev
```

Copy `.env.example` to `.env` and configure only the providers or tools you
intend to use, or save hosted API keys from **Settings -> Cloud API Keys & AI
Backends** (stored locally in `secrets.json` inside the per-user data
directory). Start the server with:

```sh
uv run helxai 8080
```

or:

```sh
uv run python -m helxai.cli 8080
```

The server serves the UI at `http://127.0.0.1:8080`. `launch.bat` and
`launch.sh` are convenience launchers for the same local server.

## Request flow

1. `helxai/cli.py` parses CLI options and launches `helxai/server/app.py`.
2. `helxai/server/routes.py` serves `ui/` and dispatches health, status,
   hardware, settings, provider key, chat, streaming, conversation, model hub,
   coding agent, compare, benchmark, remote pairing, voice, and tool requests,
   backed by helpers in `helxai/server/helpers.py`.
3. Chat requests pass through `helxai/brain/orchestrator/` and into
   `helxai/brain/router.py`.
4. `BrainRouter` combines `identity_controls.py`, `context_builder.py`, and
   `command_handlers.py` with the agent manager and
   `helxai/brain/model_router.py`.
5. Conversation and user memory use `helxai/storage/memory/`.

The provider registry in `helxai/providers/registry.py` supports OpenAI,
Anthropic, Google Gemini, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together
AI, Fireworks AI, Cloudflare Workers AI, OpenCode / custom OpenAI-compatible
endpoints, Ollama, and local OpenAI-compatible runtimes. Web search uses Serper
and Brave APIs before its HTML fallback.

## Code layout

- `helxai/cli.py`: CLI entrypoint (`helxai` / `python -m helxai.cli`).
- `helxai/desktop.py`: Native `pywebview` desktop launcher (`helxai-desktop`).
- `helxai/core/`: `config.py`, `hardware.py`, `logger.py`, `usage.py`, and `perf/`.
- `helxai/brain/`: `router.py`, `command_handlers.py`, `context_builder.py`,
  `identity_controls.py`, `orchestrator/`, `personality/`, `validation/`,
  agent coordination, planning, and `model_router.py`.
- `helxai/providers/`: `registry.py`, `openai_compat_client.py`, and hosted/local clients.
- `helxai/storage/`: `memory/`, `database/` (JSON and SQLite adapters), and `docs/`.
- `helxai/features/`: `models/`, `speech/`, `tools/`, `coding_agent/`,
  `benchmark/`, `remote/`, and `evaluator/`.
- `helxai/server/`: `app.py` (HTTP server lifecycle), `routes.py` (HTTP handlers),
  and `helpers.py` (JSON, SSE, CORS, validation).
- `ui/`: browser interface assets (`index.html`, `styles.css`, `app.js`).
- `tests/`: automated offline pytest suites.
- `scripts/`: Windows bundle builder (`build_exe.ps1`) and manual smoke scripts
  (`setup_check.py`, `test_runtime_api_smoke.py`, `test_complex_questions.py`).

## API routes

`helxai/server/routes.py` provides:

- `GET /api/health` and `GET /api/status`
- `GET /api/hardware`, `GET /api/usage`, and `GET /api/voice/status`
- `GET /api/settings`, `POST /api/settings`, `GET /api/providers`,
  `POST /api/settings/api-keys`, and `DELETE /api/settings/api-keys/<provider>`
- `POST /api/chat` and `POST /api/chat/stream`
- Conversation list, create, read, rename, and delete routes under `/api/conversations`
- Model hub routes under `/api/models`
- Coding agent workspace and edit routes under `/api/code`
- `POST /api/compare`, `/api/benchmark/*`, and `/api/remote/*`
- `POST /api/tts`, `POST /api/stt`, `POST /api/tools/google-search`, and `POST /api/tools/local-action`

The local-action endpoint is limited to actions recognized by the application;
it is not a general shell interface.

## Storage and optional dependencies

The application uses local JSON and SQLite storage. Optional PostgreSQL and
migration packages are defined under `[dependency-groups]` (`optional`) in
`pyproject.toml`:

```sh
uv sync --group optional
```

## Tests and lint

```sh
uv sync --group dev
uv run ruff check helxai tests scripts
uv run python -m pytest -v
```

Manual live checks in `scripts/` (`scripts/setup_check.py`,
`scripts/test_runtime_api_smoke.py`, and `scripts/test_complex_questions.py`)
require a running server or live provider credentials and are separate from the
offline pytest suite.
