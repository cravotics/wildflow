#!/usr/bin/env python3
"""
Test script for reference resolution functionality.
"""

from core.runtime.refs import (
    ResolutionContext, ReferenceResolver, ReferenceParser,
    resolve_refs, validate_refs, extract_refs
)


def test_reference_resolution():
    """Test reference resolution with various scenarios."""
    
    print("🔗 Testing WildFlow Reference Resolution")
    print("=" * 45)
    
    # Create test context
    context = ResolutionContext(
        inputs={
            "sales_csv": "https://example.com/sales.csv",
            "notes": {"content": "Daily notes", "author": "user"},
            "config": {"format": "json", "limit": 100}
        },
        step_outputs={
            "parse_data": {
                "output_toplines": ["Revenue up 15%", "New customers: 50"],
                "metrics": {"rows": 1000, "errors": 0},
                "status": "completed"
            },
            "summarize": {
                "text": "Sales summary for today",
                "markdown": "# Sales Report\n\nRevenue increased...",
                "confidence": 0.95
            },
            "draft_email": {
                "subject": "Daily Sales Report",
                "body": "Dear team,\n\nHere's today's summary...",
                "recipients": ["team@example.com"]
            }
        }
    )
    
    print("✅ Test context created")
    
    # Test 1: Simple input resolution
    print("\n🧪 Test 1: Simple Input Resolution")
    print("-" * 35)
    
    simple_input = "${inputs.sales_csv}"
    resolved = resolve_refs(simple_input, context)
    print(f"Input: {simple_input}")
    print(f"Resolved: {resolved}")
    assert resolved == "https://example.com/sales.csv"
    print("✅ Simple input resolution works")
    
    # Test 2: Nested input resolution
    print("\n🧪 Test 2: Nested Input Resolution")
    print("-" * 35)
    
    nested_input = "${inputs.notes.content}"
    resolved = resolve_refs(nested_input, context)
    print(f"Input: {nested_input}")
    print(f"Resolved: {resolved}")
    assert resolved == "Daily notes"
    print("✅ Nested input resolution works")
    
    # Test 3: Step output resolution
    print("\n🧪 Test 3: Step Output Resolution")
    print("-" * 35)
    
    step_output = "${steps.parse_data.output_toplines}"
    resolved = resolve_refs(step_output, context)
    print(f"Input: {step_output}")
    print(f"Resolved: {resolved}")
    assert resolved == ["Revenue up 15%", "New customers: 50"]
    print("✅ Step output resolution works")
    
    # Test 4: Deep nested step resolution
    print("\n🧪 Test 4: Deep Nested Resolution")
    print("-" * 35)
    
    deep_nested = "${steps.parse_data.metrics.rows}"
    resolved = resolve_refs(deep_nested, context)
    print(f"Input: {deep_nested}")
    print(f"Resolved: {resolved}")
    assert resolved == 1000
    print("✅ Deep nested resolution works")
    
    # Test 5: Mixed string resolution
    print("\n🧪 Test 5: Mixed String Resolution")
    print("-" * 35)
    
    mixed_string = "Process ${inputs.sales_csv} with ${steps.parse_data.metrics.rows} rows"
    resolved = resolve_refs(mixed_string, context)
    print(f"Input: {mixed_string}")
    print(f"Resolved: {resolved}")
    expected = "Process https://example.com/sales.csv with 1000 rows"
    assert resolved == expected
    print("✅ Mixed string resolution works")
    
    # Test 6: Complex data structure resolution
    print("\n🧪 Test 6: Complex Data Structure")
    print("-" * 35)
    
    complex_data = {
        "email": {
            "to": "team@example.com",
            "subject": "${steps.draft_email.subject}",
            "body": "${steps.draft_email.body}",
            "metadata": {
                "source": "${inputs.sales_csv}",
                "processed_rows": "${steps.parse_data.metrics.rows}",
                "confidence": "${steps.summarize.confidence}"
            }
        },
        "summary": "${steps.summarize.text}",
        "config": "${inputs.config}"
    }
    
    resolved = resolve_refs(complex_data, context)
    print("Input structure keys:", list(complex_data.keys()))
    print("Resolved email subject:", resolved["email"]["subject"])
    print("Resolved metadata rows:", resolved["email"]["metadata"]["processed_rows"])
    print("Resolved config:", resolved["config"])
    
    assert resolved["email"]["subject"] == "Daily Sales Report"
    assert resolved["email"]["metadata"]["processed_rows"] == 1000
    assert resolved["config"] == {"format": "json", "limit": 100}
    print("✅ Complex data structure resolution works")
    
    # Test 7: Reference extraction
    print("\n🧪 Test 7: Reference Extraction")
    print("-" * 30)
    
    test_data = {
        "input1": "${inputs.sales_csv}",
        "step1": "${steps.parse_data.output_toplines}",
        "step2": "${steps.summarize.text}",
        "mixed": "Use ${inputs.config.format} with ${steps.parse_data.metrics.rows} rows"
    }
    
    refs = extract_refs(test_data)
    print(f"Found {len(refs)} references:")
    for ref in refs:
        print(f"  - {ref.type.value}: {ref.target}" + (f".{ref.field}" if ref.field else ""))
    
    assert len(refs) == 5  # 2 inputs + 3 step references
    print("✅ Reference extraction works")
    
    # Test 8: Reference validation
    print("\n🧪 Test 8: Reference Validation")
    print("-" * 30)
    
    # Valid references
    valid_data = {
        "input": "${inputs.sales_csv}",
        "step": "${steps.parse_data.output_toplines}"
    }
    
    errors = validate_refs(
        valid_data,
        available_inputs={"sales_csv", "notes", "config"},
        available_steps={"parse_data", "summarize", "draft_email"}
    )
    
    print(f"Valid data errors: {len(errors)}")
    assert len(errors) == 0
    print("✅ Valid references pass validation")
    
    # Invalid references
    invalid_data = {
        "unknown_input": "${inputs.nonexistent}",
        "unknown_step": "${steps.missing.output}",
        "invalid_format": "${invalid.format}"
    }
    
    errors = validate_refs(
        invalid_data,
        available_inputs={"sales_csv"},
        available_steps={"parse_data"}
    )
    
    print(f"Invalid data errors: {len(errors)}")
    for error in errors:
        print(f"  - {error}")
    
    assert len(errors) == 3
    print("✅ Invalid references caught by validation")
    
    # Test 9: Circular reference detection
    print("\n🧪 Test 9: Circular Reference Detection")
    print("-" * 40)
    
    circular_data = "${steps.current_step.output}"
    errors = validate_refs(
        circular_data,
        available_inputs=set(),
        available_steps={"current_step"},
        current_step="current_step"
    )
    
    print(f"Circular reference errors: {len(errors)}")
    for error in errors:
        print(f"  - {error}")
    
    assert len(errors) == 1
    assert "circular" in errors[0].lower()
    print("✅ Circular reference detection works")
    
    # Test 10: Missing reference handling
    print("\n🧪 Test 10: Missing Reference Handling")
    print("-" * 40)
    
    missing_ref = "${inputs.nonexistent}"
    resolved = resolve_refs(missing_ref, context)
    print(f"Missing reference: {missing_ref}")
    print(f"Resolved to: {resolved}")
    assert resolved is None
    print("✅ Missing references resolve to None")
    
    mixed_missing = "Found: ${inputs.sales_csv}, Missing: ${inputs.nonexistent}"
    resolved = resolve_refs(mixed_missing, context)
    print(f"Mixed with missing: {resolved}")
    expected = "Found: https://example.com/sales.csv, Missing: "
    assert resolved == expected
    print("✅ Mixed strings with missing references work")
    
    print("\n🎉 All reference resolution tests passed!")
    return True


def test_daily_report_references():
    """Test reference resolution with the daily report blueprint pattern."""
    
    print("\n📊 Testing Daily Report Reference Pattern")
    print("=" * 45)
    
    # Simulate the daily report workflow step inputs
    context = ResolutionContext(
        inputs={
            "sales_csv": "https://example.com/sales.csv",
            "notes": "Today's notes content"
        },
        step_outputs={
            "parse_data": {
                "output_toplines": ["Revenue up 15%", "New customers: 50", "Churn rate: 2%"]
            },
            "summarize": {
                "text": "Daily sales summary with key insights",
                "markdown": "# Daily Report\n\n- Revenue increased 15%\n- 50 new customers"
            },
            "draft_email": {
                "body": "Dear team,\n\nHere's today's sales summary..."
            }
        }
    )
    
    # Test step 2: summarize step inputs
    summarize_inputs = {
        "text": "${steps.parse_data.output_toplines}",
        "style": "concise"
    }
    
    resolved = resolve_refs(summarize_inputs, context)
    print("Summarize step inputs:")
    print(f"  text: {resolved['text']}")
    print(f"  style: {resolved['style']}")
    
    assert resolved["text"] == ["Revenue up 15%", "New customers: 50", "Churn rate: 2%"]
    assert resolved["style"] == "concise"
    print("✅ Summarize step resolution works")
    
    # Test step 3: draft_email step inputs
    draft_email_inputs = {
        "summary": "${steps.summarize.text}",
        "notes": "${inputs.notes}",
        "audience": "team"
    }
    
    resolved = resolve_refs(draft_email_inputs, context)
    print("\nDraft email step inputs:")
    print(f"  summary: {resolved['summary']}")
    print(f"  notes: {resolved['notes']}")
    print(f"  audience: {resolved['audience']}")
    
    assert resolved["summary"] == "Daily sales summary with key insights"
    assert resolved["notes"] == "Today's notes content"
    assert resolved["audience"] == "team"
    print("✅ Draft email step resolution works")
    
    # Test step 4: publish_report step inputs
    publish_inputs = {
        "to": "team@example.com",
        "subject": "Daily sales",
        "body": "${steps.draft_email.body}"
    }
    
    resolved = resolve_refs(publish_inputs, context)
    print("\nPublish report step inputs:")
    print(f"  to: {resolved['to']}")
    print(f"  subject: {resolved['subject']}")
    print(f"  body: {resolved['body'][:50]}...")
    
    assert resolved["to"] == "team@example.com"
    assert resolved["subject"] == "Daily sales"
    assert resolved["body"] == "Dear team,\n\nHere's today's sales summary..."
    print("✅ Publish report step resolution works")
    
    # Test artifact resolution
    artifact_source = "${steps.summarize.markdown}"
    resolved = resolve_refs(artifact_source, context)
    print(f"\nArtifact source resolution:")
    print(f"  {artifact_source} -> {resolved[:50]}...")
    
    assert resolved == "# Daily Report\n\n- Revenue increased 15%\n- 50 new customers"
    print("✅ Artifact resolution works")
    
    print("\n🎉 Daily report reference pattern tests passed!")
    return True


if __name__ == "__main__":
    success1 = test_reference_resolution()
    success2 = test_daily_report_references()
    
    if success1 and success2:
        print("\n🌟 All reference resolution tests completed successfully!")
    else:
        print("\n❌ Some reference resolution tests failed!")
        exit(1)