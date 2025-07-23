# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Database manager for khivedev using lionagi Pile adapters.

Sets up database connections and configures Pile adapters for automatic
persistence to PostgreSQL, Qdrant, Neo4j, and Redis.
"""

import logging
import os
from typing import Any

try:
    from pydapter.extras.async_postgres_ import AsyncPostgresAdapter

    POSTGRES_AVAILABLE = True
except ImportError:
    POSTGRES_AVAILABLE = False

try:
    from pydapter.extras.async_qdrant_ import AsyncQdrantAdapter

    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False

try:
    from pydapter.extras.async_neo4j_ import AsyncNeo4jAdapter

    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False

try:
    import redis.asyncio as redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class DatabaseManager:
    """
    Database manager that configures lionagi Pile adapters.

    Handles connection setup for all persistence backends:
    - PostgreSQL for structured data
    - Qdrant for vector storage
    - Neo4j for graph relationships
    - Redis for caching
    """

    def __init__(self):
        self.config = self._load_config()
        self.logger = logging.getLogger(__name__)
        self.adapters_registered = False

    def _load_config(self) -> dict[str, Any]:
        """Load database configuration from environment."""
        return {
            # PostgreSQL (Supabase)
            "postgres_enabled": POSTGRES_AVAILABLE,
            "postgres_dsn": os.getenv(
                "POSTGRES_URL",
                "postgresql://postgres:postgres@localhost:54322/postgres",
            ),
            # Qdrant
            "vector_enabled": QDRANT_AVAILABLE and bool(os.getenv("QDRANT_URL")),
            "qdrant_url": os.getenv("QDRANT_URL", "http://localhost:6333"),
            # Neo4j
            "graph_enabled": NEO4J_AVAILABLE and bool(os.getenv("NEO4J_URL")),
            "neo4j_uri": os.getenv(
                "NEO4J_URL", "bolt://neo4j:khivedev123@localhost:7687"
            ),
            # Redis
            "cache_enabled": REDIS_AVAILABLE and bool(os.getenv("REDIS_URL")),
            "redis_url": os.getenv("REDIS_URL", "redis://localhost:6379"),
        }

    async def initialize(self) -> None:
        """Initialize database connections and register Pile adapters."""
        if self.adapters_registered:
            return

        from lionagi.protocols.generic.pile import Pile

        # Register PostgreSQL adapter
        if self.config["postgres_enabled"]:
            try:
                Pile.register_adapter(AsyncPostgresAdapter)
                await self._test_postgres_connection()
                self.logger.info("✅ PostgreSQL adapter registered")
            except Exception as e:
                self.logger.warning(f"Failed to register PostgreSQL adapter: {e}")

        # Register Qdrant adapter
        if self.config["vector_enabled"]:
            try:
                Pile.register_adapter(AsyncQdrantAdapter)
                await self._test_qdrant_connection()
                self.logger.info("✅ Qdrant adapter registered")
            except Exception as e:
                self.logger.warning(f"Failed to register Qdrant adapter: {e}")

        # Register Neo4j adapter
        if self.config["graph_enabled"]:
            try:
                Pile.register_adapter(AsyncNeo4jAdapter)
                await self._test_neo4j_connection()
                self.logger.info("✅ Neo4j adapter registered")
            except Exception as e:
                self.logger.warning(f"Failed to register Neo4j adapter: {e}")

        # Test Redis connection
        if self.config["cache_enabled"]:
            try:
                await self._test_redis_connection()
                self.logger.info("✅ Redis connection verified")
            except Exception as e:
                self.logger.warning(f"Redis connection failed: {e}")

        self.adapters_registered = True
        self.logger.info("🗄️ Database manager initialized")

    async def _test_postgres_connection(self) -> None:
        """Test PostgreSQL connection."""
        if not POSTGRES_AVAILABLE:
            return

        # Simple connection test
        import asyncpg

        conn = await asyncpg.connect(self.config["postgres_dsn"])
        result = await conn.fetchval("SELECT 1")
        await conn.close()
        assert result == 1

    async def _test_qdrant_connection(self) -> None:
        """Test Qdrant connection."""
        if not QDRANT_AVAILABLE:
            return

        from qdrant_client import AsyncQdrantClient

        client = AsyncQdrantClient(url=self.config["qdrant_url"])
        await client.get_collections()
        await client.close()

    async def _test_neo4j_connection(self) -> None:
        """Test Neo4j connection."""
        if not NEO4J_AVAILABLE:
            return

        from neo4j import AsyncGraphDatabase

        uri = self.config["neo4j_uri"]
        # Extract credentials from URI
        if "@" in uri:
            auth_part = uri.split("//")[1].split("@")[0]
            user, password = auth_part.split(":")
            clean_uri = uri.replace(f"{auth_part}@", "")
        else:
            user, password = "neo4j", "neo4j"
            clean_uri = uri

        driver = AsyncGraphDatabase.driver(clean_uri, auth=(user, password))
        await driver.verify_connectivity()
        await driver.close()

    async def _test_redis_connection(self) -> None:
        """Test Redis connection."""
        if not REDIS_AVAILABLE:
            return

        client = redis.from_url(self.config["redis_url"])
        await client.ping()
        await client.close()

    def get_persistence_config(self) -> dict[str, Any]:
        """Get persistence config for agents."""
        return {
            "postgres_enabled": self.config["postgres_enabled"],
            "postgres_dsn": self.config["postgres_dsn"],
            "vector_enabled": self.config["vector_enabled"],
            "qdrant_url": self.config["qdrant_url"],
            "graph_enabled": self.config["graph_enabled"],
            "neo4j_uri": self.config["neo4j_uri"],
            "cache_enabled": self.config["cache_enabled"],
            "redis_url": self.config["redis_url"],
        }

    async def setup_database_schema(self) -> None:
        """Set up database schema and collections."""
        if not self.config["postgres_enabled"]:
            return

        try:
            import asyncpg

            conn = await asyncpg.connect(self.config["postgres_dsn"])

            # Create tables for hook events
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS hook_events (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMPTZ DEFAULT NOW(),
                    event_type VARCHAR(50) NOT NULL,
                    tool_name VARCHAR(100) NOT NULL,
                    file_paths TEXT[] DEFAULT ARRAY[]::TEXT[],
                    command TEXT,
                    output TEXT,
                    session_id VARCHAR(100),
                    metadata JSONB DEFAULT '{}'::JSONB,
                    duration_ms FLOAT,
                    success BOOLEAN DEFAULT TRUE,
                    error_message TEXT
                )
            """
            )

            # Create tables for agent records
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_records (
                    id SERIAL PRIMARY KEY,
                    agent_id VARCHAR(100) UNIQUE NOT NULL,
                    role VARCHAR(50) NOT NULL,
                    domains TEXT[] DEFAULT ARRAY[]::TEXT[],
                    status VARCHAR(20) DEFAULT 'active',
                    parent_agent_id VARCHAR(100),
                    spawn_reason TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    last_active_at TIMESTAMPTZ DEFAULT NOW(),
                    terminated_at TIMESTAMPTZ,
                    tasks_completed INTEGER DEFAULT 0,
                    success_rate FLOAT DEFAULT 0.0,
                    average_response_time FLOAT,
                    configuration JSONB DEFAULT '{}'::JSONB,
                    context JSONB DEFAULT '{}'::JSONB
                )
            """
            )

            # Create indexes
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_hook_events_timestamp ON hook_events(timestamp)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_hook_events_type ON hook_events(event_type)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_agent_records_status ON agent_records(status)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_agent_records_role ON agent_records(role)"
            )

            await conn.close()
            self.logger.info("✅ Database schema initialized")

        except Exception as e:
            self.logger.error(f"Failed to setup database schema: {e}")
            raise


# Global database manager instance
db_manager = DatabaseManager()


async def get_database_manager() -> DatabaseManager:
    """Get initialized database manager."""
    if not db_manager.adapters_registered:
        await db_manager.initialize()
        await db_manager.setup_database_schema()
    return db_manager


async def get_persistence_config() -> dict[str, Any]:
    """Get persistence configuration for agents."""
    manager = await get_database_manager()
    return manager.get_persistence_config()
