#!/usr/bin/env python3
"""
JSON file storage adapter for HelxAI.

This adapter provides backward compatibility with the existing JSON-based storage
system while implementing the new database interface.
"""

import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime
import uuid
import logging

from .abstract_db import (
    DatabaseInterface, ConversationRecord, MessageRecord, UserProfileRecord,
    RestrictionRecord, InteractionRecord, SearchResult, DatabaseError,
    ConnectionError, QueryError, ValidationError, generate_id,
    validate_conversation, validate_user_profile, sanitize_query,
    format_timestamp, parse_timestamp, MessageRole
)

logger = logging.getLogger(__name__)


class JSONDatabaseAdapter(DatabaseInterface):
    """
    JSON file-based database adapter.
    
    Provides backward compatibility with existing JSON storage while implementing
    the new database interface for seamless migration.
    """
    
    def __init__(self, data_dir: str = "data/", backup_dir: str = "backups/", **kwargs):
        """
        Initialize JSON database adapter.
        
        Args:
            data_dir: Directory to store JSON files
            backup_dir: Directory for backup files
            **kwargs: Additional configuration parameters (ignored for JSON adapter)
        """
        self.data_dir = Path(data_dir)
        self.backup_dir = Path(backup_dir)
        self.conversations_file = self.data_dir / "conversations.json"
        self.user_profiles_file = self.data_dir / "user_profiles.json"
        self.restrictions_file = self.data_dir / "restrictions.json"
        self.interactions_file = self.data_dir / "interactions.json"
        
        # In-memory cache for performance
        self._conversations_cache: Dict[str, ConversationRecord] = {}
        self._user_profiles_cache: Dict[str, UserProfileRecord] = {}
        self._restrictions_cache: Dict[str, List[RestrictionRecord]] = {}
        self._interactions_cache: Dict[str, List[InteractionRecord]] = {}
        
        self._connected = False
        self._lock = asyncio.Lock()
    
    async def connect(self) -> bool:
        """Establish connection to JSON storage."""
        try:
            # Create directories if they don't exist
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            
            # Initialize files if they don't exist
            await self._initialize_files()
            
            # Load data into cache
            await self._load_data()
            
            self._connected = True
            logger.info(f"Connected to JSON database at {self.data_dir}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to JSON database: {e}")
            raise ConnectionError(f"Failed to connect to JSON database: {e}")
    
    async def disconnect(self) -> None:
        """Close JSON database connection."""
        try:
            # Save cache to files before disconnecting
            await self._save_data()
            self._connected = False
            logger.info("Disconnected from JSON database")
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
            
            # Add to cache
            async with self._lock:
                self._conversations_cache[conversation.id] = conversation
                
                # Save to file
                await self._save_conversations()
            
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
                # Check cache first
                if conversation_id in self._conversations_cache:
                    return self._conversations_cache[conversation_id]
                
                # Load from file if not in cache
                await self._load_conversations()
                return self._conversations_cache.get(conversation_id)
                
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
            
            async with self._lock:
                self._conversations_cache[conversation.id] = conversation
                await self._save_conversations()
            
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
                if conversation_id in self._conversations_cache:
                    del self._conversations_cache[conversation_id]
                    await self._save_conversations()
                    logger.debug(f"Deleted conversation: {conversation_id}")
                    return True
                return False
                
        except Exception as e:
            logger.error(f"Error deleting conversation {conversation_id}: {e}")
            raise QueryError(f"Failed to delete conversation: {e}")
    
    async def list_conversations(self, user_id: str, limit: int = 50, offset: int = 0) -> List[ConversationRecord]:
        """List conversations for a user with pagination."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                # Load conversations if not in cache
                if not self._conversations_cache:
                    await self._load_conversations()
                
                # Filter by user_id
                user_conversations = [
                    conv for conv in self._conversations_cache.values()
                    if conv.user_id == user_id
                ]
                
                # Sort by updated_at descending
                user_conversations.sort(key=lambda x: x.updated_at, reverse=True)
                
                # Apply pagination
                start_idx = offset
                end_idx = offset + limit
                return user_conversations[start_idx:end_idx]
                
        except Exception as e:
            logger.error(f"Error listing conversations for user {user_id}: {e}")
            raise QueryError(f"Failed to list conversations: {e}")
    
    async def search_conversations(self, query: str, user_id: str, limit: int = 10) -> List[ConversationRecord]:
        """Search conversations using text search."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            sanitized_query = sanitize_query(query.lower())
            
            async with self._lock:
                if not self._conversations_cache:
                    await self._load_conversations()
                
                # Simple text search in titles and message content
                results = []
                for conversation in self._conversations_cache.values():
                    if conversation.user_id != user_id:
                        continue
                    
                    # Check title
                    if sanitized_query in conversation.title.lower():
                        results.append(conversation)
                        continue
                    
                    # Check message content
                    if conversation.messages:
                        for message in conversation.messages:
                            if sanitized_query in message.content.lower():
                                results.append(conversation)
                                break
                
                # Sort by relevance (simple implementation)
                results.sort(key=lambda x: x.updated_at, reverse=True)
                return results[:limit]
                
        except Exception as e:
            logger.error(f"Error searching conversations: {e}")
            raise QueryError(f"Failed to search conversations: {e}")
    
    async def semantic_search(self, query: str, user_id: str, limit: int = 10) -> List[ConversationRecord]:
        """Search conversations using semantic similarity (placeholder)."""
        # JSON adapter doesn't support semantic search
        # This would require vector database integration
        logger.warning("Semantic search not supported in JSON adapter")
        return []
    
    async def add_message(self, conversation_id: str, message: MessageRecord) -> bool:
        """Add a message to a conversation."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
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
                if user_id in self._user_profiles_cache:
                    return self._user_profiles_cache[user_id]
                
                await self._load_user_profiles()
                return self._user_profiles_cache.get(user_id)
                
        except Exception as e:
            logger.error(f"Error getting user profile for {user_id}: {e}")
            raise QueryError(f"Failed to get user profile: {e}")
    
    async def update_user_profile(self, profile: UserProfileRecord) -> bool:
        """Update user profile."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            validate_user_profile(profile)
            
            async with self._lock:
                self._user_profiles_cache[profile.user_id] = profile
                await self._save_user_profiles()
            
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
                if user_id in self._restrictions_cache:
                    return self._restrictions_cache[user_id]
                
                await self._load_restrictions()
                return self._restrictions_cache.get(user_id, [])
                
        except Exception as e:
            logger.error(f"Error getting restrictions for user {user_id}: {e}")
            raise QueryError(f"Failed to get restrictions: {e}")
    
    async def add_restriction(self, restriction: RestrictionRecord) -> bool:
        """Add a new restriction."""
        if not self._connected:
            raise ConnectionError("Database not connected")
        
        try:
            async with self._lock:
                if restriction.user_id not in self._restrictions_cache:
                    await self._load_restrictions()
                
                if restriction.user_id not in self._restrictions_cache:
                    self._restrictions_cache[restriction.user_id] = []
                
                # Generate ID if not provided
                if not restriction.id:
                    restriction.id = generate_id()
                
                # Set timestamp
                if not restriction.created_at:
                    restriction.created_at = datetime.now()
                
                self._restrictions_cache[restriction.user_id].append(restriction)
                await self._save_restrictions()
            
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
                # Find and remove restriction
                restriction_found = False
                for user_id, restrictions in self._restrictions_cache.items():
                    for i, restriction in enumerate(restrictions):
                        if restriction.id == restriction_id:
                            del restrictions[i]
                            restriction_found = True
                            break
                    if restriction_found:
                        break
                
                if restriction_found:
                    await self._save_restrictions()
                    logger.debug(f"Removed restriction: {restriction_id}")
                    return True
                return False
                
        except Exception as e:
            logger.error(f"Error removing restriction {restriction_id}: {e}")
            raise QueryError(f"Failed to remove restriction: {e}")
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform database health check."""
        try:
            health = {
                "status": "healthy" if self._connected else "disconnected",
                "storage_type": "json",
                "data_dir": str(self.data_dir),
                "file_count": len(list(self.data_dir.glob("*.json"))),
                "cache_size": {
                    "conversations": len(self._conversations_cache),
                    "user_profiles": len(self._user_profiles_cache),
                    "restrictions": sum(len(restrictions) for restrictions in self._restrictions_cache.values()),
                    "interactions": sum(len(interactions) for interactions in self._interactions_cache.values())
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
    
    # Private methods for file operations
    
    async def _initialize_files(self):
        """Initialize JSON files if they don't exist."""
        files_to_init = [
            (self.conversations_file, {}),
            (self.user_profiles_file, {}),
            (self.restrictions_file, {}),
            (self.interactions_file, {})
        ]
        
        for file_path, default_data in files_to_init:
            if not file_path.exists():
                file_path.parent.mkdir(parents=True, exist_ok=True)
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(default_data, f, indent=2, ensure_ascii=False)
    
    async def _load_data(self):
        """Load all data into cache."""
        await asyncio.gather(
            self._load_conversations(),
            self._load_user_profiles(),
            self._load_restrictions(),
            self._load_interactions()
        )
    
    async def _load_conversations(self):
        """Load conversations from file."""
        try:
            if self.conversations_file.exists():
                with open(self.conversations_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Handle both dict and list formats
                if isinstance(data, dict):
                    for conv_data in data.values():
                        # Convert timestamps
                        conv_data['created_at'] = parse_timestamp(conv_data['created_at'])
                        conv_data['updated_at'] = parse_timestamp(conv_data['updated_at'])
                        
                        # Convert messages
                        if 'messages' in conv_data and conv_data['messages']:
                            for msg_data in conv_data['messages']:
                                msg_data['timestamp'] = parse_timestamp(msg_data['timestamp'])
                                msg_data['role'] = MessageRole(msg_data['role'])
                        
                        conversation = ConversationRecord(**conv_data)
                        self._conversations_cache[conversation.id] = conversation
                elif isinstance(data, list):
                    # Handle legacy list format
                    for conv_data in data:
                        if 'id' in conv_data:
                            # Convert timestamps
                            conv_data['created_at'] = parse_timestamp(conv_data['created_at'])
                            conv_data['updated_at'] = parse_timestamp(conv_data['updated_at'])
                            
                            # Convert messages
                            if 'messages' in conv_data and conv_data['messages']:
                                for msg_data in conv_data['messages']:
                                    msg_data['timestamp'] = parse_timestamp(msg_data['timestamp'])
                                    msg_data['role'] = MessageRole(msg_data['role'])
                            
                            conversation = ConversationRecord(**conv_data)
                            self._conversations_cache[conversation.id] = conversation
                    
        except Exception as e:
            logger.error(f"Error loading conversations: {e}")
            self._conversations_cache = {}
    
    async def _load_user_profiles(self):
        """Load user profiles from file."""
        try:
            if self.user_profiles_file.exists():
                with open(self.user_profiles_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for profile_data in data.values():
                    # Convert timestamps
                    if 'last_active' in profile_data and profile_data['last_active']:
                        profile_data['last_active'] = parse_timestamp(profile_data['last_active'])
                    
                    # Convert restrictions
                    if 'restrictions' in profile_data and profile_data['restrictions']:
                        for res_data in profile_data['restrictions']:
                            res_data['created_at'] = parse_timestamp(res_data['created_at'])
                            res_data['role'] = MessageRole(res_data['role'])
                    
                    # Convert interactions
                    if 'interaction_history' in profile_data and profile_data['interaction_history']:
                        for int_data in profile_data['interaction_history']:
                            int_data['timestamp'] = parse_timestamp(int_data['timestamp'])
                    
                    profile = UserProfileRecord(**profile_data)
                    self._user_profiles_cache[profile.user_id] = profile
                    
        except Exception as e:
            logger.error(f"Error loading user profiles: {e}")
            self._user_profiles_cache = {}
    
    async def _load_restrictions(self):
        """Load restrictions from file."""
        try:
            if self.restrictions_file.exists():
                with open(self.restrictions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for user_id, restrictions_data in data.items():
                    restrictions = []
                    for res_data in restrictions_data:
                        res_data['created_at'] = parse_timestamp(res_data['created_at'])
                        restriction = RestrictionRecord(**res_data)
                        restrictions.append(restriction)
                    self._restrictions_cache[user_id] = restrictions
                    
        except Exception as e:
            logger.error(f"Error loading restrictions: {e}")
            self._restrictions_cache = {}
    
    async def _load_interactions(self):
        """Load interactions from file."""
        try:
            if self.interactions_file.exists():
                with open(self.interactions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for user_id, interactions_data in data.items():
                    interactions = []
                    for int_data in interactions_data:
                        int_data['timestamp'] = parse_timestamp(int_data['timestamp'])
                        interaction = InteractionRecord(**int_data)
                        interactions.append(interaction)
                    self._interactions_cache[user_id] = interactions
                    
        except Exception as e:
            logger.error(f"Error loading interactions: {e}")
            self._interactions_cache = {}
    
    async def _save_data(self):
        """Save all cache data to files."""
        await asyncio.gather(
            self._save_conversations(),
            self._save_user_profiles(),
            self._save_restrictions(),
            self._save_interactions()
        )
    
    async def _save_conversations(self):
        """Save conversations to file."""
        try:
            # Create backup before saving
            await self._create_backup(self.conversations_file)
            
            # Convert data for JSON serialization
            data = {}
            for conv_id, conversation in self._conversations_cache.items():
                conv_data = conversation.__dict__.copy()
                conv_data['created_at'] = format_timestamp(conversation.created_at)
                conv_data['updated_at'] = format_timestamp(conversation.updated_at)
                
                if conversation.messages:
                    for msg in conv_data['messages']:
                        msg['timestamp'] = format_timestamp(msg['timestamp'])
                        msg['role'] = msg['role'].value
                
                data[conv_id] = conv_data
            
            with open(self.conversations_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logger.error(f"Error saving conversations: {e}")
    
    async def _save_user_profiles(self):
        """Save user profiles to file."""
        try:
            await self._create_backup(self.user_profiles_file)
            
            data = {}
            for user_id, profile in self._user_profiles_cache.items():
                profile_data = profile.__dict__.copy()
                
                if profile_data['last_active']:
                    profile_data['last_active'] = format_timestamp(profile.last_active)
                
                if profile.restrictions:
                    for res in profile_data['restrictions']:
                        res['created_at'] = format_timestamp(res['created_at'])
                        res['role'] = res['role'].value
                
                if profile.interaction_history:
                    for int_data in profile_data['interaction_history']:
                        int_data['timestamp'] = format_timestamp(int_data['timestamp'])
                
                data[user_id] = profile_data
            
            with open(self.user_profiles_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logger.error(f"Error saving user profiles: {e}")
    
    async def _save_restrictions(self):
        """Save restrictions to file."""
        try:
            await self._create_backup(self.restrictions_file)
            
            data = {}
            for user_id, restrictions in self._restrictions_cache.items():
                res_data = []
                for restriction in restrictions:
                    res_dict = restriction.__dict__.copy()
                    res_dict['created_at'] = format_timestamp(restriction.created_at)
                    res_data.append(res_dict)
                data[user_id] = res_data
            
            with open(self.restrictions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logger.error(f"Error saving restrictions: {e}")
    
    async def _save_interactions(self):
        """Save interactions to file."""
        try:
            await self._create_backup(self.interactions_file)
            
            data = {}
            for user_id, interactions in self._interactions_cache.items():
                int_data = []
                for interaction in interactions:
                    int_dict = interaction.__dict__.copy()
                    int_dict['timestamp'] = format_timestamp(interaction.timestamp)
                    int_data.append(int_dict)
                data[user_id] = int_data
            
            with open(self.interactions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            logger.error(f"Error saving interactions: {e}")
    
    async def _create_backup(self, file_path: Path):
        """Create a backup of a file."""
        try:
            if file_path.exists():
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_name = f"{file_path.stem}_{timestamp}.json"
                backup_path = self.backup_dir / backup_name
                shutil.copy2(file_path, backup_path)
                
                # Keep only last 5 backups
                backups = list(self.backup_dir.glob(f"{file_path.stem}_*.json"))
                if len(backups) > 5:
                    # Sort by modification time and remove oldest
                    backups.sort(key=lambda x: x.stat().st_mtime)
                    for old_backup in backups[:-5]:
                        old_backup.unlink()
                        
        except Exception as e:
            logger.warning(f"Failed to create backup for {file_path}: {e}")