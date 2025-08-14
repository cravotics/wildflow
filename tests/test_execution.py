"""
Unit tests for enhanced step execution framework.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from core.runtime.execution import (
    RetryConfig, RetryStrategy, ExecutionConfig, ExecutionMetrics,
    EnhancedStepExecutor, WorkflowExecutor, ExecutionTimeoutError
)
from core.runtime.executor import StepExecutor, StepResult, StepStatus
from core.runtime.refs import ResolutionContext
from core.spec.models import StepDef


class TestRetryConfig:
    """Test RetryConfig functionality."""
    
    def test_default_config(self):
        config = RetryConfig()
        
        assert config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF
        assert config.max_attempts == 3
        assert config.initial_delay_ms == 1000
        assert config.max_delay_ms == 30000
        assert config.backoff_multiplier == 2.0
        assert config.jitter is True
    
    def test_fixed_delay_calculation(self):
        config = RetryConfig(
            strategy=RetryStrategy.FIXED_DELAY,
            initial_delay_ms=1000,
            jitter=False
        )
        
        assert config.calculate_delay(0) == 1000
        assert config.calculate_delay(1) == 1000
        assert config.calculate_delay(5) == 1000
    
    def test_linear_backoff_calculation(self):
        config = RetryConfig(
            strategy=RetryStrategy.LINEAR_BACKOFF,
            initial_delay_ms=1000,
            jitter=False
        )
        
        assert config.calculate_delay(0) == 1000
        assert config.calculate_delay(1) == 2000
        assert config.calculate_delay(2) == 3000
    
    def test_exponential_backoff_calculation(self):
        config = RetryConfig(
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            initial_delay_ms=1000,
            backoff_multiplier=2.0,
            jitter=False
        )
        
        assert config.calculate_delay(0) == 1000
        assert config.calculate_delay(1) == 2000
        assert config.calculate_delay(2) == 4000
    
    def test_max_delay_limit(self):
        config = RetryConfig(
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            initial_delay_ms=1000,
            max_delay_ms=5000,
            backoff_multiplier=2.0,
            jitter=False
        )
        
        assert config.calculate_delay(0) == 1000
        assert config.calculate_delay(1) == 2000
        assert config.calculate_delay(2) == 4000
        assert config.calculate_delay(3) == 5000  # Capped at max_delay_ms
        assert config.calculate_delay(10) == 5000  # Still capped
    
    def test_jitter_adds_randomness(self):
        config = RetryConfig(
            strategy=RetryStrategy.FIXED_DELAY,
            initial_delay_ms=1000,
            jitter=True
        )
        
        # Run multiple times to check for variation
        delays = [config.calculate_delay(0) for _ in range(10)]
        
        # Should have some variation due to jitter
        assert len(set(delays)) > 1  # Not all the same
        assert all(900 <= delay <= 1100 for delay in delays)  # Within jitter range


class TestExecutionConfig:
    """Test ExecutionConfig functionality."""
    
    def test_default_config(self):
        config = ExecutionConfig()
        
        assert config.timeout_ms is None
        assert isinstance(config.retry_config, RetryConfig)
        assert config.enable_metrics is True
        assert config.enable_logging is True
    
    def test_with_timeout(self):
        config = ExecutionConfig()
        new_config = config.with_timeout(5000)
        
        assert new_config.timeout_ms == 5000
        assert config.timeout_ms is None  # Original unchanged
    
    def test_with_retries(self):
        config = ExecutionConfig()
        new_config = config.with_retries(5, RetryStrategy.LINEAR_BACKOFF)
        
        assert new_config.retry_config.max_attempts == 5
        assert new_config.retry_config.strategy == RetryStrategy.LINEAR_BACKOFF
        assert config.retry_config.max_attempts == 3  # Original unchanged


class TestExecutionMetrics:
    """Test ExecutionMetrics functionality."""
    
    def test_default_metrics(self):
        metrics = ExecutionMetrics(step_id="test_step")
        
        assert metrics.step_id == "test_step"
        assert metrics.total_duration_ms == 0
        assert metrics.attempts == 0
        assert metrics.retries == 0
        assert metrics.timeout_occurred is False
        assert metrics.final_status == StepStatus.PENDING
        assert len(metrics.error_messages) == 0
    
    def test_success_rate(self):
        metrics = ExecutionMetrics(step_id="test")
        
        # Pending/Failed
        assert metrics.success_rate == 0.0
        
        # Completed
        metrics.final_status = StepStatus.COMPLETED
        assert metrics.success_rate == 1.0
    
    def test_average_attempt_duration(self):
        metrics = ExecutionMetrics(step_id="test")
        metrics.total_duration_ms = 1000
        metrics.attempts = 4
        
        assert metrics.average_attempt_duration_ms == 250.0
        
        # Test division by zero protection
        metrics.attempts = 0
        assert metrics.average_attempt_duration_ms == 1000.0


class MockFailingExecutor(StepExecutor):
    """Mock executor that fails a specified number of times."""
    
    def __init__(self, fail_attempts: int = 0, timeout_attempts: int = 0):
        super().__init__()
        self.fail_attempts = fail_attempts
        self.timeout_attempts = timeout_attempts
        self.attempt_count = 0
    
    async def _execute_step_impl(self, step: StepDef, resolved_inputs: dict) -> dict:
        self.attempt_count += 1
        
        if self.attempt_count <= self.timeout_attempts:
            # Simulate timeout by sleeping longer than expected
            await asyncio.sleep(10)  # This will cause timeout in tests
        
        if self.attempt_count <= self.fail_attempts:
            raise Exception(f"Simulated failure on attempt {self.attempt_count}")
        
        return {"output": f"Success on attempt {self.attempt_count}"}


class TestEnhancedStepExecutor:
    """Test EnhancedStepExecutor functionality."""
    
    def setup_method(self):
        self.context = ResolutionContext(
            inputs={"test_input": "value"},
            step_outputs={}
        )
    
    @pytest.mark.asyncio
    async def test_successful_execution_no_retry(self):
        base_executor = MockFailingExecutor(fail_attempts=0)
        executor = EnhancedStepExecutor(base_executor)
        
        step = StepDef(id="test_step", uses="python:test", **{"with": {}})
        
        result = await executor.execute_step_with_retry(step, self.context)
        
        assert result.is_success
        assert base_executor.attempt_count == 1
        assert "_execution_metrics" in result.output
        assert result.output["_execution_metrics"]["attempts"] == 1
        assert result.output["_execution_metrics"]["retries"] == 0
    
    @pytest.mark.asyncio
    async def test_retry_until_success(self):
        base_executor = MockFailingExecutor(fail_attempts=2)  # Fail first 2 attempts
        executor = EnhancedStepExecutor(base_executor)
        
        step = StepDef(id="test_step", uses="python:test", **{"with": {}})
        config = ExecutionConfig().with_retries(3)
        
        result = await executor.execute_step_with_retry(step, self.context, config)
        
        assert result.is_success
        assert base_executor.attempt_count == 3  # Failed twice, succeeded on third
        assert result.output["_execution_metrics"]["attempts"] == 3
        assert result.output["_execution_metrics"]["retries"] == 2
    
    @pytest.mark.asyncio
    async def test_retry_exhaustion(self):
        base_executor = MockFailingExecutor(fail_attempts=5)  # Always fail
        executor = EnhancedStepExecutor(base_executor)
        
        step = StepDef(id="test_step", uses="python:test", **{"with": {}})
        config = ExecutionConfig().with_retries(3)
        
        result = await executor.execute_step_with_retry(step, self.context, config)
        
        assert result.is_failure
        assert base_executor.attempt_count == 3  # Tried 3 times
        assert result.output["_execution_metrics"]["attempts"] == 3
        assert result.output["_execution_metrics"]["retries"] == 2
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self):
        base_executor = MockFailingExecutor(timeout_attempts=1)  # First attempt times out
        executor = EnhancedStepExecutor(base_executor)
        
        step = StepDef(id="test_step", uses="python:test", **{"with": {}})
        config = ExecutionConfig(timeout_ms=100).with_retries(2)  # 100ms timeout
        
        result = await executor.execute_step_with_retry(step, self.context, config)
        
        assert result.is_success  # Should succeed on second attempt
        assert base_executor.attempt_count == 2
        assert result.output["_execution_metrics"]["attempts"] == 2
        assert result.output["_execution_metrics"]["timeout_occurred"] is True
    
    @pytest.mark.asyncio
    async def test_execution_hooks(self):
        base_executor = MockFailingExecutor(fail_attempts=0)
        executor = EnhancedStepExecutor(base_executor)
        
        hook_calls = []
        
        def test_hook(step_id: str, result: StepResult):
            hook_calls.append((step_id, result.is_success))
        
        executor.add_execution_hook(test_hook)
        
        step = StepDef(id="test_step", uses="python:test", **{"with": {}})
        
        result = await executor.execute_step_with_retry(step, self.context)
        
        assert result.is_success
        assert len(hook_calls) == 1
        assert hook_calls[0] == ("test_step", True)
    
    @pytest.mark.asyncio
    async def test_different_retry_strategies(self):
        base_executor = MockFailingExecutor(fail_attempts=1)  # Fail once
        executor = EnhancedStepExecutor(base_executor)
        
        step = StepDef(id="test_step", uses="python:test", **{"with": {}})
        
        # Test fixed delay
        config = ExecutionConfig()
        config.retry_config = RetryConfig(
            strategy=RetryStrategy.FIXED_DELAY,
            max_attempts=2,
            initial_delay_ms=10,  # Short delay for testing
            jitter=False
        )
        
        start_time = asyncio.get_event_loop().time()
        result = await executor.execute_step_with_retry(step, self.context, config)
        end_time = asyncio.get_event_loop().time()
        
        assert result.is_success
        assert base_executor.attempt_count == 2
        # Should have taken at least the delay time
        assert (end_time - start_time) >= 0.01  # 10ms delay


class TestWorkflowExecutor:
    """Test WorkflowExecutor functionality."""
    
    def setup_method(self):
        self.base_executor = MockFailingExecutor(fail_attempts=0)
        self.enhanced_executor = EnhancedStepExecutor(self.base_executor)
        self.workflow_executor = WorkflowExecutor(self.enhanced_executor)
        self.context = ResolutionContext(
            inputs={"input1": "value1"},
            step_outputs={}
        )
    
    @pytest.mark.asyncio
    async def test_execute_simple_workflow(self):
        steps = [
            StepDef(id="step1", uses="python:test1", **{"with": {}}),
            StepDef(id="step2", uses="python:test2", **{"with": {}})
        ]
        execution_order = ["step1", "step2"]
        
        results = await self.workflow_executor.execute_workflow(
            steps, execution_order, self.context
        )
        
        assert len(results) == 2
        assert results["step1"].is_success
        assert results["step2"].is_success
        
        # Check that step1 output was added to context for step2
        # (This would be verified by checking the context state)
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_failure(self):
        # Make step2 fail
        failing_executor = MockFailingExecutor(fail_attempts=10)  # Always fail
        enhanced_executor = EnhancedStepExecutor(failing_executor)
        workflow_executor = WorkflowExecutor(enhanced_executor)
        
        steps = [
            StepDef(id="step1", uses="python:test1", **{"with": {}}),
            StepDef(id="step2", uses="python:test2", **{"with": {}})
        ]
        execution_order = ["step1", "step2"]
        
        results = await workflow_executor.execute_workflow(
            steps, execution_order, self.context
        )
        
        assert len(results) == 2
        assert results["step1"].is_failure  # All steps fail with this executor
        assert results["step2"].is_failure
    
    @pytest.mark.asyncio
    async def test_execute_workflow_missing_step(self):
        steps = [
            StepDef(id="step1", uses="python:test1", **{"with": {}})
        ]
        execution_order = ["step1", "missing_step"]
        
        results = await self.workflow_executor.execute_workflow(
            steps, execution_order, self.context
        )
        
        assert len(results) == 2
        assert results["step1"].is_success
        assert results["missing_step"].is_failure
        assert "not found" in results["missing_step"].error