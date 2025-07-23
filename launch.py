#!/usr/bin/env python3

"""
Quick launcher for KhiveDev system.

Usage:
    python launch.py                    # Default configuration
    python launch.py --demo             # Run demo mode
    python launch.py --postgres <DSN>   # With PostgreSQL
"""

import asyncio
import multiprocessing as mp
import sys
from pathlib import Path

# Add khivedev to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from khivedev import RecursiveOrchestrator
from khivedev.core.orchestrator import ResourceLimits


async def launch_default():
    """Launch with default configuration."""
    print("🚀 Launching KhiveDev with default configuration")
    print("=" * 50)

    orchestrator = RecursiveOrchestrator(
        "default_khivedev", resource_limits=ResourceLimits(max_agents=20, max_depth=3)
    )

    print("✅ System initialized")
    print("🤖 Spawning initial agents...")
    print("\n🛑 Press Ctrl+C to stop\n")

    await orchestrator.run()


async def launch_demo():
    """Launch in demo mode with reduced limits."""
    print("🎭 Launching KhiveDev in DEMO mode")
    print("=" * 50)

    orchestrator = RecursiveOrchestrator(
        "demo_khivedev",
        resource_limits=ResourceLimits(
            max_agents=10, max_depth=2, spawn_cooldown_seconds=5.0
        ),
    )

    print("📝 Demo configuration:")
    print("  • Max 10 agents")
    print("  • Max depth 2")
    print("  • 5 second spawn cooldown")
    print("\n✅ Starting demo...")

    # Spawn initial agents for demo
    agents = await orchestrator.spawn_initial_agents()

    print(f"\n🤖 Spawned {len(agents)} demo agents")
    print("🔄 Watch them analyze and spawn children...")
    print("\n🛑 Press Ctrl+C to stop\n")

    # Run for limited time in demo
    demo_task = asyncio.create_task(orchestrator.run())

    try:
        await asyncio.sleep(300)  # 5 minutes demo
        print("\n⏰ Demo time limit reached")
    except KeyboardInterrupt:
        print("\n👋 Demo interrupted")
    finally:
        orchestrator.running = False
        await demo_task


async def launch_with_postgres(dsn: str):
    """Launch with PostgreSQL persistence."""
    print("🐘 Launching KhiveDev with PostgreSQL")
    print("=" * 50)

    orchestrator = RecursiveOrchestrator(
        "postgres_khivedev",
        persistence_config={"postgres_enabled": True, "postgres_dsn": dsn},
    )

    print(f"✅ Connected to PostgreSQL")
    print("💾 State will be persisted to database")
    print("\n🛑 Press Ctrl+C to stop\n")

    await orchestrator.run()


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Launch KhiveDev recursive agent system"
    )
    parser.add_argument("--demo", action="store_true", help="Run in demo mode")
    parser.add_argument("--postgres", help="PostgreSQL connection string")

    args = parser.parse_args()

    # Set multiprocessing start method
    mp.set_start_method("spawn", force=True)

    try:
        if args.demo:
            asyncio.run(launch_demo())
        elif args.postgres:
            asyncio.run(launch_with_postgres(args.postgres))
        else:
            asyncio.run(launch_default())
    except KeyboardInterrupt:
        print("\n👋 KhiveDev shutdown complete")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
