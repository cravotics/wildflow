"""
Unit tests for DAG builder and analyzer.
"""

import pytest
from core.dag.builder import DAGBuilder, DAGAnalyzer, build_dag, analyze_dag, topo_sort
from core.dag.models import WorkflowDAG, DAGNode
from core.spec.models import Spec, StepDef


class TestDAGBuilder:
    """Test DAGBuilder functionality."""
    
    def setup_method(self):
        self.builder = DAGBuilder()
    
    def test_build_simple_dag(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {"id": "step1", "uses": "python:process"},
                {"id": "step2", "uses": "llm:summarize", "with": {"text": "${steps.step1.output}"}}
            ]
        }
        
        spec = Spec(**spec_data)
        dag = self.builder.build_dag(spec)
        
        assert len(dag.nodes) == 2
        assert "step1" in dag.nodes
        assert "step2" in dag.nodes
        
        # step2 should depend on step1
        assert "step1" in dag.get_dependencies("step2")
        assert "step2" in dag.get_dependents("step1")
    
    def test_build_complex_dag(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {"id": "step1", "uses": "python:process"},
                {"id": "step2", "uses": "python:transform"},
                {"id": "step3", "uses": "llm:summarize", "with": {
                    "data1": "${steps.step1.output}",
                    "data2": "${steps.step2.result}"
                }},
                {"id": "step4", "uses": "mcp:send", "with": {"content": "${steps.step3.summary}"}}
            ]
        }
        
        spec = Spec(**spec_data)
        dag = self.builder.build_dag(spec)
        
        assert len(dag.nodes) == 4
        
        # Check dependencies
        assert dag.get_dependencies("step1") == set()
        assert dag.get_dependencies("step2") == set()
        assert dag.get_dependencies("step3") == {"step1", "step2"}
        assert dag.get_dependencies("step4") == {"step3"}
        
        # Check root and terminal nodes
        root_nodes = [node.id for node in dag.get_root_nodes()]
        terminal_nodes = [node.id for node in dag.get_terminal_nodes()]
        
        assert set(root_nodes) == {"step1", "step2"}
        assert terminal_nodes == ["step4"]
    
    def test_build_dag_with_invariants(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {"id": "step1", "uses": "python:process"},
                {"id": "step2", "uses": "llm:validate", "invariants": ["${steps.step1.count} > 0"]}
            ]
        }
        
        spec = Spec(**spec_data)
        dag = self.builder.build_dag(spec)
        
        # step2 should depend on step1 due to invariant reference
        assert "step1" in dag.get_dependencies("step2")
    
    def test_extract_step_references(self):
        # Test nested data structures
        data = {
            "text": "${steps.step1.output}",
            "config": {
                "source": "${steps.step2.result}",
                "fallback": "default"
            },
            "list": ["${steps.step3.data}", "static"]
        }
        
        refs = self.builder._extract_step_references(data)
        assert refs == {"step1", "step2", "step3"}
    
    def test_extract_step_references_from_string(self):
        text = "Process ${steps.step1.output} and ${steps.step2.result} with ${steps.step1.metadata}"
        refs = self.builder._extract_step_references_from_string(text)
        assert refs == {"step1", "step2"}
    
    def test_no_dependencies(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {"id": "step1", "uses": "python:process"},
                {"id": "step2", "uses": "llm:summarize"}
            ]
        }
        
        spec = Spec(**spec_data)
        dag = self.builder.build_dag(spec)
        
        # Both steps should be root nodes with no dependencies
        root_nodes = [node.id for node in dag.get_root_nodes()]
        assert set(root_nodes) == {"step1", "step2"}
        
        assert dag.get_dependencies("step1") == set()
        assert dag.get_dependencies("step2") == set()


class TestDAGAnalyzer:
    """Test DAGAnalyzer functionality."""
    
    def setup_method(self):
        self.analyzer = DAGAnalyzer()
    
    def create_test_dag(self) -> WorkflowDAG:
        """Create a simple test DAG."""
        dag = WorkflowDAG()
        
        step1 = StepDef(id="step1", uses="python:process")
        step2 = StepDef(id="step2", uses="llm:summarize")
        step3 = StepDef(id="step3", uses="mcp:send")
        
        dag.add_node(DAGNode(step=step1))
        dag.add_node(DAGNode(step=step2))
        dag.add_node(DAGNode(step=step3))
        
        # Chain: step1 -> step2 -> step3
        dag.add_dependency("step2", "step1")
        dag.add_dependency("step3", "step2")
        
        return dag
    
    def test_analyze_valid_dag(self):
        dag = self.create_test_dag()
        analysis = self.analyzer.analyze(dag)
        
        assert analysis.is_valid
        assert len(analysis.errors) == 0
        assert not analysis.cycle_detection.has_cycles
        assert analysis.topological_order == ["step1", "step2", "step3"]
        assert analysis.critical_path == ["step1", "step2", "step3"]
    
    def test_detect_no_cycles(self):
        dag = self.create_test_dag()
        result = self.analyzer.detect_cycles(dag)
        
        assert not result.has_cycles
        assert len(result.cycles) == 0
    
    def test_detect_cycles(self):
        dag = WorkflowDAG()
        
        step1 = StepDef(id="step1", uses="python:process")
        step2 = StepDef(id="step2", uses="llm:summarize")
        step3 = StepDef(id="step3", uses="mcp:send")
        
        dag.add_node(DAGNode(step=step1))
        dag.add_node(DAGNode(step=step2))
        dag.add_node(DAGNode(step=step3))
        
        # Create a cycle: step1 -> step2 -> step3 -> step1
        dag.add_dependency("step2", "step1")
        dag.add_dependency("step3", "step2")
        dag.add_dependency("step1", "step3")
        
        result = self.analyzer.detect_cycles(dag)
        
        assert result.has_cycles
        assert len(result.cycles) > 0
    
    def test_topological_sort(self):
        dag = self.create_test_dag()
        topo_order = self.analyzer.topological_sort(dag)
        
        assert topo_order == ["step1", "step2", "step3"]
    
    def test_topological_sort_parallel(self):
        dag = WorkflowDAG()
        
        step1 = StepDef(id="step1", uses="python:process")
        step2 = StepDef(id="step2", uses="python:transform")
        step3 = StepDef(id="step3", uses="llm:summarize")
        
        dag.add_node(DAGNode(step=step1))
        dag.add_node(DAGNode(step=step2))
        dag.add_node(DAGNode(step=step3))
        
        # step3 depends on both step1 and step2
        dag.add_dependency("step3", "step1")
        dag.add_dependency("step3", "step2")
        
        topo_order = self.analyzer.topological_sort(dag)
        
        # step1 and step2 should come before step3
        assert topo_order.index("step1") < topo_order.index("step3")
        assert topo_order.index("step2") < topo_order.index("step3")
        # step1 and step2 can be in any order (deterministic due to sorting)
        assert set(topo_order[:2]) == {"step1", "step2"}
        assert topo_order[2] == "step3"
    
    def test_find_critical_path(self):
        dag = self.create_test_dag()
        critical_path = self.analyzer.find_critical_path(dag)
        
        assert critical_path == ["step1", "step2", "step3"]
    
    def test_find_critical_path_parallel(self):
        dag = WorkflowDAG()
        
        # Create a diamond pattern
        steps = [StepDef(id=f"step{i}", uses="python:process") for i in range(1, 5)]
        for step in steps:
            dag.add_node(DAGNode(step=step))
        
        # step1 -> step2, step3 -> step4
        # step2, step3 -> step4 (step4 depends on both)
        dag.add_dependency("step2", "step1")
        dag.add_dependency("step3", "step1")
        dag.add_dependency("step4", "step2")
        dag.add_dependency("step4", "step3")
        
        critical_path = self.analyzer.find_critical_path(dag)
        
        # Should be one of the longest paths
        assert len(critical_path) == 3
        assert critical_path[0] == "step1"
        assert critical_path[-1] == "step4"
        assert critical_path[1] in ["step2", "step3"]
    
    def test_validate_dag_structure_warnings(self):
        dag = WorkflowDAG()
        analysis = self.analyzer.analyze(dag)
        
        # Empty DAG should be valid but might have warnings
        assert analysis.is_valid
    
    def test_analyze_with_cycles(self):
        dag = WorkflowDAG()
        
        step1 = StepDef(id="step1", uses="python:process")
        step2 = StepDef(id="step2", uses="llm:summarize")
        
        dag.add_node(DAGNode(step=step1))
        dag.add_node(DAGNode(step=step2))
        
        # Create cycle
        dag.add_dependency("step2", "step1")
        dag.add_dependency("step1", "step2")
        
        analysis = self.analyzer.analyze(dag)
        
        assert not analysis.is_valid
        assert len(analysis.errors) > 0
        assert analysis.cycle_detection.has_cycles
        assert "Cycle detected" in analysis.errors[0]


class TestConvenienceFunctions:
    """Test convenience functions."""
    
    def test_build_dag_function(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {"id": "step1", "uses": "python:process"},
                {"id": "step2", "uses": "llm:summarize", "with": {"text": "${steps.step1.output}"}}
            ]
        }
        
        spec = Spec(**spec_data)
        dag = build_dag(spec)
        
        assert len(dag.nodes) == 2
        assert "step1" in dag.get_dependencies("step2")
    
    def test_analyze_dag_function(self):
        dag = WorkflowDAG()
        step = StepDef(id="step1", uses="python:process")
        dag.add_node(DAGNode(step=step))
        
        analysis = analyze_dag(dag)
        
        assert analysis.is_valid
        assert analysis.dag == dag
    
    def test_topo_sort_function(self):
        dag = WorkflowDAG()
        
        step1 = StepDef(id="step1", uses="python:process")
        step2 = StepDef(id="step2", uses="llm:summarize")
        
        dag.add_node(DAGNode(step=step1))
        dag.add_node(DAGNode(step=step2))
        dag.add_dependency("step2", "step1")
        
        order = topo_sort(dag)
        
        assert order == ["step1", "step2"]