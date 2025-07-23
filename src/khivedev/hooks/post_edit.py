#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code post-edit hook for khivedev.

Called after Claude Code successfully edits files to trigger khivedev analysis.
Receives JSON input via stdin from Claude Code.
"""

import json
import sys

from .handlers import KhiveDevPostEditHandler


def main():
    """Main entry point for post-edit hook."""
    try:
        # Read JSON input from stdin
        hook_input = json.load(sys.stdin)

        # Extract session information
        session_id = hook_input.get("session_id", None)

        # Extract tool information from hook input
        tool_input = hook_input.get("tool_input", {})
        tool_output = hook_input.get("tool_output", "")

        # Extract file paths from tool input
        file_paths = []
        if "file_path" in tool_input:
            file_paths = [tool_input["file_path"]]
        elif "file_paths" in tool_input:
            file_paths = tool_input["file_paths"]

        # Convert to space-separated string for compatibility
        file_paths_str = " ".join(file_paths) if file_paths else ""

        handler = KhiveDevPostEditHandler()
        result = handler.handle(
            file_paths=file_paths_str, output=tool_output, session_id=session_id
        )

        # Always output JSON for Claude Code
        print(json.dumps(result))

        sys.exit(0)

    except Exception as e:
        print(f"Error in post-edit hook: {e}", file=sys.stderr)
        print(json.dumps({"continue": True, "error": str(e)}))
        sys.exit(0)


if __name__ == "__main__":
    main()
