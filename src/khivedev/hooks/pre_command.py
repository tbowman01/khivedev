#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code pre-command hook for khivedev.

Called before Claude Code executes bash commands to coordinate with khivedev.
Receives JSON input via stdin from Claude Code.
"""

import json
import sys

from .handlers import KhiveDevCommandHandler


def main():
    """Main entry point for pre-command hook."""
    try:
        # Read JSON input from stdin
        hook_input = json.load(sys.stdin)

        # Extract session information
        session_id = hook_input.get("session_id", None)

        # Extract command from tool input
        tool_input = hook_input.get("tool_input", {})
        command = tool_input.get("command", "")

        handler = KhiveDevCommandHandler()
        result = handler.handle_pre_command(command=command, session_id=session_id)

        # Always output JSON for Claude Code
        print(json.dumps(result))

        # Exit with 0 for continue, 1 for block
        sys.exit(0 if result.get("continue", True) else 1)

    except Exception as e:
        print(f"Error in pre-command hook: {e}", file=sys.stderr)
        # Default to continue on error
        print(json.dumps({"continue": True, "error": str(e)}))
        sys.exit(0)


if __name__ == "__main__":
    main()
