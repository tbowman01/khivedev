# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Recursive Agent - Core agent implementation with lionagi integration.

Each agent runs in its own process with:
- Native lionagi Session/Branch for conversation management
- Pile-based state management with automatic persistence
- Mail-based communication with other agents
- Capability-based permissions
- Recursive spawning abilities
"""

import asyncio
import logging
import multiprocessing as mp
import time
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from lionagi import Branch, Session, iModel
from lionagi.protocols.types import (
    Element,
    IDType,
    Mail,
    Package,
    PackageCategory,
    Pile,
)
from pydantic import BaseModel, Field

from .persistence import AgentMemory, SpawnRecord
from .protocols import AgentSpawnRequest, ImprovementProtocol


class AgentCapability(str, Enum):
    """Agent capabilities for permission control."""

    # Core capabilities
    SPAWN_AGENTS = "spawn_agents"
    MODIFY_CODE = "modify_code"
    ANALYZE_SYSTEM = "analyze_system"
    RUN_TESTS = "run_tests"

    # Communication capabilities
    SEND_MAIL = "send_mail"
    BROADCAST = "broadcast"

    # Persistence capabilities
    SAVE_STATE = "save_state"
    QUERY_HISTORY = "query_history"

    # System capabilities
    MONITOR_PERFORMANCE = "monitor_performance"
    DEPLOY_CHANGES = "deploy_changes"


class AgentRole(BaseModel):
    """Agent role definition with capabilities."""

    name: str
    description: str
    capabilities: Set[AgentCapability]
    can_spawn: bool = True
    max_children: int = 5
    preferred_children: List[str] = Field(default_factory=list)


# Predefined roles
AGENT_ROLES = {
    "orchestrator": AgentRole(
        name="orchestrator",
        description="System orchestrator that coordinates all agents",
        capabilities={
            AgentCapability.SPAWN_AGENTS,
            AgentCapability.SEND_MAIL,
            AgentCapability.BROADCAST,
            AgentCapability.MONITOR_PERFORMANCE,
            AgentCapability.SAVE_STATE,
        },
        max_children=20,
    ),
    "analyst": AgentRole(
        name="analyst",
        description="Analyzes system and identifies improvements",
        capabilities={
            AgentCapability.ANALYZE_SYSTEM,
            AgentCapability.SPAWN_AGENTS,
            AgentCapability.SEND_MAIL,
            AgentCapability.QUERY_HISTORY,
        },
        preferred_children=["implementer", "tester"],
    ),
    "implementer": AgentRole(
        name="implementer",
        description="Implements code changes and improvements",
        capabilities={
            AgentCapability.MODIFY_CODE,
            AgentCapability.RUN_TESTS,
            AgentCapability.SEND_MAIL,
            AgentCapability.SAVE_STATE,
        },
        can_spawn=False,
    ),
    "tester": AgentRole(
        name="tester",
        description="Tests changes and validates improvements",
        capabilities={
            AgentCapability.RUN_TESTS,
            AgentCapability.SEND_MAIL,
            AgentCapability.QUERY_HISTORY,
        },
        can_spawn=False,
    ),
}


class RecursiveAgent:
    """
    Core recursive agent with full lionagi integration.

    Each agent runs in its own process and can:
    - Spawn child agents recursively
    - Communicate via lionagi mail system
    - Persist state using Pile collections
    - Self-modify and improve the system
    """

    def __init__(
        self,
        agent_id: str,
        role: str,
        domains: List[str],
        parent_id: Optional[str] = None,
        orchestrator_endpoint: str = "ipc:///tmp/khivedev_orchestrator",
    ):
        # Convert agent_id to IDType for LionAGI mail compatibility
        self.agent_id = (
            IDType.validate(agent_id) if isinstance(agent_id, str) else agent_id
        )
        self.role = role
        self.domains = domains
        self.parent_id = parent_id
        self.orchestrator_endpoint = orchestrator_endpoint

        # Get role configuration
        self.role_config = AGENT_ROLES.get(role, AGENT_ROLES["analyst"])

        # Create lionagi Session and Branch
        self.session = Session(name=f"agent_{agent_id}")
        self.main_branch = self._create_branch()

        # State management using Pile
        self.memories = Pile(item_type={AgentMemory}, strict_type=True)
        self.spawn_records = Pile(item_type={SpawnRecord}, strict_type=True)
        self.pending_tasks = Pile(item_type={Element}, strict_type=False)

        # Child process management
        self.child_processes: Dict[str, mp.Process] = {}
        self.child_agents: Dict[str, Dict[str, Any]] = {}

        # Setup logging
        self.logger = self._setup_logger()

    def _create_branch(self) -> Branch:
        """Create lionagi Branch with Claude Code model."""
        system_prompt = f"""
You are a {self.role} agent specializing in {", ".join(self.domains)}.

Your capabilities include:
{chr(10).join(f"- {cap.value}" for cap in self.role_config.capabilities)}

Your purpose is to analyze, improve, and evolve the khivedev system through
recursive agent coordination and continuous improvement.
        """

        return self.session.new_branch(
            name=f"{self.role}_branch",
            system=system_prompt,
            chat_model=iModel(
                provider="claude_code",
                endpoint="query_cli",
                model="sonnet",
                api_key="dummy_api_key",
                permission_mode="bypassPermissions",
                metadata={
                    "agent_id": self.agent_id,
                    "role": self.role,
                    "domains": self.domains,
                },
            ),
        )

    def _setup_logger(self) -> logging.Logger:
        """Set up agent-specific logger."""
        agent_id_str = str(self.agent_id)[:8]  # Convert IDType to string first
        logger = logging.getLogger(f"Agent-{self.role}-{agent_id_str}")
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                f"[{self.role}:{agent_id_str}] %(asctime)s - %(levelname)s - %(message)s"
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger

    def has_capability(self, capability: AgentCapability) -> bool:
        """Check if agent has a specific capability."""
        return capability in self.role_config.capabilities

    async def spawn_child_agent(
        self, spawn_request: AgentSpawnRequest
    ) -> Optional[str]:
        """
        Spawn a child agent in a new process.

        This is the core recursive capability - agents creating agents.
        """
        if not self.has_capability(AgentCapability.SPAWN_AGENTS):
            self.logger.warning(f"Agent lacks SPAWN_AGENTS capability")
            return None

        if len(self.child_agents) >= self.role_config.max_children:
            self.logger.warning(
                f"Reached max children limit ({self.role_config.max_children})"
            )
            return None

        child_id = spawn_request.spawn_id

        self.logger.info(f"🍀 Spawning child agent: {spawn_request.agent_role}")
        self.logger.info(f"   Child ID: {child_id[:8]}")
        self.logger.info(f"   Reason: {spawn_request.spawn_reason}")

        # Record spawn in Pile
        spawn_record = SpawnRecord(
            parent_id=self.agent_id,
            child_id=child_id,
            role=spawn_request.agent_role,
            domains=spawn_request.agent_domains,
            reason=spawn_request.spawn_reason,
            timestamp=time.time(),
        )
        await self.spawn_records.ainclude(spawn_record)

        # Create child process
        process = mp.Process(
            target=_run_agent_process,
            args=(
                child_id,
                spawn_request.agent_role,
                spawn_request.agent_domains,
                self.agent_id,
                spawn_request.target_task,
                self.orchestrator_endpoint,
            ),
        )

        process.start()
        self.child_processes[child_id] = process
        self.child_agents[child_id] = {
            "role": spawn_request.agent_role,
            "domains": spawn_request.agent_domains,
            "started_at": time.time(),
        }

        # Send spawn notification via mail
        await self._notify_orchestrator_spawn(child_id, spawn_request)

        return child_id

    async def _notify_orchestrator_spawn(
        self, child_id: str, spawn_request: AgentSpawnRequest
    ):
        """Notify orchestrator of new agent spawn."""
        mail = Mail(
            sender=self.agent_id,
            recipient="orchestrator",
            package=Package(
                category=PackageCategory.SIGNAL,
                item={
                    "type": "agent_spawned",
                    "child_id": child_id,
                    "parent_id": self.agent_id,
                    "spawn_request": spawn_request.model_dump(),
                },
            ),
        )

        # Send via session's mail system with proper IDType
        self.session.mail_manager.collect(self.main_branch)
        self.main_branch.send(mail)
        await self.session.mail_manager.send(IDType.validate("orchestrator"))

    async def analyze_and_improve(self, target_area: str) -> Dict[str, Any]:
        """
        Analyze system and propose improvements.

        This is where the agent uses its Claude Code model to understand
        and improve the system.
        """
        if not self.has_capability(AgentCapability.ANALYZE_SYSTEM):
            return {"error": "Agent lacks ANALYZE_SYSTEM capability"}

        self.logger.info(f"🔍 Analyzing: {target_area}")

        # Use Claude Code to analyze
        analysis_prompt = f"""
Analyze the khivedev system in the area of: {target_area}

Consider:
1. Current implementation effectiveness
2. Potential improvements or optimizations
3. Whether child agents should be spawned for implementation
4. Specific code changes needed

Provide structured recommendations.
        """

        response = await self.main_branch.communicate(analysis_prompt)

        # Store analysis as memory
        memory = AgentMemory(
            agent_id=self.agent_id,
            content=str(response),
            memory_type="analysis",
            metadata={"target_area": target_area},
        )
        await self.memories.ainclude(memory)

        # Parse response for spawn suggestions
        spawn_suggestions = self._extract_spawn_suggestions(str(response))

        return {
            "analysis": str(response),
            "spawn_suggestions": spawn_suggestions,
            "timestamp": time.time(),
        }

    def _extract_spawn_suggestions(self, analysis: str) -> List[AgentSpawnRequest]:
        """Extract agent spawn suggestions from analysis."""
        suggestions = []

        # Simple heuristic parsing - can be enhanced with NLP
        if "implement" in analysis.lower() and self.role != "implementer":
            suggestions.append(
                AgentSpawnRequest(
                    parent_id=self.agent_id,
                    agent_role="implementer",
                    agent_domains=["code-generation", "implementation"],
                    spawn_reason="Implementation needed based on analysis",
                    capabilities=[AgentCapability.MODIFY_CODE],
                    target_task="Implement recommended changes",
                )
            )

        if "test" in analysis.lower() and self.role != "tester":
            suggestions.append(
                AgentSpawnRequest(
                    parent_id=self.agent_id,
                    agent_role="tester",
                    agent_domains=["testing", "validation"],
                    spawn_reason="Testing needed for changes",
                    capabilities=[AgentCapability.RUN_TESTS],
                    target_task="Test implemented changes",
                )
            )

        return suggestions

    async def process_mail(self):
        """Process incoming mail from other agents."""
        # Check mailbox
        if self.main_branch.id in self.session.mail_manager.mails:
            mails = self.session.mail_manager.mails[self.main_branch.id]

            for sender_id, mail_queue in mails.items():
                while mail_queue:
                    mail = mail_queue.popleft()
                    await self._handle_mail(mail)

    async def _handle_mail(self, mail: Mail):
        """Handle individual mail message."""
        if mail.category == PackageCategory.MESSAGE:
            # Regular message - add to conversation
            self.logger.info(f"📬 Received message from {mail.sender}")

        elif mail.category == PackageCategory.TOOL:
            # Tool invocation request
            tool_request = mail.package.item
            if tool_request.get("type") == ImprovementProtocol.ANALYSIS_REQUEST:
                target = tool_request.get("target_area")
                analysis = await self.analyze_and_improve(target)

                # Send response
                response_mail = Mail(
                    sender=self.agent_id,
                    recipient=mail.sender,
                    package=Package(
                        category=PackageCategory.MESSAGE,
                        item={
                            "type": ImprovementProtocol.IMPROVEMENT_PROPOSAL,
                            "analysis": analysis,
                        },
                    ),
                )
                self.main_branch.send(response_mail)

    async def persist_state(self):
        """Persist agent state using Pile's adapter system."""
        if not self.has_capability(AgentCapability.SAVE_STATE):
            return

        try:
            # Export memories to JSON (synchronous Pile method)
            self.memories.to_json_file(
                f"/tmp/khivedev_agent_{self.agent_id}_memories.json"
            )

            # Export spawn records (synchronous Pile method)
            self.spawn_records.to_csv_file(
                f"/tmp/khivedev_agent_{self.agent_id}_spawns.csv"
            )

            self.logger.info("💾 State persisted")
        except Exception as e:
            self.logger.error(f"Error persisting state: {e}")
            # Continue with shutdown even if persistence fails

    async def run_lifecycle(self, initial_task: Optional[str] = None):
        """
        Main agent lifecycle loop.

        This is where the agent lives - processing mail, analyzing system,
        spawning children, and evolving.
        """
        self.logger.info(f"🚀 Agent starting lifecycle")

        if initial_task:
            self.logger.info(f"📋 Initial task: {initial_task}")
            analysis = await self.analyze_and_improve(initial_task)

            # Spawn suggested agents
            for spawn_request in analysis.get("spawn_suggestions", []):
                await self.spawn_child_agent(spawn_request)

        try:
            while True:
                # Process incoming mail
                await self.process_mail()

                # Check child processes
                self._monitor_children()

                # Periodic state save
                if int(time.time()) % 300 == 0:
                    await self.persist_state()

                # Small async delay
                await asyncio.sleep(1)

        except KeyboardInterrupt:
            self.logger.info("🛑 Lifecycle interrupted")
        finally:
            await self._cleanup()

    def _monitor_children(self):
        """Monitor child process health."""
        for child_id, process in list(self.child_processes.items()):
            if not process.is_alive():
                self.logger.info(f"👻 Child {child_id[:8]} completed")
                process.join()
                del self.child_processes[child_id]

    async def _cleanup(self):
        """Clean up on shutdown with proper error handling."""
        self.logger.info("🧹 Agent shutting down")

        try:
            # Save final state
            await self.persist_state()
        except Exception as e:
            self.logger.error(f"Failed to persist state during cleanup: {e}")

        # Terminate child processes with null-safe handling
        for child_id, process in list(self.child_processes.items()):
            try:
                if process is not None and process.is_alive():
                    self.logger.info(f"Terminating child process {child_id[:8]}")
                    process.terminate()
                    process.join(timeout=5)

                    # Force kill if still alive
                    if process.is_alive():
                        self.logger.warning(
                            f"Force killing unresponsive child {child_id[:8]}"
                        )
                        process.kill()
                        process.join(timeout=2)
            except Exception as e:
                self.logger.error(f"Error terminating child {child_id[:8]}: {e}")
            finally:
                # Ensure cleanup even on error
                if child_id in self.child_processes:
                    del self.child_processes[child_id]


def _run_agent_process(
    agent_id: str,
    role: str,
    domains: List[str],
    parent_id: Optional[str],
    initial_task: str,
    orchestrator_endpoint: str,
):
    """Entry point for agent process."""
    try:
        agent = RecursiveAgent(
            agent_id=agent_id,
            role=role,
            domains=domains,
            parent_id=parent_id,
            orchestrator_endpoint=orchestrator_endpoint,
        )

        asyncio.run(agent.run_lifecycle(initial_task))

    except Exception as e:
        print(f"❌ Agent {agent_id} failed: {e}")
        import traceback

        traceback.print_exc()
