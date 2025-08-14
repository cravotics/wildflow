"""
LLM step executor using PydanticAI agents.

This module provides the executor for LLM steps in WildFlow workflows,
integrating with PydanticAI agents for typed outputs and validation.
"""

from typing import Dict, Any, Optional, List
import logging

from core.spec.models import StepDef
from core.runtime.executor import StepExecutor
from .pydantic_ai_agents import PydanticAIAdapter, get_agent_registry


class LLMStepExecutor(StepExecutor):
    """Step executor for LLM-based workflow steps."""
    
    def __init__(self, model_overrides: Optional[Dict[str, str]] = None):
        super().__init__()
        self.adapter = PydanticAIAdapter()
        self.model_overrides = model_overrides or {}
        self.logger = logging.getLogger(__name__)
    
    async def _execute_step_impl(
        self,
        step: StepDef,
        resolved_inputs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute an LLM step using PydanticAI agents.
        
        Args:
            step: Step definition
            resolved_inputs: Resolved input parameters
            
        Returns:
            Step output dictionary
        """
        # Extract agent name from step.uses (format: "llm:agent_name")
        if not step.uses.startswith("llm:"):
            raise ValueError(f"Invalid LLM step format: {step.uses}")
        
        agent_name = step.uses[4:]  # Remove "llm:" prefix
        
        # Check for model override
        model_override = None
        if agent_name in self.model_overrides:
            model_override = self.model_overrides[agent_name]
            self.logger.info(f"Using model override for {agent_name}: {model_override}")
        
        # Check for schema override from step definition
        schema_override = step.schema_ if hasattr(step, 'schema_') else None
        
        try:
            # Execute the agent
            result = await self.adapter.execute_agent(
                agent_name=agent_name,
                inputs=resolved_inputs,
                model_override=model_override,
                schema_override=schema_override
            )
            
            self.logger.info(f"LLM step {step.id} completed successfully")
            return result
            
        except Exception as e:
            self.logger.error(f"LLM step {step.id} failed: {str(e)}")
            raise


class LLMStepValidator:
    """Validator for LLM step configurations."""
    
    def __init__(self):
        self.registry = get_agent_registry()
        self.logger = logging.getLogger(__name__)
    
    def validate_step(self, step: StepDef) -> List[str]:
        """
        Validate an LLM step configuration.
        
        Args:
            step: Step definition to validate
            
        Returns:
            List of validation errors
        """
        errors = []
        
        if not step.uses.startswith("llm:"):
            errors.append(f"Step {step.id}: Invalid LLM step format, must start with 'llm:'")
            return errors
        
        agent_name = step.uses[4:]
        
        # Check if agent exists
        if not self.registry.get_agent(agent_name):
            errors.append(f"Step {step.id}: Unknown LLM agent '{agent_name}'")
            available_agents = self.registry.list_agents()
            if available_agents:
                errors.append(f"Available agents: {', '.join(available_agents)}")
        
        # Validate schema reference if provided
        if hasattr(step, 'schema_') and step.schema_:
            from .schemas import get_schema_class
            if not get_schema_class(step.schema_):
                errors.append(f"Step {step.id}: Unknown schema '{step.schema_}'")
        
        return errors
    
    def get_missing_schemas(self, steps: List[StepDef]) -> List[str]:
        """
        Get list of LLM steps that don't have schemas defined.
        
        Args:
            steps: List of step definitions
            
        Returns:
            List of step IDs missing schemas
        """
        missing = []
        
        for step in steps:
            if step.uses.startswith("llm:"):
                if not hasattr(step, 'schema_') or not step.schema_:
                    missing.append(step.id)
        
        return missing


def create_llm_executor(model_overrides: Optional[Dict[str, str]] = None) -> LLMStepExecutor:
    """
    Create an LLM step executor with optional model overrides.
    
    Args:
        model_overrides: Dictionary mapping agent names to model names
        
    Returns:
        Configured LLMStepExecutor
    """
    return LLMStepExecutor(model_overrides)


def validate_llm_steps(steps: List[StepDef]) -> Dict[str, List[str]]:
    """
    Validate all LLM steps in a workflow.
    
    Args:
        steps: List of step definitions
        
    Returns:
        Dictionary mapping step IDs to validation errors
    """
    validator = LLMStepValidator()
    validation_results = {}
    
    for step in steps:
        if step.uses.startswith("llm:"):
            errors = validator.validate_step(step)
            if errors:
                validation_results[step.id] = errors
    
    return validation_results


def get_available_agents() -> List[str]:
    """
    Get list of available LLM agents.
    
    Returns:
        List of agent names
    """
    registry = get_agent_registry()
    return registry.list_agents()


def get_available_schemas() -> List[str]:
    """
    Get list of available output schemas.
    
    Returns:
        List of schema names
    """
    from .schemas import list_available_schemas
    return list_available_schemas()