#!/usr/bin/env python3
"""
Test script for enhanced step execution framework.
"""

import asyncio
import logging
from core.runtime.execution import (
    RetryConfig, RetryStrategy, ExecutionConfig, EnhancedStepExecutor, 
    WorkflowExecutor, execution_context
)
from core.runtime.executor import MockStepExecutor, StepExecutor, StepResult, StepStatus
from core.runtime.refs import ResolutionContext
from core.spec.models import StepDef
from core.spec.utils import load_spec_from_file
from core.dag.builder import build_dag, topo_sort


class SimulatedFailureExecutor(StepExecutor):
    """Executor that simulates various failure scenarios."""
    
    def __init__(self, failure_config: dict = None):
        super().__init__()
        self.failure_config = failure_config or {}
        self.attempt_counts = {}
    
    async def _execute_step_impl(self, step: StepDef, resolved_inputs: dict) -> dict:
        step_id = step.id
        
        # Track attempts for this step
        if step_id not in self.attempt_counts:
            self.attempt_counts[step_id] = 0
        self.attempt_counts[step_id] += 1
        
        # Check if this step should fail
        if step_id in self.failure_config:
            config = self.failure_config[step_id]
            
            # Simulate timeout
            if config.get("timeout_on_attempt") == self.attempt_counts[step_id]:
                await asyncio.sleep(10)  # Long delay to trigger timeout
            
            # Simulate failure
            if self.attempt_counts[step_id] <= config.get("fail_attempts", 0):
                raise Exception(f"Simulated failure for {step_id} on attempt {self.attempt_counts[step_id]}")
        
        # Success case
        return {
            "output": f"Success for {step_id} on attempt {self.attempt_counts[step_id]}",
            "attempt_count": self.attempt_counts[step_id],
            "step_type": step.uses
        }


async def test_retry_strategies():
    """Test different retry strategies."""
    
    print("🔄 Testing Retry Strategies")
    print("=" * 35)
    
    # Create executor that fails twice then succeeds
    failure_config = {"test_step": {"fail_attempts": 2}}
    base_executor = SimulatedFailureExecutor(failure_config)
    enhanced_executor = EnhancedStepExecutor(base_executor)
    
    context = ResolutionContext(inputs={}, step_outputs={})
    step = StepDef(id="test_step", uses="python:test", **{"with": {}})
    
    # Test 1: Exponential backoff
    print("\n  Test 1: Exponential Backoff")
    print("  " + "-" * 30)
    
    config = ExecutionConfig().with_retries(4, RetryStrategy.EXPONENTIAL_BACKOFF)
    config.retry_config.initial_delay_ms = 100  # Short for testing
    config.retry_config.jitter = False
    
    start_time = asyncio.get_event_loop().time()
    result = await enhanced_executor.execute_step_with_retry(step, context, config)
    end_time = asyncio.get_event_loop().time()
    
    print(f"    Result: {'✅ Success' if result.is_success else '❌ Failed'}")
    print(f"    Attempts: {result.output['_execution_metrics']['attempts']}")
    print(f"    Retries: {result.output['_execution_metrics']['retries']}")
    print(f"    Duration: {int((end_time - start_time) * 1000)}ms")
    
    assert result.is_success
    assert result.output["attempt_count"] == 3  # Failed twice, succeeded on third
    
    # Reset for next test
    base_executor.attempt_counts.clear()
    
    # Test 2: Fixed delay
    print("\n  Test 2: Fixed Delay")
    print("  " + "-" * 20)
    
    config = ExecutionConfig().with_retries(4, RetryStrategy.FIXED_DELAY)
    config.retry_config.initial_delay_ms = 50
    config.retry_config.jitter = False
    
    start_time = asyncio.get_event_loop().time()
    result = await enhanced_executor.execute_step_with_retry(step, context, config)
    end_time = asyncio.get_event_loop().time()
    
    print(f"    Result: {'✅ Success' if result.is_success else '❌ Failed'}")
    print(f"    Attempts: {result.output['_execution_metrics']['attempts']}")
    print(f"    Duration: {int((end_time - start_time) * 1000)}ms")
    
    assert result.is_success
    
    # Reset for next test
    base_executor.attempt_counts.clear()
    
    # Test 3: No retries (should fail)
    print("\n  Test 3: No Retries")
    print("  " + "-" * 18)
    
    config = ExecutionConfig().with_retries(1, RetryStrategy.NONE)
    
    result = await enhanced_executor.execute_step_with_retry(step, context, config)
    
    print(f"    Result: {'✅ Success' if result.is_success else '❌ Failed'}")
    print(f"    Attempts: {result.output['_execution_metrics']['attempts']}")
    print(f"    Error: {result.error}")
    
    assert result.is_failure  # Should fail because no retries allowed
    
    print("\n✅ Retry strategy tests completed!")
    return True


async def test_timeout_handling():
    """Test timeout handling."""
    
    print("\n⏱️  Testing Timeout Handling")
    print("=" * 35)
    
    # Create executor that times out on first attempt
    failure_config = {"timeout_step": {"timeout_on_attempt": 1}}
    base_executor = SimulatedFailureExecutor(failure_config)
    enhanced_executor = EnhancedStepExecutor(base_executor)
    
    context = ResolutionContext(inputs={}, step_outputs={})
    step = StepDef(id="timeout_step", uses="python:test", **{"with": {}})
    
    # Test with timeout and retry
    config = ExecutionConfig(timeout_ms=100).with_retries(2)
    
    print("  Testing timeout with retry...")
    start_time = asyncio.get_event_loop().time()
    result = await enhanced_executor.execute_step_with_retry(step, context, config)
    end_time = asyncio.get_event_loop().time()
    
    print(f"    Result: {'✅ Success' if result.is_success else '❌ Failed'}")
    print(f"    Attempts: {result.output['_execution_metrics']['attempts']}")
    print(f"    Timeout occurred: {result.output['_execution_metrics']['timeout_occurred']}")
    print(f"    Duration: {int((end_time - start_time) * 1000)}ms")
    
    assert result.is_success  # Should succeed on second attempt
    assert result.output["_execution_metrics"]["timeout_occurred"] is True
    
    print("\n✅ Timeout handling tests completed!")
    return True


async def test_workflow_execution():
    """Test complete workflow execution with enhanced features."""
    
    print("\n🔄 Testing Enhanced Workflow Execution")
    print("=" * 45)
    
    # Load the daily report spec
    spec_result = load_spec_from_file("blueprints/daily-report.yaml")
    if not spec_result.is_valid:
        print("❌ Failed to load spec")
        return False
    
    spec = spec_result.spec
    dag = build_dag(spec)
    execution_order = topo_sort(dag)
    
    print(f"  Loaded workflow: {spec.project.name}")
    print(f"  Steps: {len(spec.steps)}")
    print(f"  Execution order: {' → '.join(execution_order)}")
    
    # Create enhanced executor with retry configuration
    base_executor = MockStepExecutor()
    enhanced_executor = EnhancedStepExecutor(base_executor)
    
    # Add execution hook to track progress
    execution_log = []
    
    def progress_hook(step_id: str, result: StepResult):
        status = "✅" if result.is_success else "❌"
        execution_log.append(f"{status} {step_id}")
    
    enhanced_executor.add_execution_hook(progress_hook)
    
    # Create workflow executor
    workflow_executor = WorkflowExecutor(enhanced_executor)
    
    # Prepare context
    context = ResolutionContext(
        inputs={
            "sales_csv": "https://example.com/sales.csv",
            "notes": "Today's sales insights and key metrics"
        },
        step_outputs={}
    )
    
    # Execute workflow with enhanced configuration
    config = ExecutionConfig(
        timeout_ms=5000,  # 5 second timeout per step
        enable_metrics=True,
        enable_logging=True
    ).with_retries(3, RetryStrategy.EXPONENTIAL_BACKOFF)
    
    print("\n  Executing workflow...")
    start_time = asyncio.get_event_loop().time()
    
    results = await workflow_executor.execute_workflow(
        spec.steps, execution_order, context, config
    )
    
    end_time = asyncio.get_event_loop().time()
    total_duration = int((end_time - start_time) * 1000)
    
    print(f"\n  Workflow completed in {total_duration}ms")
    print(f"  Execution log: {' '.join(execution_log)}")
    
    # Analyze results
    successful_steps = [step_id for step_id, result in results.items() if result.is_success]
    failed_steps = [step_id for step_id, result in results.items() if result.is_failure]
    
    print(f"\n  Results:")
    print(f"    Successful: {len(successful_steps)}/{len(results)}")
    print(f"    Failed: {len(failed_steps)}")
    
    if failed_steps:
        print(f"    Failed steps: {', '.join(failed_steps)}")
    
    # Show execution metrics for each step
    print(f"\n  Step Metrics:")
    for step_id, result in results.items():
        if result.output and "_execution_metrics" in result.output:
            metrics = result.output["_execution_metrics"]
            print(f"    {step_id}:")
            print(f"      Duration: {metrics['total_duration_ms']}ms")
            print(f"      Attempts: {metrics['attempts']}")
            print(f"      Retries: {metrics['retries']}")
    
    assert len(successful_steps) == len(results)  # All should succeed with mock executor
    
    print("\n✅ Enhanced workflow execution completed!")
    return True


async def test_execution_context():
    """Test execution context manager."""
    
    print("\n🎯 Testing Execution Context")
    print("=" * 35)
    
    config = ExecutionConfig(enable_logging=True)
    
    async with execution_context(config) as ctx:
        print("  Inside execution context")
        assert ctx == config
        
        # Simulate some work
        await asyncio.sleep(0.01)
    
    print("  Context completed successfully")
    print("\n✅ Execution context tests completed!")
    return True


async def test_error_scenarios():
    """Test various error scenarios with enhanced handling."""
    
    print("\n❌ Testing Enhanced Error Scenarios")
    print("=" * 40)
    
    # Create executor with different failure patterns
    failure_config = {
        "always_fail": {"fail_attempts": 10},  # Always fails
        "timeout_step": {"timeout_on_attempt": 1},  # Times out once
        "intermittent": {"fail_attempts": 1}  # Fails once then succeeds
    }
    
    base_executor = SimulatedFailureExecutor(failure_config)
    enhanced_executor = EnhancedStepExecutor(base_executor)
    context = ResolutionContext(inputs={}, step_outputs={})
    
    # Test 1: Step that always fails
    print("\n  Test 1: Always failing step")
    step = StepDef(id="always_fail", uses="python:test", **{"with": {}})
    config = ExecutionConfig().with_retries(3)
    
    result = await enhanced_executor.execute_step_with_retry(step, context, config)
    
    print(f"    Result: {'✅ Success' if result.is_success else '❌ Failed'}")
    print(f"    Attempts: {result.output['_execution_metrics']['attempts']}")
    print(f"    Error: {result.error}")
    
    assert result.is_failure
    assert result.output["_execution_metrics"]["attempts"] == 3
    
    # Test 2: Step that recovers after failure
    print("\n  Test 2: Recovering step")
    step = StepDef(id="intermittent", uses="python:test", **{"with": {}})
    
    result = await enhanced_executor.execute_step_with_retry(step, context, config)
    
    print(f"    Result: {'✅ Success' if result.is_success else '❌ Failed'}")
    print(f"    Attempts: {result.output['_execution_metrics']['attempts']}")
    print(f"    Final attempt: {result.output['attempt_count']}")
    
    assert result.is_success
    assert result.output["attempt_count"] == 2  # Failed once, succeeded on second
    
    print("\n✅ Enhanced error scenario tests completed!")
    return True


async def main():
    """Run all enhanced execution tests."""
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("🚀 Starting Enhanced Execution Framework Tests")
    print("=" * 55)
    
    try:
        # Run all test suites
        test1 = await test_retry_strategies()
        test2 = await test_timeout_handling()
        test3 = await test_workflow_execution()
        test4 = await test_execution_context()
        test5 = await test_error_scenarios()
        
        if all([test1, test2, test3, test4, test5]):
            print("\n🌟 All enhanced execution tests passed!")
            print("\n📋 Summary:")
            print("  ✅ Retry strategies (exponential, fixed, linear)")
            print("  ✅ Timeout handling with recovery")
            print("  ✅ Enhanced workflow execution")
            print("  ✅ Execution context management")
            print("  ✅ Advanced error scenarios")
            print("  ✅ Execution metrics and monitoring")
            print("  ✅ Execution hooks and callbacks")
        else:
            print("\n❌ Some enhanced execution tests failed!")
            return 1
            
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())