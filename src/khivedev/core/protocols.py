# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Communication protocols for agent coordination.

Defines structured message types and requests for agent interaction.
"""

import time
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional

from lionagi.protocols.generic.element import Element
from pydantic import BaseModel, Field


class ImprovementProtocol(str, Enum):
    """Standard protocol types for system improvement coordination."""

    # Analysis and planning
    ANALYSIS_REQUEST = "analysis_request"
    IMPROVEMENT_PROPOSAL = "improvement_proposal"

    # Implementation
    CODE_CHANGE_REQUEST = "code_change_request"
    CODE_REVIEW_REQUEST = "code_review_request"

    # Testing and validation
    TESTING_REQUEST = "testing_request"
    VALIDATION_REPORT = "validation_report"

    # Deployment and monitoring
    DEPLOYMENT_REQUEST = "deployment_request"
    PERFORMANCE_REPORT = "performance_report"

    # Agent coordination
    SPAWNING_REQUEST = "spawning_request"
    SPAWNING_APPROVED = "spawning_approved"
    SPAWNING_DENIED = "spawning_denied"

    # System health
    HEALTH_CHECK = "health_check"
    STATUS_UPDATE = "status_update"
    ERROR_REPORT = "error_report"


class Priority(str, Enum):
    """Message priority levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AgentSpawnRequest(Element):
    """Request to spawn a new agent."""

    spawn_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_id: str
    agent_role: str
    agent_domains: List[str]
    spawn_reason: str
    capabilities: List[str]
    target_task: str
    priority: Priority = Priority.MEDIUM
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)

    def approve(self) -> "SpawnApproval":
        """Create approval for this spawn request."""
        return SpawnApproval(
            spawn_id=self.spawn_id,
            request=self,
            approved=True,
            reason="Spawn request approved",
        )

    def deny(self, reason: str) -> "SpawnApproval":
        """Create denial for this spawn request."""
        return SpawnApproval(
            spawn_id=self.spawn_id, request=self, approved=False, reason=reason
        )


class SpawnApproval(BaseModel):
    """Approval or denial of spawn request."""

    spawn_id: str
    request: AgentSpawnRequest
    approved: bool
    reason: str
    approver_id: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)


class AnalysisRequest(BaseModel):
    """Request for system analysis."""

    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    requester_id: str
    target_area: str
    analysis_type: str = "general"
    priority: Priority = Priority.MEDIUM
    context: Dict[str, Any] = Field(default_factory=dict)
    deadline: Optional[float] = None
    timestamp: float = Field(default_factory=time.time)


class ImprovementProposal(BaseModel):
    """Proposal for system improvement."""

    proposal_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    proposer_id: str
    target_area: str
    analysis: str
    recommendations: List[Dict[str, Any]]
    estimated_impact: str
    implementation_plan: Optional[str] = None
    spawn_suggestions: List[AgentSpawnRequest] = Field(default_factory=list)
    priority: Priority = Priority.MEDIUM
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)
    timestamp: float = Field(default_factory=time.time)


class CodeChangeRequest(BaseModel):
    """Request to modify code."""

    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    requester_id: str
    target_files: List[str]
    change_description: str
    change_type: str  # "feature", "bugfix", "refactor", "optimization"
    priority: Priority = Priority.MEDIUM
    test_requirements: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)


class TestingRequest(BaseModel):
    """Request to run tests."""

    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    requester_id: str
    test_type: str  # "unit", "integration", "performance", "security"
    target_components: List[str]
    test_scenarios: List[str] = Field(default_factory=list)
    priority: Priority = Priority.MEDIUM
    timeout: Optional[float] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)


class StatusUpdate(Element):
    """Agent status update."""

    agent_id: str
    status: str  # "active", "idle", "working", "error", "shutting_down"
    current_task: Optional[str] = None
    progress: Optional[float] = Field(None, ge=0.0, le=1.0)
    child_agents: List[str] = Field(default_factory=list)
    memory_usage: Optional[float] = None
    cpu_usage: Optional[float] = None
    messages_processed: int = 0
    errors: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)


class ErrorReport(BaseModel):
    """Error report from agent."""

    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str
    error_type: str
    error_message: str
    stack_trace: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict)
    severity: str = "error"  # "warning", "error", "critical"
    recoverable: bool = True
    timestamp: float = Field(default_factory=time.time)


class PerformanceMetrics(BaseModel):
    """System performance metrics."""

    agent_id: str
    metrics_type: str  # "agent", "system", "task"
    duration: float  # seconds
    operations_count: int
    success_rate: float = Field(ge=0.0, le=1.0)
    average_latency: float  # milliseconds
    peak_memory: float  # MB
    cpu_time: float  # seconds
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)


class CoordinationMessage(BaseModel):
    """Generic coordination message between agents."""

    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sender_id: str
    recipient_id: str
    message_type: ImprovementProtocol
    payload: Dict[str, Any]
    priority: Priority = Priority.MEDIUM
    requires_response: bool = False
    correlation_id: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)

    def create_response(
        self, response_payload: Dict[str, Any]
    ) -> "CoordinationMessage":
        """Create a response to this message."""
        return CoordinationMessage(
            sender_id=self.recipient_id,
            recipient_id=self.sender_id,
            message_type=self.message_type,
            payload=response_payload,
            priority=self.priority,
            correlation_id=self.message_id,
            timestamp=time.time(),
        )
