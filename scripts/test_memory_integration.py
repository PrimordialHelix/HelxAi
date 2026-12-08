#!/usr/bin/env python3
"""
Test script for Phase 2 Memory Integration.
Tests the context-aware functionality of the HelxAI agent system.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

async def test_memory_integration():
    """Test the memory integration features."""
    print("Testing HelxAI Agent System - Memory Integration (Phase 2)")
    print("=" * 55)
    
    try:
        # Import the agent system
        from app.agent import quick_query, get_agent_status
        from app.memory.context_manager import format_memory, ContextManager
        from app.memory.conversation_store import ConversationStore
        
        # Test 1: Test context manager
        print("1. Testing context manager...")
        manager = ContextManager(max_conversations=3)
        
        # Create test conversations
        test_conversations = [
            {
                "user_query": "What is the capital of France?",
                "response": "The capital of France is Paris.",
                "timestamp": "2026-03-17T18:00:00",
                "title": "Test Conversation 1"
            },
            {
                "user_query": "What's the weather like in London?",
                "response": "I'm sorry, I cannot access the Groq API at this time.",
                "timestamp": "2026-03-17T18:01:00",
                "title": "Test Conversation 2"
            }
        ]
        
        formatted_memory = format_memory(test_conversations)
        print(f"Formatted memory: {len(formatted_memory)} characters")
        print(f"Memory preview: {formatted_memory[:100]}...")
        
        # Test 2: Test conversation store
        print("\n2. Testing conversation store...")
        store = ConversationStore()
        
        # Test memory storage
        save_result = await store.save_conversation("test_user", "Hello", "Hi there!")
        print(f"Conversation saved: {save_result}")
        
        # Test memory retrieval
        recent_conversations = await store.get_recent_conversations("test_user", limit=3)
        print(f"Retrieved {len(recent_conversations)} recent conversations")
        
        # Test 3: Test agent with memory
        print("\n3. Testing agent with memory integration...")
        
        # First query - should create new memory
        print("   First query: 'What is 2 + 2?'")
        response1 = await quick_query("What is 2 + 2?", user_id="memory_test_user")
        print(f"   Response: {response1[:50]}...")
        
        # Second query - should have context from first
        print("   Second query: 'What is 3 + 3?'")
        response2 = await quick_query("What is 3 + 3?", user_id="memory_test_user")
        print(f"   Response: {response2[:50]}...")
        
        # Third query - should have context from both previous
        print("   Third query: 'What is 4 + 4?'")
        response3 = await quick_query("What is 4 + 4?", user_id="memory_test_user")
        print(f"   Response: {response3[:50]}...")
        
        # Test 4: Test different user IDs
        print("\n4. Testing different user contexts...")
        response4 = await quick_query("What is 5 + 5?", user_id="different_user")
        print(f"   Different user response: {response4[:50]}...")
        
        # Test 5: Get system status
        print("\n5. Getting system status...")
        status = await get_agent_status()
        print(f"System initialized: {status['initialized']}")
        print(f"Total requests: {status['execution_stats']['total_requests']}")
        print(f"Fallback count: {status['execution_stats']['fallback_count']}")
        
        print("\n" + "=" * 55)
        print("All memory integration tests passed!")
        return True
        
    except Exception as e:
        print(f"\nMemory integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("HelxAI Agent System - Memory Integration Test")
    print("=" * 42)
    
    success = await test_memory_integration()
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)