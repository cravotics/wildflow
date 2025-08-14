"""
Unit tests for PydanticAI integration.
"""

import pytest
import asyncio
from core.runtime.adapters.schemas import (
    SummaryOut, EmailOut, AnalysisOut, get_schema_class, list_available_schemas
)
from core.runtime.adapters.pydantic_ai_agents import (
    AgentRegistry, PydanticAIAdapter, create_custom_agent, get_agent_registry
)
from core.runtime.adapters.llm_executor import (
    LLMStepExecutor, LLMStepValidator, validate_llm_steps, get_available_agents
)
from core.spec.models import StepDef


class TestSchemas:
    """Test Pydantic schemas for agent outputs."""
    
    def test_summary_out_schema(self):
        summary = SummaryOut(
            text="Test summary",
            markdown="# Test\n\nSummary content",
            toplines=["Point 1", "Point 2"],
            confidence=0.95,
            word_count=10
        )
        
        assert summary.text == "Test summary"
        assert summary.confidence == 0.95
        assert len(summary.toplines) == 2
        assert summary.word_count == 10
    
    def test_email_out_schema(self):
        email = EmailOut(
            subject="Test Subject",
            body="Test email body",
            recipients=["test@example.com"],
            priority="high",
            tone="formal"
        )
        
        assert email.subject == "Test Subject"
        assert email.body == "Test email body"
        assert email.recipients == ["test@example.com"]
        assert email.priority == "high"
        assert email.tone == "formal"
    
    def test_analysis_out_schema(self):
        analysis = AnalysisOut(
            insights=["Insight 1", "Insight 2"],
            metrics={"accuracy": 0.95, "recall": 0.88},
            recommendations=["Recommendation 1"],
            confidence=0.92,
            data_quality="high"
        )
        
        assert len(analysis.insights) == 2
        assert analysis.metrics["accuracy"] == 0.95
        assert analysis.confidence == 0.92
        assert analysis.data_quality == "high"
    
    def test_schema_registry(self):
        # Test getting schema by name
        schema_class = get_schema_class("SummaryOut")
        assert schema_class == SummaryOut
        
        # Test fully qualified name
        schema_class = get_schema_class("core.runtime.adapters.schemas.EmailOut")
        assert schema_class == EmailOut
        
        # Test unknown schema
        schema_class = get_schema_class("UnknownSchema")
        assert schema_class is None
        
        # Test listing schemas
        schemas = list_available_schemas()
        assert "SummaryOut" in schemas
        assert "EmailOut" in schemas


class TestAgentRegistry:
    """Test agent registry functionality."""
    
    def setup_method(self):
        self.registry = AgentRegistry()
    
    def test_default_agents_registered(self):
        agents = self.registry.list_agents()
        
        assert "summarize" in agents
        assert "email_writer" in agents
        assert "analyze" in agents
        assert "classify" in agents
        assert "validate" in agents
        assert "generate" in agents
    
    def test_get_agent(self):
        agent = self.registry.get_agent("summarize")
        assert agent is not None
        assert agent.output_type == SummaryOut
        
        # Test non-existent agent
        agent = self.registry.get_agent("nonexistent")
        assert agent is None
    
    def test_register_custom_agent(self):
        from core.runtime.adapters.pydantic_ai_agents import Agent, create_model
        
        custom_agent = Agent(
            model=create_model(),
            output_type=SummaryOut,
            instructions="Custom agent instructions"
        )
        
        self.registry.register_agent("custom", custom_agent)
        
        retrieved_agent = self.registry.get_agent("custom")
        assert retrieved_agent is not None
        assert retrieved_agent.instructions == "Custom agent instructions"
    
    def test_model_override(self):
        # Test creating agent with model override
        overridden_agent = self.registry.create_agent_with_override(
            "summarize", 
            "gpt-4"
        )
        
        assert overridden_agent is not None
        assert overridden_agent.output_type == SummaryOut
        
        # Test with non-existent base agent
        overridden_agent = self.registry.create_agent_with_override(
            "nonexistent", 
            "gpt-4"
        )
        
        assert overridden_agent is None


class TestPydanticAIAdapter:
    """Test PydanticAI adapter functionality."""
    
    def setup_method(self):
        self.adapter = PydanticAIAdapter()
    
    @pytest.mark.asyncio
    async def test_execute_agent_success(self):
        inputs = {
            "text": "This is a test document that needs to be summarized.",
            "style": "concise"
        }
        
        result = await self.adapter.execute_agent("summarize", inputs)
        
        assert isinstance(result, dict)
        assert "text" in result
        assert "confidence" in result
        assert "_agent_metadata" in result
        
        metadata = result["_agent_metadata"]
        assert metadata["agent_name"] == "summarize"
        assert metadata["schema_type"] == "SummaryOut"
        assert "text" in metadata["input_keys"]
    
    @pytest.mark.asyncio
    async def test_execute_agent_with_model_override(self):
        inputs = {"text": "Test content"}
        
        result = await self.adapter.execute_agent(
            "summarize", 
            inputs, 
            model_override="gpt-4"
        )
        
        assert isinstance(result, dict)
        assert "_agent_metadata" in result
        # Note: In mock implementation, model name might not change
    
    @pytest.mark.asyncio
    async def test_execute_agent_with_schema_override(self):
        inputs = {"text": "Test content"}
        
        result = await self.adapter.execute_agent(
            "summarize",
            inputs,
            schema_override="EmailOut"
        )
        
        assert isinstance(result, dict)
        # Should have email-specific fields due to schema override
        assert "subject" in result or "body" in result
    
    @pytest.mark.asyncio
    async def test_execute_nonexistent_agent(self):
        inputs = {"text": "Test"}
        
        with pytest.raises(ValueError, match="Agent not found"):
            await self.adapter.execute_agent("nonexistent", inputs)


class TestLLMStepExecutor:
    """Test LLM step executor."""
    
    def setup_method(self):
        self.executor = LLMStepExecutor()
    
    @pytest.mark.asyncio
    async def test_execute_llm_step(self):
        step = StepDef(
            id="test_summarize",
            uses="llm:summarize",
            **{"with": {}}
        )
        
        resolved_inputs = {
            "text": "This is a test document for summarization.",
            "style": "concise"
        }
        
        result = await self.executor._execute_step_impl(step, resolved_inputs)
        
        assert isinstance(result, dict)
        assert "text" in result
        assert "confidence" in result
        assert "_agent_metadata" in result
    
    @pytest.mark.asyncio
    async def test_execute_with_model_override(self):
        executor = LLMStepExecutor(model_overrides={"summarize": "gpt-4"})
        
        step = StepDef(
            id="test_summarize",
            uses="llm:summarize",
            **{"with": {}}
        )
        
        resolved_inputs = {"text": "Test content"}
        
        result = await executor._execute_step_impl(step, resolved_inputs)
        
        assert isinstance(result, dict)
        assert "_agent_metadata" in result
    
    @pytest.mark.asyncio
    async def test_invalid_llm_step_format(self):
        step = StepDef(
            id="invalid_step",
            uses="python:not_llm",  # Wrong prefix
            **{"with": {}}
        )
        
        with pytest.raises(ValueError, match="Invalid LLM step format"):
            await self.executor._execute_step_impl(step, {})


class TestLLMStepValidator:
    """Test LLM step validator."""
    
    def setup_method(self):
        self.validator = LLMStepValidator()
    
    def test_validate_valid_step(self):
        step = StepDef(
            id="valid_step",
            uses="llm:summarize",
            **{"with": {}}
        )
        
        errors = self.validator.validate_step(step)
        assert len(errors) == 0
    
    def test_validate_invalid_format(self):
        step = StepDef(
            id="invalid_step",
            uses="python:not_llm",
            **{"with": {}}
        )
        
        errors = self.validator.validate_step(step)
        assert len(errors) > 0
        assert "Invalid LLM step format" in errors[0]
    
    def test_validate_unknown_agent(self):
        step = StepDef(
            id="unknown_agent_step",
            uses="llm:unknown_agent",
            **{"with": {}}
        )
        
        errors = self.validator.validate_step(step)
        assert len(errors) > 0
        assert "Unknown LLM agent" in errors[0]
    
    def test_get_missing_schemas(self):
        steps = [
            StepDef(id="with_schema", uses="llm:summarize", schema_="SummaryOut", **{"with": {}}),
            StepDef(id="without_schema", uses="llm:email_writer", **{"with": {}}),
            StepDef(id="python_step", uses="python:process", **{"with": {}})
        ]
        
        missing = self.validator.get_missing_schemas(steps)
        assert "without_schema" in missing
        assert "with_schema" not in missing
        assert "python_step" not in missing


class TestIntegrationFunctions:
    """Test integration utility functions."""
    
    def test_validate_llm_steps(self):
        steps = [
            StepDef(id="valid_llm", uses="llm:summarize", **{"with": {}}),
            StepDef(id="invalid_llm", uses="llm:unknown", **{"with": {}}),
            StepDef(id="python_step", uses="python:process", **{"with": {}})
        ]
        
        results = validate_llm_steps(steps)
        
        # Should only have errors for invalid_llm
        assert "invalid_llm" in results
        assert "valid_llm" not in results
        assert "python_step" not in results
        
        assert len(results["invalid_llm"]) > 0
    
    def test_get_available_agents(self):
        agents = get_available_agents()
        
        assert isinstance(agents, list)
        assert "summarize" in agents
        assert "email_writer" in agents
        assert len(agents) > 0
    
    def test_create_custom_agent(self):
        agent = create_custom_agent(
            name="test_custom",
            instructions="Test instructions",
            output_schema=SummaryOut,
            model_name="gpt-4o-mini"
        )
        
        assert agent is not None
        assert agent.output_type == SummaryOut
        assert agent.instructions == "Test instructions"
        
        # Should be registered globally
        registry = get_agent_registry()
        retrieved = registry.get_agent("test_custom")
        assert retrieved is not None


class TestEndToEndIntegration:
    """Test end-to-end LLM integration."""
    
    @pytest.mark.asyncio
    async def test_complete_llm_workflow(self):
        # Create executor with model overrides
        model_overrides = {"summarize": "gpt-4o-mini"}
        executor = LLMStepExecutor(model_overrides)
        
        # Define steps
        steps = [
            StepDef(
                id="summarize_content",
                uses="llm:summarize",
                schema_="SummaryOut",
                **{"with": {}}
            ),
            StepDef(
                id="write_email",
                uses="llm:email_writer",
                schema_="EmailOut",
                **{"with": {}}
            )
        ]
        
        # Validate steps
        validation_results = validate_llm_steps(steps)
        assert len(validation_results) == 0  # No errors
        
        # Execute first step
        summarize_inputs = {
            "text": "This is a comprehensive report about quarterly sales performance...",
            "style": "executive"
        }
        
        summary_result = await executor._execute_step_impl(steps[0], summarize_inputs)
        
        assert "text" in summary_result
        assert "confidence" in summary_result
        assert "_agent_metadata" in summary_result
        
        # Execute second step using output from first
        email_inputs = {
            "summary": summary_result["text"],
            "audience": "executives",
            "tone": "professional"
        }
        
        email_result = await executor._execute_step_impl(steps[1], email_inputs)
        
        assert "subject" in email_result
        assert "body" in email_result
        assert "_agent_metadata" in email_result
        
        # Verify metadata
        assert email_result["_agent_metadata"]["agent_name"] == "email_writer"
        assert email_result["_agent_metadata"]["schema_type"] == "EmailOut"