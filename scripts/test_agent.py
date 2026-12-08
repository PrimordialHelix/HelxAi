#!/usr/bin/env python3
"""
Test script for the ALFRED agent system.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

async def test_agent_system():
    """Test the complete ALFRED agent system."""
    print("Testing ALFRED Agent System...")
    print("=" * 40)
    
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
        
        # Test 3: Test direct response (no tool needed)
        print("\n3. Testing direct response...")
        query1 = "What is the capital of France?"
        response1 = await run_agent_query(query1, "groq")
        print(f"User: {query1}")
        print(f"ALFRED: {response1[:100]}...")
        print("Direct response test completed")
        
        # Test 4: Test tool usage (weather query)
        print("\n4. Testing tool usage...")
        query2 = "What's the current weather in New York?"
        response2 = await run_agent_query(query2, "groq")
        print(f"User: {query2}")
        print(f"ALFRED: {response2[:100]}...")
        print("Tool usage test completed")
        
        # Test 5: Test another tool query (news)
        print("\n5. Testing another tool query...")
        query3 = "Tell me the latest news today"
        response3 = await run_agent_query(query3, "groq")
        print(f"User: {query3}")
        print(f"ALFRED: {response3[:100]}...")
        print("News query test completed")
        
        # Test 6: Test simple calculation (no tool needed)
        print("\n6. Testing simple calculation...")
        query4 = "What is 15 multiplied by 23?"
        response4 = await run_agent_query(query4, "groq")
        print(f"User: {query4}")
        print(f"ALFRED: {response4[:100]}...")
        print("Calculation test completed")
        
        # Test 7: Get final status
        print("\n7. Getting final system status...")
        final_status = await get_agent_status()
        print(f"Total requests: {final_status['execution_stats']['total_requests']}")
        print(f"Tool usage count: {final_status['execution_stats']['tool_usage_count']}")
        print(f"Fallback count: {final_status['execution_stats']['fallback_count']}")
        print(f"Average response time: {final_status['execution_stats']['average_response_time']:.2f}s")
        
        print("\n" + "=" * 40)
        print("All agent system tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Agent system test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("ALFRED Agent System Test")
    print("=" * 25)
    
    success = await test_agent_system()
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)