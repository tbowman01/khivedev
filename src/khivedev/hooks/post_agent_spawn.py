#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code post-agent-spawn hook for khivedev.

Called after Task tool completes agent spawning to update system state.
Receives JSON input via stdin from Claude Code.
"""

import json
import sys

from .handlers import KhiveDevAgentSpawnHandler


def main():
    """Main entry point for post-agent-spawn hook."""
    try:
        # Read JSON input from stdin
        hook_input = json.load(sys.stdin)

        # Extract session information
        session_id = hook_input.get("session_id", None)

        # Extract tool output from hook input
        tool_output = hook_input.get("tool_output", "")

        handler = KhiveDevAgentSpawnHandler()
        result = handler.handle_post_spawn(output=tool_output, session_id=session_id)

        # Always output JSON for Claude Code
        print(json.dumps(result))

        sys.exit(0)

    except Exception as e:
        print(f"Error in post-agent-spawn hook: {e}", file=sys.stderr)
        print(json.dumps({"continue": True, "error": str(e)}))
        sys.exit(0)


if __name__ == "__main__":
    main()
