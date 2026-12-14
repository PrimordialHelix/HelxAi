#!/usr/bin/env python3
"""
Simple test script for database functionality.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

async def test_basic_functionality():
    """Test basic database functionality."""
    print("Testing basic database functionality...")
    
    try:
        # Test database factory
        from app.database.factory import get_database_factory
        
        factory = get_database_factory()
        print("Database factory created")
        
        # Test getting default adapter
        from app.database.factory import get_default_database
        db = await get_default_database()
        print(f"Default database adapter: {type(db).__name__}")
        
        # Test health check
        health = await db.health_check()
        print(f"Health check: {health['status']}")
        
        # Test JSON adapter directly
        from app.database.json_adapter import JSONDatabaseAdapter
        from app.database.abstract_db import ConversationRecord, MessageRecord, MessageRole
        from datetime import datetime
        
        adapter = JSONDatabaseAdapter(data_dir="test_data/", backup_dir="test_backups/")
        await adapter.connect()
        print("JSON adapter connected")
        
        # Test creating conversation
        conversation = ConversationRecord(
            id="test_conv_1",
            user_id="test_user",
            title="Test Conversation",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            tags=["test"],
            metadata={"test": True},
            messages=[],
            embeddings=None,
            summary=None
        )
        
        conv_id = await adapter.create_conversation(conversation)
        print(f"Created conversation: {conv_id}")
        
        # Test getting conversation
        retrieved = await adapter.get_conversation(conv_id)
        print(f"Retrieved conversation: {retrieved.title}")
        
        # Test adding message
        message = MessageRecord(
            id="test_msg_1",
            role=MessageRole.USER,
            content="Hello, world!",
            timestamp=datetime.now(),
            metadata={"test": True}
        )
        
        await adapter.add_message(conv_id, message)
        print("Added message to conversation")
        
        # Test listing conversations
        conversations = await adapter.list_conversations("test_user")
        print(f"Listed conversations: {len(conversations)} found")
        
        # Test search
        search_results = await adapter.search_conversations("Test", "test_user")
        print(f"Search results: {len(search_results)} found")
        
        # Disconnect
        await adapter.disconnect()
        print("JSON adapter disconnected")
        
        print("\nAll basic tests passed!")
        return True
        
    except Exception as e:
        print(f"\n[ERR] Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("HelxAI Database Basic Test")
    print("=" * 30)
    
    success = await test_basic_functionality()
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)