# Developer Guide

This guide describes the current Python application structure and the local
checks used during development.

## Setup

Use Python 3.10 or newer. From the repository root, create a virtual
environment and install the development requirements:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
```

In Windows PowerShell, activate the environment with
`.\.venv\Scripts\Activate.ps1`.

Copy `.env.example` to `.env` and configure only the providers or tools you
intend to use. Start the server with:

```sh
helxai 8080
```

or:

```sh
python -m helxai.cli 8080
```

The server serves the UI at `http://localhost:8080`. `launch.bat` and
`launch.sh` are convenience launchers for the same local server.

## Request flow

1. `helxai/cli.py` parses CLI options and launches `helxai/server/app.py`.
2. `helxai/server/routes.py` serves `ui/` and dispatches chat, streaming,
   conversation, status, voice, and tool requests, backed by helpers in
   `helxai/server/helpers.py`.
3. Chat requests pass through `helxai/orchestrator/` and into
   `helxai/brain/router.py`.
4. `BrainRouter` combines `identity_controls.py`, `context_builder.py`, and
   `command_handlers.py` with the agent manager and
   `helxai/brain/model_router.py`.
5. Conversation and user memory use `helxai/memory/`.

The model router supports Groq, OpenRouter, Cloudflare, and Ollama. External
providers require their corresponding environment variables. Web search uses
the configured Serper and Brave APIs before its HTML fallback.

## Code layout

- `helxai/cli.py`: CLI entrypoint (`helxai` / `python -m helxai.cli`).
- `helxai/server/`: `app.py` (HTTP server lifecycle and chat orchestration),
  `routes.py` (HTTP handlers), and `helpers.py` (JSON, SSE, CORS, validation).
- `helxai/orchestrator/`: request routing and local actions.
- `helxai/brain/`: `router.py`, `command_handlers.py`, `context_builder.py`,
  `identity_controls.py`, agent coordination, planning, and model routing.
- `helxai/providers/`: hosted and local provider clients.
- `helxai/personality/`: personality engine and response modes.
- `helxai/memory/`: conversation and user-memory stores.
- `helxai/database/`: JSON and SQLite adapters and database selection.
- `helxai/tools/`: web search, calculator, and project debugger.
- `helxai/validation/`: response validation and self-critique.
- `helxai/speech/`: text-to-speech and speech-to-text modules.
- `helxai/evaluator/`: live prompt generation, judging, and scoring utilities.
- `helxai/perf/`: scoring accelerator and optional C extension.
- `ui/`: browser interface assets (`index.html`, `styles.css`, `app.js`).
- `tests/`: automated offline pytest suites.
- `scripts/`: manual smoke scripts (`scripts/setup_check.py`,
  `scripts/test_runtime_api_smoke.py`, `scripts/test_complex_questions.py`),
  conversation export, and benchmarks.

## API routes

`helxai/server/routes.py` provides:

- `GET /api/status`
- `GET /api/usage`
- `GET /api/voice/status`
- `POST /api/chat`
- `POST /api/chat/stream`
- Conversation list, create, read, rename, and delete routes under
  `/api/conversations`
- `GET /api/orchestrator/status`
- `GET /api/avatar/state`
- `POST /api/tts` and `POST /api/stt`
- `POST /api/tools/google-search`
- `POST /api/tools/local-action`

The local-action endpoint is limited to actions recognized by the application;
it is not a general shell interface.

## Storage and optional dependencies

The application uses local JSON and SQLite storage. PostgreSQL and migration
packages are listed in `requirements-optional.txt`; install them only when
needed for a database configuration that uses those packages.

## Tests and lint

Install the development dependencies with `python -m pip install -r
requirements-dev.txt`, then run:

```sh
python -m pytest -v
ruff check helxai tests scripts
```

Manual live checks in `scripts/` (`scripts/setup_check.py`,
`scripts/test_runtime_api_smoke.py`, and `scripts/test_complex_questions.py`)
require a running server or live provider credentials and are separate from the
offline pytest suite.
