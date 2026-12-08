#!/usr/bin/env python3
"""
Offline test script for the ALFRED agent system.
Tests core functionality without external API dependencies.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

async def test_agent_offline():
    """Test the agent system offline capabilities."""
    print("Testing ALFRED Agent System (Offline Mode)...")
    print("=" * 45)
    
    try:
        # Import the agent system
        from app.agent import get_agent_executor, run_agent_query, get_agent_status
        
        # Test 1: Initialize agent system
        print("1. Initializing agent system...")
        agent = await get_agent_executor("groq")
        print("Agent system initialized successfully")
        
        # Test 2: Get system status
        print("\n2. Getting system status...")
        status = await get_agent_status()
        print(f"System status: {status['initialized']}")
        print(f"Provider: {status['provider']}")
        print(f"Tools available: {status['tools_status']['available_tools']}")
        
        # Test 3: Test planner directly
        print("\n3. Testing planner module...")
        from app.agent.planner import create_planner
        planner = await create_planner("groq")
        
        # Test with a simple query that should trigger tool usage
        test_query = "What's the current weather in New York?"
        decision = await planner.decide_action(test_query)
        print(f"Planner decision: {decision}")
        
        # Test 4: Test tool registry
        print("\n4. Testing tool registry...")
        from app.agent.tools import tools_registry
        tools = tools_registry.list_tools()
        print(f"Available tools: {tools}")
        
        # Test 5: Test tool execution (should fail gracefully)
        print("\n5. Testing tool execution...")
        try:
            from app.agent.tools import execute_tool
            result = await execute_tool("live_info", "test query")
            print(f"Tool result: {result[:50]}...")
        except Exception as e:
            print(f"Tool execution handled gracefully: {type(e).__name__}")
        
        # Test 6: Test responder
        print("\n6. Testing responder module...")
        from app.agent.responder import create_responder
        responder = await create_responder("groq")
        
        # Test direct response
        response = await responder.generate_response("Hello, how are you?")
        print(f"Responder output: {response[:50]}...")
        
        # Test 7: Test executor
        print("\n7. Testing executor module...")
        from app.agent.executor import AgentExecutor
        executor = AgentExecutor("groq")
        await executor.initialize()
        
        # Test status
        exec_status = await executor.get_status()
        print(f"Executor status: {exec_status['initialized']}")
        
        print("\n" + "=" * 45)
        print("All offline agent system tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Agent system test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("ALFRED Agent System Offline Test")
    print("=" * 32)
    
    success = await test_agent_offline()
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)