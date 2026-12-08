#!/usr/bin/env python3
"""
HelxAI agent system.

This module provides a modular assistant with planning and tool usage.

Architecture Overview:
- Planner: Decision-making layer using main LLM (Groq/OpenRouter)
- Tools: Puter.js integration for real-time information
- Responder: Final response generation with tool result integration
- Executor: Core engine orchestrating the entire workflow

Key Features:
- Single-step agent system (Phase 1)
- Dynamic tool usage decisions
- Robust fallback mechanisms
- Clean separation of concerns
- Extensible tool registry
- Comprehensive logging and error handling
"""

from .planner import Planner, create_planner
from .responder import Responder, create_responder
from .voice_manager import VoiceManager
from .personality_layer import PersonalityEngine
from .tools import (
    ToolsRegistry, 
    execute_tool, 
    get_google_search,
    get_live_info, 
    get_tools_status,
    ToolError
)
from .executor import (
    AgentExecutor, 
    get_agent_executor, 
    run_agent_query, 
    get_agent_status
)

__version__ = "1.0.0"
__author__ = "HelxAI Agent System"

# Re-export main classes and functions for easy import
__all__ = [
    # Core Components
    "Planner",
    "Responder", 
    "VoiceManager",
    "PersonalityEngine",
    "ToolsRegistry",
    "AgentExecutor",
    
    # Factory Functions
    "create_planner",
    "create_responder",
    "get_agent_executor",
    
    # Main Functions
    "run_agent_query",
    "get_agent_status",
    
    # Tools
    "execute_tool",
    "get_google_search",
    "get_live_info",
    "get_tools_status",
    "ToolError"
]


def create_agent_system(provider: str = "groq"):
    """
    Create and initialize the complete HelxAI agent system.
    
    Args:
        provider: Provider to use ("groq" or "openrouter")
        
    Returns:
        Initialized AgentExecutor instance
    """
    import asyncio
    executor = AgentExecutor(provider)
    asyncio.run(executor.initialize())
    return executor


# Convenience function for quick agent queries
async def quick_query(user_query: str, provider: str = "groq", user_id: str = "default_user") -> str:
    """
    Quick function to run an agent query without manual initialization.
    
    Args:
        user_query: The user's query
        provider: Provider to use ("groq" or "openrouter")
        user_id: User identifier for memory context
        
    Returns:
        Final response string
    """
    return await run_agent_query(user_query, provider, user_id)


# Example usage function
async def example_usage():
    """
    Example of how to use the HelxAI agent system.
    """
    # Initialize the agent system
    agent = await get_agent_executor("groq")
    
    # Run some example queries
    queries = [
        "What's the current weather in New York?",
        "Tell me about the latest news today",
        "How do I make a cup of coffee?",
        "What's 2 + 2?"
    ]
    
    for query in queries:
        print(f"\nUser: {query}")
        response = await agent.run_agent(query)
        print(f"Helx: {response}")
    
    # Get system status
    status = await get_agent_status()
    print(f"\nSystem Status: {status}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())
