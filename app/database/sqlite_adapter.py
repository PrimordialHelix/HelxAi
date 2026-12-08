#!/usr/bin/env python3
"""
SQLite database adapter for HelxAI.

This adapter provides a lightweight, single-file database solution with
better performance and ACID compliance compared to JSON storage.
"""

import asyncio
import sqlite3
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Any, Tuple
from datetime import datetime
from contextlib import asynccontextmanager

from .abstract_db import (
    DatabaseInterface, ConversationRecord, MessageRecord, UserProfileRecord,
    RestrictionRecord, InteractionRecord, SearchResult, DatabaseError,
    ConnectionError, QueryError, ValidationError, generate_id,
    validate_conversation, validate_user_profile, sanitize_query,
    format_timestamp, parse_timestamp, MessageRole
)

logger = logging.getLogger(__name__)


class SQLiteDatabaseAdapter(DatabaseInterface):
    """
    SQLite database adapter.
    
    Provides a lightweight, single-file database solution with ACID compliance
    and better performance than JSON storage.
    """
    
    def __init__(self, db_path: str = "helxai.db", enable_foreign_keys: bool = True):
        """
        Initialize SQLite database adapter.
        
        Args:
            db_path: Path to SQLite database file
            enable_foreign_keys: Enable foreign key constraints
        """
        self.db_path = Path(db_path)
        self.enable_foreign_keys = enable_foreign_keys
        self._connection = None
        self._lock = asyncio.Lock()
        self._connected = False
    
    async def connect(self) -> bool:
        """Establish connection to SQLite database."""
        try:
            # Create directory if it doesn't exist
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Connect to database
            self._connection = sqlite3.connect(
                self.db_path,
                check_same_thread=False,
                timeout=30.0
            )
            self._connection.row_factory = sqlite3.Row  # Enable dict-like access
            
            # Configure connection
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=NORMAL")
            self._connection.execute("PRAGMA cache_size=10000")
            self._connection.execute("PRAGMA temp_store=memory")
            
            if self.enable_foreign_keys:
                self._connection.execute("PRAGMA foreign_keys=ON")
            
            # Create tables
            await self._create_tables()
            
            self._connected = True
            logger.info(f"Connected to SQLite database at {self.db_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to SQLite database: {e}")
            raise ConnectionError(f"Failed to connect to SQLite database: {e}")
    
    async def disconnect(self) -> None:
        """Close SQLite database connection."""
        try:
            if self._connection:
                self._connection.close()
                self._connection = None
            self._connected = False
            logger.info("Disconnected from SQLite database")
        except Exception as e:
            logger.error(f"Error during disconnect: {e}")
    
    async def create_conversation(self, conversation: ConversationRecord) -> str:
        """Create a new conversation."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            validate_conversation(conversation)
            
            # Generate ID if not provided
            if not conversation.id:
                conversation.id = generate_id()
            
            # Set timestamps
            if not conversation.created_at:
                conversation.created_at = datetime.now()
            conversation.updated_at = datetime.now()
            
            # Serialize messages
            messages_json = json.dumps([
                {
                    'id': msg.id,
                    'role': msg.role.value,
                    'content': msg.content,
                    'timestamp': format_timestamp(msg.timestamp),
                    'metadata': msg.metadata or {}
                }
                for msg in (conversation.messages or [])
            ])
            
            # Serialize metadata
            metadata_json = json.dumps(conversation.metadata or {})
            tags_json = json.dumps(conversation.tags or [])
            embeddings_json = json.dumps(conversation.embeddings or [])
            
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    INSERT INTO conversations (
                        id, user_id, title, created_at, updated_at,
                        tags, metadata, messages, embeddings, summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    conversation.id, conversation.user_id, conversation.title,
                    format_timestamp(conversation.created_at),
                    format_timestamp(conversation.updated_at),
                    tags_json, metadata_json, messages_json,
                    embeddings_json, conversation.summary
                ))
                self._connection.commit()
            
            logger.debug(f"Created conversation: {conversation.id}")
            return conversation.id
            
        except Exception as e:
            logger.error(f"Error creating conversation: {e}")
            raise QueryError(f"Failed to create conversation: {e}")
    
    async def get_conversation(self, conversation_id: str) -> Optional[ConversationRecord]:
        """Retrieve a conversation by ID."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    SELECT * FROM conversations WHERE id = ?
                """, (conversation_id,))
                
                row = cursor.fetchone()
                if not row:
                    return None
                
                return self._row_to_conversation(row)
                
        except Exception as e:
            logger.error(f"Error getting conversation {conversation_id}: {e}")
            raise QueryError(f"Failed to get conversation: {e}")
    
    async def update_conversation(self, conversation: ConversationRecord) -> bool:
        """Update an existing conversation."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            validate_conversation(conversation)
            
            # Update timestamp
            conversation.updated_at = datetime.now()
            
            # Serialize data
            messages_json = json.dumps([
                {
                    'id': msg.id,
                    'role': msg.role.value,
                    'content': msg.content,
                    'timestamp': format_timestamp(msg.timestamp),
                    'metadata': msg.metadata or {}
                }
                for msg in (conversation.messages or [])
            ])
            
            metadata_json = json.dumps(conversation.metadata or {})
            tags_json = json.dumps(conversation.tags or [])
            embeddings_json = json.dumps(conversation.embeddings or [])
            
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    UPDATE conversations SET
                        title = ?, updated_at = ?, tags = ?, metadata = ?,
                        messages = ?, embeddings = ?, summary = ?
                    WHERE id = ?
                """, (
                    conversation.title, format_timestamp(conversation.updated_at),
                    tags_json, metadata_json, messages_json, embeddings_json,
                    conversation.summary, conversation.id
                ))
                self._connection.commit()
            
            logger.debug(f"Updated conversation: {conversation.id}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating conversation {conversation.id}: {e}")
            raise QueryError(f"Failed to update conversation: {e}")
    
    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation by ID."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
                self._connection.commit()
                
                return cursor.rowcount > 0
                
        except Exception as e:
            logger.error(f"Error deleting conversation {conversation_id}: {e}")
            raise QueryError(f"Failed to delete conversation: {e}")
    
    async def list_conversations(self, user_id: str, limit: int = 50, offset: int = 0) -> List[ConversationRecord]:
        """List conversations for a user with pagination."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    SELECT * FROM conversations 
                    WHERE user_id = ? 
                    ORDER BY updated_at DESC 
                    LIMIT ? OFFSET ?
                """, (user_id, limit, offset))
                
                rows = cursor.fetchall()
                return [self._row_to_conversation(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Error listing conversations for user {user_id}: {e}")
            raise QueryError(f"Failed to list conversations: {e}")
    
    async def search_conversations(self, query: str, user_id: str, limit: int = 10) -> List[ConversationRecord]:
        """Search conversations using text search."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            sanitized_query = sanitize_query(query)
            
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    SELECT * FROM conversations 
                    WHERE user_id = ? AND (
                        title LIKE ? OR messages LIKE ?
                    )
                    ORDER BY updated_at DESC 
                    LIMIT ?
                """, (user_id, f"%{sanitized_query}%", f"%{sanitized_query}%", limit))
                
                rows = cursor.fetchall()
                return [self._row_to_conversation(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Error searching conversations: {e}")
            raise QueryError(f"Failed to search conversations: {e}")
    
    async def semantic_search(self, query: str, user_id: str, limit: int = 10) -> List[ConversationRecord]:
        """Search conversations using semantic similarity (placeholder)."""
        # SQLite adapter doesn't support semantic search natively
        # This would require vector database integration
        logger.warning("Semantic search not supported in SQLite adapter")
        return []
    
    async def add_message(self, conversation_id: str, message: MessageRecord) -> bool:
        """Add a message to a conversation."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            # Get existing conversation
            conversation = await self.get_conversation(conversation_id)
            if not conversation:
                raise QueryError(f"Conversation {conversation_id} not found")
            
            # Generate message ID if not provided
            if not message.id:
                message.id = generate_id()
            
            # Set timestamp
            if not message.timestamp:
                message.timestamp = datetime.now()
            
            # Add message to conversation
            if not conversation.messages:
                conversation.messages = []
            conversation.messages.append(message)
            
            # Update conversation
            await self.update_conversation(conversation)
            
            return True
            
        except Exception as e:
            logger.error(f"Error adding message to conversation {conversation_id}: {e}")
            raise QueryError(f"Failed to add message: {e}")
    
    async def get_user_profile(self, user_id: str) -> Optional[UserProfileRecord]:
        """Get user profile by ID."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    SELECT * FROM user_profiles WHERE user_id = ?
                """, (user_id,))
                
                row = cursor.fetchone()
                if not row:
                    return None
                
                return self._row_to_user_profile(row)
                
        except Exception as e:
            logger.error(f"Error getting user profile for {user_id}: {e}")
            raise QueryError(f"Failed to get user profile: {e}")
    
    async def update_user_profile(self, profile: UserProfileRecord) -> bool:
        """Update user profile."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            validate_user_profile(profile)
            
            # Serialize data
            preferences_json = json.dumps(profile.preferences or {})
            restrictions_json = json.dumps([
                {
                    'id': res.id,
                    'user_id': res.user_id,
                    'restriction_type': res.restriction_type,
                    'restriction_value': res.restriction_value,
                    'created_at': format_timestamp(res.created_at),
                    'active': res.active
                }
                for res in (profile.restrictions or [])
            ])
            interactions_json = json.dumps([
                {
                    'id': int_rec.id,
                    'user_id': int_rec.user_id,
                    'interaction_type': int_rec.interaction_type,
                    'timestamp': format_timestamp(int_rec.timestamp),
                    'details': int_rec.details or {}
                }
                for int_rec in (profile.interaction_history or [])
            ])
            
            last_active_str = format_timestamp(profile.last_active) if profile.last_active else None
            
            async with self._lock:
                cursor = self._connection.cursor()
                
                # Check if profile exists
                cursor.execute("SELECT user_id FROM user_profiles WHERE user_id = ?", (profile.user_id,))
                if cursor.fetchone():
                    # Update existing profile
                    cursor.execute("""
                        UPDATE user_profiles SET
                            preferences = ?, restrictions = ?, interaction_history = ?,
                            embeddings_model = ?, last_active = ?, data_retention_policy = ?
                        WHERE user_id = ?
                    """, (
                        preferences_json, restrictions_json, interactions_json,
                        profile.embeddings_model, last_active_str, profile.data_retention_policy,
                        profile.user_id
                    ))
                else:
                    # Insert new profile
                    cursor.execute("""
                        INSERT INTO user_profiles (
                            user_id, preferences, restrictions, interaction_history,
                            embeddings_model, last_active, data_retention_policy
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        profile.user_id, preferences_json, restrictions_json, interactions_json,
                        profile.embeddings_model, last_active_str, profile.data_retention_policy
                    ))
                
                self._connection.commit()
            
            logger.debug(f"Updated user profile: {profile.user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating user profile {profile.user_id}: {e}")
            raise QueryError(f"Failed to update user profile: {e}")
    
    async def get_restrictions(self, user_id: str) -> List[RestrictionRecord]:
        """Get user restrictions."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    SELECT * FROM restrictions WHERE user_id = ? AND active = 1
                """, (user_id,))
                
                rows = cursor.fetchall()
                return [self._row_to_restriction(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Error getting restrictions for user {user_id}: {e}")
            raise QueryError(f"Failed to get restrictions: {e}")
    
    async def add_restriction(self, restriction: RestrictionRecord) -> bool:
        """Add a new restriction."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            # Generate ID if not provided
            if not restriction.id:
                restriction.id = generate_id()
            
            # Set timestamp
            if not restriction.created_at:
                restriction.created_at = datetime.now()
            
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("""
                    INSERT INTO restrictions (
                        id, user_id, restriction_type, restriction_value,
                        created_at, active
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    restriction.id, restriction.user_id, restriction.restriction_type,
                    restriction.restriction_value, format_timestamp(restriction.created_at),
                    restriction.active
                ))
                self._connection.commit()
            
            logger.debug(f"Added restriction: {restriction.id}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding restriction: {e}")
            raise QueryError(f"Failed to add restriction: {e}")
    
    async def remove_restriction(self, restriction_id: str) -> bool:
        """Remove a restriction."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                cursor.execute("UPDATE restrictions SET active = 0 WHERE id = ?", (restriction_id,))
                self._connection.commit()
                
                return cursor.rowcount > 0
                
        except Exception as e:
            logger.error(f"Error removing restriction {restriction_id}: {e}")
            raise QueryError(f"Failed to remove restriction: {e}")
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform database health check."""
        try:
            async with self._lock:
                cursor = self._connection.cursor()
                
                # Get basic stats
                cursor.execute("SELECT COUNT(*) FROM conversations")
                conversation_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM user_profiles")
                user_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM restrictions WHERE active = 1")
                restriction_count = cursor.fetchone()[0]
                
                # Get database file size
                file_size = self.db_path.stat().st_size if self.db_path.exists() else 0
                
                health = {
                    "status": "healthy" if self._connected else "disconnected",
                    "storage_type": "sqlite",
                    "db_path": str(self.db_path),
                    "file_size": file_size,
                    "stats": {
                        "conversations": conversation_count,
                        "users": user_count,
                        "active_restrictions": restriction_count
                    },
                    "last_check": datetime.now().isoformat()
                }
                return health
                
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "status": "error",
                "error": str(e),
                "last_check": datetime.now().isoformat()
            }
    
    # Private methods
    
    async def _create_tables(self):
        """Create database tables."""
        try:
            cursor = self._connection.cursor()
            
            # Create conversations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    tags TEXT DEFAULT '[]',
                    metadata TEXT DEFAULT '{}',
                    messages TEXT DEFAULT '[]',
                    embeddings TEXT DEFAULT '[]',
                    summary TEXT,
                    FOREIGN KEY (user_id) REFERENCES user_profiles (user_id)
                )
            """)
            
            # Create user_profiles table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id TEXT PRIMARY KEY,
                    preferences TEXT NOT NULL DEFAULT '{}',
                    restrictions TEXT DEFAULT '[]',
                    interaction_history TEXT DEFAULT '[]',
                    embeddings_model TEXT DEFAULT 'text-embedding-ada-002',
                    last_active TEXT,
                    data_retention_policy TEXT DEFAULT 'keep_all'
                )
            """)
            
            # Create restrictions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS restrictions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    restriction_type TEXT NOT NULL,
                    restriction_value TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    active INTEGER DEFAULT 1,
                    FOREIGN KEY (user_id) REFERENCES user_profiles (user_id)
                )
            """)
            
            # Create indexes for performance
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_updated_at ON conversations(updated_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_restrictions_user_id ON restrictions(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_restrictions_active ON restrictions(active)")
            
            self._connection.commit()
            logger.info("SQLite tables created successfully")
            
        except Exception as e:
            logger.error(f"Error creating tables: {e}")
            raise QueryError(f"Failed to create tables: {e}")
    
    def _row_to_conversation(self, row) -> ConversationRecord:
        """Convert SQLite row to ConversationRecord."""
        messages = []
        if row['messages']:
            for msg_data in json.loads(row['messages']):
                messages.append(MessageRecord(
                    id=msg_data['id'],
                    role=MessageRole(msg_data['role']),
                    content=msg_data['content'],
                    timestamp=parse_timestamp(msg_data['timestamp']),
                    metadata=msg_data.get('metadata', {})
                ))
        
        return ConversationRecord(
            id=row['id'],
            user_id=row['user_id'],
            title=row['title'],
            created_at=parse_timestamp(row['created_at']),
            updated_at=parse_timestamp(row['updated_at']),
            tags=json.loads(row['tags'] or '[]'),
            metadata=json.loads(row['metadata'] or '{}'),
            messages=messages,
            embeddings=json.loads(row['embeddings'] or '[]'),
            summary=row['summary']
        )
    
    def _row_to_user_profile(self, row) -> UserProfileRecord:
        """Convert SQLite row to UserProfileRecord."""
        restrictions = []
        if row['restrictions']:
            for res_data in json.loads(row['restrictions']):
                restrictions.append(RestrictionRecord(
                    id=res_data['id'],
                    user_id=res_data['user_id'],
                    restriction_type=res_data['restriction_type'],
                    restriction_value=res_data['restriction_value'],
                    created_at=parse_timestamp(res_data['created_at']),
                    active=res_data['active']
                ))
        
        interactions = []
        if row['interaction_history']:
            for int_data in json.loads(row['interaction_history']):
                interactions.append(InteractionRecord(
                    id=int_data['id'],
                    user_id=int_data['user_id'],
                    interaction_type=int_data['interaction_type'],
                    timestamp=parse_timestamp(int_data['timestamp']),
                    details=int_data.get('details', {})
                ))
        
        return UserProfileRecord(
            user_id=row['user_id'],
            preferences=json.loads(row['preferences'] or '{}'),
            restrictions=restrictions,
            interaction_history=interactions,
            embeddings_model=row['embeddings_model'],
            last_active=parse_timestamp(row['last_active']) if row['last_active'] else None,
            data_retention_policy=row['data_retention_policy']
        )
    
    def _row_to_restriction(self, row) -> RestrictionRecord:
        """Convert SQLite row to RestrictionRecord."""
        return RestrictionRecord(
            id=row['id'],
            user_id=row['user_id'],
            restriction_type=row['restriction_type'],
            restriction_value=row['restriction_value'],
            created_at=parse_timestamp(row['created_at']),
            active=bool(row['active'])
        )