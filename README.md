<div align="center">

<img src="docs/images/helx-banner.png" alt="HelxAI" width="760">

# HelxAI

**Local-first AI studio for your desktop. Private chat, multi-provider routing, coding agent, model hub, and voice in one lightweight app.**

Built by [PrimordialHelix](https://primordialhelix.github.io/)

[![CI](https://github.com/PrimordialHelix/HelxAi/actions/workflows/main.yml/badge.svg)](https://github.com/PrimordialHelix/HelxAi/actions/workflows/main.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-38bdf8.svg)](pyproject.toml)
[![uv](https://img.shields.io/badge/uv-managed-22c55e.svg)](https://docs.astral.sh/uv/)

[Quick Start](#quick-start) · [Features](#features) · [Desktop App](#desktop-app-windows) · [Supported Providers](#supported-providers) · [Architecture](#architecture) · [Development](#development)

</div>

## Overview

HelxAI runs locally on your machine with zero cloud lock-in and zero mandatory accounts. Launch it in a native desktop window (no browser tab, no terminal window) or serve it locally over loopback (`127.0.0.1`), pair it with small offline GGUF models like **LFM2.5-2.6B** or **LFM3-1.7B**, or route across hosted APIs when you want heavier reasoning.

## Features

| Area | What You Get |
| :--- | :--- |
| **Desktop Studio UI** | Dark and Light themes, collapsible sidebar, retractable Inspector (`Ctrl+I`), `F5` refresh, floating sampling and model popovers, streaming SSE output with code copy buttons. |
| **Open-Source Model Hub** | Live hardware detection (CPU, GPU, VRAM, RAM, free storage) with `Fits my PC` filters, 1-click Hugging Face GGUF downloads with progress and cancel, Ollama tag discovery, and local `.gguf` import. |
| **Instant Document Chat** | Drop `.txt`, `.md`, `.py`, `.json`, or `.pdf` files into a slide-over panel for grounded answers with no separate embedding download required. |
| **Diff-First Coding Agent** | Scoped workspace explorer (`Code` mode) with unified diff previews before any file write, `Ask` / `Auto` approval modes, and a `Small-Model` context trim toggle. |
| **Compare & Benchmark** | Side-by-side multi-model prompt comparison (`Compare`) and local TTFT / tokens-per-second hardware benchmarking (`Benchmark`). |
| **Voice & Same-Wi-Fi Remote** | Optional local TTS/STT voice controls (`Voice`) and opt-in LAN phone access (`Remote`) protected by a 6-digit pairing PIN and inline QR code. |
| **Local-First Security** | Loopback-only `127.0.0.1` default bind, strict localhost CORS, path-traversal protection, masked API key storage outside the repo, and isolated Private Chat sessions. |

## Quick Start

Requires **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/PrimordialHelix/HelxAi.git
cd HelxAi
uv sync
uv run helxai
```

Open `http://127.0.0.1:8080`, or launch directly as a native desktop window:

```powershell
uv sync --group desktop
uv run helxai-desktop
```

## Desktop App (Windows)

Build a standalone portable Windows bundle (`dist\HelxAI\HelxAI.exe`) that runs on other Windows 10/11 PCs with no Python installation and zero CMD windows:

```powershell
uv sync --group desktop
.\scripts\build_exe.ps1 -CreateDesktopShortcut
```

Zip `dist\HelxAI\` to share it across machines. User settings, models, and conversations are stored in `%LOCALAPPDATA%\HelxAI`.

## Supported Providers

Configure local runtimes or API keys directly inside **Settings -> Cloud API Keys & AI Backends** (stored locally with masked readback):

- **Local Runtimes:** `llama-server` (`llama.cpp`), LM Studio, KoboldCpp, Ollama
- **Cloud & Coding APIs:** OpenAI, Anthropic, Google Gemini, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together AI, Fireworks AI, Cloudflare Workers AI, and OpenCode / custom OpenAI-compatible endpoints

## Architecture

```text
HelxAi/
├── helxai/
│   ├── cli.py           # HTTP server CLI entrypoint
│   ├── desktop.py       # Native pywebview desktop launcher
│   ├── core/            # Config, hardware profiler, logging, usage, perf
│   ├── brain/           # Multi-agent router, planner, orchestrator, personality
│   ├── providers/       # Local OpenAI-compatible, Ollama, and cloud API clients
│   ├── storage/         # Memory, SQLite/JSON database adapters, document store
│   ├── features/        # Model hub, coding agent, compare/benchmark, voice, remote
│   └── server/          # Loopback HTTP/SSE server, routes, security helpers
├── ui/                  # Zero-build vanilla HTML, CSS, and JS studio frontend
├── scripts/             # Windows .exe builder and standalone helper scripts
├── tests/               # Offline pytest suite
└── docs/                # Developer and agent architecture guides
```

## Development

```powershell
uv sync --group dev
uv run ruff check helxai tests scripts
uv run python -m pytest -v
```

See [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for architecture details and contribution guidelines.

## License

Released under the [MIT License](LICENSE).
