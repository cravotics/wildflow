"""
Unit tests for DAG models.
"""

import pytest
from core.dag.models import DAGNode, WorkflowDAG, NodeStatus, CycleDetectionResult, DAGAnalysis
from core.spec.models import StepDef


class TestDAGNode:
    """Test DAGNode functionality."""
    
    def test_create_node(self):
        step = StepDef(id="test_step", uses="llm:summarize")
        node = DAGNode(step=step)
        
        assert node.id == "test_step"
        assert node.step.uses == "llm:summarize"
        assert node.status == NodeStatus.PENDING
        assert len(node.dependencies) == 0
        assert len(node.dependents) == 0
    
    def test_node_properties(self):
        step = StepDef(id="test_step", uses="llm:summarize")
        node = DAGNode(step=step)
        
        # Initially root and terminal
        assert node.is_root
        assert node.is_terminal
        assert not node.is_ready
        
        # Add dependencies
        node.dependencies.add("dep1")
        assert not node.is_root
        assert node.is_terminal
        
        # Add dependents
        node.dependents.add("dep2")
        assert not node.is_root
        assert not node.is_terminal
        
        # Set ready status
        node.status = NodeStatus.READY
        assert node.is_ready


class TestWorkflowDAG:
    """Test WorkflowDAG functionality."""
    
    def setup_method(self):
        self.dag = WorkflowDAG()
        
        # Create test steps
        self.step1 = StepDef(id="step1", uses="python:process")
        self.step2 = StepDef(id="step2", uses="llm:summarize")
        self.step3 = StepDef(id="step3", uses="mcp:send")
        
        # Create nodes
        self.node1 = DAGNode(step=self.step1)
        self.node2 = DAGNode(step=self.step2)
        self.node3 = DAGNode(step=self.step3)
    
    def test_add_nodes(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        
        assert len(self.dag.nodes) == 2
        assert "step1" in self.dag.nodes
        assert "step2" in self.dag.nodes
        assert self.dag.get_node("step1") == self.node1
        assert self.dag.get_node("step2") == self.node2
    
    def test_add_dependencies(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        
        # step2 depends on step1
        self.dag.add_dependency("step2", "step1")
        
        assert "step1" in self.node2.dependencies
        assert "step2" in self.node1.dependents
        assert self.dag.get_dependencies("step2") == {"step1"}
        assert self.dag.get_dependents("step1") == {"step2"}
    
    def test_add_dependency_nonexistent_node(self):
        self.dag.add_node(self.node1)
        
        with pytest.raises(ValueError):
            self.dag.add_dependency("step1", "nonexistent")
    
    def test_get_root_nodes(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        self.dag.add_node(self.node3)
        
        # step2 depends on step1, step3 depends on step2
        self.dag.add_dependency("step2", "step1")
        self.dag.add_dependency("step3", "step2")
        
        root_nodes = self.dag.get_root_nodes()
        assert len(root_nodes) == 1
        assert root_nodes[0].id == "step1"
    
    def test_get_terminal_nodes(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        self.dag.add_node(self.node3)
        
        # step2 depends on step1, step3 depends on step2
        self.dag.add_dependency("step2", "step1")
        self.dag.add_dependency("step3", "step2")
        
        terminal_nodes = self.dag.get_terminal_nodes()
        assert len(terminal_nodes) == 1
        assert terminal_nodes[0].id == "step3"
    
    def test_get_all_dependencies(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        self.dag.add_node(self.node3)
        
        # Chain: step1 -> step2 -> step3
        self.dag.add_dependency("step2", "step1")
        self.dag.add_dependency("step3", "step2")
        
        # step3 should have transitive dependencies on both step1 and step2
        all_deps = self.dag.get_all_dependencies("step3")
        assert all_deps == {"step1", "step2"}
        
        # step2 should only depend on step1
        all_deps = self.dag.get_all_dependencies("step2")
        assert all_deps == {"step1"}
        
        # step1 has no dependencies
        all_deps = self.dag.get_all_dependencies("step1")
        assert all_deps == set()
    
    def test_get_all_dependents(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        self.dag.add_node(self.node3)
        
        # Chain: step1 -> step2 -> step3
        self.dag.add_dependency("step2", "step1")
        self.dag.add_dependency("step3", "step2")
        
        # step1 should have transitive dependents on both step2 and step3
        all_deps = self.dag.get_all_dependents("step1")
        assert all_deps == {"step2", "step3"}
        
        # step2 should only have step3 as dependent
        all_deps = self.dag.get_all_dependents("step2")
        assert all_deps == {"step3"}
        
        # step3 has no dependents
        all_deps = self.dag.get_all_dependents("step3")
        assert all_deps == set()
    
    def test_dag_stats(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        self.dag.add_node(self.node3)
        
        # Add dependencies
        self.dag.add_dependency("step2", "step1")
        self.dag.add_dependency("step3", "step2")
        
        assert self.dag.node_count() == 3
        assert self.dag.edge_count() == 2
    
    def test_to_dict(self):
        self.dag.add_node(self.node1)
        self.dag.add_node(self.node2)
        self.dag.add_dependency("step2", "step1")
        
        dag_dict = self.dag.to_dict()
        
        assert "nodes" in dag_dict
        assert "stats" in dag_dict
        assert len(dag_dict["nodes"]) == 2
        assert dag_dict["stats"]["node_count"] == 2
        assert dag_dict["stats"]["edge_count"] == 1
        assert "step1" in dag_dict["stats"]["root_nodes"]
        assert "step2" in dag_dict["stats"]["terminal_nodes"]


class TestCycleDetectionResult:
    """Test CycleDetectionResult functionality."""
    
    def test_no_cycles(self):
        result = CycleDetectionResult(has_cycles=False)
        assert not result
        assert not result.has_cycles
        assert len(result.cycles) == 0
    
    def test_with_cycles(self):
        cycles = [["step1", "step2", "step3"]]
        result = CycleDetectionResult(has_cycles=True, cycles=cycles)
        assert result
        assert result.has_cycles
        assert result.cycles == cycles


class TestDAGAnalysis:
    """Test DAGAnalysis functionality."""
    
    def test_create_analysis(self):
        dag = WorkflowDAG()
        analysis = DAGAnalysis(dag=dag)
        
        assert analysis.dag == dag
        assert analysis.is_valid
        assert len(analysis.errors) == 0
        assert len(analysis.warnings) == 0
    
    def test_add_error(self):
        dag = WorkflowDAG()
        analysis = DAGAnalysis(dag=dag)
        
        analysis.add_error("Test error")
        
        assert not analysis.is_valid
        assert "Test error" in analysis.errors
    
    def test_add_warning(self):
        dag = WorkflowDAG()
        analysis = DAGAnalysis(dag=dag)
        
        analysis.add_warning("Test warning")
        
        assert analysis.is_valid  # Warnings don't affect validity
        assert "Test warning" in analysis.warnings
    
    def test_to_dict(self):
        dag = WorkflowDAG()
        analysis = DAGAnalysis(dag=dag)
        analysis.add_error("Test error")
        analysis.add_warning("Test warning")
        analysis.topological_order = ["step1", "step2"]
        analysis.critical_path = ["step1", "step2"]
        
        analysis_dict = analysis.to_dict()
        
        assert not analysis_dict["is_valid"]
        assert "Test error" in analysis_dict["errors"]
        assert "Test warning" in analysis_dict["warnings"]
        assert analysis_dict["topological_order"] == ["step1", "step2"]
        assert analysis_dict["critical_path"] == ["step1", "step2"]