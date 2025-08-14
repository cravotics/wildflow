# WildFlow

WildFlow turns a short YAML spec into a running, monitored, and self-healing workflow. It uses Kiro for spec-to-code and hooks, Temporal for durability, PydanticAI for typed LLM steps, and MCP tools for safe integrations.

## Features

- **Spec IQ**: Natural language spec to typed DAG with static checks, dry-run simulator, and invariant prompts
- **Self-healing guardrails**: PydanticAI output validation plus step-level invariants. On failure, Kiro proposes a spec or code patch and opens a PR
- **Cost and time planner**: Pre-run budget estimates and live budget enforcement
- **Shadow and time-travel runs**: Deterministic replay and A/B comparison for spec changes
- **Policy and safety**: Sandboxed tool calls, RBAC, audit log, signed step manifests
- **Blueprints**: Importable spec templates for common workflows

## Quick Start

### Prerequisites

- Python 3.11+
- Node 20+ (for UI)
- Docker Desktop

### Installation

```bash
# 1) Clone and install
git clone <your repo> wildflow && cd wildflow
python -m venv .venv && source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# 2) Start infrastructure
docker compose -f infra/docker/compose.yaml up -d

# 3) Run services
uvicorn apps.api.main:app --reload --port 8000
python apps.worker.worker.py  # in a second terminal

# For Streamlit UI:
streamlit run apps/ui/main.py
```

### Try a Blueprint

1. Open the UI at http://localhost:8501
2. Load `blueprints/daily-report.yaml`
3. Click Validate, then Run
4. Approve the paused step when prompted

## Architecture

WildFlow follows a microservices architecture:

- **API Service** (`apps/api/`) - FastAPI REST API
- **Worker Service** (`apps/worker/`) - Temporal workers
- **UI Service** (`apps/ui/`) - Streamlit web interface
- **Core Libraries** (`core/`) - Shared business logic

## Development

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
pytest

# Code formatting and linting
ruff check .
ruff format .

# Type checking
mypy .

# Pre-commit hooks
pre-commit install
```

## Documentation

- [Architecture Overview](docs/architecture.md)
- [YAML Spec Reference](docs/spec-reference.md)
- [API Documentation](docs/api.md)
- [Deployment Guide](docs/deployment.md)

## License

MIT License - see [LICENSE](LICENSE) file for details.