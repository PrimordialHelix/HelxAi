# HelxAI

Built by PrimordialHelix · [Portfolio](https://primordialhelix.github.io/)

HelxAI is a local-first Python assistant with a web interface, conversation
memory, planning and knowledge agents, and configurable hosted or local model
providers.

## Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/) (recommended) or `pip`
- Provider credentials only for the hosted services you choose
- Ollama or another local runtime for offline model responses

## Run

With `uv` (recommended):

```sh
uv sync
uv run helxai 8080
```

With standard `venv` and `pip` on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
helxai 8080
```

You can also run directly with `uv run python -m helxai.cli 8080`, or use
`launch.bat` and `launch.sh`. Open `http://localhost:8080` in your browser.

## Desktop App & Portable Windows Executable

To run HelxAI Studio in a native desktop window (no separate browser tab):

```powershell
uv sync --group desktop
uv run helxai-desktop
```

To build a portable Windows folder bundle (`dist\HelxAI\HelxAI.exe`) that runs on
other Windows PCs without installing Python:

```powershell
uv sync --group desktop
.\scripts\build_exe.ps1 -CreateDesktopShortcut
```

The build packages `ui/`, `knowledge/`, and `assets/` into `dist\HelxAI\` using
`--noconsole --windowed` (no Command Prompt or PowerShell window on launch). Pass
`-CreateDesktopShortcut` to place a `HelxAI.lnk` shortcut on your Desktop. When
launched from the frozen executable, user conversations, memory, settings,
secrets, and downloaded models are stored in `%LOCALAPPDATA%\HelxAI` so the
folder works from any location. To share it with another Windows PC, zip the
entire `dist\HelxAI\` folder, extract it on the target machine, and run
`HelxAI.exe`.

## Configuration

Copy `.env.example` to `.env` and set only the variables for services you use,
or save provider keys through `POST /api/settings/api-keys` (stored locally in
`secrets.json` inside your per-user data directory, never in the repository).
Hosted model providers are optional; the local application and its fallback
responses can run without their API keys.

The provider registry (`helxai/providers/registry.py`) supports OpenAI,
Anthropic, Google Gemini, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together AI,
Fireworks AI, Cloudflare Workers AI, OpenCode / custom OpenAI-compatible
endpoints (`OPENCODE_API_KEY`, `OPENCODE_BASE_URL`, `OPENCODE_MODEL`), Ollama,
and local OpenAI-compatible runtimes (`LOCAL_LLM_BASE_URL` / `LOCAL_LLM_MODEL`,
such as `llama-server`, LM Studio, or KoboldCpp). Local GGUF downloads are
stored in a per-user app-data folder (`%LOCALAPPDATA%\HelxAI\models` on Windows,
`~/.local/share/helxai/models` on Linux/macOS, overridable via
`HELX_MODELS_DIR`). Web search tries Serper, then Brave, then its HTML fallback.

The default JSON and SQLite paths do not require the optional database
dependencies. Install those separately only if your setup needs them:

```sh
uv sync --group optional
```

## Main areas

- `helxai/cli.py`: CLI and local server entrypoint (`helxai` / `python -m helxai.cli`).
- `helxai/desktop.py`: native pywebview desktop launcher (`helxai-desktop`).
- `helxai/core/`: configuration (`config.py`), hardware profiler (`hardware.py`),
  logging (`logger.py`), usage tracking (`usage.py`), and performance helpers (`perf/`).
- `helxai/brain/`: request routing (`router.py`), orchestrator (`orchestrator/`),
  personality (`personality/`), validation (`validation/`), and specialized agents.
- `helxai/providers/`: unified provider registry (`registry.py`), OpenAI-compatible
  and Anthropic clients (`openai_compat_client.py`), and local/hosted adapters.
- `helxai/storage/`: conversation/user memory (`memory/`), database adapters (`database/`),
  and document helpers (`docs/`).
- `helxai/features/`: model hub (`models/`), speech (`speech/`), tools (`tools/`),
  diff-first coding agent (`coding_agent/`), benchmark (`benchmark/`), LAN pairing
  (`remote/`), and evaluator (`evaluator/`).
- `helxai/server/`: HTTP server lifecycle (`app.py`), route handlers (`routes.py`),
  and JSON/SSE/CORS helpers (`helpers.py`).
- `ui/`: web interface assets (`index.html`, `styles.css`, `app.js`).
- `tests/`: automated offline pytest suites.
- `scripts/`: build script (`build_exe.ps1`) and manual smoke/benchmark utilities.

## HTTP API

The server exposes health, status, hardware, settings, masked API key
management, provider listing, chat, streaming chat, conversation management,
model hub, coding workspace, multi-model compare, local benchmark, PIN-paired
remote access, voice, and web-search endpoints. Routes are dispatched in
`helxai/server/routes.py` and served by `helxai/server/app.py`.

## Checks

Install development dependencies and run the test suite and linter:

```sh
uv sync --group dev
uv run ruff check helxai tests scripts
uv run pytest -v
```

Manual live checks live in `scripts/` (`scripts/setup_check.py`,
`scripts/test_runtime_api_smoke.py`, `scripts/test_complex_questions.py`) and
are separate from the offline pytest suite.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md). This project is released under the
[MIT License](LICENSE).
