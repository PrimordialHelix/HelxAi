#!/usr/bin/env python3
"""Database factory for HelxAI."""

import asyncio
import importlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .abstract_db import DatabaseError, DatabaseInterface, DatabaseType

logger = logging.getLogger(__name__)


class DatabaseFactory:
    """Creates and caches database adapters from configuration."""

    def __init__(self, config_path: str = "config/database_config.json"):
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = {}
        self.adapters: Dict[str, DatabaseInterface] = {}
        self._lock = asyncio.Lock()
        self._load_config()
    
    def _load_config(self):
        """Load database configuration from file."""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                logger.info(f"Loaded database configuration from {self.config_path}")
            else:
                logger.warning(f"Database configuration file not found: {self.config_path}")
                self._create_default_config()
        except Exception as e:
            logger.error(f"Failed to load database configuration: {e}")
            self._create_default_config()
    
    def _create_default_config(self):
        """Create default database configuration."""
        self.config = {
            "database": {
                "default_type": "json",
                "types": {
                    "json": {
                        "adapter": "helxai.storage.database.json_adapter.JSONDatabaseAdapter",
                        "config": {
                            "data_dir": "data/",
                            "backup_dir": "backups/"
                        }
                    },
                    "sqlite": {
                        "adapter": "helxai.storage.database.sqlite_adapter.SQLiteDatabaseAdapter",
                        "config": {
                            "db_path": "helxai.db"
                        }
                    }
                }
            }
        }
        logger.info("Using default database configuration")
    
    async def get_adapter(self, db_type: Optional[DatabaseType] = None) -> DatabaseInterface:
        """Get or create a database adapter."""
        if db_type is None:
            db_type = self.config.get("database", {}).get("default_type", "json")

        if db_type in self.adapters:
            return self.adapters[db_type]

        async with self._lock:
            if db_type in self.adapters:
                return self.adapters[db_type]

            adapter = await self._create_adapter(db_type)
            self.adapters[db_type] = adapter
            logger.info(f"Created database adapter: {db_type}")
            return adapter

    async def _create_adapter(self, db_type: DatabaseType) -> DatabaseInterface:
        """Create a new database adapter instance."""
        try:
            db_config = self.config.get("database", {}).get("types", {}).get(db_type)
            if not db_config:
                raise DatabaseError(f"Database type '{db_type}' not configured")

            adapter_path = db_config["adapter"]
            module_path, class_name = adapter_path.rsplit(".", 1)
            module = importlib.import_module(module_path)
            adapter_class = getattr(module, class_name)

            adapter_config = db_config.get("config", {})
            adapter = adapter_class(**adapter_config)
            await adapter.connect()
            return adapter
            
        except Exception as e:
            logger.error(f"Failed to create database adapter {db_type}: {e}")
            raise DatabaseError(f"Failed to create database adapter {db_type}: {e}")
    
    async def get_default_adapter(self) -> DatabaseInterface:
        """Get the default database adapter."""
        default_type = self.config.get("database", {}).get("default_type", "json")
        return await self.get_adapter(default_type)
    
    async def migrate_database(self, source_type: DatabaseType, target_type: DatabaseType) -> bool:
        """Migrate data from source_type to target_type."""
        try:
            source_adapter = await self.get_adapter(source_type)
            target_adapter = await self.get_adapter(target_type)
            logger.info(f"Starting migration from {source_type} to {target_type}")

            # Adapters do not expose a user list, so check the known user IDs.
            users = ['user', 'primordialhelx', 'default', 'system', '']
            migrated_count = 0

            for user_id in users:
                profile = await source_adapter.get_user_profile(user_id)
                if profile:
                    await target_adapter.update_user_profile(profile)
                    migrated_count += 1

            for user_id in users:
                convs = await source_adapter.list_conversations(user_id)
                for conv in convs:
                    await target_adapter.update_conversation(conv)
                    migrated_count += 1

            for user_id in users:
                restrictions = await source_adapter.get_restrictions(user_id)
                for r in restrictions:
                    await target_adapter.add_restriction(r)
                    migrated_count += 1
            
            logger.info(f"Migration from {source_type} to {target_type} completed ({migrated_count} records)")
            return True
            
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            return False
    
    async def health_check_all(self) -> Dict[str, Any]:
        """Perform health check on all database adapters."""
        health_status = {}
        
        for db_type in self.config.get("database", {}).get("types", {}):
            try:
                adapter = await self.get_adapter(db_type)
                health_status[db_type] = await adapter.health_check()
            except Exception as e:
                health_status[db_type] = {
                    "status": "error",
                    "error": str(e),
                    "last_check": datetime.now().isoformat()
                }
        
        return health_status
    
    async def close_all(self):
        """Close all database adapter connections."""
        for adapter in self.adapters.values():
            try:
                await adapter.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting adapter: {e}")
        
        self.adapters.clear()
        logger.info("All database adapters disconnected")
    
    def get_available_types(self) -> List[str]:
        """Get list of available database types."""
        return list(self.config.get("database", {}).get("types", {}).keys())
    
    def get_default_type(self) -> str:
        """Get the default database type."""
        return self.config.get("database", {}).get("default_type", "json")
    
    def set_default_type(self, db_type: DatabaseType) -> bool:
        """Set and persist the default database type."""
        try:
            if db_type not in self.get_available_types():
                raise DatabaseError(f"Database type '{db_type}' not available")

            self.config["database"]["default_type"] = db_type
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)

            logger.info(f"Set default database type to: {db_type}")
            return True
        except Exception as e:
            logger.error(f"Failed to set default database type: {e}")
            return False

    def add_database_type(self, db_type: str, adapter_path: str, config: Dict[str, Any]) -> bool:
        """Register a new database type in the configuration."""
        try:
            if "database" not in self.config:
                self.config["database"] = {}
            if "types" not in self.config["database"]:
                self.config["database"]["types"] = {}

            self.config["database"]["types"][db_type] = {
                "adapter": adapter_path,
                "config": config
            }
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)

            logger.info(f"Added database type: {db_type}")
            return True
        except Exception as e:
            logger.error(f"Failed to add database type {db_type}: {e}")
            return False

    def remove_database_type(self, db_type: str) -> bool:
        """Remove a database type from the configuration."""
        try:
            if db_type in self.config.get("database", {}).get("types", {}):
                del self.config["database"]["types"][db_type]
                with open(self.config_path, 'w', encoding='utf-8') as f:
                    json.dump(self.config, f, indent=2, ensure_ascii=False)
                if db_type in self.adapters:
                    del self.adapters[db_type]
                logger.info(f"Removed database type: {db_type}")
                return True
            else:
                logger.warning(f"Database type {db_type} not found")
                return False
        except Exception as e:
            logger.error(f"Failed to remove database type {db_type}: {e}")
            return False


_db_factory: Optional[DatabaseFactory] = None


def get_database_factory(config_path: str = "config/database_config.json") -> DatabaseFactory:
    """Get the global database factory instance."""
    global _db_factory
    if _db_factory is None:
        _db_factory = DatabaseFactory(config_path)
    return _db_factory


async def get_default_database() -> DatabaseInterface:
    """Get the default database adapter."""
    factory = get_database_factory()
    return await factory.get_default_adapter()


async def get_database(db_type: DatabaseType) -> DatabaseInterface:
    """Get a specific database adapter."""
    factory = get_database_factory()
    return await factory.get_adapter(db_type)
