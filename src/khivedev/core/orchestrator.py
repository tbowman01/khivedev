# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Recursive Orchestrator - System coordinator with database backing.

The orchestrator manages:
- Agent lifecycle and health monitoring
- Spawn approval and resource governance
- System-wide coordination and metrics
- Persistence of system state
"""

import asyncio
import logging
import multiprocessing as mp
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from lionagi import Branch, Session, iModel
from lionagi.protocols.generic.element import Element, IDType
from lionagi.protocols.generic.pile import Pile
from lionagi.protocols.types import Mail, MailManager, Package, PackageCategory
from pydantic import BaseModel, Field

from .agent import AGENT_ROLES, AgentCapability, AgentRole, RecursiveAgent
from .database import get_database_manager, get_persistence_config
from .persistence import (
    PersistentAgentState,
    SpawnRecord,
    SystemImprovement,
    SystemMetric,
)
from .protocols import (
    AgentSpawnRequest,
    ImprovementProtocol,
    Priority,
    SpawnApproval,
    StatusUpdate,
)


class AgentRegistry(Element):
    """Registry entry for an agent."""

    agent_id: str
    role: str
    domains: List[str]
    parent_id: Optional[str] = None
    process_pid: Optional[int] = None
    status: str = "active"  # active, idle, error, dead
    started_at: float = Field(default_factory=time.time)
    last_heartbeat: float = Field(default_factory=time.time)
    children: List[str] = Field(default_factory=list)
    metrics: Dict[str, float] = Field(default_factory=dict)


class ResourceLimits(BaseModel):
    """System resource limits."""

    max_agents: int = 50
    max_depth: int = 5
    max_children_per_agent: int = 5
    max_memory_gb: float = 16.0
    max_cpu_percent: float = 80.0
    spawn_cooldown_seconds: float = 10.0
    bootstrap_cooldown_seconds: float = 2.0  # Separate cooldown for system bootstrap


class RecursiveOrchestrator:
    """
    Main orchestrator for the recursive agent system.

    Manages agent lifecycle, coordinates system improvements,
    and maintains system-wide state with database persistence.
    """

    def __init__(
        self,
        name: str = "khivedev_orchestrator",
        persistence_config: Optional[Dict[str, Any]] = None,
        resource_limits: Optional[ResourceLimits] = None,
    ):
        self.name = name
        self.persistence_config = persistence_config or {}
        self.limits = resource_limits or ResourceLimits()

        # Create orchestrator's session
        self.session = Session(name=name)
        self.orchestrator_branch = self._create_branch()

        # Agent management
        self.agent_registry = Pile(item_type={AgentRegistry}, strict_type=True)
        self.agent_processes: Dict[str, mp.Process] = {}

        # System state
        self.improvements = Pile(item_type={SystemImprovement}, strict_type=True)
        self.metrics = Pile(item_type={SystemMetric}, strict_type=True)
        self.spawn_requests = Pile(item_type={AgentSpawnRequest}, strict_type=True)

        # Persistence
        self.state = PersistentAgentState("orchestrator", persistence_config)
        self.database_manager = None

        # Control flags
        self.running = False
        self.last_spawn_time: Dict[str, float] = {}

        # Logging
        self.logger = self._setup_logger()

    def _create_branch(self) -> Branch:
        """Create orchestrator branch."""
        return self.session.new_branch(
            name="orchestrator_branch",
            system="You are the khivedev orchestrator managing recursive agent coordination.",
            chat_model=iModel(
                provider="claude_code",
                endpoint="query_cli",
                model="sonnet",
                api_key="dummy_api_key",
                permission_mode="bypassPermissions",
                metadata={"role": "orchestrator"},
            ),
        )

    def _setup_logger(self) -> logging.Logger:
        """Set up orchestrator logger."""
        logger = logging.getLogger("RecursiveOrchestrator")
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                "🎭 [ORCHESTRATOR] %(asctime)s - %(levelname)s - %(message)s"
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger

    async def spawn_agent(
        self,
        role: str,
        domains: List[str],
        initial_task: Optional[str] = None,
        parent_id: Optional[str] = None,
        priority: Priority = Priority.MEDIUM,
    ) -> Optional[str]:
        """
        Spawn a new agent with resource governance.

        This is the primary way agents enter the system.
        """
        # Create spawn request
        spawn_request = AgentSpawnRequest(
            parent_id=parent_id or "orchestrator",
            agent_role=role,
            agent_domains=domains,
            spawn_reason=(
                "Orchestrator initiated" if not parent_id else "Parent requested"
            ),
            capabilities=[cap.value for cap in AGENT_ROLES[role].capabilities],
            target_task=initial_task or f"Execute {role} responsibilities",
            priority=priority,
        )

        # Check spawn approval
        approval = await self._approve_spawn(spawn_request)
        if not approval.approved:
            self.logger.warning(f"❌ Spawn denied: {approval.reason}")
            return None

        agent_id = spawn_request.spawn_id
        self.logger.info(f"🍀 Spawning {role} agent: {agent_id[:8]}")

        # Create agent process
        process = mp.Process(
            target=_run_orchestrated_agent,
            args=(
                agent_id,
                role,
                domains,
                parent_id,
                initial_task,
                self.persistence_config,
            ),
            name=f"Agent-{role}-{agent_id[:8]}",
        )

        process.start()

        # Register agent
        registry_entry = AgentRegistry(
            agent_id=agent_id,
            role=role,
            domains=domains,
            parent_id=parent_id,
            process_pid=process.pid,
            status="active",
        )

        await self.agent_registry.ainclude(registry_entry)
        self.agent_processes[agent_id] = process

        # Update parent's children if applicable - ensure Pile integration works
        if parent_id and parent_id != "orchestrator":
            # Find parent in registry with proper Pile access
            parent_found = False
            for registry_agent in self.agent_registry.values():
                if registry_agent.agent_id == parent_id:
                    registry_agent.children.append(agent_id)
                    parent_found = True
                    break

            if not parent_found:
                self.logger.warning(
                    f"Parent agent {parent_id[:8]} not found in registry"
                )

        # Record spawn
        await self.state.record_spawn(
            SpawnRecord(
                parent_id=parent_id or "orchestrator",
                child_id=agent_id,
                role=role,
                domains=domains,
                reason=spawn_request.spawn_reason,
            )
        )

        # Update last spawn time
        self.last_spawn_time[parent_id or "orchestrator"] = time.time()

        return agent_id

    async def _approve_spawn(self, request: AgentSpawnRequest) -> SpawnApproval:
        """
        Approve or deny spawn request based on resource limits.

        Implements resource governance to prevent runaway spawning.
        """
        # Check total agent limit
        if len(self.agent_registry) >= self.limits.max_agents:
            return request.deny("System at maximum agent capacity")

        # Check spawn cooldown (use bootstrap cooldown for initial system spawn)
        last_spawn = self.last_spawn_time.get(request.parent_id, 0)
        cooldown_time = (
            self.limits.bootstrap_cooldown_seconds
            if request.parent_id == "orchestrator" and len(self.agent_registry) < 5
            else self.limits.spawn_cooldown_seconds
        )
        if time.time() - last_spawn < cooldown_time:
            return request.deny(
                f"Spawn cooldown period not met (required: {cooldown_time}s)"
            )

        # Check parent's children limit
        if request.parent_id and request.parent_id in self.agent_registry:
            parent = self.agent_registry[request.parent_id]
            if len(parent.children) >= self.limits.max_children_per_agent:
                return request.deny("Parent at maximum children limit")

        # Check depth limit
        depth = await self._calculate_agent_depth(request.parent_id)
        if depth >= self.limits.max_depth:
            return request.deny("Maximum agent hierarchy depth reached")

        # Check system resources
        if not await self._check_system_resources():
            return request.deny("Insufficient system resources")

        # Approved!
        return request.approve()

    async def _calculate_agent_depth(self, agent_id: Optional[str]) -> int:
        """Calculate depth of agent in hierarchy."""
        if not agent_id or agent_id == "orchestrator":
            return 0

        depth = 0
        current_id = agent_id

        while current_id and current_id != "orchestrator":
            if current_id in self.agent_registry:
                agent = self.agent_registry[current_id]
                current_id = agent.parent_id
                depth += 1
            else:
                break

            if depth > self.limits.max_depth:
                break  # Prevent infinite loops

        return depth

    async def _check_system_resources(self) -> bool:
        """Check if system has resources for new agent."""
        try:
            import psutil

            # Check memory
            memory = psutil.virtual_memory()
            if memory.percent > 90:
                return False

            # Check CPU
            cpu_percent = psutil.cpu_percent(interval=0.1)
            if cpu_percent > self.limits.max_cpu_percent:
                return False

            return True

        except ImportError:
            # If psutil not available, assume resources are OK
            return True

    async def spawn_initial_agents(self) -> List[str]:
        """Spawn initial set of agents for system bootstrap."""
        self.logger.info("🌱 Spawning initial agent ecosystem")

        initial_agents = [
            {
                "role": "analyst",
                "domains": ["system-analysis", "architecture"],
                "task": "Analyze khivedev system and identify improvement opportunities",
            },
            {
                "role": "orchestrator",
                "domains": ["agent-coordination", "resource-management"],
                "task": "Coordinate multi-agent workflows and resource allocation",
            },
        ]

        spawned_ids = []

        for agent_spec in initial_agents:
            agent_id = await self.spawn_agent(
                role=agent_spec["role"],
                domains=agent_spec["domains"],
                initial_task=agent_spec["task"],
                priority=Priority.HIGH,
            )

            if agent_id:
                spawned_ids.append(agent_id)
                await asyncio.sleep(2)  # Stagger spawns

        self.logger.info(f"✅ Spawned {len(spawned_ids)} initial agents")
        return spawned_ids

    async def process_orchestrator_mail(self):
        """Process mail sent to orchestrator."""
        if "orchestrator" not in self.session.mail_manager.mails:
            return

        mails = self.session.mail_manager.mails["orchestrator"]

        for sender_id, mail_queue in list(mails.items()):
            while mail_queue:
                mail = mail_queue.popleft()
                await self._handle_orchestrator_mail(mail)

    async def _handle_orchestrator_mail(self, mail: Mail):
        """Handle mail sent to orchestrator."""
        package_type = mail.package.item.get("type")

        if package_type == "agent_spawned":
            # Child agent notification
            child_id = mail.package.item["child_id"]
            spawn_request = AgentSpawnRequest(**mail.package.item["spawn_request"])

            self.logger.info(
                f"📝 Registered child spawn: {child_id[:8]} by {mail.sender}"
            )

            # We don't need to create process as parent already did
            # Just register it
            registry_entry = AgentRegistry(
                agent_id=child_id,
                role=spawn_request.agent_role,
                domains=spawn_request.agent_domains,
                parent_id=mail.sender,
                status="active",
            )

            await self.agent_registry.ainclude(registry_entry)

        elif package_type == ImprovementProtocol.STATUS_UPDATE:
            # Agent status update
            status = StatusUpdate(**mail.package.item)
            await self._update_agent_status(status)

        elif package_type == ImprovementProtocol.ERROR_REPORT:
            # Agent error
            error = mail.package.item
            self.logger.error(
                f"🚨 Agent error from {mail.sender}: {error['error_message']}"
            )

            # Update agent status
            if mail.sender in self.agent_registry:
                agent = self.agent_registry[mail.sender]
                agent.status = "error"

    async def _update_agent_status(self, status: StatusUpdate):
        """Update agent registry with status."""
        if status.agent_id in self.agent_registry:
            agent = self.agent_registry[status.agent_id]
            agent.status = status.status
            agent.last_heartbeat = time.time()

            # Update metrics
            if status.memory_usage:
                agent.metrics["memory_mb"] = status.memory_usage
            if status.cpu_usage:
                agent.metrics["cpu_percent"] = status.cpu_usage

            agent.metrics["messages_processed"] = status.messages_processed

    def monitor_agent_health(self):
        """Monitor health of all agents."""
        current_time = time.time()
        unhealthy_agents = []

        for agent in self.agent_registry.values():
            # Check process alive
            if agent.agent_id in self.agent_processes:
                process = self.agent_processes[agent.agent_id]
                if not process.is_alive():
                    agent.status = "dead"
                    unhealthy_agents.append(agent.agent_id)

            # Check heartbeat timeout (60 seconds)
            elif current_time - agent.last_heartbeat > 60:
                agent.status = "unresponsive"
                unhealthy_agents.append(agent.agent_id)

        if unhealthy_agents:
            self.logger.warning(f"⚠️ Unhealthy agents detected: {len(unhealthy_agents)}")

    async def coordinate_improvement(self, improvement: SystemImprovement):
        """Coordinate system improvement across agents."""
        self.logger.info(f"🔧 Coordinating improvement: {improvement.description}")

        # Record improvement
        await self.improvements.ainclude(improvement)
        await self.state.save_improvement(improvement)

        # Find suitable implementer
        implementers = [
            agent
            for agent in self.agent_registry.values()
            if agent.role == "implementer" and agent.status == "active"
        ]

        if not implementers:
            # Spawn new implementer
            implementer_id = await self.spawn_agent(
                role="implementer",
                domains=["implementation", improvement.target_area],
                initial_task=f"Implement: {improvement.description}",
                priority=Priority.HIGH,
            )

            if implementer_id:
                improvement.implementer_id = implementer_id
        else:
            # Assign to least busy implementer
            implementer = min(implementers, key=lambda a: a.metrics.get("workload", 0))
            improvement.implementer_id = implementer.agent_id

            # Send implementation request
            mail = Mail(
                sender="orchestrator",
                recipient=implementer.agent_id,
                package=Package(
                    category=PackageCategory.TOOL,
                    item={
                        "type": ImprovementProtocol.CODE_CHANGE_REQUEST,
                        "improvement": improvement.model_dump(),
                    },
                ),
            )

            self.orchestrator_branch.send(mail)
            # Ensure IDType compatibility for mail recipient
            recipient_id = (
                IDType.validate(implementer.agent_id)
                if isinstance(implementer.agent_id, str)
                else implementer.agent_id
            )
            await self.session.mail_manager.send(recipient_id)

    async def collect_metrics(self):
        """Collect system-wide metrics."""
        metric = SystemMetric(
            metric_name="total_agents",
            metric_value=float(len(self.agent_registry)),
            metric_unit="count",
            component="orchestrator",
        )
        await self.metrics.ainclude(metric)

        # Active agents
        active_count = sum(
            1 for a in self.agent_registry.values() if a.status == "active"
        )
        metric = SystemMetric(
            metric_name="active_agents",
            metric_value=float(active_count),
            metric_unit="count",
            component="orchestrator",
        )
        await self.metrics.ainclude(metric)

        # Calculate total memory usage
        total_memory = sum(
            a.metrics.get("memory_mb", 0) for a in self.agent_registry.values()
        )
        metric = SystemMetric(
            metric_name="total_memory_usage",
            metric_value=total_memory,
            metric_unit="MB",
            component="orchestrator",
        )
        await self.metrics.ainclude(metric)

    async def persist_state(self):
        """Persist orchestrator state."""
        try:
            # Export registry (synchronous Pile method)
            self.agent_registry.to_json_file("/tmp/khivedev_registry.json")

            # Export improvements (synchronous Pile method)
            self.improvements.to_csv_file("/tmp/khivedev_improvements.csv")

            # Export metrics to DataFrame
            if len(self.metrics) > 0:
                try:
                    df = self.metrics.to_df()
                    if df is not None:
                        df.to_parquet("/tmp/khivedev_metrics.parquet")
                except Exception as e:
                    self.logger.warning(f"Could not export metrics to parquet: {e}")

            self.logger.info("💾 Orchestrator state persisted")
        except Exception as e:
            self.logger.error(f"Error persisting state: {e}")
            # Continue shutdown even if persistence fails

    async def run(self):
        """
        Main orchestrator loop.

        Coordinates the entire recursive agent system.
        """
        self.logger.info(f"🎭 Starting {self.name}")
        self.running = True

        # Initialize database connections
        try:
            self.database_manager = await get_database_manager()
            updated_config = await get_persistence_config()
            self.state.config.update(updated_config)
            self.logger.info("✅ Database persistence initialized")
        except Exception as e:
            self.logger.warning(f"Database initialization failed: {e}")

        # Spawn initial agents
        initial_agents = await self.spawn_initial_agents()

        if not initial_agents:
            self.logger.error("❌ Failed to spawn initial agents")
            return

        try:
            while self.running:
                # Process orchestrator mail
                await self.process_orchestrator_mail()

                # Monitor agent health
                self.monitor_agent_health()

                # Collect metrics
                await self.collect_metrics()

                # Clean up dead agents
                self._cleanup_dead_agents()

                # Periodic state persistence
                if int(time.time()) % 300 == 0:
                    await self.persist_state()

                # Process mail exchanges
                self.session.mail_manager.collect_all()
                self.session.mail_manager.send_all()

                await asyncio.sleep(2)

        except KeyboardInterrupt:
            self.logger.info("🛑 Orchestrator interrupted")
        finally:
            await self.shutdown()

    def _cleanup_dead_agents(self):
        """Clean up dead agent processes."""
        dead_agents = []

        for agent_id, process in list(self.agent_processes.items()):
            if not process.is_alive():
                process.join(timeout=1)
                dead_agents.append(agent_id)

        for agent_id in dead_agents:
            del self.agent_processes[agent_id]
            if agent_id in self.agent_registry:
                agent = self.agent_registry[agent_id]
                agent.status = "dead"

    async def shutdown(self):
        """Graceful shutdown of orchestrator with improved error handling."""
        self.logger.info("🛑 Shutting down orchestrator")
        self.running = False

        try:
            # Save final state
            await self.persist_state()
        except Exception as e:
            self.logger.error(f"Failed to persist state during shutdown: {e}")

        # Terminate all agents with timeout and null-safe handling
        shutdown_tasks = []
        for agent_id, process in list(self.agent_processes.items()):
            if process is not None:
                shutdown_tasks.append(self._shutdown_agent_process(agent_id, process))

        # Execute shutdowns concurrently with timeout
        try:
            await asyncio.gather(*shutdown_tasks, return_exceptions=True)
        except Exception as e:
            self.logger.error(f"Error during agent shutdown: {e}")

        self.logger.info("👋 Orchestrator shutdown complete")

    async def _shutdown_agent_process(self, agent_id: str, process: mp.Process):
        """Shutdown individual agent process with proper async handling."""
        try:
            if process.is_alive():
                self.logger.info(f"Terminating agent {agent_id[:8]}")
                process.terminate()

                # Wait for graceful termination with timeout
                for _ in range(50):  # 5 seconds total
                    if not process.is_alive():
                        break
                    await asyncio.sleep(0.1)

                # Force kill if still alive
                if process.is_alive():
                    self.logger.warning(
                        f"Force killing unresponsive agent {agent_id[:8]}"
                    )
                    process.kill()
                    process.join(timeout=2)

        except Exception as e:
            self.logger.error(f"Error shutting down agent {agent_id[:8]}: {e}")
        finally:
            # Ensure cleanup
            if agent_id in self.agent_processes:
                del self.agent_processes[agent_id]

    def get_status(self) -> Dict[str, Any]:
        """Get current system status."""
        active_agents = sum(
            1 for a in self.agent_registry.values() if a.status == "active"
        )

        return {
            "orchestrator": self.name,
            "total_agents": len(self.agent_registry),
            "active_agents": active_agents,
            "running_processes": len(self.agent_processes),
            "total_improvements": len(self.improvements),
            "metrics_collected": len(self.metrics),
            "uptime": time.time()
            - min(
                (a.started_at for a in self.agent_registry.values()),
                default=time.time(),
            ),
        }


def _run_orchestrated_agent(
    agent_id: str,
    role: str,
    domains: List[str],
    parent_id: Optional[str],
    initial_task: Optional[str],
    persistence_config: Dict[str, Any],
):
    """Entry point for orchestrated agent process."""
    try:
        # Create agent with persistence
        agent = RecursiveAgent(
            agent_id=agent_id, role=role, domains=domains, parent_id=parent_id
        )

        # Set persistence config
        agent.persistence_config = persistence_config

        # Run lifecycle
        asyncio.run(agent.run_lifecycle(initial_task))

    except Exception as e:
        print(f"❌ Orchestrated agent {agent_id} failed: {e}")
        import traceback

        traceback.print_exc()
