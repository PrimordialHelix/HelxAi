#!/usr/bin/env python3
"""
Quick test script for database functionality.
"""

import sys
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

def test_imports():
    """Test that we can import the database modules."""
    print("Testing imports...")
    
    try:
        from app.database.factory import get_database_factory
        print("Database factory imported")
        
        from app.database.json_adapter import JSONDatabaseAdapter
        print("JSON adapter imported")
        
        from app.database.abstract_db import ConversationRecord, MessageRecord, MessageRole
        print("Abstract database classes imported")
        
        from datetime import datetime
        print("Datetime imported")
        
        print("\nAll imports successful!")
        return True
        
    except Exception as e:
        print(f"\n[ERR] Import failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_basic_creation():
    """Test basic object creation."""
    print("\nTesting basic object creation...")
    
    try:
        from app.database.abstract_db import ConversationRecord, MessageRecord, MessageRole
        from datetime import datetime
        
        # Test creating a conversation record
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
        print("Conversation record created")
        
        # Test creating a message record
        message = MessageRecord(
            id="test_msg_1",
            role=MessageRole.USER,
            content="Hello, world!",
            timestamp=datetime.now(),
            metadata={"test": True}
        )
        print("Message record created")
        
        print("\nBasic object creation successful!")
        return True
        
    except Exception as e:
        print(f"\n[ERR] Object creation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main test function."""
    print("HelxAI Database Quick Test")
    print("=" * 25)
    
    success = True
    success &= test_imports()
    success &= test_basic_creation()
    
    if success:
        print("\nAll quick tests passed!")
    else:
        print("\nSome tests failed!")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)