"""
DAG builder for WildFlow workflows.

This module constructs directed acyclic graphs from WildFlow specifications
by analyzing step dependencies through reference patterns.
"""

import re
from typing import Dict, Set, List, Optional, Any

from core.spec.models import Spec, StepDef
from .models import WorkflowDAG, DAGNode, DAGAnalysis, CycleDetectionResult


class DAGBuilder:
    """Builds workflow DAGs from WildFlow specifications."""
    
    def __init__(self):
        self.step_reference_pattern = re.compile(r'\$\{steps\.([a-zA-Z_][a-zA-Z0-9_-]*)')
        self.input_reference_pattern = re.compile(r'\$\{inputs\.([a-zA-Z_][a-zA-Z0-9_-]*)')
    
    def build_dag(self, spec: Spec) -> WorkflowDAG:
        """
        Build a DAG from a WildFlow specification.
        
        Args:
            spec: Validated WildFlow specification
            
        Returns:
            WorkflowDAG representing the workflow
        """
        dag = WorkflowDAG(spec=spec)
        
        # Create nodes for all steps
        for step in spec.steps:
            node = DAGNode(step=step)
            dag.add_node(node)
        
        # Analyze dependencies and add edges
        step_dependencies = self._extract_step_dependencies(spec)
        
        for step_id, dependencies in step_dependencies.items():
            for dep_id in dependencies:
                if dep_id in dag.nodes:  # Only add if dependency exists
                    dag.add_dependency(step_id, dep_id)
        
        return dag
    
    def _extract_step_dependencies(self, spec: Spec) -> Dict[str, Set[str]]:
        """
        Extract step dependencies from the specification.
        
        Args:
            spec: WildFlow specification
            
        Returns:
            Dictionary mapping step IDs to their dependencies
        """
        dependencies = {}
        
        for step in spec.steps:
            step_deps = set()
            
            # Analyze step inputs for references
            step_deps.update(self._extract_step_references(step.with_))
            
            # Analyze invariants for references
            for invariant in step.invariants:
                step_deps.update(self._extract_step_references_from_string(invariant))
            
            dependencies[step.id] = step_deps
        
        return dependencies
    
    def _extract_step_references(self, data: Any) -> Set[str]:
        """Extract step references from nested data structure."""
        refs = set()
        
        if isinstance(data, str):
            refs.update(self._extract_step_references_from_string(data))
        elif isinstance(data, dict):
            for value in data.values():
                refs.update(self._extract_step_references(value))
        elif isinstance(data, list):
            for item in data:
                refs.update(self._extract_step_references(item))
        
        return refs
    
    def _extract_step_references_from_string(self, text: str) -> Set[str]:
        """Extract step references from a string using regex."""
        matches = self.step_reference_pattern.findall(text)
        return set(matches)


class DAGAnalyzer:
    """Analyzes workflow DAGs for validity and properties."""
    
    def analyze(self, dag: WorkflowDAG) -> DAGAnalysis:
        """
        Perform comprehensive analysis of a workflow DAG.
        
        Args:
            dag: WorkflowDAG to analyze
            
        Returns:
            DAGAnalysis with validation results and properties
        """
        analysis = DAGAnalysis(dag=dag)
        
        # Check for cycles
        cycle_result = self.detect_cycles(dag)
        analysis.cycle_detection = cycle_result
        
        if cycle_result.has_cycles:
            for cycle in cycle_result.cycles:
                analysis.add_error(f"Cycle detected: {' -> '.join(cycle + [cycle[0]])}")
        
        # Generate topological order if no cycles
        if not cycle_result.has_cycles:
            analysis.topological_order = self.topological_sort(dag)
            
            # Find critical path
            analysis.critical_path = self.find_critical_path(dag)
        
        # Validate DAG structure
        self._validate_dag_structure(dag, analysis)
        
        return analysis
    
    def detect_cycles(self, dag: WorkflowDAG) -> CycleDetectionResult:
        """
        Detect cycles in the DAG using DFS.
        
        Args:
            dag: WorkflowDAG to check
            
        Returns:
            CycleDetectionResult with cycle information
        """
        WHITE, GRAY, BLACK = 0, 1, 2
        colors = {node_id: WHITE for node_id in dag.nodes}
        cycles = []
        
        def dfs(node_id: str, path: List[str]) -> None:
            if colors[node_id] == GRAY:
                # Found a back edge - cycle detected
                cycle_start = path.index(node_id)
                cycle = path[cycle_start:] + [node_id]
                cycles.append(cycle)
                return
            
            if colors[node_id] == BLACK:
                return
            
            colors[node_id] = GRAY
            path.append(node_id)
            
            node = dag.get_node(node_id)
            if node:
                for dependent_id in node.dependents:
                    dfs(dependent_id, path)
            
            path.pop()
            colors[node_id] = BLACK
        
        # Start DFS from all unvisited nodes
        for node_id in dag.nodes:
            if colors[node_id] == WHITE:
                dfs(node_id, [])
        
        return CycleDetectionResult(
            has_cycles=len(cycles) > 0,
            cycles=cycles
        )
    
    def topological_sort(self, dag: WorkflowDAG) -> List[str]:
        """
        Perform topological sort using Kahn's algorithm.
        
        Args:
            dag: WorkflowDAG to sort
            
        Returns:
            List of node IDs in topological order
        """
        # Calculate in-degrees
        in_degree = {node_id: len(node.dependencies) for node_id, node in dag.nodes.items()}
        
        # Initialize queue with nodes having no dependencies
        queue = [node_id for node_id, degree in in_degree.items() if degree == 0]
        result = []
        
        while queue:
            # Sort queue for deterministic ordering
            queue.sort()
            current = queue.pop(0)
            result.append(current)
            
            # Update in-degrees of dependents
            node = dag.get_node(current)
            if node:
                for dependent_id in node.dependents:
                    in_degree[dependent_id] -= 1
                    if in_degree[dependent_id] == 0:
                        queue.append(dependent_id)
        
        return result
    
    def find_critical_path(self, dag: WorkflowDAG) -> List[str]:
        """
        Find the critical path (longest path) through the DAG.
        
        For now, this assumes all steps have equal weight.
        In the future, this could use estimated execution times.
        
        Args:
            dag: WorkflowDAG to analyze
            
        Returns:
            List of node IDs representing the critical path
        """
        # Use topological order for dynamic programming
        topo_order = self.topological_sort(dag)
        
        # Calculate longest distances
        distances = {node_id: 0 for node_id in dag.nodes}
        predecessors = {node_id: None for node_id in dag.nodes}
        
        for node_id in topo_order:
            node = dag.get_node(node_id)
            if node:
                for dependent_id in node.dependents:
                    new_distance = distances[node_id] + 1
                    if new_distance > distances[dependent_id]:
                        distances[dependent_id] = new_distance
                        predecessors[dependent_id] = node_id
        
        # Find the terminal node with maximum distance
        terminal_nodes = dag.get_terminal_nodes()
        if not terminal_nodes:
            return []
        
        max_node = max(terminal_nodes, key=lambda n: distances[n.id])
        
        # Reconstruct path
        path = []
        current = max_node.id
        while current is not None:
            path.append(current)
            current = predecessors[current]
        
        path.reverse()
        return path
    
    def _validate_dag_structure(self, dag: WorkflowDAG, analysis: DAGAnalysis) -> None:
        """Validate DAG structure and add warnings/errors."""
        
        # Check for isolated nodes
        for node in dag.nodes.values():
            if node.is_root and node.is_terminal and dag.node_count() > 1:
                analysis.add_warning(f"Step '{node.id}' is isolated (no dependencies or dependents)")
        
        # Check for missing dependencies
        for node in dag.nodes.values():
            for dep_id in node.dependencies:
                if dep_id not in dag.nodes:
                    analysis.add_error(f"Step '{node.id}' depends on non-existent step '{dep_id}'")
        
        # Check for very long chains
        if len(analysis.critical_path) > 20:
            analysis.add_warning(f"Critical path is very long ({len(analysis.critical_path)} steps)")
        
        # Check for very wide parallelism
        root_count = len(dag.get_root_nodes())
        if root_count > 10:
            analysis.add_warning(f"Many parallel root steps ({root_count})")


def build_dag(spec: Spec) -> WorkflowDAG:
    """
    Convenience function to build a DAG from a specification.
    
    Args:
        spec: WildFlow specification
        
    Returns:
        WorkflowDAG representing the workflow
    """
    builder = DAGBuilder()
    return builder.build_dag(spec)


def analyze_dag(dag: WorkflowDAG) -> DAGAnalysis:
    """
    Convenience function to analyze a DAG.
    
    Args:
        dag: WorkflowDAG to analyze
        
    Returns:
        DAGAnalysis with validation results
    """
    analyzer = DAGAnalyzer()
    return analyzer.analyze(dag)


def topo_sort(dag: WorkflowDAG) -> List[str]:
    """
    Convenience function for topological sorting.
    
    Args:
        dag: WorkflowDAG to sort
        
    Returns:
        List of node IDs in topological order
    """
    analyzer = DAGAnalyzer()
    return analyzer.topological_sort(dag)