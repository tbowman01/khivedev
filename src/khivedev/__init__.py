# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
KhiveDev - Revolutionary agent orchestration built on lionagi

A pure LionAGI implementation featuring:
- True recursive agent spawning (no CLI constraints)
- Native Pile-based state management
- Built-in persistence via pydapter adapters
- Process isolation with fault tolerance
- Self-modifying system capabilities
"""

__version__ = "1.0.0"
__author__ = "HaiyangLi (Ocean)"

from .core.agent import AgentCapability, RecursiveAgent
from .core.orchestrator import RecursiveOrchestrator, ResourceLimits
from .core.persistence import PersistentAgentState
from .core.protocols import AgentSpawnRequest, ImprovementProtocol

__all__ = [
    "RecursiveAgent",
    "RecursiveOrchestrator",
    "ResourceLimits",
    "AgentSpawnRequest",
    "ImprovementProtocol",
    "AgentCapability",
    "PersistentAgentState",
]
