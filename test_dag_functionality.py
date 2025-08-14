#!/usr/bin/env python3
"""
Test script for DAG construction and analysis functionality.
"""

from core.spec.utils import load_spec_from_file
from core.dag.builder import build_dag, analyze_dag, topo_sort
from core.dag.models import NodeStatus


def test_dag_functionality():
    """Test DAG construction and analysis with the daily report blueprint."""
    
    print("🔧 Testing WildFlow DAG Construction & Analysis")
    print("=" * 55)
    
    # Load the blueprint spec
    spec_file = "blueprints/daily-report.yaml"
    print(f"Loading spec: {spec_file}")
    
    result = load_spec_from_file(spec_file)
    if not result.is_valid:
        print("❌ Spec validation failed!")
        return False
    
    print("✅ Spec loaded successfully!")
    
    # Build DAG
    print("\n🏗️  Building DAG...")
    dag = build_dag(result.spec)
    
    print(f"✅ DAG built with {dag.node_count()} nodes and {dag.edge_count()} edges")
    
    # Show DAG structure
    print("\n📊 DAG Structure:")
    print("-" * 30)
    
    for node_id, node in dag.nodes.items():
        deps = list(node.dependencies) if node.dependencies else ["(none)"]
        print(f"  {node_id}: {node.step.uses}")
        print(f"    Dependencies: {', '.join(deps)}")
        print(f"    Dependents: {', '.join(list(node.dependents)) if node.dependents else '(none)'}")
        print()
    
    # Analyze DAG
    print("🔍 Analyzing DAG...")
    analysis = analyze_dag(dag)
    
    if not analysis.is_valid:
        print("❌ DAG analysis failed!")
        for error in analysis.errors:
            print(f"  • {error}")
        return False
    
    print("✅ DAG analysis passed!")
    
    # Show analysis results
    print("\n📈 Analysis Results:")
    print("-" * 30)
    
    print(f"Valid: {analysis.is_valid}")
    print(f"Has cycles: {analysis.cycle_detection.has_cycles}")
    
    if analysis.warnings:
        print("Warnings:")
        for warning in analysis.warnings:
            print(f"  • {warning}")
    
    # Show topological order
    print(f"\n🔄 Topological Order:")
    topo_order = topo_sort(dag)
    for i, step_id in enumerate(topo_order, 1):
        node = dag.get_node(step_id)
        print(f"  {i}. {step_id} ({node.step.uses})")
    
    # Show critical path
    print(f"\n⚡ Critical Path ({len(analysis.critical_path)} steps):")
    for i, step_id in enumerate(analysis.critical_path, 1):
        node = dag.get_node(step_id)
        print(f"  {i}. {step_id} ({node.step.uses})")
    
    # Show root and terminal nodes
    root_nodes = dag.get_root_nodes()
    terminal_nodes = dag.get_terminal_nodes()
    
    print(f"\n🌱 Root Nodes ({len(root_nodes)}):")
    for node in root_nodes:
        print(f"  • {node.id} ({node.step.uses})")
    
    print(f"\n🎯 Terminal Nodes ({len(terminal_nodes)}):")
    for node in terminal_nodes:
        print(f"  • {node.id} ({node.step.uses})")
    
    # Test dependency analysis
    print(f"\n🔗 Dependency Analysis:")
    print("-" * 30)
    
    for node_id in dag.nodes:
        all_deps = dag.get_all_dependencies(node_id)
        all_dependents = dag.get_all_dependents(node_id)
        
        if all_deps or all_dependents:
            print(f"{node_id}:")
            if all_deps:
                print(f"  All dependencies: {', '.join(sorted(all_deps))}")
            if all_dependents:
                print(f"  All dependents: {', '.join(sorted(all_dependents))}")
    
    # Test DAG serialization
    print(f"\n💾 DAG Serialization:")
    dag_dict = dag.to_dict()
    analysis_dict = analysis.to_dict()
    
    print(f"  DAG nodes: {len(dag_dict['nodes'])}")
    print(f"  DAG edges: {dag_dict['stats']['edge_count']}")
    print(f"  Analysis valid: {analysis_dict['is_valid']}")
    print(f"  Analysis errors: {len(analysis_dict['errors'])}")
    print(f"  Analysis warnings: {len(analysis_dict['warnings'])}")
    
    print("\n🎉 All DAG tests passed!")
    return True


def test_cycle_detection():
    """Test cycle detection with a problematic spec."""
    
    print("\n🔄 Testing Cycle Detection")
    print("=" * 30)
    
    # Create a spec with a cycle
    from core.spec.models import Spec
    
    spec_data = {
        "version": "0.2",
        "project": {"name": "cycle-test", "owners": ["user@example.com"]},
        "steps": [
            {
                "id": "step1",
                "uses": "llm:process",
                "with": {"input": "${steps.step3.output}"}  # Creates cycle
            },
            {
                "id": "step2", 
                "uses": "llm:transform",
                "with": {"data": "${steps.step1.result}"}
            },
            {
                "id": "step3",
                "uses": "llm:finalize", 
                "with": {"processed": "${steps.step2.output}"}
            }
        ]
    }
    
    try:
        spec = Spec(**spec_data)
        dag = build_dag(spec)
        analysis = analyze_dag(dag)
        
        print(f"DAG built with {dag.node_count()} nodes")
        print(f"Has cycles: {analysis.cycle_detection.has_cycles}")
        print(f"Valid: {analysis.is_valid}")
        
        if analysis.cycle_detection.has_cycles:
            print("✅ Cycle detection working correctly!")
            print("Detected cycles:")
            for i, cycle in enumerate(analysis.cycle_detection.cycles, 1):
                cycle_str = " -> ".join(cycle + [cycle[0]])
                print(f"  {i}. {cycle_str}")
        else:
            print("❌ Cycle detection failed - should have detected cycles")
            return False
        
        if not analysis.is_valid:
            print("✅ Analysis correctly marked DAG as invalid")
            print("Errors:")
            for error in analysis.errors:
                print(f"  • {error}")
        else:
            print("❌ Analysis should have marked DAG as invalid")
            return False
            
    except Exception as e:
        print(f"❌ Error testing cycle detection: {e}")
        return False
    
    return True


if __name__ == "__main__":
    success = test_dag_functionality()
    if success:
        success = test_cycle_detection()
    
    if success:
        print("\n🎉 All tests completed successfully!")
    else:
        print("\n❌ Some tests failed!")
        exit(1)