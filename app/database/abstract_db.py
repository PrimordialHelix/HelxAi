#!/usr/bin/env python3
"""
Database abstraction layer for HelxAI.

This module defines the abstract base classes and interfaces for database operations,
enabling support for multiple database backends while maintaining a consistent API.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any, Literal, Union
from datetime import datetime
from dataclasses import dataclass
from enum import Enum

# Type definitions
DatabaseType = Literal["json", "sqlite", "postgresql", "mongodb", "redis", "chromadb"]
StorageMode = Literal["file", "memory", "hybrid"]
MigrationStrategy = Literal["online", "offline", "incremental"]


class MessageRole(Enum):
    """Message roles in conversations."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


@dataclass
class MessageRecord:
    """Represents a single message in a conversation."""
    id: str
    role: MessageRole
    content: str
    timestamp: datetime
    metadata: Dict[str, Any] = None


@dataclass
class ConversationRecord:
    """Represents a conversation with enhanced metadata."""
    id: str
    user_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    tags: List[str] = None
    metadata: Dict[str, Any] = None
    messages: List[MessageRecord] = None
    embeddings: Optional[List[float]] = None  # For semantic search
    summary: Optional[str] = None


@dataclass
class RestrictionRecord:
    """Represents a user restriction."""
    id: str
    user_id: str
    restriction_type: str
    restriction_value: str
    created_at: datetime
    active: bool = True


@dataclass
class InteractionRecord:
    """Represents a user interaction."""
    id: str
    user_id: str
    interaction_type: str
    timestamp: datetime
    details: Dict[str, Any]


@dataclass
class UserProfileRecord:
    """Enhanced user profile with comprehensive data."""
    user_id: str
    preferences: Dict[str, Any]
    restrictions: List[RestrictionRecord]
    interaction_history: List[InteractionRecord]
    embeddings_model: str = "text-embedding-ada-002"
    last_active: datetime = None
    data_retention_policy: str = "keep_all"


@dataclass
class MigrationRecord:
    """Tracks database migration progress."""
    migration_id: str
    source_type: DatabaseType
    target_type: DatabaseType
    started_at: datetime
    completed_at: Optional[datetime] = None
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    progress: float = 0.0
    error_message: Optional[str] = None


@dataclass
class SearchResult:
    """Represents a search result."""
    conversation_id: str
    score: float
    snippet: str
    metadata: Dict[str, Any]


class DatabaseInterface(ABC):
    """
    Abstract base class for database operations.
    
    All database adapters must implement this interface to ensure consistency
    across different database backends.
    """
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the database."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close database connection."""
        pass
    
    @abstractmethod
    async def create_conversation(self, conversation: ConversationRecord) -> str:
        """Create a new conversation and return its ID."""
        pass
    
    @abstractmethod
    async def get_conversation(self, conversation_id: str) -> Optional[ConversationRecord]:
        """Retrieve a conversation by ID."""
        pass
    
    @abstractmethod
    async def update_conversation(self, conversation: ConversationRecord) -> bool:
        """Update an existing conversation."""
        pass
    
    @abstractmethod
    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation by ID."""
        pass
    
    @abstractmethod
    async def list_conversations(self, user_id: str, limit: int = 50, offset: int = 0) -> List[ConversationRecord]:
        """List conversations for a user with pagination."""
        pass
    
    @abstractmethod
    async def search_conversations(self, query: str, user_id: str, limit: int = 10) -> List[ConversationRecord]:
        """Search conversations using text search."""
        pass
    
    @abstractmethod
    async def semantic_search(self, query: str, user_id: str, limit: int = 10) -> List[ConversationRecord]:
        """Search conversations using semantic similarity."""
        pass
    
    @abstractmethod
    async def add_message(self, conversation_id: str, message: MessageRecord) -> bool:
        """Add a message to a conversation."""
        pass
    
    @abstractmethod
    async def get_user_profile(self, user_id: str) -> Optional[UserProfileRecord]:
        """Get user profile by ID."""
        pass
    
    @abstractmethod
    async def update_user_profile(self, profile: UserProfileRecord) -> bool:
        """Update user profile."""
        pass
    
    @abstractmethod
    async def get_restrictions(self, user_id: str) -> List[RestrictionRecord]:
        """Get user restrictions."""
        pass
    
    @abstractmethod
    async def add_restriction(self, restriction: RestrictionRecord) -> bool:
        """Add a new restriction."""
        pass
    
    @abstractmethod
    async def remove_restriction(self, restriction_id: str) -> bool:
        """Remove a restriction."""
        pass
    
    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        """Perform database health check."""
        pass


class VectorDatabaseInterface(ABC):
    """
    Abstract base class for vector database operations.
    
    Used for semantic search and embedding storage.
    """
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the vector database."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close vector database connection."""
        pass
    
    @abstractmethod
    async def add_embeddings(self, conversation_id: str, embeddings: List[float]) -> bool:
        """Add conversation embeddings to the vector database."""
        pass
    
    @abstractmethod
    async def query_similar(self, query_embeddings: List[float], limit: int = 10) -> List[SearchResult]:
        """Query similar conversations based on embeddings."""
        pass
    
    @abstractmethod
    async def delete_embeddings(self, conversation_id: str) -> bool:
        """Delete embeddings for a conversation."""
        pass
    
    @abstractmethod
    async def update_embeddings(self, conversation_id: str, embeddings: List[float]) -> bool:
        """Update embeddings for a conversation."""
        pass
    
    @abstractmethod
    async def get_embeddings(self, conversation_id: str) -> Optional[List[float]]:
        """Get embeddings for a conversation."""
        pass


class CacheInterface(ABC):
    """
    Abstract base class for caching operations.
    
    Provides caching layer for frequently accessed data.
    """
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the cache."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close cache connection."""
        pass
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: int = 3600) -> bool:
        """Set value in cache with optional TTL."""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        pass
    
    @abstractmethod
    async def invalidate_pattern(self, pattern: str) -> bool:
        """Invalidate cache keys matching pattern."""
        pass
    
    @abstractmethod
    async def clear(self) -> bool:
        """Clear all cache entries."""
        pass


class MigrationInterface(ABC):
    """
    Abstract base class for database migration operations.
    """
    
    @abstractmethod
    async def plan_migration(self, source_config: Dict[str, Any], target_config: Dict[str, Any]) -> MigrationRecord:
        """Plan a database migration."""
        pass
    
    @abstractmethod
    async def execute_migration(self, migration: MigrationRecord) -> bool:
        """Execute a planned migration."""
        pass
    
    @abstractmethod
    async def validate_migration(self, migration: MigrationRecord) -> bool:
        """Validate migration results."""
        pass
    
    @abstractmethod
    async def rollback_migration(self, migration_id: str) -> bool:
        """Rollback a failed migration."""
        pass
    
    @abstractmethod
    async def get_migration_status(self, migration_id: str) -> MigrationRecord:
        """Get migration status."""
        pass


class TransferInterface(ABC):
    """
    Abstract base class for data transfer operations.
    """
    
    @abstractmethod
    async def backup(self, backup_path: str, compression: bool = True, encryption: bool = False) -> bool:
        """Create a backup of the database."""
        pass
    
    @abstractmethod
    async def restore(self, backup_path: str, validation: bool = True) -> bool:
        """Restore database from backup."""
        pass
    
    @abstractmethod
    async def sync(self, target_db: DatabaseInterface) -> bool:
        """Synchronize with another database."""
        pass
    
    @abstractmethod
    async def export_data(self, export_path: str, format: str = "json") -> bool:
        """Export data to file."""
        pass
    
    @abstractmethod
    async def import_data(self, import_path: str, format: str = "json") -> bool:
        """Import data from file."""
        pass


class DatabaseHealth:
    """Database health status and metrics."""
    
    def __init__(self):
        self.status: str = "unknown"
        self.response_time: float = 0.0
        self.connection_count: int = 0
        self.error_count: int = 0
        self.last_check: datetime = None
        self.details: Dict[str, Any] = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert health status to dictionary."""
        return {
            "status": self.status,
            "response_time": self.response_time,
            "connection_count": self.connection_count,
            "error_count": self.error_count,
            "last_check": self.last_check.isoformat() if self.last_check else None,
            "details": self.details
        }


class DatabaseError(Exception):
    """Base exception for database operations."""
    pass


class ConnectionError(DatabaseError):
    """Raised when database connection fails."""
    pass


class QueryError(DatabaseError):
    """Raised when database query fails."""
    pass


class MigrationError(DatabaseError):
    """Raised when database migration fails."""
    pass


class ValidationError(DatabaseError):
    """Raised when data validation fails."""
    pass


# Utility functions for database operations
def generate_id() -> str:
    """Generate a unique ID for database records."""
    import uuid
    return str(uuid.uuid4())


def validate_conversation(conversation: ConversationRecord) -> bool:
    """Validate conversation data."""
    if not conversation.id:
        raise ValidationError("Conversation ID is required")
    if not conversation.user_id:
        raise ValidationError("User ID is required")
    if not conversation.title:
        raise ValidationError("Conversation title is required")
    if not conversation.created_at:
        raise ValidationError("Created timestamp is required")
    return True


def validate_user_profile(profile: UserProfileRecord) -> bool:
    """Validate user profile data."""
    if not profile.user_id:
        raise ValidationError("User ID is required")
    if not profile.preferences:
        raise ValidationError("User preferences are required")
    return True


def sanitize_query(query: str) -> str:
    """Sanitize search query to prevent injection attacks."""
    # Remove potentially dangerous characters
    dangerous_chars = ["'", '"', ";", "--", "/*", "*/", "xp_", "sp_"]
    for char in dangerous_chars:
        query = query.replace(char, "")
    return query.strip()


def format_timestamp(timestamp: datetime) -> str:
    """Format timestamp for database storage."""
    return timestamp.isoformat()


def parse_timestamp(timestamp_str: str) -> datetime:
    """Parse timestamp from database storage."""
    try:
        # Try ISO format first
        return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
    except ValueError:
        # Fallback to basic parsing
        import re
        # Remove timezone info if present for basic parsing
        timestamp_str = re.sub(r'[+-]\d{2}:\d{2}$', '', timestamp_str)
        try:
            return datetime.strptime(timestamp_str, '%Y-%m-%dT%H:%M:%S.%f')
        except ValueError:
            return datetime.strptime(timestamp_str, '%Y-%m-%dT%H:%M:%S')
