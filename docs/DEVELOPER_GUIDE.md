# HelxAI (Alfred) - Complete Developer Documentation

# HelxAI Developer Guide

Version 1.0. This guide describes the current root runtime and architecture.

## 🚀 Quick Start TL;DR (Under 2 Minutes)

1. **Prerequisites**: Python 3.10+, `pip install -r requirements.txt`
2. **Launch** (recommended):
   ```
   cd Alfred
   launch.bat  # Windows - auto-opens browser
   ```
   Or: `python main.py 8080`
3. **Access**: http://localhost:8080 (web chat UI)
4. **Test Self-Improvement**:
   ```
   python test_complex.py  # Generates/judges/improves on complex questions
   ```
5. **Key Endpoints**:
   - `POST /api/chat`: Core chat (streaming: `/api/chat/stream`)
   - `GET /api/status`: Provider/orchestrator status
   - `/api/conversations`: Manage saved chats

**Done!** UI ready with voice/tools/memory/agents/evaluator.

## 📊 System Flow Diagram

```mermaid
graph TD
    A[User/Voice/UI → POST /api/chat] --> B[helx_server.py: HelxHTTPRequestHandler.handle_chat()]
    B --> C[AlfredMasterOrchestrator.handle()]
    C --> D{Local Action? <br/>e.g. 'open chrome'}
    D -->|Yes| E[local_actions.py → Whitelist Exec]
    D -->|No| F[BrainRouter.respond()]
    F --> G[AgentManager.process()]
    G --> H[Emotion/Memory/Task Analysis]
    H --> I[Agent Governor → Score/Select <br/>knowledge/emotion/planner]
    I --> J[ModelRouter.generate() <br/>Groq→OpenRouter→CF→Ollama]
    J --> K[Response Validation/Naturalization]
    K --> L[Personality/Reflection/Memory Store]
    L --> M[Avatar State + Trace]
    M --> N[HTTP Response + UI Update]
    J -.->|Fallback| O[Failsafe Response]
```

## 🏗️ Architecture Breakdown

HelxAI (Alfred) is a **local-first AI voice assistant** with multi-agent orchestration, persistent memory, self-improvement, and web UI.

**Core Purpose**: Personal companion (Priti mode) or developer tool (PrimordialHelx mode) with safe local actions, internet tools, goals, and adaptive learning.

**Capabilities**:
- Streaming chat with tool use (search, voice, calc).
- Adaptive agents (emotion/planner/knowledge) with learning weights.
- Provider failover + health monitoring.
- JSON memory (conversations, user profile, goals).
- Evaluator: Auto-generates complex tests → judges → auto-fixes code.
- Desktop packaging (PyInstaller/Tauri).

**Data Flow**:
```
Input → HTTP Server → Orchestrator (local?) → Brain (agents/providers) → Memory/Reflection → Response + State
```

## 📁 Folder-by-Folder Explanation

| Folder | Purpose | Key Files | Interactions |
|--------|---------|-----------|--------------|
| `app/` | Core Python logic | `helx_server.py` (server), `orchestrator/`, `brain/`, `ai_providers/` | Entry → Orchestrator → Brain → Providers |
| `app/orchestrator/` | Top-level routing | `master_orchestrator.py`, `local_actions.py` | Server → Local (if match) → Brain |
| `app/brain/` | Intelligence core | `__init__.py` (BrainRouter), `agent_manager.py`, `model_router.py` | Agents select → Provider route |
| `app/agents/` | Automation tools | `automation_agent.py` | Local whitelisted app launches |
| `app/ai_providers/` | LLM clients | `groq_client.py` (primary), `openrouter_client.py` | ModelRouter → Priority failover |
| `app/memory/` | JSON persistence | `conversation_logger.py`, `identity_memory.py` | Brain → Read/Write per request |
| `data/` | Runtime state | `memory.json`, `conversations.json`, `provider_health.json` | Memory systems read/write |
| `ui/reconstructed/` | Web frontend | `index.html`, `styles.css` | Served by helx_server.py |
| `evaluator/` | Self-improvement | `core.py`, `judge.py`, `improver.py` | `test_complex.py` → Loop until perfect |
| `config/` | Settings | `database_config.json`, `personality.json` | Loaded at Brain init |
| `docs/` | Internal docs | `ALFRED_UNIFIED_ARCHITECTURE.md` | Reference only |
| `HelxAi/` | Subproject (UI?) | Various | Not core runtime |

## 🔍 File-Level Deep Dive

**Critical Files**:

1. **`app/helx_server.py`** (Core Server, 800+ lines):
   - Custom `ThreadingHTTPServer` + `HelxHTTPRequestHandler`.
   - Serves UI/static files; handles CORS/SSE streaming.
   - Chat logic: Ensure conversation → Orchestrator → Cache/Respond.

2. **`app/orchestrator/master_orchestrator.py`**:
   - `AlfredMasterOrchestrator`: Workspace-aware router.
   - Local actions first (whitelist: chrome/vscode/notepad).

3. **`app/brain/__init__.py`** (BrainRouter, 1000+ lines):
   - Identity/mode gating, emotion/memory/restrictions.
   - Delegates to AgentManager.process().

4. **`app/brain/agent_manager.py`**:
   - Coordinates agents (KnowledgeAgent, EmotionAgent, PlannerAgent).
   - Governor scoring + adaptive weights + meta-cognition.

5. **`app/brain/model_router.py`**:
   - Provider health (`provider_health.json`); score/retry logic.

6. **`data/*.json`**: Persistent state (e.g., `memory.json`: user prefs).

**Others**: `main.py` (launcher), `test_complex.py` (evaluator driver).

## ⚙️ Function-Level Explanation (Critical Only)

### `handle_chat()` in `app/helx_server.py`
- **Inputs**: user_message (str), conversation_id, private_mode, web_search.
- **Logic**:
  1. `_ensure_conversation()` → Get/create JSON chat.
  2. `_brain_for_conversation()` → Session-aware BrainRouter.
  3. Optional Google search augmentation.
  4. `_cached_response()` or `generate_ai_response()` → Orchestrator.handle().
  5. Store user/AI messages.
- **Outputs**: JSON {response, provider, tokens, conversation}.
- **Used**: Every /api/chat POST.

### `AlfredMasterOrchestrator.handle()` in `master_orchestrator.py`
- **Inputs**: user_input, brain (BrainRouter), history, private_mode.
- **Logic**:
  1. `local_actions.execute()` (15s timeout wrapper).
  2. BrainRouter.respond() (15s timeout).
  3. Build route/trace/avatar_state.
- **Outputs**: Dict {response, provider, route, avatar_state, latency_ms}.
- **Used**: Server → Brain gateway.

### `BrainRouter.respond()` in `app/brain/__init__.py`
- **Inputs**: user_input, history, private_mode.
- **Logic**:
  1. Identity gate/mode check.
  2. Emotion detect → Memory retrieve → AgentManager.process().
  3. Provider route → Validate/naturalize/store reflection.
- **Outputs**: Final response string.
- **Used**: Every non-local request.

### `AgentManager.process()` in `agent_manager.py`
- **Inputs**: user_input, history, private_mode.
- **Logic**:
  1. TaskAnalyzer → Intent (info/emotional/planning).
  2. Governor score agents (weights from adaptive_agent_weights.py).
  3. MetaCognition plan/evaluate.
  4. Aggregate → Fallback if low score.
- **Outputs**: Dict {response, selected_agent, scores, governor, meta_cognition}.
- **Used**: Brain → Agent selection.

### ModelRouter Selection (`model_router.py`)
- **Logic**: Score providers by health/success_rate/latency/consecutive_failures.
- **Chain**: Groq (fast) → OpenRouter → Cloudflare → Ollama (offline).
- **Health**: data/provider_health.json updated per call.

## 🔄 Execution Flow: Real Example Trace

**Request**: `POST /api/chat {message: "What's the weather?"}`

1. `handle_chat()` → conversation ensure → web_search=true.
2. MasterOrchestrator.handle() → No local → BrainRouter.respond().
3. AgentManager → Analyze: intent="info", subtype="live_data".
4. Governor → knowledge_agent score highest → ModelRouter.generate().
5. Groq succeeds → Response validated → Memory stored.
6. Server → JSON + /api/status update (route: ["master_orchestrator", "provider_router"]).

**Full Trace Output** (from /api/orchestrator/status):
```
{
  "route": ["master_orchestrator", "alfred_core", "provider_router"],
  "provider": "groq",
  "latency_ms": 1200,
  "avatar_state": {...}
}
```

## 🧠 Key Components

- **AlfredMasterOrchestrator**: Safe routing layer.
- **BrainRouter**: Identity-aware multi-agent hub.
- **AgentManager + Governor**: Adaptive routing with learning.
- **ModelRouter**: Intelligent provider failover.
- **Evaluator**: `test_complex.py` → 5 questions/loop → Judge → Improver → Code fixes.

## 🔧 Design Decisions

- **Fallback-First**: 15s timeouts everywhere; failsafe strings for edge cases.
- **Mode Gating**: Priti (concise/user) vs PrimordialHelx (verbose/dev).
- **JSON Memory**: Simple, portable, no DB deps.
- **Health Monitoring**: Providers self-heal via success_rate scoring.
- **Tradeoffs**: Local-first (fast/privacy) vs Cloud (smarter but flaky).

## 🚨 Failure & Fallback Handling

- **Timeouts**: 15s brain/orchestrator; client disconnect safe.
- **Provider Chain**: Groq (0-fail) → OpenRouter → Cloudflare → Ollama → Failsafe strings.
- **Agent Fallback**: Low score → Safe response (e.g., planning: "1. Next step...").
- **Examples**: "Provider unavailable" → "Try again soon."

## 👤 Modes & Identity System

- **Detection**: First message → "Who: 1=Priti 2=PrimordialHelx".
- **Priti (normal)**: Concise, empathetic, restrictions.
- **PrimordialHelx (dev)**: Verbose, /system debug, full access.
- **Files**: data/identity_memory.json, user_memory.json.

## 🧩 Memory System Deep Dive

- **Short-Term**: In-memory last 5 exchanges.
- **Long-Term**: data/memory.json (user prefs, patterns).
- **Conversations**: data/conversations.json (CRUD via /api/conversations).
- **Read/Write**: Every respond() → memory_manager.save_memory().
- **Retrieval**: Relevance score → Snippet in agent context.

## 🐛 How to Debug

1. **Logs**: Console + data/learning_log.json (weights/reflections).
2. **Status**: `curl http://localhost:8080/api/status` → Provider health.
3. **Orchestrator Trace**: `/api/orchestrator/status` → Last route.
4. **Provider Health**: data/provider_health.json.
5. **Eval Logs**: Run `test_complex.py` → data/evaluator_improvements.json.
6. **Memory Dump**: Inspect data/memory.json.

## ➕ How to Extend the System

### 1. Add New Tool (local_actions.py)
```
# In local_actions.py
def execute(self, query):
    if "open calculator" in query.lower():
        return {"action": "open_calc", "response": "Calculator opened"}
```

### 2. Add New Agent (app/brain/new_agent.py)
```
class NewAgent:
    def run(self, input, context): ...
# In agent_manager.py
self.new_agent = NewAgent()
# Governor auto-scores
```

### 3. Add New Provider (app/ai_providers/new_client.py)
```
def generate_response(prompt): ...
# In model_router.py providers list
("new", new_client),
```

**Test**: `python test_complex.py` auto-validates.

## ⚙️ Setup & Usage

### Full Setup
```
cd Alfred
setup.bat  # pip install -r requirements.txt + .env
```

### Run Modes
- Dev: `launch.bat`
- Packaged: `helx_backend.exe --port 8080`
- Eval: `python test_complex.py`

### Commands
- New Chat: `POST /api/conversations`
- Search: Toggle web_search in UI.

The implementation includes modular agents, heuristic evaluator checks, and optional provider integrations. It should be tested and verified before deployment.

