"""
Enhanced step execution framework for WildFlow workflows.

This module provides advanced step execution capabilities including
retry mechanisms, timeout handling, and execution state management.
"""

import asyncio
import time
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
import logging
from contextlib import asynccontextmanager

from core.spec.models import StepDef
from .refs import ResolutionContext
from .executor import StepExecutor, StepResult, StepStatus


class RetryStrategy(str, Enum):
    """Retry strategies for step execution."""
    NONE = "none"
    FIXED_DELAY = "fixed_delay"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"


@dataclass
class RetryConfig:
    """Configuration for step retry behavior."""
    
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    max_attempts: int = 3
    initial_delay_ms: int = 1000
    max_delay_ms: int = 30000
    backoff_multiplier: float = 2.0
    jitter: bool = True
    
    def calculate_delay(self, attempt: int) -> int:
        """Calculate delay for the given attempt number (0-based)."""
        if self.strategy == RetryStrategy.NONE:
            return 0
        elif self.strategy == RetryStrategy.FIXED_DELAY:
            delay = self.initial_delay_ms
        elif self.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = self.initial_delay_ms * (attempt + 1)
        elif self.strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = self.initial_delay_ms * (self.backoff_multiplier ** attempt)
        else:
            delay = self.initial_delay_ms
        
        # Apply maximum delay limit
        delay = min(delay, self.max_delay_ms)
        
        # Add jitter to prevent thundering herd
        if self.jitter and delay > 0:
            import random
            jitter_amount = delay * 0.1  # 10% jitter
            delay += random.uniform(-jitter_amount, jitter_amount)
        
        return max(0, int(delay))


@dataclass
class ExecutionConfig:
    """Configuration for step execution."""
    
    timeout_ms: Optional[int] = None
    retry_config: RetryConfig = field(default_factory=RetryConfig)
    enable_metrics: bool = True
    enable_logging: bool = True
    
    def with_timeout(self, timeout_ms: int) -> 'ExecutionConfig':
        """Create a copy with the specified timeout."""
        config = ExecutionConfig(
            timeout_ms=timeout_ms,
            retry_config=self.retry_config,
            enable_metrics=self.enable_metrics,
            enable_logging=self.enable_logging
        )
        return config
    
    def with_retries(self, max_attempts: int, strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF) -> 'ExecutionConfig':
        """Create a copy with the specified retry configuration."""
        retry_config = RetryConfig(
            strategy=strategy,
            max_attempts=max_attempts,
            initial_delay_ms=self.retry_config.initial_delay_ms,
            max_delay_ms=self.retry_config.max_delay_ms,
            backoff_multiplier=self.retry_config.backoff_multiplier,
            jitter=self.retry_config.jitter
        )
        config = ExecutionConfig(
            timeout_ms=self.timeout_ms,
            retry_config=retry_config,
            enable_metrics=self.enable_metrics,
            enable_logging=self.enable_logging
        )
        return config


@dataclass
class ExecutionMetrics:
    """Metrics collected during step execution."""
    
    step_id: str
    total_duration_ms: int = 0
    attempts: int = 0
    retries: int = 0
    timeout_occurred: bool = False
    final_status: StepStatus = StepStatus.PENDING
    error_messages: List[str] = field(default_factory=list)
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate (0.0 to 1.0)."""
        return 1.0 if self.final_status == StepStatus.COMPLETED else 0.0
    
    @property
    def average_attempt_duration_ms(self) -> float:
        """Calculate average duration per attempt."""
        return self.total_duration_ms / max(1, self.attempts)


class ExecutionTimeoutError(Exception):
    """Exception raised when step execution times out."""
    
    def __init__(self, step_id: str, timeout_ms: int):
        self.step_id = step_id
        self.timeout_ms = timeout_ms
        super().__init__(f"Step '{step_id}' timed out after {timeout_ms}ms")


class EnhancedStepExecutor:
    """Enhanced step executor with retry logic and advanced error handling."""
    
    def __init__(self, base_executor: StepExecutor):
        self.base_executor = base_executor
        self.logger = logging.getLogger(__name__)
        self._execution_hooks: List[Callable] = []
    
    def add_execution_hook(self, hook: Callable[[str, StepResult], None]) -> None:
        """Add a hook that gets called after each step execution."""
        self._execution_hooks.append(hook)
    
    async def execute_step_with_retry(
        self,
        step: StepDef,
        context: ResolutionContext,
        config: ExecutionConfig = None
    ) -> StepResult:
        """
        Execute a step with retry logic and advanced error handling.
        
        Args:
            step: Step definition to execute
            context: Resolution context
            config: Execution configuration
            
        Returns:
            StepResult with execution outcome
        """
        if config is None:
            config = ExecutionConfig()
        
        metrics = ExecutionMetrics(step_id=step.id)
        start_time = time.time()
        
        last_result = None
        
        for attempt in range(config.retry_config.max_attempts):
            metrics.attempts += 1
            
            if attempt > 0:
                metrics.retries += 1
                delay_ms = config.retry_config.calculate_delay(attempt - 1)
                
                if config.enable_logging:
                    self.logger.info(f"Retrying step '{step.id}' (attempt {attempt + 1}/{config.retry_config.max_attempts}) after {delay_ms}ms delay")
                
                if delay_ms > 0:
                    await asyncio.sleep(delay_ms / 1000.0)
            
            try:
                # Execute with timeout if configured
                if config.timeout_ms:
                    result = await asyncio.wait_for(
                        self.base_executor.execute_step(step, context),
                        timeout=config.timeout_ms / 1000.0
                    )
                else:
                    result = await self.base_executor.execute_step(step, context)
                
                # Success - break out of retry loop
                if result.is_success:
                    metrics.final_status = StepStatus.COMPLETED
                    break
                else:
                    # Step failed, but we might retry
                    last_result = result
                    metrics.error_messages.append(result.error or "Unknown error")
                    
                    if config.enable_logging:
                        self.logger.warning(f"Step '{step.id}' failed (attempt {attempt + 1}): {result.error}")
                    
                    # Don't retry if this is the last attempt
                    if attempt == config.retry_config.max_attempts - 1:
                        metrics.final_status = StepStatus.FAILED
                        break
            
            except asyncio.TimeoutError:
                metrics.timeout_occurred = True
                error_msg = f"Step timed out after {config.timeout_ms}ms"
                metrics.error_messages.append(error_msg)
                
                if config.enable_logging:
                    self.logger.error(f"Step '{step.id}' timed out (attempt {attempt + 1})")
                
                last_result = StepResult(
                    step_id=step.id,
                    status=StepStatus.FAILED,
                    error=error_msg
                )
                
                # Don't retry timeouts if this is the last attempt
                if attempt == config.retry_config.max_attempts - 1:
                    metrics.final_status = StepStatus.FAILED
                    break
            
            except Exception as e:
                error_msg = f"Unexpected error: {str(e)}"
                metrics.error_messages.append(error_msg)
                
                if config.enable_logging:
                    self.logger.error(f"Step '{step.id}' failed with unexpected error (attempt {attempt + 1}): {error_msg}")
                
                last_result = StepResult(
                    step_id=step.id,
                    status=StepStatus.FAILED,
                    error=error_msg
                )
                
                # Don't retry unexpected errors if this is the last attempt
                if attempt == config.retry_config.max_attempts - 1:
                    metrics.final_status = StepStatus.FAILED
                    break
        
        # Calculate final metrics
        end_time = time.time()
        metrics.total_duration_ms = int((end_time - start_time) * 1000)
        
        # Create final result
        if metrics.final_status == StepStatus.COMPLETED and result:
            final_result = result
        else:
            # Use the last result or create a failure result
            final_result = last_result or StepResult(
                step_id=step.id,
                status=StepStatus.FAILED,
                error="All retry attempts failed"
            )
        
        # Add metrics to result
        if hasattr(final_result, 'metrics'):
            final_result.metrics = metrics
        else:
            # Store metrics as additional data
            if not final_result.output:
                final_result.output = {}
            final_result.output['_execution_metrics'] = {
                'total_duration_ms': metrics.total_duration_ms,
                'attempts': metrics.attempts,
                'retries': metrics.retries,
                'timeout_occurred': metrics.timeout_occurred,
                'success_rate': metrics.success_rate
            }
        
        # Call execution hooks
        for hook in self._execution_hooks:
            try:
                hook(step.id, final_result)
            except Exception as e:
                self.logger.warning(f"Execution hook failed for step '{step.id}': {e}")
        
        if config.enable_logging:
            if final_result.is_success:
                self.logger.info(f"Step '{step.id}' completed successfully after {metrics.attempts} attempts in {metrics.total_duration_ms}ms")
            else:
                self.logger.error(f"Step '{step.id}' failed after {metrics.attempts} attempts in {metrics.total_duration_ms}ms")
        
        return final_result
    
    async def execute_step(
        self,
        step: StepDef,
        context: ResolutionContext
    ) -> StepResult:
        """Execute a step with default configuration."""
        return await self.execute_step_with_retry(step, context)


class WorkflowExecutor:
    """Orchestrates execution of complete workflows."""
    
    def __init__(self, step_executor: EnhancedStepExecutor):
        self.step_executor = step_executor
        self.logger = logging.getLogger(__name__)
    
    async def execute_workflow(
        self,
        steps: List[StepDef],
        execution_order: List[str],
        initial_context: ResolutionContext,
        config: ExecutionConfig = None
    ) -> Dict[str, StepResult]:
        """
        Execute a complete workflow in the specified order.
        
        Args:
            steps: List of step definitions
            execution_order: Order to execute steps (from topological sort)
            initial_context: Initial resolution context
            config: Execution configuration
            
        Returns:
            Dictionary mapping step IDs to their results
        """
        if config is None:
            config = ExecutionConfig()
        
        # Create step lookup
        step_lookup = {step.id: step for step in steps}
        results = {}
        context = ResolutionContext(
            inputs=initial_context.inputs.copy(),
            step_outputs=initial_context.step_outputs.copy()
        )
        
        self.logger.info(f"Starting workflow execution with {len(steps)} steps")
        
        for step_id in execution_order:
            if step_id not in step_lookup:
                error_msg = f"Step '{step_id}' not found in step definitions"
                self.logger.error(error_msg)
                results[step_id] = StepResult(
                    step_id=step_id,
                    status=StepStatus.FAILED,
                    error=error_msg
                )
                continue
            
            step = step_lookup[step_id]
            
            self.logger.info(f"Executing step: {step_id} ({step.uses})")
            
            # Execute step
            result = await self.step_executor.execute_step_with_retry(step, context, config)
            results[step_id] = result
            
            if result.is_success:
                # Add output to context for subsequent steps
                context.step_outputs[step_id] = result.output
                self.logger.debug(f"Step '{step_id}' output added to context")
            else:
                # Step failed - decide whether to continue or abort
                self.logger.error(f"Step '{step_id}' failed: {result.error}")
                
                # For now, continue execution (could be configurable)
                # In production, you might want to abort on critical step failures
                continue
        
        self.logger.info(f"Workflow execution completed. {len([r for r in results.values() if r.is_success])}/{len(results)} steps succeeded")
        
        return results


@asynccontextmanager
async def execution_context(config: ExecutionConfig = None):
    """Async context manager for step execution."""
    if config is None:
        config = ExecutionConfig()
    
    start_time = time.time()
    
    try:
        yield config
    finally:
        end_time = time.time()
        duration_ms = int((end_time - start_time) * 1000)
        
        if config.enable_logging:
            logger = logging.getLogger(__name__)
            logger.debug(f"Execution context completed in {duration_ms}ms")