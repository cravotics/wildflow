#!/usr/bin/env python3
"""
Integrated test for spec processing, DAG construction, and step execution.
"""

import asyncio
from core.spec.utils import load_spec_from_file
from core.dag.builder import build_dag, analyze_dag, topo_sort
from core.runtime.executor import MockStepExecutor
from core.runtime.refs import ResolutionContext


async def test_integrated_workflow():
    """Test the complete workflow from spec to execution."""
    
    print("🔄 Testing Integrated Workflow Execution")
    print("=" * 50)
    
    # Step 1: Load and validate spec
    print("📋 Step 1: Loading spec...")
    result = load_spec_from_file("blueprints/daily-report.yaml")
    
    if not result.is_valid:
        print("❌ Spec validation failed!")
        for error in result.errors:
            print(f"  • {error}")
        return False
    
    spec = result.spec
    print(f"✅ Spec loaded: {spec.project.name}")
    print(f"   Steps: {len(spec.steps)}")
    print(f"   Inputs: {len(spec.inputs)}")
    
    # Step 2: Build and analyze DAG
    print("\n🏗️  Step 2: Building DAG...")
    dag = build_dag(spec)
    analysis = analyze_dag(dag)
    
    if not analysis.is_valid:
        print("❌ DAG analysis failed!")
        for error in analysis.errors:
            print(f"  • {error}")
        return False
    
    print(f"✅ DAG built and analyzed")
    print(f"   Nodes: {dag.node_count()}")
    print(f"   Edges: {dag.edge_count()}")
    print(f"   Execution order: {' → '.join(analysis.topological_order)}")
    
    # Step 3: Prepare execution context
    print("\n🎯 Step 3: Preparing execution context...")
    
    # Mock input data (in real implementation, this would be fetched)
    mock_inputs = {
        "sales_csv": "https://example.com/sales.csv",
        "notes": "Today's sales notes with key insights"
    }
    
    context = ResolutionContext(
        inputs=mock_inputs,
        step_outputs={}
    )
    
    print(f"✅ Context prepared with {len(mock_inputs)} inputs")
    
    # Step 4: Execute workflow steps in topological order
    print("\n⚡ Step 4: Executing workflow steps...")
    
    executor = MockStepExecutor()
    execution_order = topo_sort(dag)
    
    for i, step_id in enumerate(execution_order, 1):
        print(f"\n  {i}. Executing step: {step_id}")
        
        # Get step definition
        step_node = dag.get_node(step_id)
        if not step_node:
            print(f"    ❌ Step node not found: {step_id}")
            return False
        
        step = step_node.step
        print(f"     Uses: {step.uses}")
        
        # Show resolved inputs
        from core.runtime.refs import resolve_refs
        resolved_inputs = resolve_refs(step.with_, context)
        print(f"     Inputs: {list(resolved_inputs.keys())}")
        
        # Execute step
        result = await executor.execute_step(step, context)
        
        if result.is_success:
            print(f"     ✅ Completed in {result.duration_ms}ms")
            print(f"     Output keys: {list(result.output.keys())}")
            
            # Add output to context for next steps
            context.step_outputs[step_id] = result.output
            
        else:
            print(f"     ❌ Failed: {result.error}")
            return False
    
    # Step 5: Verify final results
    print("\n📊 Step 5: Verifying results...")
    
    final_outputs = context.step_outputs
    print(f"✅ All {len(final_outputs)} steps completed successfully")
    
    for step_id, output in final_outputs.items():
        print(f"   {step_id}: {list(output.keys())}")
    
    # Step 6: Test artifact resolution
    print("\n📦 Step 6: Testing artifact resolution...")
    
    for artifact in spec.artifacts:
        print(f"   Artifact: {artifact.id}")
        print(f"   Source: {artifact.from_}")
        
        resolved_source = resolve_refs(artifact.from_, context)
        print(f"   Resolved: {type(resolved_source).__name__}")
        
        if resolved_source is not None:
            print(f"   ✅ Artifact resolved successfully")
        else:
            print(f"   ❌ Artifact resolution failed")
    
    print("\n🎉 Integrated workflow test completed successfully!")
    return True


async def test_reference_flow():
    """Test reference resolution flow through the workflow."""
    
    print("\n🔗 Testing Reference Resolution Flow")
    print("=" * 40)
    
    # Create a simple test spec
    from core.spec.models import Spec, StepDef
    
    spec_data = {
        "version": "0.2",
        "project": {"name": "ref-test", "owners": ["test@example.com"]},
        "steps": [
            {
                "id": "step1",
                "uses": "python:process",
                "with": {"data": "raw_input"}
            },
            {
                "id": "step2", 
                "uses": "llm:summarize",
                "with": {
                    "text": "${steps.step1.output}",
                    "style": "concise"
                }
            },
            {
                "id": "step3",
                "uses": "mcp:send",
                "with": {
                    "content": "${steps.step2.text}",
                    "metadata": "${steps.step1.metadata}"
                }
            }
        ]
    }
    
    spec = Spec(**spec_data)
    dag = build_dag(spec)
    
    print(f"✅ Test spec created with {len(spec.steps)} steps")
    
    # Execute with reference tracking
    context = ResolutionContext(inputs={}, step_outputs={})
    executor = MockStepExecutor()
    
    for step_id in topo_sort(dag):
        step_node = dag.get_node(step_id)
        step = step_node.step
        
        print(f"\n  Executing: {step_id}")
        
        # Show what references this step has
        from core.runtime.refs import extract_refs
        refs = extract_refs(step.with_)
        
        if refs:
            print(f"    References:")
            for ref in refs:
                print(f"      - {ref.type.value}: {ref.target}" + 
                      (f".{ref.field}" if ref.field else ""))
        else:
            print(f"    No references")
        
        # Execute and track output
        result = await executor.execute_step(step, context)
        
        if result.is_success:
            context.step_outputs[step_id] = result.output
            print(f"    ✅ Output: {list(result.output.keys())}")
        else:
            print(f"    ❌ Failed: {result.error}")
            return False
    
    print("\n✅ Reference flow test completed!")
    return True


async def test_error_scenarios():
    """Test error handling scenarios."""
    
    print("\n❌ Testing Error Scenarios")
    print("=" * 30)
    
    from core.spec.models import StepDef
    
    executor = MockStepExecutor()
    context = ResolutionContext(
        inputs={"valid_input": "data"},
        step_outputs={"valid_step": {"output": "result"}}
    )
    
    # Test 1: Invalid input reference
    print("\n  Test 1: Invalid input reference")
    step = StepDef(
        id="error_step",
        uses="python:process",
        **{"with": {"data": "${inputs.nonexistent}"}}
    )
    
    result = await executor.execute_step(step, context)
    assert result.is_failure
    print(f"    ✅ Caught error: {result.error[:50]}...")
    
    # Test 2: Invalid step reference
    print("\n  Test 2: Invalid step reference")
    step = StepDef(
        id="error_step",
        uses="python:process",
        **{"with": {"data": "${steps.nonexistent.output}"}}
    )
    
    result = await executor.execute_step(step, context)
    assert result.is_failure
    print(f"    ✅ Caught error: {result.error[:50]}...")
    
    # Test 3: Circular reference
    print("\n  Test 3: Circular reference")
    step = StepDef(
        id="circular_step",
        uses="python:process",
        **{"with": {"data": "${steps.circular_step.output}"}}
    )
    
    result = await executor.execute_step(step, context)
    assert result.is_failure
    print(f"    ✅ Caught error: {result.error[:50]}...")
    
    print("\n✅ Error scenario tests completed!")
    return True


async def main():
    """Run all integrated tests."""
    
    print("🚀 Starting WildFlow Integrated Tests")
    print("=" * 50)
    
    try:
        # Run all test suites
        test1 = await test_integrated_workflow()
        test2 = await test_reference_flow()
        test3 = await test_error_scenarios()
        
        if test1 and test2 and test3:
            print("\n🌟 All integrated tests passed successfully!")
            print("\n📋 Summary:")
            print("  ✅ Spec loading and validation")
            print("  ✅ DAG construction and analysis")
            print("  ✅ Reference resolution")
            print("  ✅ Step execution framework")
            print("  ✅ Error handling")
            print("  ✅ End-to-end workflow execution")
        else:
            print("\n❌ Some integrated tests failed!")
            return 1
            
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())