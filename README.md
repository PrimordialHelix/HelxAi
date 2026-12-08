# HelxAI

HelxAI is a local-first Python assistant with a web interface, a multi-agent response pipeline, provider failover, local memory, and optional voice tools.

The app runs on Windows, macOS, and Linux. Provider credentials are optional; Ollama and the local fallback can run without hosted API keys.

## Screenshot

<<<<<<< HEAD
![GenHelxAi](docs/images/helx-banner.png)
=======
<<<<<<< HEAD
![GenHelxAi](docs/images/helx-banner.png)
=======
![HelxAI](docs/images/helx-banner.png)
>>>>>>> b1e74c7 (Add README banner)
>>>>>>> 27d8be7 (Update application name in README)

## Quick start

Python 3.10 or newer is required.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py 8080
```

Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py 8080
```

Open `http://localhost:8080`.

You can also use `launch.bat` on Windows or `launch.sh` on macOS/Linux.

## Configuration

Copy `.env.example` to `.env`. Leave provider values empty for local/offline use.

Supported provider variables:

- `GROQ_API_KEY`
- `OPENROUTER_API_KEY`
- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_API_TOKEN`
- `OLLAMA_URL`
- `OLLAMA_MODEL`
- `BRAVE_SEARCH_API_KEY`
- `SERPER_API_KEY`

Provider order is Groq, OpenRouter, Cloudflare, then Ollama.

## Features

- Web chat and streaming chat
- Priti normal mode and PrimordialHelx developer mode
- Private chat isolation
- Local conversation and memory stores
- Groq, OpenRouter, Cloudflare, and Ollama provider routing
- Optional Brave or Serper search with HTML search fallback
- Voice input and text-to-speech where system dependencies are available
- Calculator and alarm tools
- Flappy Bird UI is present
- PyInstaller and Tauri desktop packaging support
- Heuristic evaluator scripts for offline regression checks

## Architecture

```mermaid
graph TD
    UI[Web UI] --> HTTP[Helx HTTP server]
    HTTP --> Orchestrator[AlfredMasterOrchestrator]
    Orchestrator --> Actions[Local actions]
    Orchestrator --> Brain[BrainRouter]
    Brain --> Agents[Emotion, planner, memory, knowledge agents]
    Agents --> Router[ModelRouter]
    Router --> Providers[Groq, OpenRouter, Cloudflare, Ollama]
    Agents --> Stores[Local memory and conversation stores]
```

Main files:

- `main.py`: application entry point
- `app/helx_server.py`: HTTP server and API handlers
- `app/orchestrator/`: routing and local actions
- `app/brain/`: agents and model routing
- `app/ai_providers/`: hosted and local provider clients
- `memory/`: local conversation and memory stores
- `ui/reconstructed/`: web interface
- `evaluator/`: heuristic scoring and improvement checks

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/status` | Server and provider status |
| `POST` | `/api/chat` | Standard chat |
| `POST` | `/api/chat/stream` | Streaming chat |
| `GET` | `/api/conversations` | List conversations |
| `POST` | `/api/conversations` | Create a conversation |
| `GET` | `/api/conversations/{id}` | Read a conversation |
| `POST` | `/api/tools/google-search` | Search with the configured adapter or fallback |
| `POST` | `/api/tools/local-action` | Execute a whitelisted local action |

Chat request example:

```json
{
  "message": "What is 2 plus 2?",
  "conversation_id": null,
  "private_chat": false,
  "web_search": false
}
```

## Tests

```sh
python -m pip install -r requirements-dev.txt
pytest -q
ruff check app memory tests
black --check app memory
python test_complex.py
```

`test_complex.py` writes `test_complex_report.json` and records prompts, answers, providers, and pass/fail values.

## Project structure

```text
app/          Runtime server, agents, providers, memory integration
assets/       Images and packaged assets
config/       Application configuration
data/         Runtime state; ignored by Git
docs/         Architecture and development documentation
evaluator/    Heuristic evaluator implementation
memory/       Local JSON-backed stores
scripts/      Build and maintenance scripts
src-tauri/    Tauri desktop shell
tests/        Offline pytest suite
ui/           Reconstructed web UI
```

## Roadmap

- Expand automated provider integration tests
- Improve local model model selection
- Add a complete desktop build in CI
- Replace heuristic evaluator checks with deterministic fixtures

## Contributing

See `CONTRIBUTING.md`.

## License

This project is released under the [MIT License](LICENSE).
