"""
Step executor framework for WildFlow workflows.

This module provides the base execution framework for workflow steps,
including input resolution, output validation, and error handling.
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import asyncio
import logging

from core.spec.models import StepDef
from .refs import ResolutionContext, resolve_refs, validate_refs


class StepStatus(str, Enum):
    """Status of step execution."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StepResult:
    """Result of step execution."""
    
    step_id: str
    status: StepStatus
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration_ms: Optional[int] = None
    
    @property
    def is_success(self) -> bool:
        """Check if step completed successfully."""
        return self.status == StepStatus.COMPLETED
    
    @property
    def is_failure(self) -> bool:
        """Check if step failed."""
        return self.status == StepStatus.FAILED


class StepExecutionError(Exception):
    """Exception raised during step execution."""
    
    def __init__(self, step_id: str, message: str, cause: Optional[Exception] = None):
        self.step_id = step_id
        self.message = message
        self.cause = cause
        super().__init__(f"Step '{step_id}' failed: {message}")


class StepExecutor:
    """Base class for step execution with common logic."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    async def execute_step(
        self,
        step: StepDef,
        context: ResolutionContext
    ) -> StepResult:
        """
        Execute a workflow step with input resolution and error handling.
        
        Args:
            step: Step definition to execute
            context: Resolution context with inputs and step outputs
            
        Returns:
            StepResult with execution outcome
        """
        start_time = asyncio.get_event_loop().time()
        
        try:
            self.logger.info(f"Starting execution of step '{step.id}' ({step.uses})")
            
            # Validate references before execution
            validation_errors = self._validate_step_references(step, context)
            if validation_errors:
                error_msg = f"Reference validation failed: {'; '.join(validation_errors)}"
                self.logger.error(f"Step '{step.id}': {error_msg}")
                return StepResult(
                    step_id=step.id,
                    status=StepStatus.FAILED,
                    error=error_msg
                )
            
            # Resolve step inputs
            resolved_inputs = self._resolve_step_inputs(step, context)
            self.logger.debug(f"Step '{step.id}' resolved inputs: {list(resolved_inputs.keys())}")
            
            # Execute the step based on its type
            output = await self._execute_step_impl(step, resolved_inputs)
            
            # Validate output if schema is specified
            if step.schema_:
                validation_result = self._validate_step_output(step, output)
                if not validation_result.is_valid:
                    error_msg = f"Output validation failed: {'; '.join(validation_result.errors)}"
                    self.logger.error(f"Step '{step.id}': {error_msg}")
                    return StepResult(
                        step_id=step.id,
                        status=StepStatus.FAILED,
                        error=error_msg
                    )
            
            # Check invariants
            invariant_errors = self._check_invariants(step, output, context)
            if invariant_errors:
                error_msg = f"Invariant validation failed: {'; '.join(invariant_errors)}"
                self.logger.error(f"Step '{step.id}': {error_msg}")
                return StepResult(
                    step_id=step.id,
                    status=StepStatus.FAILED,
                    error=error_msg
                )
            
            end_time = asyncio.get_event_loop().time()
            duration_ms = int((end_time - start_time) * 1000)
            
            self.logger.info(f"Step '{step.id}' completed successfully in {duration_ms}ms")
            
            return StepResult(
                step_id=step.id,
                status=StepStatus.COMPLETED,
                output=output,
                duration_ms=duration_ms
            )
            
        except Exception as e:
            end_time = asyncio.get_event_loop().time()
            duration_ms = int((end_time - start_time) * 1000)
            
            error_msg = str(e)
            self.logger.error(f"Step '{step.id}' failed after {duration_ms}ms: {error_msg}")
            
            return StepResult(
                step_id=step.id,
                status=StepStatus.FAILED,
                error=error_msg,
                duration_ms=duration_ms
            )
    
    def _validate_step_references(
        self,
        step: StepDef,
        context: ResolutionContext
    ) -> List[str]:
        """Validate that all references in step inputs are valid."""
        available_inputs = set(context.inputs.keys())
        available_steps = set(context.step_outputs.keys())
        
        # Validate step inputs
        errors = validate_refs(
            step.with_,
            available_inputs,
            available_steps,
            current_step=step.id
        )
        
        # Validate invariants
        for invariant in step.invariants:
            invariant_errors = validate_refs(
                invariant,
                available_inputs,
                available_steps,
                current_step=step.id
            )
            errors.extend(invariant_errors)
        
        return errors
    
    def _resolve_step_inputs(
        self,
        step: StepDef,
        context: ResolutionContext
    ) -> Dict[str, Any]:
        """Resolve all references in step inputs."""
        return resolve_refs(step.with_, context)
    
    async def _execute_step_impl(
        self,
        step: StepDef,
        resolved_inputs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the actual step logic. To be implemented by subclasses.
        
        Args:
            step: Step definition
            resolved_inputs: Resolved input parameters
            
        Returns:
            Step output dictionary
        """
        raise NotImplementedError("Subclasses must implement _execute_step_impl")
    
    def _validate_step_output(self, step: StepDef, output: Dict[str, Any]):
        """Validate step output against schema. To be implemented."""
        # Placeholder for output validation
        # In a real implementation, this would validate against the Pydantic schema
        from dataclasses import dataclass
        
        @dataclass
        class ValidationResult:
            is_valid: bool = True
            errors: List[str] = None
            
            def __post_init__(self):
                if self.errors is None:
                    self.errors = []
        
        return ValidationResult()
    
    def _check_invariants(
        self,
        step: StepDef,
        output: Dict[str, Any],
        context: ResolutionContext
    ) -> List[str]:
        """Check step invariants against output."""
        errors = []
        
        # Create a temporary context with the current step's output
        temp_context = ResolutionContext(
            inputs=context.inputs,
            step_outputs={**context.step_outputs, step.id: output}
        )
        
        for invariant in step.invariants:
            try:
                # Resolve the invariant expression
                resolved_invariant = resolve_refs(invariant, temp_context)
                
                # For now, just check if it's a non-empty string or truthy value
                # In a real implementation, this would evaluate the expression
                if not resolved_invariant:
                    errors.append(f"Invariant failed: {invariant}")
                    
            except Exception as e:
                errors.append(f"Invariant evaluation error: {invariant} - {str(e)}")
        
        return errors


class MockStepExecutor(StepExecutor):
    """Mock step executor for testing purposes."""
    
    async def _execute_step_impl(
        self,
        step: StepDef,
        resolved_inputs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Mock implementation that returns test output."""
        
        # Simulate different step types
        if step.uses.startswith("python:"):
            return {
                "output": f"Processed {len(resolved_inputs)} inputs",
                "status": "completed",
                "metadata": {"processed_at": "2024-01-01T00:00:00Z"}
            }
        elif step.uses.startswith("llm:"):
            return {
                "text": f"Generated text for {step.id}",
                "markdown": f"# Generated Markdown for {step.id}\n\nContent here...",
                "confidence": 0.95,
                "tokens_used": 150
            }
        elif step.uses.startswith("mcp:"):
            return {
                "status": "sent",
                "message_id": f"msg_{step.id}",
                "timestamp": "2024-01-01T00:00:00Z"
            }
        else:
            return {
                "output": "Generic step output",
                "step_type": step.uses
            }