# KhiveDev - Revolutionary Agent Orchestration Built on LionAGI

KhiveDev is a pure LionAGI implementation of recursive agent orchestration,
where agents can spawn other agents in a true multi-process environment with
native persistence.

## 🌟 Key Features

- **True Recursive Spawning**: Agents can create child agents without
  constraints
- **Process Isolation**: Each agent runs in its own process with fault tolerance
- **Native Persistence**: Leverages lionagi's Pile + pydapter for automatic
  state management
- **Mail-Based Communication**: Built on lionagi's proven mail system
- **Self-Modifying System**: Agents can analyze and improve the system while
  running
- **Resource Governance**: Smart limits prevent runaway agent spawning
- **Database Backing**: Full persistence with PostgreSQL, Qdrant, and Neo4j
  support

<img width="1067" height="1359" alt="image" src="https://github.com/user-attachments/assets/76a904aa-5d45-4ee6-a9ac-7df616218e10" />



## 🏗️ Architecture

```
🎭 RecursiveOrchestrator
├── 🤖 Agent Process (analyst)
│   ├── 🍀 Child Agent (implementer)
│   └── 🍀 Child Agent (tester)
├── 🤖 Agent Process (architect)
│   └── 🍀 Child Agent (optimizer)
└── 📊 Persistent State (Pile + Adapters)
    ├── PostgreSQL (state & memories)
    ├── Qdrant (vector search)
    └── Neo4j (agent lineage graph)
```

## 🚀 Quick Start

### Installation

```bash
# Basic installation
pip install -e .

# With all persistence backends
pip install -e ".[all]"

# With specific backends
pip install -e ".[postgres]"  # PostgreSQL support
pip install -e ".[vector]"    # Qdrant vector search
pip install -e ".[graph]"     # Neo4j graph database
```

### Basic Usage

```python
import asyncio
from khivedev import RecursiveOrchestrator, RecursiveAgent

async def run_system():
    # Create orchestrator
    orchestrator = RecursiveOrchestrator(
        "my_khivedev_system",
        persistence_config={
            "postgres_dsn": "postgresql://user:pass@localhost/khivedev",
            "postgres_enabled": True
        }
    )

    # Spawn initial analyst agent
    analyst_id = await orchestrator.spawn_agent(
        role="analyst",
        domains=["system-analysis", "improvement-identification"],
        initial_task="Analyze the system and spawn agents to implement improvements"
    )

    # Run the orchestrator
    await orchestrator.run()

# Start the system
asyncio.run(run_system())
```

## 🧬 Agent Roles

### Built-in Roles

- **orchestrator**: System coordinator with spawn authority
- **analyst**: Analyzes system and identifies improvements
- **implementer**: Implements code changes
- **tester**: Tests and validates changes

### Agent Capabilities

```python
class AgentCapability(Enum):
    SPAWN_AGENTS = "spawn_agents"       # Can create child agents
    MODIFY_CODE = "modify_code"         # Can change system code
    ANALYZE_SYSTEM = "analyze_system"   # Can analyze for improvements
    RUN_TESTS = "run_tests"            # Can execute tests
    SAVE_STATE = "save_state"          # Can persist state
```

## 💾 Persistence

KhiveDev uses lionagi's Pile for all persistence needs:

```python
# Agent memories automatically persisted
memory = AgentMemory(
    agent_id=self.agent_id,
    content="Discovered optimization opportunity",
    memory_type=MemoryType.ANALYSIS
)
await self.memories.ainclude(memory)  # Saved to PostgreSQL!

# Export state to various formats
await self.memories.to_json_file("memories.json")
await self.spawn_records.to_csv_file("spawns.csv")
await self.metrics.to_df().to_parquet("metrics.parquet")
```

## 📬 Communication

Agents communicate via lionagi's mail system:

```python
# Send analysis request
mail = Mail(
    sender=self.agent_id,
    recipient=target_agent_id,
    package=Package(
        category=PackageCategory.TOOL,
        item={
            "type": ImprovementProtocol.ANALYSIS_REQUEST,
            "target_area": "performance"
        }
    )
)
self.main_branch.send(mail)
```

## 🔧 Configuration

### Resource Limits

```python
limits = ResourceLimits(
    max_agents=50,              # Maximum total agents
    max_depth=5,                # Maximum hierarchy depth
    max_children_per_agent=5,   # Children per agent
    max_memory_gb=16.0,         # Memory limit
    spawn_cooldown_seconds=10.0 # Spawn rate limit
)
```

### Persistence Configuration

```python
persistence_config = {
    # PostgreSQL
    "postgres_enabled": True,
    "postgres_dsn": "postgresql://user:pass@localhost/khivedev",

    # Qdrant vector search
    "vector_enabled": True,
    "qdrant_url": "http://localhost:6333",

    # Neo4j graph database
    "graph_enabled": True,
    "neo4j_uri": "bolt://localhost:7687"
}
```

## 🎯 Advanced Usage

### Custom Agent Role

```python
from khivedev.core.agent import AgentRole, AGENT_ROLES

# Define custom role
AGENT_ROLES["optimizer"] = AgentRole(
    name="optimizer",
    description="Optimizes system performance",
    capabilities={
        AgentCapability.ANALYZE_SYSTEM,
        AgentCapability.MODIFY_CODE,
        AgentCapability.RUN_TESTS
    },
    preferred_children=["tester"]
)
```

### Monitoring System Status

```python
# Get system status
status = orchestrator.get_status()
print(f"Total agents: {status['total_agents']}")
print(f"Active agents: {status['active_agents']}")
print(f"Improvements: {status['total_improvements']}")

# Access agent registry
for agent in orchestrator.agent_registry.values():
    print(f"{agent.role}: {agent.status} (children: {len(agent.children)})")
```

## 🏗️ Development

### Running Tests

```bash
pytest tests/
```

### Code Quality

```bash
# Format code
black src/

# Lint
ruff check src/

# Type checking
mypy src/
```

## 📚 Documentation

- [Architecture Overview](docs/architecture.md)
- [Agent Development Guide](docs/agents.md)
- [Persistence Patterns](docs/persistence.md)
- [Communication Protocols](docs/protocols.md)

## 🤝 Contributing

KhiveDev is part of the Lion ecosystem developed by HaiyangLi (Ocean).
Contributions welcome!

## 📄 License

Apache-2.0 License - see LICENSE file

---

**KhiveDev**: Where agents create agents, and systems evolve themselves. 🧬
