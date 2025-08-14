# Design Document

## Overview

WildFlow is a production-ready workflow orchestration platform that transforms YAML specifications into durable, monitored, and self-healing workflows. The system follows a microservices architecture with clear separation between the API layer, workflow orchestration, agent execution, and storage components.

The platform leverages proven technologies: FastAPI for the REST API, Temporal for durable workflow orchestration, PydanticAI for typed LLM interactions, and MCP (Model Context Protocol) for safe tool integrations. The design emphasizes developer experience, cost control, and operational reliability.

## Architecture

### High-Level Architecture

```mermaid
graph TB
    UI[Next.js/Streamlit UI] --> API[FastAPI API]
    API --> Temporal[Temporal Server]
    API --> DB[(PostgreSQL)]
    API --> Cache[(Redis)]
    
    Temporal --> Worker[Temporal Workers]
    Worker --> Agents[PydanticAI Agents]
    Worker --> Tools[MCP Tools]
    Worker --> Storage[S3/R2/MinIO]
    
    Worker --> Observability[OpenTelemetry/Langfuse]
    API --> Auth[RBAC/Security]
    
    Kiro[Kiro Hooks] --> API
    Kiro --> Worker
```

### Service Architecture

The system is composed of three main services:

1. **API Service** (`apps/api/`) - FastAPI application handling REST endpoints, spec validation, and user management
2. **Worker Service** (`apps/worker/`) - Temporal workers executing workflow activities and managing agent interactions  
3. **UI Service** (`apps/ui/`) - Next.js or Streamlit frontend for spec editing, monitoring, and management

### Core Libraries

- **Spec Processing** (`core/spec/`) - YAML parsing, validation, and DAG construction
- **Runtime** (`core/runtime/`) - Step execution, reference resolution, and adapter management
- **Observability** (`core/observability/`) - OpenTelemetry and Langfuse integration
- **Security** (`core/security/`) - RBAC, audit logging, and sandboxing

## Components and Interfaces

### 1. Spec Processing Layer

**Purpose:** Parse, validate, and transform YAML specs into executable DAGs

**Key Components:**
- `SpecParser`: Validates YAML against Pydantic v2 schema
- `DAGBuilder`: Constructs directed acyclic graph from step dependencies  
- `StaticAnalyzer`: Performs cycle detection and invariant validation
- `CostEstimator`: Predicts resource usage based on historical data

**Interfaces:**
```python
class SpecProcessor:
    def validate_spec(self, yaml_content: str) -> ValidationResult
    def build_dag(self, spec: Spec) -> WorkflowDAG
    def estimate_cost(self, dag: WorkflowDAG) -> CostEstimate
```

### 2. Workflow Orchestration Layer

**Purpose:** Execute workflows durably using Temporal with proper error handling and recovery

**Key Components:**
- `RunSpecWorkflow`: Main Temporal workflow coordinating step execution
- `StepExecutor`: Temporal activity executing individual workflow steps
- `ApprovalManager`: Handles human approval requirements with signals
- `RetryPolicy`: Configures exponential backoff and failure handling

**Interfaces:**
```python
@workflow.defn
class RunSpecWorkflow:
    async def run(self, spec: dict, run_id: str) -> WorkflowResult
    
    @workflow.signal
    def approve(self, step_id: str) -> None
    
    @workflow.query  
    def get_status(self) -> WorkflowStatus
```

### 3. Agent and Tool Integration Layer

**Purpose:** Execute LLM agents and external tools with type safety and sandboxing

**Key Components:**
- `AgentRegistry`: Manages PydanticAI agents with typed outputs
- `MCPAdapter`: Interfaces with MCP tools in sandboxed environments
- `PythonAdapter`: Executes Python functions with input validation
- `OutputValidator`: Validates agent outputs against Pydantic schemas

**Interfaces:**
```python
class StepExecutor:
    async def execute_llm_step(self, step: StepDef, inputs: dict) -> dict
    async def execute_python_step(self, step: StepDef, inputs: dict) -> dict  
    async def execute_mcp_step(self, step: StepDef, inputs: dict) -> dict
```

### 4. Storage and Artifact Management

**Purpose:** Persist workflow artifacts with multi-backend support and lifecycle management

**Key Components:**
- `StorageManager`: Abstracts storage operations across backends
- `ArtifactStore`: Manages artifact metadata and access control
- `BackendFactory`: Creates storage clients for R2/S3/MinIO
- `LifecycleManager`: Handles artifact retention and cleanup

**Interfaces:**
```python
class StorageManager:
    async def store_artifact(self, artifact: Artifact, data: bytes) -> str
    async def retrieve_artifact(self, artifact_id: str) -> bytes
    async def list_artifacts(self, project_id: str) -> List[ArtifactMetadata]
```

### 5. Observability and Monitoring

**Purpose:** Provide comprehensive visibility into workflow execution and system health

**Key Components:**
- `TracingManager`: OpenTelemetry span creation and context propagation
- `MetricsCollector`: Captures performance and cost metrics
- `PhoenixIntegration`: Sends LLM traces to Phoenix for prompt analysis and embedding visualization
- `AlertManager`: Triggers notifications for failures and budget overruns

**Interfaces:**
```python
class ObservabilityManager:
    def start_workflow_span(self, workflow_id: str) -> Span
    def record_step_metrics(self, step_id: str, metrics: StepMetrics) -> None
    def send_llm_trace(self, trace: LLMTrace) -> None
    def log_to_phoenix(self, prompt: str, response: str, metadata: dict) -> None
```

## Data Models

### Core Spec Models

```python
class Spec(BaseModel):
    version: str
    project: Project
    models: Optional[Models] = None
    storage: Optional[StorageCfg] = None
    inputs: List[InputDef] = []
    steps: List[StepDef]
    artifacts: List[ArtifactDef] = []

class StepDef(BaseModel):
    id: str
    uses: str  # llm:agent_name, python:function_name, mcp:tool_name
    schema: Optional[str] = None
    with_: Dict[str, Any] = Field(alias="with")
    invariants: List[str] = []
    approvals: Dict[str, Any] = {}
```

### Runtime Models

```python
class WorkflowRun(BaseModel):
    id: str
    project_id: str
    spec_version: str
    status: WorkflowStatus
    started_at: datetime
    completed_at: Optional[datetime]
    cost: CostBreakdown
    artifacts: List[str]

class StepResult(BaseModel):
    step_id: str
    status: StepStatus
    output: Dict[str, Any]
    metrics: StepMetrics
    error: Optional[str] = None
```

### Agent Schemas

```python
class SummaryOut(BaseModel):
    text: str
    markdown: Optional[str] = None
    toplines: List[str] = []

class EmailOut(BaseModel):
    subject: str
    body: str
    recipients: List[str] = []
```

## Error Handling

### Error Categories

1. **Spec Validation Errors**: Invalid YAML syntax, missing fields, schema violations
2. **Runtime Errors**: Step execution failures, timeout errors, resource exhaustion
3. **Integration Errors**: Agent failures, MCP tool errors, storage issues
4. **Policy Violations**: Budget overruns, permission denials, invariant failures

### Error Recovery Strategies

1. **Automatic Retry**: Temporal handles transient failures with exponential backoff
2. **Self-Healing**: Kiro hooks analyze failures and propose spec/code fixes
3. **Human Intervention**: Pause workflows for manual approval when automated recovery fails
4. **Graceful Degradation**: Continue workflow execution when non-critical steps fail

### Error Propagation

```python
class WorkflowError(Exception):
    step_id: str
    error_type: ErrorType
    message: str
    context: Dict[str, Any]
    recoverable: bool
```

## Testing Strategy

### Unit Testing

- **Spec Processing**: Test YAML parsing, validation, and DAG construction
- **Agent Integration**: Test PydanticAI agents with mocked LLM responses
- **Storage Operations**: Test artifact storage/retrieval with local backends
- **Security**: Test RBAC enforcement and sandboxing mechanisms

### Integration Testing

- **Workflow Execution**: Test end-to-end workflow runs with Temporal test server
- **MCP Tools**: Test tool integrations with mock MCP servers
- **Storage Backends**: Test against real R2/S3/MinIO instances
- **Observability**: Verify OpenTelemetry spans and Langfuse traces

### Contract Testing

- **API Contracts**: Ensure API responses match OpenAPI specifications
- **MCP Contracts**: Verify MCP tool interfaces remain stable
- **Storage Contracts**: Test storage backend compatibility

### Performance Testing

- **Load Testing**: Simulate concurrent workflow executions
- **Cost Modeling**: Validate cost estimation accuracy
- **Resource Usage**: Monitor memory and CPU consumption under load

### End-to-End Testing

- **Blueprint Workflows**: Test complete workflows using provided blueprints
- **Shadow Runs**: Verify deterministic replay and comparison features
- **Self-Healing**: Test automatic error recovery and fix proposals

## Security Considerations

### Authentication and Authorization

- **RBAC Implementation**: Role-based access control with project-scoped permissions
- **Service Accounts**: Machine-to-machine authentication for automated workflows
- **Token Management**: Secure storage and rotation of API keys and secrets

### Sandboxing and Isolation

- **Container Isolation**: Run MCP tools in separate containers with resource limits
- **Network Policies**: Restrict outbound connections from sandboxed environments
- **File System Access**: Limit file system access to designated directories

### Audit and Compliance

- **Audit Logging**: Comprehensive logging of all user actions and system events
- **Data Encryption**: Encrypt sensitive data at rest and in transit
- **Compliance**: Support for SOC2, GDPR, and other regulatory requirements

## Deployment Architecture

### Local Development

```yaml
# docker-compose.yml
services:
  temporal:
    image: temporalio/auto-setup:latest
  postgres:
    image: postgres:15
  redis:
    image: redis:7
  minio:
    image: minio/minio
  phoenix:
    image: arizephoenix/phoenix:latest
  prometheus:
    image: prom/prometheus:latest
  grafana:
    image: grafana/grafana:latest
```

### Production Deployment

- **Container Orchestration**: Kubernetes or Docker Swarm for service management
- **Load Balancing**: NGINX or cloud load balancers for API traffic distribution
- **Database**: Managed PostgreSQL with read replicas for scalability
- **Storage**: Cloud-native object storage (R2, S3) with CDN integration
- **Monitoring**: Prometheus/Grafana stack with custom dashboards

### Scaling Considerations

- **Horizontal Scaling**: Multiple worker instances for parallel workflow execution
- **Database Sharding**: Partition workflow data by project or time ranges
- **Caching Strategy**: Redis for frequently accessed specs and metadata
- **CDN Integration**: Cache static assets and frequently accessed artifacts