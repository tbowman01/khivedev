# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code hook handlers for khivedev integration.

Individual handler classes for different types of Claude Code hook events.
These are called by the CLI command modules.
"""

from typing import Any, Dict, Optional

import anyio
from lionagi.libs.concurrency import shield

from ..core.orchestrator import RecursiveOrchestrator
from .manager import ClaudeHookManager


class BaseKhiveDevHandler:
    """Base handler for khivedev Claude Code hooks."""

    def __init__(self, orchestrator: Optional[RecursiveOrchestrator] = None):
        self.manager = ClaudeHookManager(orchestrator)

    async def run_async_handler(self, handler_coro) -> Dict[str, Any]:
        """Run async handler with proper cancellation handling using lionagi primitives."""
        try:
            # Shield critical operations from cancellation using lionagi's shield
            result = await shield(handler_coro)
            return result
        except Exception as e:
            # Always return a valid response to prevent Claude Code crash
            # This ensures hooks don't crash Claude Code when Task agents are cancelled
            return {"error": str(e), "continue": True}


class KhiveDevPreEditHandler(BaseKhiveDevHandler):
    """Handler for pre-edit hook events."""

    def handle(
        self, file_paths: str = "", tool_name: str = "", session_id: str = None
    ) -> Dict[str, Any]:
        """Handle pre-edit hook synchronously."""
        paths = (
            [p.strip() for p in file_paths.split() if p.strip()] if file_paths else []
        )

        # Run async handler using anyio for better cancellation handling
        return anyio.run(
            self.run_async_handler(
                self.manager.handle_pre_edit(paths, tool_name, session_id)
            ),
            backend="asyncio",
        )


class KhiveDevPostEditHandler(BaseKhiveDevHandler):
    """Handler for post-edit hook events."""

    def handle(
        self, file_paths: str = "", output: str = "", session_id: str = None
    ) -> Dict[str, Any]:
        """Handle post-edit hook synchronously."""
        paths = (
            [p.strip() for p in file_paths.split() if p.strip()] if file_paths else []
        )

        return anyio.run(
            self.run_async_handler(
                self.manager.handle_post_edit(paths, output, session_id)
            ),
            backend="asyncio",
        )


class KhiveDevCommandHandler(BaseKhiveDevHandler):
    """Handler for command execution hook events."""

    def handle_pre_command(
        self, command: str = "", session_id: str = None
    ) -> Dict[str, Any]:
        """Handle pre-command hook synchronously."""
        return anyio.run(
            self.run_async_handler(self.manager.handle_pre_command(command, session_id))
        )

    def handle_post_command(
        self, output: str = "", session_id: str = None
    ) -> Dict[str, Any]:
        """Handle post-command hook synchronously."""
        return anyio.run(
            self.run_async_handler(self.manager.handle_post_command(output, session_id))
        )


class KhiveDevAgentSpawnHandler(BaseKhiveDevHandler):
    """Handler for agent spawn hook events."""

    def handle_pre_spawn(
        self, task_description: str = "", session_id: str = None
    ) -> Dict[str, Any]:
        """Handle pre-agent-spawn hook synchronously."""
        return anyio.run(
            self.run_async_handler(
                self.manager.handle_agent_spawn(
                    task_description, is_pre=True, session_id=session_id
                )
            ),
            backend="asyncio",
        )

    def handle_post_spawn(
        self, output: str = "", session_id: str = None
    ) -> Dict[str, Any]:
        """Handle post-agent-spawn hook synchronously."""
        # Extract task description from output or use default
        task_description = output[:200] if output else "Agent spawn completed"

        return anyio.run(
            self.run_async_handler(
                self.manager.handle_agent_spawn(
                    task_description, is_pre=False, session_id=session_id
                )
            ),
            backend="asyncio",
        )


class KhiveDevPromptHandler(BaseKhiveDevHandler):
    """Handler for prompt submission hook events."""

    def handle(self, prompt: str = "", session_id: str = None) -> Dict[str, Any]:
        """Handle prompt submission hook synchronously."""
        return anyio.run(
            self.run_async_handler(
                self.manager.handle_prompt_submitted(prompt, session_id)
            ),
            backend="asyncio",
        )


class KhiveDevNotificationHandler(BaseKhiveDevHandler):
    """Handler for notification hook events."""

    def handle(self, message: str = "", session_id: str = None) -> Dict[str, Any]:
        """Handle notification hook synchronously."""
        return anyio.run(
            self.run_async_handler(
                self.manager.handle_notification(message, session_id)
            ),
            backend="asyncio",
        )
