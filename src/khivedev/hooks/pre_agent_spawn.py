#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code pre-agent-spawn hook for khivedev.

Called before Task tool spawns agents to coordinate system resources.
Receives JSON input via stdin from Claude Code.
"""

import json
import sys

from .handlers import KhiveDevAgentSpawnHandler


def main():
    """Main entry point for pre-agent-spawn hook."""
    try:
        # Read JSON input from stdin
        hook_input = json.load(sys.stdin)

        # Extract session information
        session_id = hook_input.get("session_id", None)

        # Extract task information from tool input
        tool_input = hook_input.get("tool_input", {})

        # For Task tool, the task description is usually in the description field
        task_description = tool_input.get("description", "")
        if not task_description:
            # Fallback: check other possible fields
            task_description = tool_input.get("prompt", "")
            if not task_description:
                task_description = (
                    str(tool_input)[:200] if tool_input else "No description"
                )

        handler = KhiveDevAgentSpawnHandler()
        result = handler.handle_pre_spawn(
            task_description=task_description, session_id=session_id
        )

        # Always output JSON for Claude Code
        print(json.dumps(result))

        sys.exit(0)

    except Exception as e:
        print(f"Error in pre-agent-spawn hook: {e}", file=sys.stderr)
        print(json.dumps({"continue": True, "error": str(e)}))
        sys.exit(0)


if __name__ == "__main__":
    main()
