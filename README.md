# HelxAI

Built by PrimordialHelix · [Portfolio](https://primordialhelix.github.io/)

HelxAI is a local-first Python assistant with a web interface, conversation
memory, planning and knowledge agents, and configurable hosted or local model
providers.

## Requirements

- Python 3.10 or newer
- Provider credentials only for the hosted services you choose
- Ollama and a local model for local model responses

## Run

Create and activate a virtual environment, then install the package or runtime
dependencies:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
helxai 8080
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
helxai 8080
```

You can also run directly with `python main.py 8080`, or use `launch.bat` and
`launch.sh`. Open `http://localhost:8080` in your browser.

## Configuration

Copy `.env.example` to `.env` and set only the variables for services you use.
Hosted model providers are optional; the local application and its fallback
responses can run without their API keys.

The model router supports Groq, OpenRouter, Cloudflare, and Ollama. Web search
tries Serper, then Brave, then its HTML fallback. The search keys
`SERPER_API_KEY` and `BRAVE_API_KEY` are optional; `BRAVE_SEARCH_API_KEY` is
also accepted as a legacy Brave key.

The default JSON and SQLite paths do not require the optional database
dependencies. Install those separately only if your setup needs them:

```sh
python -m pip install -r requirements-optional.txt
```

## Main areas

- `main.py`: CLI and local server entrypoint.
- `app/helx_server.py`: HTTP server lifecycle and chat orchestration.
- `app/server_routes.py`: HTTP route handlers for UI assets, chat, streaming,
  conversations, voice, and tools.
- `app/server_helpers.py`: JSON, SSE, CORS, and payload validation helpers.
- `app/orchestrator/`: request routing and local actions.
- `app/brain/`: `router.py`, `command_handlers.py`, `context_builder.py`,
  `identity_controls.py`, agents, and `model_router.py`.
- `app/ai_providers/`: hosted and local provider clients.
- `app/tools/`: web search and other tools.
- `memory/`: conversation and user-memory storage.
- `speech/`: text-to-speech and speech-to-text wrappers.
- `evaluator/`: live model evaluation and scoring scripts.
- `ui/reconstructed/`: web interface assets.
- `tests/`: automated offline pytest suites.
- `scripts/`: manual smoke checks, setup verification, and benchmarks.

## HTTP API

The server exposes status, chat, streaming chat, conversation management,
voice, web-search, and whitelisted local-action endpoints. Routes are
dispatched in `app/server_routes.py` and served by `app/helx_server.py`.

## Checks

Install development dependencies and run the test suite and linter:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -v
ruff check app memory tests speech evaluator main.py launcher.py
```

Manual live checks live in `scripts/` (`scripts/setup_check.py`,
`scripts/test_runtime_api_smoke.py`, `scripts/test_complex_questions.py`) and
are separate from the offline pytest suite.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md). This project is released under the
[MIT License](LICENSE).
