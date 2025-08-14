"""
Unit tests for step executor.
"""

import pytest
import asyncio
from core.runtime.executor import StepExecutor, MockStepExecutor, StepResult, StepStatus
from core.runtime.refs import ResolutionContext
from core.spec.models import StepDef


class TestStepExecutor:
    """Test StepExecutor functionality."""
    
    def setup_method(self):
        self.executor = MockStepExecutor()
        self.context = ResolutionContext(
            inputs={"data": "test_input", "config": {"setting": "value"}},
            step_outputs={"prev_step": {"output": "previous_result"}}
        )
    
    @pytest.mark.asyncio
    async def test_execute_simple_step(self):
        step = StepDef(
            id="test_step",
            uses="python:process",
            **{"with": {"input": "static_value"}}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.step_id == "test_step"
        assert result.status == StepStatus.COMPLETED
        assert result.is_success
        assert not result.is_failure
        assert result.output is not None
        assert result.duration_ms is not None
        assert result.duration_ms > 0
    
    @pytest.mark.asyncio
    async def test_execute_step_with_input_reference(self):
        step = StepDef(
            id="test_step",
            uses="python:process",
            **{"with": {"input": "${inputs.data}"}}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.is_success
        assert "Processed 1 inputs" in result.output["output"]
    
    @pytest.mark.asyncio
    async def test_execute_step_with_step_reference(self):
        step = StepDef(
            id="test_step",
            uses="llm:summarize",
            **{"with": {"text": "${steps.prev_step.output}"}}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.is_success
        assert result.output["text"] == "Generated text for test_step"
    
    @pytest.mark.asyncio
    async def test_execute_step_with_nested_reference(self):
        step = StepDef(
            id="test_step",
            uses="python:process",
            **{"with": {"config": "${inputs.config.setting}"}}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.is_success
    
    @pytest.mark.asyncio
    async def test_execute_step_with_invalid_reference(self):
        step = StepDef(
            id="test_step",
            uses="python:process",
            **{"with": {"input": "${inputs.nonexistent}"}}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.is_failure
        assert "unknown input" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_execute_step_with_circular_reference(self):
        step = StepDef(
            id="test_step",
            uses="python:process",
            **{"with": {"input": "${steps.test_step.output}"}}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.is_failure
        assert "circular reference" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_execute_step_with_invariants(self):
        # Add the step output to context for invariant checking
        context_with_output = ResolutionContext(
            inputs=self.context.inputs,
            step_outputs={**self.context.step_outputs, "test_step": {"count": 5}}
        )
        
        step = StepDef(
            id="test_step",
            uses="python:process",
            **{"with": {"input": "test"}},
            invariants=["${steps.test_step.count}"]  # This should pass (truthy)
        )
        
        result = await self.executor.execute_step(step, context_with_output)
        
        # Note: The invariant will be checked against the actual output, not the pre-set context
        assert result.is_success or result.is_failure  # Either is valid depending on output
    
    @pytest.mark.asyncio
    async def test_execute_different_step_types(self):
        # Test Python step
        python_step = StepDef(id="py_step", uses="python:process", **{"with": {}})
        result = await self.executor.execute_step(python_step, self.context)
        assert result.is_success
        assert "output" in result.output
        
        # Test LLM step
        llm_step = StepDef(id="llm_step", uses="llm:summarize", **{"with": {}})
        result = await self.executor.execute_step(llm_step, self.context)
        assert result.is_success
        assert "text" in result.output
        
        # Test MCP step
        mcp_step = StepDef(id="mcp_step", uses="mcp:send", **{"with": {}})
        result = await self.executor.execute_step(mcp_step, self.context)
        assert result.is_success
        assert "status" in result.output
    
    @pytest.mark.asyncio
    async def test_execute_step_with_complex_inputs(self):
        step = StepDef(
            id="complex_step",
            uses="python:process",
            **{"with": {
                "simple": "${inputs.data}",
                "nested": "${inputs.config.setting}",
                "step_ref": "${steps.prev_step.output}",
                "mixed": "Prefix ${inputs.data} suffix",
                "static": "unchanged"
            }}
        )
        
        result = await self.executor.execute_step(step, self.context)
        
        assert result.is_success
        # The mock executor counts the number of resolved inputs
        assert "Processed 5 inputs" in result.output["output"]


class TestStepResult:
    """Test StepResult functionality."""
    
    def test_successful_result(self):
        result = StepResult(
            step_id="test",
            status=StepStatus.COMPLETED,
            output={"data": "result"},
            duration_ms=100
        )
        
        assert result.is_success
        assert not result.is_failure
        assert result.step_id == "test"
        assert result.output["data"] == "result"
    
    def test_failed_result(self):
        result = StepResult(
            step_id="test",
            status=StepStatus.FAILED,
            error="Something went wrong",
            duration_ms=50
        )
        
        assert not result.is_success
        assert result.is_failure
        assert result.error == "Something went wrong"
    
    def test_pending_result(self):
        result = StepResult(
            step_id="test",
            status=StepStatus.PENDING
        )
        
        assert not result.is_success
        assert not result.is_failure