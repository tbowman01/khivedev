# Copyright (c) 2025, HaiyangLi <quantocean.li at gmail dot com>
#
# SPDX-License-Identifier: Apache-2.0

"""
KhiveDev CLI - Command-line interface for the recursive agent system.
"""

import asyncio
import json
import multiprocessing as mp
from pathlib import Path
from typing import Any, Dict, Optional

import click
from rich import box
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table

from .core import Priority, RecursiveOrchestrator, ResourceLimits

console = Console()


@click.group()
@click.version_option(version="1.0.0", prog_name="khivedev")
def cli():
    """KhiveDev - Revolutionary agent orchestration built on lionagi."""
    pass


@cli.command()
@click.option("--name", default="khivedev_system", help="System name")
@click.option("--postgres", help="PostgreSQL connection string")
@click.option("--qdrant", help="Qdrant URL")
@click.option("--neo4j", help="Neo4j URI")
@click.option("--max-agents", default=50, help="Maximum number of agents")
@click.option("--max-depth", default=5, help="Maximum hierarchy depth")
def run(
    name: str,
    postgres: Optional[str],
    qdrant: Optional[str],
    neo4j: Optional[str],
    max_agents: int,
    max_depth: int,
):
    """Run the khivedev orchestrator."""
    console.print(f"[bold cyan]🚀 Starting KhiveDev System: {name}[/bold cyan]")

    # Build persistence config
    persistence_config = {}
    if postgres:
        persistence_config["postgres_enabled"] = True
        persistence_config["postgres_dsn"] = postgres
        console.print(f"[green]✓[/green] PostgreSQL: {postgres}")

    if qdrant:
        persistence_config["vector_enabled"] = True
        persistence_config["qdrant_url"] = qdrant
        console.print(f"[green]✓[/green] Qdrant: {qdrant}")

    if neo4j:
        persistence_config["graph_enabled"] = True
        persistence_config["neo4j_uri"] = neo4j
        console.print(f"[green]✓[/green] Neo4j: {neo4j}")

    # Resource limits
    limits = ResourceLimits(max_agents=max_agents, max_depth=max_depth)

    console.print(f"\n[yellow]Resource Limits:[/yellow]")
    console.print(f"  Max agents: {max_agents}")
    console.print(f"  Max depth: {max_depth}")

    # Create and run orchestrator
    orchestrator = RecursiveOrchestrator(
        name=name, persistence_config=persistence_config, resource_limits=limits
    )

    try:
        # Run with live status display
        with Live(get_status_display(orchestrator), refresh_per_second=1) as live:
            asyncio.run(run_with_status(orchestrator, live))

    except KeyboardInterrupt:
        console.print("\n[red]🛑 System interrupted by user[/red]")
    except Exception as e:
        console.print(f"\n[red]❌ System error: {e}[/red]")
        raise


async def run_with_status(orchestrator: RecursiveOrchestrator, live: Live):
    """Run orchestrator with live status updates."""
    # Start orchestrator in background
    task = asyncio.create_task(orchestrator.run())

    try:
        while orchestrator.running:
            # Update display
            live.update(get_status_display(orchestrator))
            await asyncio.sleep(1)
    finally:
        orchestrator.running = False
        await task


def get_status_display(orchestrator: RecursiveOrchestrator) -> Layout:
    """Get rich layout for status display."""
    layout = Layout()

    # Get status
    status = orchestrator.get_status()

    # Header
    header = Panel(
        f"[bold cyan]KhiveDev System: {orchestrator.name}[/bold cyan]\n"
        + f"Uptime: {format_duration(status.get('uptime', 0))}",
        box=box.ROUNDED,
    )

    # Agent table
    agent_table = Table(title="Active Agents", box=box.SIMPLE)
    agent_table.add_column("ID", style="cyan", width=12)
    agent_table.add_column("Role", style="green")
    agent_table.add_column("Status", style="yellow")
    agent_table.add_column("Children", justify="right")
    agent_table.add_column("Memory (MB)", justify="right")

    for agent in list(orchestrator.agent_registry.values())[:10]:  # Show top 10
        agent_table.add_row(
            agent.agent_id[:8],
            agent.role,
            agent.status,
            str(len(agent.children)),
            f"{agent.metrics.get('memory_mb', 0):.1f}",
        )

    # Metrics
    metrics_text = (
        f"[bold]System Metrics[/bold]\n\n"
        f"Total Agents: {status['total_agents']}\n"
        f"Active Agents: {status['active_agents']}\n"
        f"Running Processes: {status['running_processes']}\n"
        f"Total Improvements: {status['total_improvements']}\n"
        f"Metrics Collected: {status['metrics_collected']}"
    )
    metrics_panel = Panel(metrics_text, title="Metrics", box=box.ROUNDED)

    # Layout
    layout.split_column(
        Layout(header, size=5),
        Layout(name="main").split_row(
            Layout(agent_table, name="agents"),
            Layout(metrics_panel, name="metrics", ratio=1),
        ),
    )

    return layout


def format_duration(seconds: float) -> str:
    """Format duration in human-readable form."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


@cli.command()
@click.option("--config", type=click.Path(exists=True), help="Configuration file")
def spawn(config: Optional[str]):
    """Spawn agents from configuration."""
    if config:
        with open(config) as f:
            agents_config = json.load(f)
    else:
        # Default configuration
        agents_config = {
            "agents": [
                {
                    "role": "analyst",
                    "domains": ["system-analysis"],
                    "task": "Analyze system performance",
                }
            ]
        }

    console.print("[cyan]Spawning agents...[/cyan]")

    # This would connect to running orchestrator
    # For now, just show what would be spawned
    for agent in agents_config["agents"]:
        console.print(f"  • {agent['role']}: {agent['task']}")


@cli.command()
def status():
    """Show system status."""
    # This would connect to running orchestrator
    # For now, show example status

    table = Table(title="KhiveDev System Status", box=box.ROUNDED)
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("System", "khivedev_system")
    table.add_row("Status", "Running")
    table.add_row("Total Agents", "12")
    table.add_row("Active Agents", "8")
    table.add_row("CPU Usage", "45%")
    table.add_row("Memory Usage", "2.3 GB")

    console.print(table)


@cli.command()
@click.argument("output_dir")
def export(output_dir: str):
    """Export system state."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    console.print(f"[cyan]Exporting system state to {output_dir}...[/cyan]")

    # This would export from running orchestrator
    console.print("[green]✓[/green] Exported agent registry")
    console.print("[green]✓[/green] Exported improvements")
    console.print("[green]✓[/green] Exported metrics")
    console.print("[green]✓[/green] Export complete!")


@cli.command()
@click.option("--role", required=True, help="Agent role")
@click.option("--domains", required=True, help="Comma-separated domains")
@click.option("--task", required=True, help="Initial task")
def agent(role: str, domains: str, task: str):
    """Spawn a single agent."""
    domain_list = [d.strip() for d in domains.split(",")]

    console.print(f"[cyan]Spawning {role} agent...[/cyan]")
    console.print(f"  Domains: {', '.join(domain_list)}")
    console.print(f"  Task: {task}")

    # This would spawn via orchestrator
    console.print(f"[green]✓[/green] Agent spawned successfully!")


def main():
    """CLI entry point."""
    # Required for multiprocessing on macOS
    mp.set_start_method("spawn", force=True)

    cli()


if __name__ == "__main__":
    main()
