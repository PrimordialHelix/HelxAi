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
```

In Windows PowerShell, activate the environment with
`.\.venv\Scripts\Activate.ps1`.

Copy `.env.example` to `.env` and configure only the providers or tools you
intend to use. Start the server with:

```sh
python main.py 8080
```

The server serves the UI at `http://localhost:8080`. `launch.bat` and
`launch.sh` are convenience launchers for the same local server.

## Request flow

1. `main.py` adds the application directory to the import path and starts
   `app/helx_server.py`.
2. The HTTP server serves `ui/reconstructed/` and handles chat, conversation,
   status, and tool requests.
3. Chat requests pass through `app/orchestrator/` and into `app/brain/`.
4. The brain coordinates its agents and routes model requests through
   `app/brain/model_router.py`.
5. Conversation and user memory use the top-level `memory/` package.

The model router supports Groq, OpenRouter, Cloudflare, and Ollama. External
providers require their corresponding environment variables. Web search uses
the configured Serper and Brave APIs before its HTML fallback.

## Code layout

- `app/helx_server.py`: HTTP server and API handlers.
- `app/orchestrator/`: request routing and local actions.
- `app/brain/`: request analysis, agent coordination, planning, and model
  routing.
- `app/ai_providers/`: provider clients.
- `app/tools/`: web search and related tools.
- `app/database/`: JSON and SQLite adapters and database selection.
- `memory/`: conversation and user-memory stores.
- `ui/reconstructed/`: browser interface assets.
- `tests/`: unit tests, including tests that mock network and provider calls.

## API routes

The HTTP handler in `app/helx_server.py` provides:

- `GET /api/status`
- `POST /api/chat`
- `POST /api/chat/stream`
- Conversation list, create, read, and delete routes under
  `/api/conversations`
- `GET /api/orchestrator/status`
- `GET /api/avatar/state`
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
python -m pytest -q
ruff check app memory tests
```

The evaluator entry point is `test_complex.py`. It makes model requests and
should be run only when the required provider configuration is available; it
is separate from the offline pytest suite.

## Desktop packaging status

The repository includes a PyInstaller sidecar specification and a script to
build the Python backend executable. See [DESKTOP_BUILD.md](../DESKTOP_BUILD.md)
for the current steps. The Tauri project is incomplete: its package manifest
and Tauri configuration are absent, so a complete desktop application build
is not currently available from this checkout.
