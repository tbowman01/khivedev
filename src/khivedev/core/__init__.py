# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""Core components of khivedev."""

from .agent import AGENT_ROLES, AgentCapability, AgentRole, RecursiveAgent
from .orchestrator import RecursiveOrchestrator, ResourceLimits
from .persistence import (
    AgentMemory,
    MemoryType,
    PersistentAgentState,
    SpawnRecord,
    SystemImprovement,
    SystemMetric,
)
from .protocols import (
    AgentSpawnRequest,
    AnalysisRequest,
    CodeChangeRequest,
    ErrorReport,
    ImprovementProposal,
    ImprovementProtocol,
    PerformanceMetrics,
    Priority,
    StatusUpdate,
    TestingRequest,
)

__all__ = [
    # Agent
    "RecursiveAgent",
    "AgentCapability",
    "AgentRole",
    "AGENT_ROLES",
    # Orchestrator
    "RecursiveOrchestrator",
    "ResourceLimits",
    # Protocols
    "AgentSpawnRequest",
    "ImprovementProtocol",
    "Priority",
    "AnalysisRequest",
    "ImprovementProposal",
    "CodeChangeRequest",
    "TestingRequest",
    "StatusUpdate",
    "ErrorReport",
    "PerformanceMetrics",
    # Persistence
    "PersistentAgentState",
    "AgentMemory",
    "SpawnRecord",
    "SystemImprovement",
    "SystemMetric",
    "MemoryType",
]
