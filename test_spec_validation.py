#!/usr/bin/env python3
"""
Simple test script for spec validation.
"""

from core.spec.utils import load_spec_from_file, get_spec_summary, validate_references
from core.spec.parser import SpecParser

def test_spec_validation():
    """Test spec validation with the daily report blueprint."""
    
    print("🔍 Testing WildFlow Spec Validation")
    print("=" * 50)
    
    # Load the blueprint spec
    spec_file = "blueprints/daily-report.yaml"
    print(f"Loading spec: {spec_file}")
    
    result = load_spec_from_file(spec_file)
    
    if not result.is_valid:
        print("❌ Validation failed!")
        for error in result.errors:
            print(f"  • {error}")
        return False
    
    print("✅ Spec is valid!")
    
    # Check references
    ref_errors = validate_references(result.spec)
    if ref_errors:
        print("\n⚠️  Reference warnings:")
        for error in ref_errors:
            print(f"  • {error}")
    else:
        print("✅ All references are valid!")
    
    # Check for LLM steps without schemas
    parser = SpecParser()
    missing_schemas = parser.get_llm_steps_without_schema(result.spec)
    if missing_schemas:
        print(f"\n⚠️  LLM steps without schemas: {missing_schemas}")
        print("  These steps will need auto-generated schemas")
    else:
        print("✅ All LLM steps have schemas!")
    
    # Show summary
    print("\n📊 Spec Summary:")
    print("-" * 30)
    summary = get_spec_summary(result.spec)
    
    print(f"Project: {summary['project_name']}")
    print(f"Version: {summary['version']}")
    print(f"Owners: {', '.join(summary['owners'])}")
    print(f"Budget: {summary['budget']['tokens']} tokens, ${summary['budget']['dollars']}")
    print(f"Default Model: {summary['models']['default']}")
    print(f"Storage: {summary['storage']['provider']} ({summary['storage']['bucket']})")
    print(f"Steps: {summary['counts']['steps']} total")
    print(f"  - LLM: {summary['counts']['llm_steps']}")
    print(f"  - Python: {summary['counts']['python_steps']}")
    print(f"  - MCP: {summary['counts']['mcp_steps']}")
    print(f"Inputs: {summary['counts']['inputs']}")
    print(f"Artifacts: {summary['counts']['artifacts']}")
    
    if summary['approval_required']:
        print(f"Approval Required: {', '.join(summary['approval_required'])}")
    
    print("\n🎉 All tests passed!")
    return True

if __name__ == "__main__":
    test_spec_validation()