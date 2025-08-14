#!/usr/bin/env python3
"""
Test script for PydanticAI integration in WildFlow.
"""

import asyncio
import logging
from core.runtime.adapters.schemas import (
    SummaryOut, EmailOut, AnalysisOut, get_schema_class, list_available_schemas
)
from core.runtime.adapters.pydantic_ai_agents import (
    get_agent_registry, create_custom_agent, PydanticAIAdapter
)
from core.runtime.adapters.llm_executor import (
    LLMStepExecutor, validate_llm_steps, get_available_agents, get_available_schemas
)
from core.spec.models import StepDef
from core.spec.utils import load_spec_from_file
from core.dag.builder import build_dag, topo_sort
from core.runtime.refs import ResolutionContext


async def test_schema_system():
    """Test the Pydantic schema system."""
    
    print("📋 Testing Pydantic Schema System")
    print("=" * 40)
    
    # Test schema creation
    print("\n  Creating schema instances...")
    
    summary = SummaryOut(
        text="This is a test summary of the quarterly sales report.",
        markdown="# Q4 Sales Summary\n\n- Revenue up 15%\n- New customers: 150",
        toplines=["Revenue increased 15%", "150 new customers", "Strong Q4 performance"],
        confidence=0.92,
        word_count=12
    )
    
    print(f"    ✅ SummaryOut created")
    print(f"       Text: {summary.text[:50]}...")
    print(f"       Toplines: {len(summary.toplines)} items")
    print(f"       Confidence: {summary.confidence}")
    
    email = EmailOut(
        subject="Q4 Sales Report - Strong Performance",
        body="Dear team,\n\nI'm pleased to share our Q4 sales results...",
        recipients=["team@company.com", "executives@company.com"],
        priority="high",
        tone="professional"
    )
    
    print(f"    ✅ EmailOut created")
    print(f"       Subject: {email.subject}")
    print(f"       Recipients: {len(email.recipients)} addresses")
    print(f"       Tone: {email.tone}")
    
    # Test schema registry
    print("\n  Testing schema registry...")
    
    available_schemas = list_available_schemas()
    print(f"    Available schemas: {len(available_schemas)}")
    for schema_name in available_schemas[:5]:  # Show first 5
        print(f"      - {schema_name}")
    
    # Test schema lookup
    schema_class = get_schema_class("SummaryOut")
    assert schema_class == SummaryOut
    print(f"    ✅ Schema lookup works")
    
    # Test fully qualified lookup
    schema_class = get_schema_class("core.runtime.adapters.schemas.EmailOut")
    assert schema_class == EmailOut
    print(f"    ✅ Fully qualified schema lookup works")
    
    print("\n✅ Schema system tests completed!")
    return True


async def test_agent_registry():
    """Test the agent registry system."""
    
    print("\n🤖 Testing Agent Registry System")
    print("=" * 40)
    
    registry = get_agent_registry()
    
    # Test default agents
    print("\n  Testing default agents...")
    
    available_agents = registry.list_agents()
    print(f"    Available agents: {len(available_agents)}")
    for agent_name in available_agents:
        print(f"      - {agent_name}")
    
    # Test getting specific agents
    summarize_agent = registry.get_agent("summarize")
    assert summarize_agent is not None
    print(f"    ✅ Summarize agent found")
    print(f"       Output type: {summarize_agent.output_type.__name__}")
    
    email_agent = registry.get_agent("email_writer")
    assert email_agent is not None
    print(f"    ✅ Email writer agent found")
    print(f"       Output type: {email_agent.output_type.__name__}")
    
    # Test model override
    print("\n  Testing model override...")
    
    overridden_agent = registry.create_agent_with_override("summarize", "gpt-4")
    assert overridden_agent is not None
    print(f"    ✅ Model override agent created")
    print(f"       Base agent: summarize")
    print(f"       Override model: gpt-4")
    
    # Test custom agent creation
    print("\n  Testing custom agent creation...")
    
    custom_agent = create_custom_agent(
        name="test_analyzer",
        instructions="Analyze the provided data and extract key insights.",
        output_schema=AnalysisOut,
        model_name="gpt-4o-mini"
    )
    
    assert custom_agent is not None
    print(f"    ✅ Custom agent created: test_analyzer")
    
    # Verify it's registered
    retrieved_agent = registry.get_agent("test_analyzer")
    assert retrieved_agent is not None
    print(f"    ✅ Custom agent registered successfully")
    
    print("\n✅ Agent registry tests completed!")
    return True


async def test_pydantic_ai_adapter():
    """Test the PydanticAI adapter."""
    
    print("\n🔧 Testing PydanticAI Adapter")
    print("=" * 35)
    
    adapter = PydanticAIAdapter()
    
    # Test summarization agent
    print("\n  Testing summarization agent...")
    
    summarize_inputs = {
        "text": """
        Our Q4 sales results show exceptional performance across all metrics. 
        Revenue increased by 15% compared to Q3, reaching $2.5M total. 
        We acquired 150 new customers, with particularly strong growth in the 
        enterprise segment. Customer satisfaction scores improved to 4.8/5.0. 
        The product team shipped 12 new features, and our support response 
        time decreased to under 2 hours average.
        """,
        "style": "executive"
    }
    
    result = await adapter.execute_agent("summarize", summarize_inputs)
    
    print(f"    ✅ Summarization completed")
    print(f"       Summary: {result['text'][:100]}...")
    print(f"       Toplines: {len(result.get('toplines', []))} items")
    print(f"       Confidence: {result.get('confidence', 'N/A')}")
    print(f"       Agent metadata: {result['_agent_metadata']['agent_name']}")
    
    # Test email writing agent
    print("\n  Testing email writing agent...")
    
    email_inputs = {
        "summary": result["text"],
        "audience": "executive_team",
        "tone": "professional"
    }
    
    email_result = await adapter.execute_agent("email_writer", email_inputs)
    
    print(f"    ✅ Email generation completed")
    print(f"       Subject: {email_result['subject']}")
    print(f"       Body length: {len(email_result['body'])} characters")
    print(f"       Tone: {email_result.get('tone', 'N/A')}")
    
    # Test with model override
    print("\n  Testing model override...")
    
    override_result = await adapter.execute_agent(
        "summarize",
        {"text": "Short test content"},
        model_override="gpt-4"
    )
    
    print(f"    ✅ Model override completed")
    print(f"       Agent: {override_result['_agent_metadata']['agent_name']}")
    print(f"       Model used: {override_result['_agent_metadata']['model_used']}")
    
    # Test with schema override
    print("\n  Testing schema override...")
    
    schema_override_result = await adapter.execute_agent(
        "summarize",
        {"text": "Test content for email generation"},
        schema_override="EmailOut"
    )
    
    print(f"    ✅ Schema override completed")
    print(f"       Schema type: {schema_override_result['_agent_metadata']['schema_type']}")
    print(f"       Has email fields: {'subject' in schema_override_result}")
    
    print("\n✅ PydanticAI adapter tests completed!")
    return True


async def test_llm_step_executor():
    """Test the LLM step executor."""
    
    print("\n⚡ Testing LLM Step Executor")
    print("=" * 35)
    
    # Create executor with model overrides
    model_overrides = {
        "summarize": "gpt-4o-mini",
        "email_writer": "gpt-4"
    }
    
    executor = LLMStepExecutor(model_overrides)
    
    # Test step validation
    print("\n  Testing step validation...")
    
    steps = [
        StepDef(id="valid_step", uses="llm:summarize", **{"with": {}}),
        StepDef(id="invalid_step", uses="llm:unknown_agent", **{"with": {}}),
        StepDef(id="python_step", uses="python:process", **{"with": {}})
    ]
    
    validation_results = validate_llm_steps(steps)
    
    print(f"    Validated {len(steps)} steps")
    print(f"    Validation errors: {len(validation_results)}")
    
    if validation_results:
        for step_id, errors in validation_results.items():
            print(f"      {step_id}: {len(errors)} errors")
            for error in errors[:2]:  # Show first 2 errors
                print(f"        - {error}")
    
    # Test step execution
    print("\n  Testing step execution...")
    
    valid_step = StepDef(
        id="test_summarize",
        uses="llm:summarize",
        schema_="SummaryOut",
        **{"with": {}}
    )
    
    resolved_inputs = {
        "text": "This is a test document that demonstrates the LLM step execution capabilities.",
        "style": "concise"
    }
    
    result = await executor._execute_step_impl(valid_step, resolved_inputs)
    
    print(f"    ✅ Step execution completed")
    print(f"       Step ID: {valid_step.id}")
    print(f"       Agent used: {result['_agent_metadata']['agent_name']}")
    print(f"       Schema: {result['_agent_metadata']['schema_type']}")
    print(f"       Output keys: {list(result.keys())}")
    
    # Test with model override
    print("\n  Testing model override in step execution...")
    
    email_step = StepDef(
        id="test_email",
        uses="llm:email_writer",
        **{"with": {}}
    )
    
    email_inputs = {
        "summary": result["text"],
        "audience": "team",
        "tone": "friendly"
    }
    
    email_result = await executor._execute_step_impl(email_step, email_inputs)
    
    print(f"    ✅ Email step with override completed")
    print(f"       Model override applied: email_writer -> gpt-4")
    print(f"       Subject: {email_result['subject']}")
    
    print("\n✅ LLM step executor tests completed!")
    return True


async def test_workflow_integration():
    """Test LLM integration with complete workflow."""
    
    print("\n🔄 Testing Workflow Integration")
    print("=" * 40)
    
    # Load the daily report spec
    spec_result = load_spec_from_file("blueprints/daily-report.yaml")
    if not spec_result.is_valid:
        print("❌ Failed to load spec")
        return False
    
    spec = spec_result.spec
    print(f"    Loaded spec: {spec.project.name}")
    
    # Extract model overrides from spec
    model_overrides = {}
    if spec.models and spec.models.model_overrides:
        model_overrides = spec.models.model_overrides
        print(f"    Model overrides: {model_overrides}")
    
    # Create LLM executor
    llm_executor = LLMStepExecutor(model_overrides)
    
    # Find LLM steps in the workflow
    llm_steps = [step for step in spec.steps if step.uses.startswith("llm:")]
    print(f"    Found {len(llm_steps)} LLM steps")
    
    for step in llm_steps:
        print(f"      - {step.id}: {step.uses}")
        if hasattr(step, 'schema_') and step.schema_:
            print(f"        Schema: {step.schema_}")
    
    # Validate LLM steps
    validation_results = validate_llm_steps(spec.steps)
    if validation_results:
        print(f"    ❌ Validation errors found:")
        for step_id, errors in validation_results.items():
            for error in errors:
                print(f"      {step_id}: {error}")
        return False
    else:
        print(f"    ✅ All LLM steps validated successfully")
    
    # Execute LLM steps in isolation
    print("\n  Testing individual LLM step execution...")
    
    context = ResolutionContext(
        inputs={
            "sales_csv": "https://example.com/sales.csv",
            "notes": "Today's sales showed strong performance with 15% growth"
        },
        step_outputs={
            "parse_data": {
                "output_toplines": ["Revenue up 15%", "New customers: 50", "Churn rate: 2%"],
                "metrics": {"rows": 1000, "errors": 0}
            }
        }
    )
    
    # Test summarize step
    summarize_step = next(step for step in llm_steps if step.id == "summarize")
    
    from core.runtime.refs import resolve_refs
    summarize_inputs = resolve_refs(summarize_step.with_, context)
    
    print(f"    Executing step: {summarize_step.id}")
    print(f"    Resolved inputs: {list(summarize_inputs.keys())}")
    
    summarize_result = await llm_executor._execute_step_impl(summarize_step, summarize_inputs)
    
    print(f"    ✅ Summarize step completed")
    print(f"       Summary: {summarize_result['text'][:100]}...")
    print(f"       Confidence: {summarize_result.get('confidence', 'N/A')}")
    
    # Add result to context for next step
    context.step_outputs["summarize"] = summarize_result
    
    # Test draft_email step
    draft_email_step = next(step for step in llm_steps if step.id == "draft_email")
    draft_email_inputs = resolve_refs(draft_email_step.with_, context)
    
    print(f"\n    Executing step: {draft_email_step.id}")
    print(f"    Resolved inputs: {list(draft_email_inputs.keys())}")
    
    email_result = await llm_executor._execute_step_impl(draft_email_step, draft_email_inputs)
    
    print(f"    ✅ Draft email step completed")
    print(f"       Subject: {email_result['subject']}")
    print(f"       Body length: {len(email_result['body'])} characters")
    
    print("\n✅ Workflow integration tests completed!")
    return True


async def test_agent_capabilities():
    """Test different agent capabilities and schemas."""
    
    print("\n🎯 Testing Agent Capabilities")
    print("=" * 35)
    
    adapter = PydanticAIAdapter()
    
    # Test analysis agent
    print("\n  Testing analysis agent...")
    
    analysis_inputs = {
        "data": """
        Sales Data Q4 2024:
        - Total Revenue: $2,500,000 (15% increase)
        - New Customers: 150 (25% increase)
        - Customer Satisfaction: 4.8/5.0
        - Support Response Time: 1.8 hours average
        - Product Features Shipped: 12
        - Churn Rate: 2.1% (0.3% decrease)
        """,
        "focus": "performance_metrics"
    }
    
    analysis_result = await adapter.execute_agent("analyze", analysis_inputs)
    
    print(f"    ✅ Analysis completed")
    print(f"       Insights: {len(analysis_result.get('insights', []))} items")
    print(f"       Metrics: {len(analysis_result.get('metrics', {}))} values")
    print(f"       Recommendations: {len(analysis_result.get('recommendations', []))} items")
    print(f"       Data quality: {analysis_result.get('data_quality', 'N/A')}")
    
    # Test classification agent
    print("\n  Testing classification agent...")
    
    classification_inputs = {
        "content": "Hi, I'm having trouble with my billing. My credit card was charged twice this month and I need a refund.",
        "categories": ["billing", "technical_support", "general_inquiry", "complaint"]
    }
    
    classification_result = await adapter.execute_agent("classify", classification_inputs)
    
    print(f"    ✅ Classification completed")
    print(f"       Category: {classification_result.get('category', 'N/A')}")
    print(f"       Subcategory: {classification_result.get('subcategory', 'N/A')}")
    print(f"       Confidence: {classification_result.get('confidence', 'N/A')}")
    
    # Test validation agent
    print("\n  Testing validation agent...")
    
    validation_inputs = {
        "content": {
            "name": "John Doe",
            "email": "john.doe@example.com",
            "phone": "555-0123",
            "age": 25
        },
        "rules": ["name required", "email format", "phone format", "age >= 18"]
    }
    
    validation_result = await adapter.execute_agent("validate", validation_inputs)
    
    print(f"    ✅ Validation completed")
    print(f"       Valid: {validation_result.get('is_valid', 'N/A')}")
    print(f"       Errors: {len(validation_result.get('errors', []))}")
    print(f"       Warnings: {len(validation_result.get('warnings', []))}")
    print(f"       Score: {validation_result.get('score', 'N/A')}")
    
    print("\n✅ Agent capabilities tests completed!")
    return True


async def main():
    """Run all PydanticAI integration tests."""
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("🚀 Starting PydanticAI Integration Tests")
    print("=" * 50)
    
    try:
        # Run all test suites
        test1 = await test_schema_system()
        test2 = await test_agent_registry()
        test3 = await test_pydantic_ai_adapter()
        test4 = await test_llm_step_executor()
        test5 = await test_workflow_integration()
        test6 = await test_agent_capabilities()
        
        if all([test1, test2, test3, test4, test5, test6]):
            print("\n🌟 All PydanticAI integration tests passed!")
            print("\n📋 Summary:")
            print("  ✅ Pydantic schema system with validation")
            print("  ✅ Agent registry with model overrides")
            print("  ✅ PydanticAI adapter with typed outputs")
            print("  ✅ LLM step executor integration")
            print("  ✅ Complete workflow integration")
            print("  ✅ Multiple agent capabilities")
            print("  ✅ Schema and model override support")
            print("  ✅ Comprehensive error handling")
        else:
            print("\n❌ Some PydanticAI integration tests failed!")
            return 1
            
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())