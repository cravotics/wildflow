"""
PydanticAI agent integration for WildFlow.

This module provides typed LLM agents using PydanticAI with output validation
and model override support for different agent types.
"""

import re
from typing import Dict, Any, Optional, Type, Union, List
from pydantic import BaseModel
import logging

# Import PydanticAI components (these would be real imports in production)
try:
    from pydantic_ai import Agent, RunContext
    from pydantic_ai.models.openai import OpenAIModel
    from pydantic_ai.models.anthropic import AnthropicModel
    PYDANTIC_AI_AVAILABLE = True
except ImportError:
    # Mock classes for development/testing when PydanticAI isn't installed
    PYDANTIC_AI_AVAILABLE = False
    
    class Agent:
        def __init__(self, model, output_type=None, instructions="", tools=None):
            self.model = model
            self.output_type = output_type
            self.instructions = instructions
            self.tools = tools or []
        
        async def run(self, inputs):
            # Mock implementation
            from dataclasses import dataclass
            
            @dataclass
            class MockResult:
                output: Any
                metrics: Any = None
            
            # Create mock output based on output_type
            if self.output_type:
                mock_data = self._create_mock_output()
                output = self.output_type(**mock_data)
            else:
                output = {"result": "Mock agent output"}
            
            return MockResult(output=output)
        
        def _create_mock_output(self):
            """Create mock output data based on output type."""
            type_name = self.output_type.__name__
            
            if type_name == "SummaryOut":
                return {
                    "text": "This is a mock summary of the input content.",
                    "markdown": "# Mock Summary\n\nThis is a **mock summary** of the input content.",
                    "toplines": ["Key point 1", "Key point 2", "Key point 3"],
                    "confidence": 0.95,
                    "word_count": 10
                }
            elif type_name == "EmailOut":
                return {
                    "subject": "Mock Email Subject",
                    "body": "Dear recipient,\n\nThis is a mock email body.\n\nBest regards,\nMock Agent",
                    "recipients": ["recipient@example.com"],
                    "priority": "normal",
                    "tone": "professional"
                }
            elif type_name == "AnalysisOut":
                return {
                    "insights": ["Mock insight 1", "Mock insight 2"],
                    "metrics": {"accuracy": 0.95, "processing_time": 1.2},
                    "recommendations": ["Mock recommendation 1", "Mock recommendation 2"],
                    "confidence": 0.88,
                    "data_quality": "high"
                }
            elif type_name == "ClassificationOut":
                return {
                    "category": "mock_category",
                    "subcategory": "mock_subcategory",
                    "confidence": 0.85,
                    "alternatives": [{"alternative_category": 0.15}],
                    "reasoning": "Mock classification reasoning"
                }
            elif type_name == "ValidationOut":
                return {
                    "is_valid": True,
                    "errors": [],
                    "warnings": ["Mock warning"],
                    "score": 0.9,
                    "suggestions": ["Mock suggestion"]
                }
            elif type_name == "GenerationOut":
                return {
                    "generated_content": "Mock generated content",
                    "content_type": "mock_type",
                    "style": "mock_style",
                    "word_count": 4,
                    "metadata": {"mock_key": "mock_value"}
                }
            else:
                # Generic mock output - try to create minimal valid data
                return {"result": f"Mock output for {type_name}"}
    
    class RunContext:
        def __init__(self, data=None):
            self.data = data
    
    class OpenAIModel:
        def __init__(self, model="gpt-4o-mini"):
            self.model = model
    
    class AnthropicModel:
        def __init__(self, model="claude-3-sonnet"):
            self.model = model

from .schemas import (
    SummaryOut, EmailOut, AnalysisOut, ClassificationOut,
    TranslationOut, ValidationOut, ExtractionOut, GenerationOut,
    get_schema_class
)


class ModelProvider(str):
    """Supported model providers."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


def create_model(model_name: str = "gpt-4o-mini", provider: str = ModelProvider.OPENAI):
    """
    Create a model instance for the specified provider.
    
    Args:
        model_name: Name of the model
        provider: Model provider (openai, anthropic)
        
    Returns:
        Model instance
    """
    if provider == ModelProvider.OPENAI:
        return OpenAIModel(model=model_name)
    elif provider == ModelProvider.ANTHROPIC:
        return AnthropicModel(model=model_name)
    else:
        raise ValueError(f"Unsupported model provider: {provider}")


class AgentRegistry:
    """Registry for managing PydanticAI agents."""
    
    def __init__(self):
        self.agents: Dict[str, Agent] = {}
        self.logger = logging.getLogger(__name__)
        self._initialize_default_agents()
    
    def _initialize_default_agents(self):
        """Initialize default agents for common tasks."""
        
        # Summarization agent
        self.register_agent(
            "summarize",
            Agent(
                model=create_model(),
                output_type=SummaryOut,
                instructions="""
                You are a professional summarization agent. Create concise, accurate summaries 
                of the provided content. Include key points as toplines and provide both plain 
                text and markdown versions when possible. Always assess your confidence in the summary.
                """
            )
        )
        
        # Email writing agent
        self.register_agent(
            "email_writer",
            Agent(
                model=create_model(),
                output_type=EmailOut,
                instructions="""
                You are a professional email writing agent. Create clear, well-structured emails
                based on the provided content and context. Adapt the tone and style to the specified
                audience. Always include appropriate subject lines and maintain professional standards.
                """
            )
        )
        
        # Data analysis agent
        self.register_agent(
            "analyze",
            Agent(
                model=create_model(),
                output_type=AnalysisOut,
                instructions="""
                You are a data analysis agent. Analyze the provided data and extract meaningful
                insights, metrics, and recommendations. Assess data quality and provide confidence
                scores for your analysis. Focus on actionable insights.
                """
            )
        )
        
        # Classification agent
        self.register_agent(
            "classify",
            Agent(
                model=create_model(),
                output_type=ClassificationOut,
                instructions="""
                You are a classification agent. Categorize the provided content into appropriate
                categories and subcategories. Provide confidence scores and alternative classifications.
                Explain your reasoning for the classification decision.
                """
            )
        )
        
        # Validation agent
        self.register_agent(
            "validate",
            Agent(
                model=create_model(),
                output_type=ValidationOut,
                instructions="""
                You are a validation agent. Check the provided content for correctness, completeness,
                and adherence to specified criteria. Identify errors, warnings, and provide
                suggestions for improvement. Assign an overall validation score.
                """
            )
        )
        
        # Content generation agent
        self.register_agent(
            "generate",
            Agent(
                model=create_model(),
                output_type=GenerationOut,
                instructions="""
                You are a content generation agent. Create high-quality content based on the
                provided requirements and context. Adapt style and tone as specified. Track
                word count and provide relevant metadata.
                """
            )
        )
    
    def register_agent(self, name: str, agent: Agent) -> None:
        """
        Register an agent with the given name.
        
        Args:
            name: Agent name
            agent: PydanticAI Agent instance
        """
        self.agents[name] = agent
        self.logger.debug(f"Registered agent: {name}")
    
    def get_agent(self, name: str) -> Optional[Agent]:
        """
        Get an agent by name.
        
        Args:
            name: Agent name
            
        Returns:
            Agent instance or None if not found
        """
        return self.agents.get(name)
    
    def list_agents(self) -> List[str]:
        """
        Get list of registered agent names.
        
        Returns:
            List of agent names
        """
        return list(self.agents.keys())
    
    def create_agent_with_override(
        self, 
        base_agent_name: str, 
        model_override: str,
        provider: str = ModelProvider.OPENAI
    ) -> Optional[Agent]:
        """
        Create a new agent based on an existing one with model override.
        
        Args:
            base_agent_name: Name of the base agent
            model_override: New model name to use
            provider: Model provider
            
        Returns:
            New agent instance with overridden model
        """
        base_agent = self.get_agent(base_agent_name)
        if not base_agent:
            return None
        
        # Create new agent with overridden model
        new_model = create_model(model_override, provider)
        
        new_agent = Agent(
            model=new_model,
            output_type=base_agent.output_type,
            instructions=base_agent.instructions,
            tools=base_agent.tools
        )
        
        return new_agent


class PydanticAIAdapter:
    """Adapter for executing PydanticAI agents in WildFlow workflows."""
    
    def __init__(self, registry: AgentRegistry = None):
        self.registry = registry or AgentRegistry()
        self.logger = logging.getLogger(__name__)
    
    async def execute_agent(
        self,
        agent_name: str,
        inputs: Dict[str, Any],
        model_override: Optional[str] = None,
        schema_override: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute a PydanticAI agent with the given inputs.
        
        Args:
            agent_name: Name of the agent to execute
            inputs: Input parameters for the agent
            model_override: Optional model override
            schema_override: Optional schema override
            
        Returns:
            Agent output as dictionary
        """
        # Get the agent
        if model_override:
            agent = self.registry.create_agent_with_override(agent_name, model_override)
            if not agent:
                raise ValueError(f"Failed to create agent with model override: {agent_name}")
        else:
            agent = self.registry.get_agent(agent_name)
            if not agent:
                raise ValueError(f"Agent not found: {agent_name}")
        
        # Override schema if specified
        if schema_override:
            schema_class = get_schema_class(schema_override)
            if schema_class:
                # Create new agent with overridden schema
                agent = Agent(
                    model=agent.model,
                    output_type=schema_class,
                    instructions=agent.instructions,
                    tools=agent.tools
                )
            else:
                self.logger.warning(f"Schema not found: {schema_override}, using default")
        
        self.logger.info(f"Executing agent: {agent_name}")
        self.logger.debug(f"Agent inputs: {list(inputs.keys())}")
        
        try:
            # Execute the agent
            result = await agent.run(inputs)
            
            # Convert output to dictionary
            if hasattr(result.output, 'model_dump'):
                output_dict = result.output.model_dump()
            elif hasattr(result.output, 'dict'):
                output_dict = result.output.dict()
            else:
                output_dict = dict(result.output) if result.output else {}
            
            # Add execution metadata
            output_dict['_agent_metadata'] = {
                'agent_name': agent_name,
                'model_used': getattr(agent.model, 'model', 'unknown'),
                'schema_type': agent.output_type.__name__ if agent.output_type else 'unknown',
                'input_keys': list(inputs.keys())
            }
            
            # Add metrics if available
            if hasattr(result, 'metrics') and result.metrics:
                output_dict['_agent_metadata']['metrics'] = {
                    'input_tokens': getattr(result.metrics, 'input_tokens', None),
                    'output_tokens': getattr(result.metrics, 'output_tokens', None),
                    'latency_ms': getattr(result.metrics, 'latency_ms', None),
                }
            
            self.logger.info(f"Agent {agent_name} completed successfully")
            return output_dict
            
        except Exception as e:
            self.logger.error(f"Agent {agent_name} failed: {str(e)}")
            raise


# Global registry instance
_global_registry = AgentRegistry()


def get_agent_registry() -> AgentRegistry:
    """Get the global agent registry."""
    return _global_registry


def register_custom_agent(name: str, agent: Agent) -> None:
    """
    Register a custom agent globally.
    
    Args:
        name: Agent name
        agent: PydanticAI Agent instance
    """
    _global_registry.register_agent(name, agent)


def create_custom_agent(
    name: str,
    instructions: str,
    output_schema: Type[BaseModel],
    model_name: str = "gpt-4o-mini",
    tools: List = None
) -> Agent:
    """
    Create a custom agent with the specified parameters.
    
    Args:
        name: Agent name
        instructions: Agent instructions/prompt
        output_schema: Pydantic schema for output validation
        model_name: Model to use
        tools: Optional list of tools
        
    Returns:
        Configured Agent instance
    """
    model = create_model(model_name)
    
    agent = Agent(
        model=model,
        output_type=output_schema,
        instructions=instructions,
        tools=tools or []
    )
    
    # Register the agent
    register_custom_agent(name, agent)
    
    return agent


# Tool functions for agents
async def redact_emails(ctx: RunContext, text: str) -> str:
    """Tool to redact email addresses from text."""
    return re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)


async def extract_numbers(ctx: RunContext, text: str) -> List[float]:
    """Tool to extract numbers from text."""
    import re
    numbers = re.findall(r'-?\d+\.?\d*', text)
    return [float(n) for n in numbers if n]


async def word_count(ctx: RunContext, text: str) -> int:
    """Tool to count words in text."""
    return len(text.split())


# Add tools to default agents
def add_default_tools():
    """Add default tools to agents that can benefit from them."""
    registry = get_agent_registry()
    
    # Add email redaction tool to email agent
    email_agent = registry.get_agent("email_writer")
    if email_agent and hasattr(email_agent, 'tools'):
        email_agent.tools.append(redact_emails)
    
    # Add number extraction to analysis agent
    analysis_agent = registry.get_agent("analyze")
    if analysis_agent and hasattr(analysis_agent, 'tools'):
        analysis_agent.tools.extend([extract_numbers, word_count])


# Initialize tools
if PYDANTIC_AI_AVAILABLE:
    add_default_tools()