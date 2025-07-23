#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code notification hook for khivedev.

Called when Claude Code sends notifications to track system events.
Receives JSON input via stdin from Claude Code.
"""

import json
import sys

from .handlers import KhiveDevNotificationHandler


def main():
    """Main entry point for notification hook."""
    try:
        # Read JSON input from stdin
        hook_input = json.load(sys.stdin)

        # Extract session information
        session_id = hook_input.get("session_id", None)

        # Extract notification message from hook input
        # For notification events, the message is typically in the notification field
        message = hook_input.get("notification", "")
        if not message:
            # Fallback: check if it's in a different field
            message = hook_input.get("message", "")

        handler = KhiveDevNotificationHandler()
        result = handler.handle(message=message, session_id=session_id)

        # Always output JSON for Claude Code
        print(json.dumps(result))

        sys.exit(0)

    except Exception as e:
        print(f"Error in notification hook: {e}", file=sys.stderr)
        print(json.dumps({"continue": True, "error": str(e)}))
        sys.exit(0)


if __name__ == "__main__":
    main()
