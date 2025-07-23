# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
Main entry point for khivedev hooks module.

This allows running the hooks module directly for testing purposes.
"""

from .manager import ClaudeHookManager


def main():
    """Main entry point for testing hook manager."""
    print("KhiveDev Claude Code Hooks Integration")
    print("=====================================")

    manager = ClaudeHookManager()
    print(f"Hook manager initialized")
    print(f"Event log: {manager.hook_log_path}")
    print(f"Event count: {manager.event_count}")

    summary = manager.get_event_summary()
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
