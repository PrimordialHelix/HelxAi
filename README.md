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

You can also run directly with `python -m helxai.cli 8080`, or use `launch.bat` and
`launch.sh`. Open `http://localhost:8080` in your browser.

## Desktop App & Portable Windows Executable

To run HelxAI Studio in a native desktop window (no separate browser tab):

```powershell
python -m pip install -r requirements-desktop.txt
helxai --desktop
# or
helxai-desktop
```

To build a portable Windows folder bundle (`dist\HelxAI\HelxAI.exe`) that runs on
other Windows PCs without installing Python:

```powershell
python -m pip install -r requirements-desktop.txt
.\scripts\build_exe.ps1 -CreateDesktopShortcut
```

The build packages `ui/`, `knowledge/`, and `assets/` into `dist\HelxAI\` using
`--noconsole --windowed` (no Command Prompt or PowerShell window on launch). Pass
`-CreateDesktopShortcut` to place a `HelxAI.lnk` shortcut on your Desktop. When
launched from the frozen executable, user conversations, memory, settings, and
downloaded models are stored in `%LOCALAPPDATA%\HelxAI` so the folder works from
any location. To share it with another Windows PC, zip the entire `dist\HelxAI\`
folder, extract it on the target machine, and run `HelxAI.exe`.

## Configuration

Copy `.env.example` to `.env` and set only the variables for services you use.
Hosted model providers are optional; the local application and its fallback
responses can run without their API keys.

The model router supports Groq, OpenRouter, Cloudflare, Ollama, and local
OpenAI-compatible runtimes (`LOCAL_LLM_BASE_URL` / `LOCAL_LLM_MODEL`, such as
`llama-server`, LM Studio, or KoboldCpp). Local GGUF downloads are stored in a
per-user app-data folder (`%LOCALAPPDATA%\HelxAI\models` on Windows,
`~/.local/share/helxai/models` on Linux/macOS, overridable via
`HELX_MODELS_DIR`). Web search tries Serper, then Brave, then its HTML
fallback. The search keys `SERPER_API_KEY` and `BRAVE_API_KEY` are optional;
`BRAVE_SEARCH_API_KEY` is also accepted as a legacy Brave key.

The default JSON and SQLite paths do not require the optional database
dependencies. Install those separately only if your setup needs them:

```sh
python -m pip install -r requirements-optional.txt
```

## Main areas

- `helxai/cli.py`: CLI and local server entrypoint (`helxai` / `python -m helxai.cli`).
- `helxai/server/`: HTTP server lifecycle (`app.py`), route handlers (`routes.py`),
  and JSON/SSE/CORS helpers (`helpers.py`).
- `helxai/orchestrator/`: request routing and local actions.
- `helxai/brain/`: `router.py`, `command_handlers.py`, `context_builder.py`,
  `identity_controls.py`, agents, and `model_router.py`.
- `helxai/providers/`: hosted and local provider clients.
- `helxai/personality/`: personality engine and response modes.
- `helxai/memory/`: conversation and user-memory storage.
- `helxai/database/`: JSON and SQLite adapters.
- `helxai/tools/`: web search, calculator, and project debugger.
- `helxai/validation/`: response validation and self-critique.
- `helxai/speech/`: text-to-speech and speech-to-text wrappers.
- `helxai/evaluator/`: live model evaluation and scoring scripts.
- `helxai/perf/`: scoring accelerator and optional C extension.
- `ui/`: web interface assets (`index.html`, `styles.css`, `app.js`).
- `tests/`: automated offline pytest suites.
- `scripts/`: manual smoke checks, setup verification, export, and benchmarks.

## HTTP API

The server exposes status, chat, streaming chat, conversation management,
voice, web-search, and whitelisted local-action endpoints. Routes are
dispatched in `helxai/server/routes.py` and served by `helxai/server/app.py`.

## Checks

Install development dependencies and run the test suite and linter:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -v
ruff check helxai tests scripts
```

Manual live checks live in `scripts/` (`scripts/setup_check.py`,
`scripts/test_runtime_api_smoke.py`, `scripts/test_complex_questions.py`) and
are separate from the offline pytest suite.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md). This project is released under the
[MIT License](LICENSE).
