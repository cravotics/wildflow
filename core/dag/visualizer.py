"""
DAG visualization utilities for WildFlow.

This module provides functions to visualize workflow DAGs in various formats
including text-based representations and graph descriptions.
"""

from typing import List, Dict, Set, Optional
from .models import WorkflowDAG, DAGAnalysis


class DAGVisualizer:
    """Visualizes workflow DAGs in various formats."""
    
    def __init__(self):
        pass
    
    def to_text(self, dag: WorkflowDAG, show_details: bool = False) -> str:
        """
        Generate a text representation of the DAG.
        
        Args:
            dag: WorkflowDAG to visualize
            show_details: Whether to show detailed step information
            
        Returns:
            String representation of the DAG
        """
        lines = []
        lines.append("Workflow DAG")
        lines.append("=" * 50)
        
        # Show basic stats
        lines.append(f"Nodes: {dag.node_count()}")
        lines.append(f"Edges: {dag.edge_count()}")
        lines.append("")
        
        # Show nodes in topological order if possible
        from .builder import topo_sort
        try:
            node_order = topo_sort(dag)
        except:
            node_order = list(dag.nodes.keys())
        
        lines.append("Execution Order:")
        lines.append("-" * 20)
        
        for i, node_id in enumerate(node_order, 1):
            node = dag.get_node(node_id)
            if node:
                prefix = f"{i:2d}. "
                if show_details:
                    lines.append(f"{prefix}{node_id}")
                    lines.append(f"    Uses: {node.step.uses}")
                    if node.dependencies:
                        deps = ", ".join(sorted(node.dependencies))
                        lines.append(f"    Depends on: {deps}")
                    if node.step.schema_:
                        lines.append(f"    Schema: {node.step.schema_}")
                    if node.step.invariants:
                        lines.append(f"    Invariants: {len(node.step.invariants)}")
                    lines.append("")
                else:
                    deps_str = ""
                    if node.dependencies:
                        deps = ", ".join(sorted(node.dependencies))
                        deps_str = f" (depends on: {deps})"
                    lines.append(f"{prefix}{node_id}: {node.step.uses}{deps_str}")
        
        return "\n".join(lines)
    
    def to_mermaid(self, dag: WorkflowDAG) -> str:
        """
        Generate a Mermaid diagram representation of the DAG.
        
        Args:
            dag: WorkflowDAG to visualize
            
        Returns:
            Mermaid diagram syntax
        """
        lines = []
        lines.append("graph TD")
        
        # Add nodes with labels
        for node_id, node in dag.nodes.items():
            # Clean up the uses string for display
            uses_display = node.step.uses.replace(":", "_")
            label = f"{node_id}[{node_id}<br/>{node.step.uses}]"
            
            # Add styling based on step type
            if node.step.uses.startswith("llm:"):
                lines.append(f"    {label}")
                lines.append(f"    {node_id} --> {node_id}_style{{LLM}}")
                lines.append(f"    classDef llm fill:#e1f5fe,stroke:#01579b")
                lines.append(f"    class {node_id} llm")
            elif node.step.uses.startswith("python:"):
                lines.append(f"    {label}")
                lines.append(f"    classDef python fill:#f3e5f5,stroke:#4a148c")
                lines.append(f"    class {node_id} python")
            elif node.step.uses.startswith("mcp:"):
                lines.append(f"    {label}")
                lines.append(f"    classDef mcp fill:#e8f5e8,stroke:#1b5e20")
                lines.append(f"    class {node_id} mcp")
            else:
                lines.append(f"    {label}")
        
        lines.append("")
        
        # Add edges
        for node_id, node in dag.nodes.items():
            for dep_id in sorted(node.dependencies):
                lines.append(f"    {dep_id} --> {node_id}")
        
        return "\n".join(lines)
    
    def to_dot(self, dag: WorkflowDAG) -> str:
        """
        Generate a Graphviz DOT representation of the DAG.
        
        Args:
            dag: WorkflowDAG to visualize
            
        Returns:
            DOT format string
        """
        lines = []
        lines.append("digraph WorkflowDAG {")
        lines.append("    rankdir=TD;")
        lines.append("    node [shape=box, style=rounded];")
        lines.append("")
        
        # Add nodes with styling
        for node_id, node in dag.nodes.items():
            label = f"{node_id}\\n{node.step.uses}"
            
            # Style based on step type
            if node.step.uses.startswith("llm:"):
                color = "lightblue"
            elif node.step.uses.startswith("python:"):
                color = "lightgreen"
            elif node.step.uses.startswith("mcp:"):
                color = "lightyellow"
            else:
                color = "lightgray"
            
            lines.append(f'    {node_id} [label="{label}", fillcolor={color}, style=filled];')
        
        lines.append("")
        
        # Add edges
        for node_id, node in dag.nodes.items():
            for dep_id in sorted(node.dependencies):
                lines.append(f"    {dep_id} -> {node_id};")
        
        lines.append("}")
        return "\n".join(lines)
    
    def to_ascii_tree(self, dag: WorkflowDAG) -> str:
        """
        Generate an ASCII tree representation of the DAG.
        
        This works best for tree-like DAGs. For complex DAGs with
        multiple dependencies, it may not be as clear.
        
        Args:
            dag: WorkflowDAG to visualize
            
        Returns:
            ASCII tree representation
        """
        lines = []
        visited = set()
        
        def render_node(node_id: str, prefix: str = "", is_last: bool = True) -> None:
            if node_id in visited:
                lines.append(f"{prefix}{'└── ' if is_last else '├── '}{node_id} (already shown)")
                return
            
            visited.add(node_id)
            node = dag.get_node(node_id)
            if not node:
                return
            
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{node_id}: {node.step.uses}")
            
            # Show dependents
            dependents = sorted(node.dependents)
            for i, dependent_id in enumerate(dependents):
                is_last_child = (i == len(dependents) - 1)
                child_prefix = prefix + ("    " if is_last else "│   ")
                render_node(dependent_id, child_prefix, is_last_child)
        
        # Start with root nodes
        root_nodes = sorted([node.id for node in dag.get_root_nodes()])
        
        if not root_nodes:
            lines.append("No root nodes found (possible cycle)")
            return "\n".join(lines)
        
        lines.append("Workflow Tree:")
        for i, root_id in enumerate(root_nodes):
            is_last_root = (i == len(root_nodes) - 1)
            render_node(root_id, "", is_last_root)
            if not is_last_root:
                lines.append("")
        
        return "\n".join(lines)


def visualize_dag(dag: WorkflowDAG, format: str = "text", **kwargs) -> str:
    """
    Convenience function to visualize a DAG in the specified format.
    
    Args:
        dag: WorkflowDAG to visualize
        format: Output format ("text", "mermaid", "dot", "tree")
        **kwargs: Additional arguments for the visualizer
        
    Returns:
        String representation in the specified format
    """
    visualizer = DAGVisualizer()
    
    if format == "text":
        return visualizer.to_text(dag, **kwargs)
    elif format == "mermaid":
        return visualizer.to_mermaid(dag)
    elif format == "dot":
        return visualizer.to_dot(dag)
    elif format == "tree":
        return visualizer.to_ascii_tree(dag)
    else:
        raise ValueError(f"Unsupported format: {format}")


def visualize_analysis(analysis: DAGAnalysis) -> str:
    """
    Generate a text summary of DAG analysis results.
    
    Args:
        analysis: DAGAnalysis to summarize
        
    Returns:
        Formatted analysis summary
    """
    lines = []
    lines.append("DAG Analysis Results")
    lines.append("=" * 40)
    
    # Overall status
    status = "✅ VALID" if analysis.is_valid else "❌ INVALID"
    lines.append(f"Status: {status}")
    lines.append("")
    
    # Errors
    if analysis.errors:
        lines.append("Errors:")
        for error in analysis.errors:
            lines.append(f"  • {error}")
        lines.append("")
    
    # Warnings
    if analysis.warnings:
        lines.append("Warnings:")
        for warning in analysis.warnings:
            lines.append(f"  • {warning}")
        lines.append("")
    
    # Cycle information
    if analysis.cycle_detection:
        if analysis.cycle_detection.has_cycles:
            lines.append("Cycles Detected:")
            for i, cycle in enumerate(analysis.cycle_detection.cycles, 1):
                cycle_str = " → ".join(cycle + [cycle[0]])
                lines.append(f"  {i}. {cycle_str}")
        else:
            lines.append("✅ No cycles detected")
        lines.append("")
    
    # Execution order
    if analysis.topological_order:
        lines.append("Execution Order:")
        for i, step_id in enumerate(analysis.topological_order, 1):
            lines.append(f"  {i}. {step_id}")
        lines.append("")
    
    # Critical path
    if analysis.critical_path:
        lines.append(f"Critical Path ({len(analysis.critical_path)} steps):")
        for i, step_id in enumerate(analysis.critical_path, 1):
            lines.append(f"  {i}. {step_id}")
        lines.append("")
    
    # DAG statistics
    dag_stats = analysis.dag.to_dict()["stats"]
    lines.append("Statistics:")
    lines.append(f"  Nodes: {dag_stats['node_count']}")
    lines.append(f"  Edges: {dag_stats['edge_count']}")
    lines.append(f"  Root nodes: {len(dag_stats['root_nodes'])}")
    lines.append(f"  Terminal nodes: {len(dag_stats['terminal_nodes'])}")
    
    return "\n".join(lines)