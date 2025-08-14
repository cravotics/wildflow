"""
Data models for WildFlow DAG representation.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional, Any
from enum import Enum

from core.spec.models import StepDef, Spec


class NodeStatus(str, Enum):
    """Status of a DAG node."""
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class DAGNode:
    """Represents a single node in the workflow DAG."""
    
    step: StepDef
    dependencies: Set[str] = field(default_factory=set)
    dependents: Set[str] = field(default_factory=set)
    status: NodeStatus = NodeStatus.PENDING
    
    @property
    def id(self) -> str:
        """Get the node ID (same as step ID)."""
        return self.step.id
    
    @property
    def is_ready(self) -> bool:
        """Check if node is ready to execute (all dependencies completed)."""
        return self.status == NodeStatus.READY
    
    @property
    def is_terminal(self) -> bool:
        """Check if node is a terminal node (no dependents)."""
        return len(self.dependents) == 0
    
    @property
    def is_root(self) -> bool:
        """Check if node is a root node (no dependencies)."""
        return len(self.dependencies) == 0


@dataclass
class WorkflowDAG:
    """Represents the complete workflow as a directed acyclic graph."""
    
    nodes: Dict[str, DAGNode] = field(default_factory=dict)
    spec: Optional[Spec] = None
    
    def add_node(self, node: DAGNode) -> None:
        """Add a node to the DAG."""
        self.nodes[node.id] = node
    
    def add_dependency(self, dependent_id: str, dependency_id: str) -> None:
        """Add a dependency relationship between two nodes."""
        if dependent_id not in self.nodes or dependency_id not in self.nodes:
            raise ValueError(f"Both nodes must exist in DAG: {dependent_id}, {dependency_id}")
        
        self.nodes[dependent_id].dependencies.add(dependency_id)
        self.nodes[dependency_id].dependents.add(dependent_id)
    
    def get_node(self, node_id: str) -> Optional[DAGNode]:
        """Get a node by ID."""
        return self.nodes.get(node_id)
    
    def get_root_nodes(self) -> List[DAGNode]:
        """Get all root nodes (nodes with no dependencies)."""
        return [node for node in self.nodes.values() if node.is_root]
    
    def get_terminal_nodes(self) -> List[DAGNode]:
        """Get all terminal nodes (nodes with no dependents)."""
        return [node for node in self.nodes.values() if node.is_terminal]
    
    def get_ready_nodes(self) -> List[DAGNode]:
        """Get all nodes that are ready to execute."""
        return [node for node in self.nodes.values() if node.is_ready]
    
    def get_dependencies(self, node_id: str) -> Set[str]:
        """Get direct dependencies of a node."""
        node = self.get_node(node_id)
        return node.dependencies if node else set()
    
    def get_dependents(self, node_id: str) -> Set[str]:
        """Get direct dependents of a node."""
        node = self.get_node(node_id)
        return node.dependents if node else set()
    
    def get_all_dependencies(self, node_id: str) -> Set[str]:
        """Get all transitive dependencies of a node."""
        visited = set()
        to_visit = [node_id]
        
        while to_visit:
            current = to_visit.pop()
            if current in visited:
                continue
            
            visited.add(current)
            node = self.get_node(current)
            if node:
                to_visit.extend(node.dependencies)
        
        visited.discard(node_id)  # Remove the node itself
        return visited
    
    def get_all_dependents(self, node_id: str) -> Set[str]:
        """Get all transitive dependents of a node."""
        visited = set()
        to_visit = [node_id]
        
        while to_visit:
            current = to_visit.pop()
            if current in visited:
                continue
            
            visited.add(current)
            node = self.get_node(current)
            if node:
                to_visit.extend(node.dependents)
        
        visited.discard(node_id)  # Remove the node itself
        return visited
    
    def node_count(self) -> int:
        """Get the total number of nodes."""
        return len(self.nodes)
    
    def edge_count(self) -> int:
        """Get the total number of edges (dependencies)."""
        return sum(len(node.dependencies) for node in self.nodes.values())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert DAG to dictionary representation."""
        return {
            "nodes": {
                node_id: {
                    "step_id": node.step.id,
                    "uses": node.step.uses,
                    "dependencies": list(node.dependencies),
                    "dependents": list(node.dependents),
                    "status": node.status.value
                }
                for node_id, node in self.nodes.items()
            },
            "stats": {
                "node_count": self.node_count(),
                "edge_count": self.edge_count(),
                "root_nodes": [node.id for node in self.get_root_nodes()],
                "terminal_nodes": [node.id for node in self.get_terminal_nodes()]
            }
        }


@dataclass
class CycleDetectionResult:
    """Result of cycle detection analysis."""
    
    has_cycles: bool
    cycles: List[List[str]] = field(default_factory=list)
    
    def __bool__(self) -> bool:
        """Return True if cycles were found."""
        return self.has_cycles


@dataclass
class DAGAnalysis:
    """Analysis results for a workflow DAG."""
    
    dag: WorkflowDAG
    is_valid: bool = True
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    cycle_detection: Optional[CycleDetectionResult] = None
    topological_order: List[str] = field(default_factory=list)
    critical_path: List[str] = field(default_factory=list)
    
    def add_error(self, error: str) -> None:
        """Add an error to the analysis."""
        self.errors.append(error)
        self.is_valid = False
    
    def add_warning(self, warning: str) -> None:
        """Add a warning to the analysis."""
        self.warnings.append(warning)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert analysis to dictionary representation."""
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "has_cycles": self.cycle_detection.has_cycles if self.cycle_detection else False,
            "cycles": self.cycle_detection.cycles if self.cycle_detection else [],
            "topological_order": self.topological_order,
            "critical_path": self.critical_path,
            "dag_stats": self.dag.to_dict()["stats"]
        }