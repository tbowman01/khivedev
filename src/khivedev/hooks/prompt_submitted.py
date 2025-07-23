#!/usr/bin/env python3
# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Claude Code prompt-submitted hook for khivedev.

Called when user submits prompts to track khivedev-related interactions.
Receives JSON input via stdin from Claude Code.
"""

import json
import sys

from .handlers import KhiveDevPromptHandler


def main():
    """Main entry point for prompt-submitted hook."""
    try:
        # Read JSON input from stdin
        hook_input = json.load(sys.stdin)

        # Extract session information
        session_id = hook_input.get("session_id", None)

        # Extract user prompt from hook input
        # For UserPromptSubmit events, the prompt is typically in user_input
        prompt = hook_input.get("user_input", "")
        if not prompt:
            # Fallback: check other possible fields
            prompt = hook_input.get("prompt", "")

        handler = KhiveDevPromptHandler()
        result = handler.handle(prompt=prompt, session_id=session_id)

        # Always output JSON for Claude Code
        print(json.dumps(result))

        sys.exit(0)

    except Exception as e:
        print(f"Error in prompt-submitted hook: {e}", file=sys.stderr)
        print(json.dumps({"continue": True, "error": str(e)}))
        sys.exit(0)


if __name__ == "__main__":
    main()
