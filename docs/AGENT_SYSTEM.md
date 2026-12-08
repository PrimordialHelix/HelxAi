# HelxAI Agent System - Phase 1 Implementation

## Overview

The HelxAI Agent System is a modular assistant with basic planning and tool usage. It is intended as a maintainable foundation for agent routing and provider integration.

## Architecture

### Core Components

#### 1. Planner (`app/agent/planner.py`)
- **Purpose**: Decision-making layer using main LLM (Groq/OpenRouter)
- **Function**: Determines whether to respond directly or use a tool
- **Output**: Strict JSON format for deterministic behavior
- **Features**:
  - Structured decision prompts
  - JSON response validation
  - Error handling and fallback mechanisms

#### 2. Tools (`app/agent/tools.py`)
- **Purpose**: Tool registry and execution layer
- **Function**: Manages available tools including Puter.js integration
- **Features**:
  - Extensible tool registry
  - Puter.js API integration for real-time information
  - Timeout handling and error management
  - Response normalization

#### 3. Responder (`app/agent/responder.py`)
- **Purpose**: Final response generation
- **Function**: Creates natural, human-like responses incorporating tool results
- **Features**:
  - Clean response formatting
  - Tool result integration
  - Response normalization
  - Natural language generation

#### 4. Executor (`app/agent/executor.py`)
- **Purpose**: Core engine orchestrating the entire workflow
- **Function**: Coordinates between planner, tools, and responder
- **Features**:
  - Complete workflow orchestration
  - Comprehensive logging
  - Performance monitoring
  - Robust fallback mechanisms

## Key Features

### ✅ Single-Step Agent System (Phase 1)
- Clean separation of concerns
- Modular architecture
- Easy to understand and maintain

### ✅ Dynamic Tool Usage
- Intelligent decision-making for tool usage
- Real-time information retrieval via Puter.js
- Automatic fallback when tools fail

### ✅ Robust Error Handling
- Multiple fallback mechanisms
- Graceful degradation
- Comprehensive error logging

### ✅ Extensible Design
- Easy to add new tools
- Modular components
- Clean interfaces

### ✅ Production Ready
- Comprehensive logging
- Performance monitoring
- Error handling
- Clean code practices

## Usage

### Basic Usage

```python
from app.agent import run_agent_query

# Run a query with automatic tool usage
response = await run_agent_query("What's the current weather in New York?")
print(response)
```

### Advanced Usage

```python
from app.agent import get_agent_executor

# Initialize agent system
agent = await get_agent_executor("groq")

# Run queries
response1 = await agent.run_agent("What is the capital of France?")
response2 = await agent.run_agent("What's the current weather in Tokyo?")

# Get system status
status = await agent.get_status()
print(f"Total requests: {status['execution_stats']['total_requests']}")
```

### Tool Registry

```python
from app.agent.tools import tools_registry

# List available tools
tools = tools_registry.list_tools()
print(f"Available tools: {tools}")

# Execute a tool directly
result = await tools_registry.get_tool("live_info")("current news")
```

## File Structure

```
app/agent/
├── __init__.py          # Main module exports and convenience functions
├── planner.py           # Decision-making and planning logic
├── tools.py            # Tool registry and Puter.js integration
├── responder.py        # Response generation and formatting
└── executor.py         # Core orchestration engine

scripts/
└── test_agent.py       # Comprehensive test suite

docs/
└── AGENT_SYSTEM.md     # This documentation
```

## Tool Integration

### Puter.js Integration

The system integrates with Puter.js for real-time information:

- **API Endpoint**: `https://api.puter.com/v1/gemini/search`
- **Timeout**: 10 seconds
- **Response Format**: Clean text only
- **Error Handling**: Comprehensive error management

### Tool Registry

The tool registry provides:

- Easy tool registration
- Dynamic tool discovery
- Error handling for unknown tools
- Extensible architecture

## Decision Logic

### Planner Prompts

The planner uses structured prompts to decide between:

1. **Direct Response**: For queries that don't need real-time data
2. **Tool Usage**: For queries requiring current information

### JSON Response Format

```json
{
  "action": "respond" OR "tool",
  "tool": "tool_name" (only if action is "tool"),
  "input": "rewritten query for the tool" (only if action is "tool")
}
```

## Fallback System

The system implements multiple fallback levels:

1. **Planner Failure**: Default to direct response
2. **Tool Failure**: Fall back to direct response
3. **Unknown Tool**: Safe fallback handling
4. **System Errors**: Graceful error messages

## Performance Monitoring

The executor tracks:

- Total request count
- Tool usage statistics
- Fallback frequency
- Average response time
- System status

## Error Handling

### Tool Errors
- Timeout handling
- API error management
- Invalid response handling
- Graceful degradation

### System Errors
- Planner failures
- Responder failures
- Network issues
- Provider unavailability

## Configuration

### Provider Selection
- **Groq**: Default provider for high performance
- **OpenRouter**: Alternative provider for flexibility

### Tool Configuration
- Timeout settings
- API endpoints
- Error handling parameters

## Testing

### Test Suite (`scripts/test_agent.py`)

The test suite covers:

1. Agent system initialization
2. System status verification
3. Direct response testing
4. Tool usage testing
5. Error handling verification
6. Performance monitoring

### Running Tests

```bash
cd e:/Alfred
python scripts/test_agent.py
```

## Future Enhancements (Phase 2+)

### Planned Features
- Multi-step reasoning
- Memory integration
- Multiple tool support
- Advanced caching
- Semantic search integration

### Upgrade Path
The current architecture is designed for easy upgrades:

1. **Phase 2**: Add memory and multi-step reasoning
2. **Phase 3**: Implement advanced caching and search
3. **Phase 4**: Production deployment optimizations

## Dependencies

### Core Dependencies
- `aiohttp>=3.9.1` - Async HTTP client for tool integration
- `groq>=0.9.0` - Main LLM provider
- `openai>=1.30.0` - Alternative LLM provider

### Optional Dependencies
- `ollama>=0.1.5` - Offline AI support
- `chromadb>=0.4.15` - Vector database (Phase 2+)

## Best Practices

### Code Organization
- Keep components modular
- Use clear naming conventions
- Maintain separation of concerns
- Document interfaces clearly

### Error Handling
- Always provide fallbacks
- Log errors comprehensively
- Handle timeouts gracefully
- Validate all inputs

### Performance
- Use async/await throughout
- Implement proper timeouts
- Monitor response times
- Optimize tool calls

## Troubleshooting

### Common Issues

1. **Tool Timeout**: Check network connectivity and API availability
2. **Planner Errors**: Verify LLM provider configuration
3. **Response Quality**: Adjust prompts and temperature settings
4. **Performance**: Monitor system resources and response times

### Debug Mode

Enable debug logging for detailed troubleshooting:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Contributing

### Adding New Tools

1. Implement the tool function in `tools.py`
2. Register it in the `ToolsRegistry`
3. Update the planner prompt if needed
4. Add tests for the new tool

### Modifying Components

1. Follow existing patterns
2. Maintain backward compatibility
3. Update documentation
4. Add appropriate tests

## License

This implementation is part of the HelxAI framework.

## Support

For issues and questions:
- Check the troubleshooting section
- Review the test suite for examples
- Examine the logging output for debugging
- Consult the architecture documentation