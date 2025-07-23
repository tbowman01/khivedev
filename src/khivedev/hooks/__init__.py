# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code hooks integration for khivedev system.

This module provides hooks that integrate with Claude Code's lifecycle events
to monitor and coordinate with the khivedev recursive agent system.
"""

from .handlers import (
    KhiveDevAgentSpawnHandler,
    KhiveDevCommandHandler,
    KhiveDevNotificationHandler,
    KhiveDevPostEditHandler,
    KhiveDevPreEditHandler,
    KhiveDevPromptHandler,
)
from .manager import ClaudeHookManager

__all__ = [
    "ClaudeHookManager",
    "KhiveDevPreEditHandler",
    "KhiveDevPostEditHandler",
    "KhiveDevCommandHandler",
    "KhiveDevAgentSpawnHandler",
    "KhiveDevPromptHandler",
    "KhiveDevNotificationHandler",
]
