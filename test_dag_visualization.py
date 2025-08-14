#!/usr/bin/env python3
"""
Test script for DAG visualization functionality.
"""

from core.spec.utils import load_spec_from_file
from core.dag.builder import build_dag, analyze_dag
from core.dag.visualizer import visualize_dag, visualize_analysis


def test_dag_visualization():
    """Test DAG visualization with the daily report blueprint."""
    
    print("🎨 Testing WildFlow DAG Visualization")
    print("=" * 45)
    
    # Load and build DAG
    result = load_spec_from_file("blueprints/daily-report.yaml")
    if not result.is_valid:
        print("❌ Spec validation failed!")
        return False
    
    dag = build_dag(result.spec)
    analysis = analyze_dag(dag)
    
    print("✅ DAG built and analyzed successfully!")
    print()
    
    # Test text visualization
    print("📝 Text Visualization:")
    print("-" * 30)
    text_viz = visualize_dag(dag, format="text")
    print(text_viz)
    print()
    
    # Test detailed text visualization
    print("📋 Detailed Text Visualization:")
    print("-" * 35)
    detailed_viz = visualize_dag(dag, format="text", show_details=True)
    print(detailed_viz)
    print()
    
    # Test tree visualization
    print("🌳 Tree Visualization:")
    print("-" * 25)
    tree_viz = visualize_dag(dag, format="tree")
    print(tree_viz)
    print()
    
    # Test Mermaid visualization
    print("🧜‍♀️ Mermaid Diagram:")
    print("-" * 20)
    mermaid_viz = visualize_dag(dag, format="mermaid")
    print(mermaid_viz)
    print()
    
    # Test DOT visualization
    print("🔗 Graphviz DOT:")
    print("-" * 18)
    dot_viz = visualize_dag(dag, format="dot")
    print(dot_viz)
    print()
    
    # Test analysis visualization
    print("📊 Analysis Summary:")
    print("-" * 22)
    analysis_viz = visualize_analysis(analysis)
    print(analysis_viz)
    print()
    
    print("🎉 All visualization tests passed!")
    return True


if __name__ == "__main__":
    success = test_dag_visualization()
    
    if success:
        print("\n✨ Visualization testing completed successfully!")
    else:
        print("\n❌ Visualization testing failed!")
        exit(1)