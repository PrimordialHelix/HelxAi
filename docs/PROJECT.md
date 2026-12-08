# ALFRED AI Assistant

## Project Structure

```
├── ai_providers/           # AI provider implementations
│   ├── __init__.py
│   ├── cloudflare_client.py    # Cloudflare Workers AI
│   ├── groq_client.py          # Groq API (primary)
│   ├── offline_model.py        # Ollama local model
│   └── openrouter_client.py    # OpenRouter API
├── brain/                    # Core intelligence
│   ├── __init__.py           # Main BrainRouter class
│   └── model_router.py       # Multi-provider routing
├── data/                     # Persistent storage
│   ├── Information.json      # Conversation history
│   ├── knowledge.json        # Knowledge base
│   ├── settings.json         # Configuration
│   └── usage_tracker.json    # Provider usage tracking
├── memory/                   # Memory management
│   └── conversation_logger.py # Conversation logging
└── personality/              # Personality modes
    ├── __init__.py
    ├── emotion_detector.py   # Emotion detection
    ├── engine.py             # Hubby personality
    ├── normal_mode.py        # Normal conversation
    ├── planner_mode.py       # Task planning
    └── tone_scaler.py        # Response scaling
```

## Core Components

### BrainRouter (brain/__init__.py)
Main intelligence router that:
- Manages multiple AI providers
- Handles personality modes (normal, planner, hubby)
- Routes requests based on availability and quotas
- Tracks provider usage and conversation history

### ModelRouter (brain/model_router.py)
Intelligent provider router that:
- Selects best available provider based on quotas
- Manages daily usage limits
- Logs all conversations with provider metadata
- Provides usage statistics and status

### AI Providers
- **Groq**: Primary provider (fast, ~10k requests/day)
- **OpenRouter**: Secondary (token-based, ~7.5M tokens/day)
- **Cloudflare**: Tertiary (limited, 10 requests/day)
- **Ollama**: Fallback (unlimited, runs locally)

### Personality Modes
- **Normal**: Standard conversational mode
- **Planner**: Task management and planning
- **Hubby**: Emotional support and empathy

## Conversation Storage

All conversations are stored in `data/Information.json` with:
- User messages
- Assistant responses
- Timestamps
- Provider used
- Tokens consumed

## Usage

```python
from brain import BrainRouter

# Initialize
brain = BrainRouter()

# Switch modes
brain.switch_mode("normal")      # Normal conversation
brain.switch_mode("planner")     # Task planning
brain.switch_mode("hubby")       # Emotional support

# Generate response
response = brain.respond("Hello, how are you?")

# Get provider status
status = brain.get_provider_status()

# Force offline mode
brain.force_offline()
```

## Environment Variables

Required for online providers:
```bash
GROQ_API_KEY=your_groq_key
OPENROUTER_API_KEY=your_openrouter_key
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_API_TOKEN=your_api_token
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5
```

## Features

- **Multi-Provider**: Automatic provider selection and fallback
- **Offline Support**: Works without internet using Ollama
- **Conversation Memory**: All chats stored in Information.json
- **Emotion Detection**: Responds to user emotional state
- **Task Management**: Planner mode for task tracking
- **Usage Tracking**: Monitors provider quotas and costs
- **Clean Code**: Minimal dependencies, no explanations in code

## Installation

1. Install Python 3.10+
2. Install required packages: `pip install requests python-dotenv`
3. Install Ollama for offline mode: https://ollama.com/
4. Pull the model you want to use, for example: `ollama pull qwen3.5`
5. Set environment variables for online providers
6. Run: `python -c "from brain import BrainRouter; print('Ready!')"`

## License

MIT License - see LICENSE file for details.
