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

Create and activate a virtual environment, then install the runtime
dependencies:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py 8080
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py 8080
```

Open `http://localhost:8080`. The `launch.bat` and `launch.sh` scripts also
start the server on port 8080.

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

- `main.py`: starts the local server.
- `app/helx_server.py`: serves the web UI and HTTP API.
- `app/orchestrator/`: request routing and local actions.
- `app/brain/`: agent coordination, planning, and model routing.
- `app/ai_providers/`: hosted and local provider clients.
- `app/tools/`: web search and other tools.
- `memory/`: conversation and user-memory storage.
- `ui/reconstructed/`: web interface assets.
- `tests/`: offline unit tests.

## HTTP API

The server exposes status, chat, streaming chat, conversation management,
web-search, and whitelisted local-action endpoints. The conversation and tool
routes are handled by `app/helx_server.py`.

## Checks

Install development dependencies and run the test suite and linter:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check app memory tests
```

The desktop sidecar can be built with the steps in
[DESKTOP_BUILD.md](DESKTOP_BUILD.md). The Tauri packaging configuration is not
complete in this repository.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md). This project is released under the
[MIT License](LICENSE).
