#!/usr/bin/env python3
"""
Test script for the new database abstraction layer.
"""

import asyncio
import sys
import os
from pathlib import Path
from datetime import datetime

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

async def test_database_factory():
    """Test the database factory."""
    print("Testing Database Factory...")
    
    from app.database.factory import get_database_factory, get_default_database
    
    # Test factory creation
    factory = get_database_factory()
    print(f"Database factory created")
    
    # Test getting default adapter
    db = await get_default_database()
    print(f"Default database adapter: {type(db).__name__}")
    
    # Test health check
    health = await db.health_check()
    print(f"Health check: {health['status']}")
    
    # Test available types
    available_types = factory.get_available_types()
    print(f"Available database types: {available_types}")
    
    return db

async def test_json_adapter():
    """Test the JSON adapter."""
    print("\nTesting JSON Adapter...")
    
    from app.database.json_adapter import JSONDatabaseAdapter
    from app.database.abstract_db import ConversationRecord, MessageRecord, UserProfileRecord, MessageRole
    
    # Create adapter
    adapter = JSONDatabaseAdapter(data_dir="test_data/", backup_dir="test_backups/")
    
    # Connect
    await adapter.connect()
    print("JSON adapter connected")
    
    # Test conversation operations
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
    
    # Create conversation
    conv_id = await adapter.create_conversation(conversation)
    print(f"Created conversation: {conv_id}")
    
    # Get conversation
    retrieved = await adapter.get_conversation(conv_id)
    print(f"Retrieved conversation: {retrieved.title}")
    
    # Add message
    message = MessageRecord(
        id="test_msg_1",
        role=MessageRole.USER,
        content="Hello, world!",
        timestamp=None,
        metadata={"test": True}
    )
    
    await adapter.add_message(conv_id, message)
    print("Added message to conversation")
    
    # List conversations
    conversations = await adapter.list_conversations("test_user")
    print(f"Listed conversations: {len(conversations)} found")
    
    # Test user profile
    profile = UserProfileRecord(
        user_id="test_user",
        preferences={"theme": "dark"},
        restrictions=[],
        interaction_history=[],
        embeddings_model="text-embedding-ada-002",
        last_active=None,
        data_retention_policy="keep_all"
    )
    
    await adapter.update_user_profile(profile)
    print("Updated user profile")
    
    # Health check
    health = await adapter.health_check()
    print(f"Health check: {health['status']}")
    
    # Disconnect
    await adapter.disconnect()
    print("JSON adapter disconnected")
    
    return True

async def test_sqlite_adapter():
    """Test the SQLite adapter."""
    print("\nTesting SQLite Adapter...")
    
    from app.database.sqlite_adapter import SQLiteDatabaseAdapter
    from app.database.abstract_db import ConversationRecord, MessageRole
    
    # Create adapter
    adapter = SQLiteDatabaseAdapter(db_path="test_helxai.db")
    
    # Connect
    await adapter.connect()
    print("SQLite adapter connected")
    
    # Test conversation operations
    conversation = ConversationRecord(
        id="test_sqlite_conv_1",
        user_id="test_user",
        title="SQLite Test Conversation",
        created_at=None,
        updated_at=None,
        tags=["test", "sqlite"],
        metadata={"test": True},
        messages=[],
        embeddings=None,
        summary=None
    )
    
    # Create conversation
    conv_id = await adapter.create_conversation(conversation)
    print(f"Created conversation: {conv_id}")
    
    # Get conversation
    retrieved = await adapter.get_conversation(conv_id)
    print(f"Retrieved conversation: {retrieved.title}")
    
    # List conversations
    conversations = await adapter.list_conversations("test_user")
    print(f"Listed conversations: {len(conversations)} found")
    
    # Search conversations
    search_results = await adapter.search_conversations("Test", "test_user")
    print(f"Search results: {len(search_results)} found")
    
    # Health check
    health = await adapter.health_check()
    print(f"Health check: {health['status']}")
    
    # Disconnect
    await adapter.disconnect()
    print("SQLite adapter disconnected")
    
    return True

async def test_conversation_store_integration():
    """Test the conversation store with database integration."""
    print("\nTesting Conversation Store Integration...")
    
    from app.memory.conversation_store import ConversationStore
    
    # Create store
    store = ConversationStore()
    print("Conversation store created")
    
    # Test database adapter
    db_adapter = await store.get_db_adapter()
    print(f"Database adapter: {type(db_adapter).__name__}")
    
    # Test creating conversation via database
    conv_id = await store.create_conversation_db("test_user", "Database Test Conversation", False)
    print(f"Created conversation via database: {conv_id}")
    
    # Test getting conversation via database
    conversation = await store.get_conversation_db(conv_id, "test_user")
    if conversation:
        print(f"Retrieved conversation via database: {conversation['title']}")
    
    # Test listing conversations via database
    conversations = await store.list_conversations_db("test_user")
    print(f"Listed conversations via database: {len(conversations)} found")
    
    # Test adding message via database
    result = await store.add_message_db(conv_id, "test_user", "user", "Hello from database!")
    print(f"Added message via database: {result}")
    
    return True

async def cleanup_test_files():
    """Clean up test files."""
    print("\nCleaning up test files...")
    
    import shutil
    
    test_files = [
        "test_data/",
        "test_backups/",
        "test_helxai.db",
        "test_helxai.db-shm",
        "test_helxai.db-wal"
    ]
    
    for test_file in test_files:
        path = Path(test_file)
        if path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            print(f"Removed {test_file}")
    
    print("Cleanup complete")

async def main():
    """Main test function."""
    print("HelxAI Database Abstraction Layer Test")
    print("=" * 50)
    
    try:
        # Test database factory
        await test_database_factory()
        
        # Test JSON adapter
        await test_json_adapter()
        
        # Test SQLite adapter
        await test_sqlite_adapter()
        
        # Test conversation store integration
        await test_conversation_store_integration()
        
        # Clean up
        await cleanup_test_files()
        
        print("\n" + "=" * 50)
        print("✅ All tests passed successfully!")
        print("Database abstraction layer is working correctly.")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)