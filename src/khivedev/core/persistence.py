# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Persistence layer using lionagi Pile + pydapter adapters.

Provides automatic persistence for:
- Agent memories and state
- Spawn records and lineage
- System improvements and metrics
- Mail archives

No custom database code needed - Pile handles everything!
"""

import time
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional

from lionagi.protocols.generic.element import Element
from lionagi.protocols.generic.pile import Pile
from pydantic import BaseModel, Field

# Import adapters when available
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


class MemoryType(str, Enum):
    """Types of agent memories."""

    ANALYSIS = "analysis"
    DECISION = "decision"
    OBSERVATION = "observation"
    ERROR = "error"
    SUCCESS = "success"
    LEARNING = "learning"


class AgentMemory(Element):
    """Agent memory that can be persisted via Pile."""

    agent_id: str
    content: str
    memory_type: MemoryType = MemoryType.OBSERVATION
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)

    # For vector search
    embedding: Optional[List[float]] = None

    def to_message(self) -> Dict[str, Any]:
        """Convert memory to message format."""
        return {
            "role": "assistant",
            "content": self.content,
            "metadata": {
                "memory_id": self.id,
                "memory_type": self.memory_type,
                "confidence": self.confidence,
                **self.metadata,
            },
        }


class SpawnRecord(Element):
    """Record of agent spawn event."""

    parent_id: str
    child_id: str
    role: str
    domains: List[str]
    reason: str
    success: bool = True
    timestamp: float = Field(default_factory=time.time)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SystemImprovement(Element):
    """Record of system improvement."""

    improvement_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    proposer_id: str
    implementer_id: Optional[str] = None
    target_area: str
    description: str
    status: str = "proposed"  # proposed, implementing, testing, deployed, rejected
    impact_score: float = Field(default=0.0, ge=0.0, le=10.0)
    code_changes: List[Dict[str, Any]] = Field(default_factory=list)
    test_results: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)


class SystemMetric(Element):
    """System performance metric."""

    metric_name: str
    metric_value: float
    metric_unit: str
    agent_id: Optional[str] = None
    component: str = "system"
    tags: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)


class PersistentAgentState:
    """
    Manages persistent state for an agent using Pile collections.

    All persistence is handled automatically by Pile + adapters.
    """

    def __init__(
        self, agent_id: str, persistence_config: Optional[Dict[str, Any]] = None
    ):
        self.agent_id = agent_id
        self.config = persistence_config or {}

        # Register adapters if available
        self._register_adapters()

        # Create Pile collections for different data types
        self.memories = Pile(item_type={AgentMemory}, strict_type=True)

        self.spawn_records = Pile(item_type={SpawnRecord}, strict_type=True)

        self.improvements = Pile(item_type={SystemImprovement}, strict_type=True)

        self.metrics = Pile(item_type={SystemMetric}, strict_type=True)

    def _register_adapters(self):
        """Register available persistence adapters."""
        if POSTGRES_AVAILABLE and self.config.get("postgres_enabled", True):
            Pile.register_adapter(AsyncPostgresAdapter)

        if QDRANT_AVAILABLE and self.config.get("vector_enabled", False):
            Pile.register_adapter(AsyncQdrantAdapter)

        if NEO4J_AVAILABLE and self.config.get("graph_enabled", False):
            Pile.register_adapter(AsyncNeo4jAdapter)

    async def save_memory(self, memory: AgentMemory):
        """Save agent memory."""
        await self.memories.ainclude(memory)

        # If PostgreSQL is enabled, it's automatically persisted
        if POSTGRES_AVAILABLE and self.config.get("postgres_dsn"):
            await self.memories.adapt_to(
                "async_pg", table="agent_memories", dsn=self.config["postgres_dsn"]
            )

    async def recall_memories(
        self, memory_type: Optional[MemoryType] = None, limit: int = 10
    ) -> List[AgentMemory]:
        """Recall agent memories."""
        if POSTGRES_AVAILABLE and self.config.get("postgres_dsn"):
            # Query from PostgreSQL
            query = {
                "query": "SELECT * FROM agent_memories WHERE agent_id = $1",
                "params": [self.agent_id],
                "dsn": self.config["postgres_dsn"],
            }

            if memory_type:
                query["query"] += " AND memory_type = $2"
                query["params"].append(memory_type.value)

            query["query"] += f" ORDER BY timestamp DESC LIMIT {limit}"

            memories = await Pile.adapt_from(
                query, obj_key="async_pg", subj_cls=AgentMemory, many=True
            )

            # Update local pile
            self.memories.clear()
            self.memories.include(memories)

            return memories
        else:
            # Use local pile
            all_memories = list(self.memories)
            if memory_type:
                all_memories = [m for m in all_memories if m.memory_type == memory_type]

            # Sort by timestamp descending
            all_memories.sort(key=lambda m: m.timestamp, reverse=True)
            return all_memories[:limit]

    async def semantic_search(
        self, query_embedding: List[float], limit: int = 5
    ) -> List[AgentMemory]:
        """Search memories by semantic similarity."""
        if QDRANT_AVAILABLE and self.config.get("qdrant_url"):
            # Search in Qdrant
            search_params = {
                "collection": f"agent_{self.agent_id}_memories",
                "vector": query_embedding,
                "limit": limit,
                "url": self.config["qdrant_url"],
            }

            return await Pile.adapt_from(
                search_params, obj_key="async_qdrant", subj_cls=AgentMemory, many=True
            )
        else:
            # Fallback to recent memories
            return await self.recall_memories(limit=limit)

    async def record_spawn(self, spawn_record: SpawnRecord):
        """Record agent spawn event."""
        await self.spawn_records.ainclude(spawn_record)

        # Update graph if Neo4j available
        if NEO4J_AVAILABLE and self.config.get("neo4j_uri"):
            cypher = """
            MERGE (parent:Agent {id: $parent_id})
            MERGE (child:Agent {id: $child_id, role: $role})
            CREATE (parent)-[:SPAWNED {
                timestamp: $timestamp,
                reason: $reason
            }]->(child)
            """

            await self.spawn_records.adapt_to(
                "async_neo4j",
                query=cypher,
                params={
                    "parent_id": spawn_record.parent_id,
                    "child_id": spawn_record.child_id,
                    "role": spawn_record.role,
                    "timestamp": spawn_record.timestamp,
                    "reason": spawn_record.reason,
                },
                uri=self.config["neo4j_uri"],
            )

    async def get_lineage(self) -> Dict[str, Any]:
        """Get agent's spawn lineage from graph."""
        if NEO4J_AVAILABLE and self.config.get("neo4j_uri"):
            cypher = """
            MATCH (agent:Agent {id: $agent_id})
            OPTIONAL MATCH (agent)-[:SPAWNED*]->(descendants)
            OPTIONAL MATCH (ancestors)-[:SPAWNED*]->(agent)
            RETURN agent, 
                   collect(DISTINCT descendants) as descendants,
                   collect(DISTINCT ancestors) as ancestors
            """

            result = await Pile.adapt_from(
                {
                    "query": cypher,
                    "params": {"agent_id": self.agent_id},
                    "uri": self.config["neo4j_uri"],
                },
                obj_key="async_neo4j",
            )

            return result
        else:
            # Use local spawn records
            descendants = [
                r for r in self.spawn_records if r.parent_id == self.agent_id
            ]
            ancestors = [r for r in self.spawn_records if r.child_id == self.agent_id]

            return {
                "agent_id": self.agent_id,
                "descendants": descendants,
                "ancestors": ancestors,
            }

    async def save_improvement(self, improvement: SystemImprovement):
        """Save system improvement record."""
        await self.improvements.ainclude(improvement)

    async def track_metric(self, metric: SystemMetric):
        """Track system metric."""
        metric.agent_id = self.agent_id
        await self.metrics.ainclude(metric)

    async def export_state(self, output_dir: str):
        """Export complete agent state to files."""
        from pathlib import Path

        output_path = Path(output_dir) / f"agent_{self.agent_id}"
        output_path.mkdir(parents=True, exist_ok=True)

        # Export each collection
        await self.memories.to_json_file(output_path / "memories.json")
        await self.spawn_records.to_csv_file(output_path / "spawn_records.csv")
        await self.improvements.to_json_file(output_path / "improvements.json")

        # Export metrics as DataFrame
        if len(self.metrics) > 0:
            df = self.metrics.to_df()
            df.to_parquet(output_path / "metrics.parquet")

    async def import_state(self, input_dir: str):
        """Import agent state from files."""
        from pathlib import Path

        input_path = Path(input_dir) / f"agent_{self.agent_id}"

        if (input_path / "memories.json").exists():
            self.memories = Pile.adapt_from(
                input_path / "memories.json", obj_key="json"
            )

        if (input_path / "spawn_records.csv").exists():
            self.spawn_records = Pile.adapt_from(
                input_path / "spawn_records.csv", obj_key="csv"
            )

        if (input_path / "improvements.json").exists():
            self.improvements = Pile.adapt_from(
                input_path / "improvements.json", obj_key="json"
            )
