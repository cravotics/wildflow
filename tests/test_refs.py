"""
Unit tests for reference resolution system.
"""

import pytest
from core.runtime.refs import (
    Reference, ReferenceType, ResolutionContext, ReferenceParser, 
    ReferenceResolver, resolve_refs, validate_refs, extract_refs
)


class TestReference:
    """Test Reference data class."""
    
    def test_create_reference(self):
        ref = Reference(
            type=ReferenceType.INPUT,
            source="inputs",
            target="data",
            field="value",
            raw="${inputs.data.value}"
        )
        
        assert ref.type == ReferenceType.INPUT
        assert ref.source == "inputs"
        assert ref.target == "data"
        assert ref.field == "value"
        assert str(ref) == "${inputs.data.value}"
    
    def test_reference_without_field(self):
        ref = Reference(
            type=ReferenceType.STEP,
            source="steps",
            target="step1",
            raw="${steps.step1}"
        )
        
        assert ref.field is None
        assert str(ref) == "${steps.step1}"


class TestResolutionContext:
    """Test ResolutionContext functionality."""
    
    def setup_method(self):
        self.context = ResolutionContext(
            inputs={"data": "input_value", "config": {"setting": "test"}},
            step_outputs={
                "step1": {"output": "result1", "metadata": {"count": 5}},
                "step2": "simple_result"
            }
        )
    
    def test_get_input(self):
        assert self.context.get_input("data") == "input_value"
        assert self.context.get_input("nonexistent") is None
    
    def test_get_input_with_field(self):
        assert self.context.get_input("config", "setting") == "test"
        assert self.context.get_input("config", "nonexistent") is None
        assert self.context.get_input("nonexistent", "field") is None
    
    def test_get_step_output_simple(self):
        assert self.context.get_step_output("step2") == "simple_result"
        assert self.context.get_step_output("nonexistent") is None
    
    def test_get_step_output_with_field(self):
        assert self.context.get_step_output("step1", "output") == "result1"
        assert self.context.get_step_output("step1", "metadata.count") == 5
        assert self.context.get_step_output("step1", "nonexistent") is None
        assert self.context.get_step_output("step1", "metadata.nonexistent") is None
    
    def test_get_nested_value(self):
        data = {"level1": {"level2": {"value": "found"}}}
        assert self.context._get_nested_value(data, "level1.level2.value") == "found"
        assert self.context._get_nested_value(data, "level1.level2") == {"value": "found"}
        assert self.context._get_nested_value(data, "nonexistent") is None
        assert self.context._get_nested_value(data, "level1.nonexistent") is None


class TestReferenceParser:
    """Test ReferenceParser functionality."""
    
    def setup_method(self):
        self.parser = ReferenceParser()
    
    def test_parse_input_reference(self):
        ref = self.parser.parse_reference("inputs.data")
        
        assert ref.type == ReferenceType.INPUT
        assert ref.source == "inputs"
        assert ref.target == "data"
        assert ref.field is None
    
    def test_parse_input_reference_with_field(self):
        ref = self.parser.parse_reference("inputs.config.setting")
        
        assert ref.type == ReferenceType.INPUT
        assert ref.source == "inputs"
        assert ref.target == "config"
        assert ref.field == "setting"
    
    def test_parse_step_reference(self):
        ref = self.parser.parse_reference("steps.step1")
        
        assert ref.type == ReferenceType.STEP
        assert ref.source == "steps"
        assert ref.target == "step1"
        assert ref.field is None
    
    def test_parse_step_reference_with_field(self):
        ref = self.parser.parse_reference("steps.step1.output.data")
        
        assert ref.type == ReferenceType.STEP
        assert ref.source == "steps"
        assert ref.target == "step1"
        assert ref.field == "output.data"
    
    def test_parse_unknown_reference(self):
        ref = self.parser.parse_reference("unknown.format")
        
        assert ref.type == ReferenceType.UNKNOWN
        assert ref.source == ""
        assert ref.target == ""
    
    def test_find_references_in_text(self):
        text = "Process ${inputs.data} with ${steps.step1.output}"
        refs = self.parser.find_references(text)
        
        assert len(refs) == 2
        assert refs[0].type == ReferenceType.INPUT
        assert refs[0].target == "data"
        assert refs[1].type == ReferenceType.STEP
        assert refs[1].target == "step1"
        assert refs[1].field == "output"
    
    def test_find_no_references(self):
        text = "No references here"
        refs = self.parser.find_references(text)
        
        assert len(refs) == 0
    
    def test_extract_references_from_dict(self):
        data = {
            "input": "${inputs.data}",
            "config": {
                "source": "${steps.step1.output}",
                "fallback": "default"
            }
        }
        
        refs = self.parser.extract_references(data)
        
        assert len(refs) == 2
        ref_targets = {ref.target for ref in refs}
        assert ref_targets == {"data", "step1"}
    
    def test_extract_references_from_list(self):
        data = ["${inputs.item1}", "${steps.step2.result}", "static"]
        
        refs = self.parser.extract_references(data)
        
        assert len(refs) == 2
        ref_targets = {ref.target for ref in refs}
        assert ref_targets == {"item1", "step2"}
    
    def test_extract_references_nested(self):
        data = {
            "list": [
                {"value": "${inputs.nested}"},
                "${steps.another.field}"
            ],
            "text": "Mix ${inputs.data} and ${steps.process.output}"
        }
        
        refs = self.parser.extract_references(data)
        
        assert len(refs) == 4
        ref_targets = {ref.target for ref in refs}
        assert ref_targets == {"nested", "another", "data", "process"}


class TestReferenceResolver:
    """Test ReferenceResolver functionality."""
    
    def setup_method(self):
        self.resolver = ReferenceResolver()
        self.context = ResolutionContext(
            inputs={
                "data": "input_data",
                "config": {"setting": "test_value"}
            },
            step_outputs={
                "step1": {"output": "result1", "count": 42},
                "step2": "simple_output"
            }
        )
    
    def test_resolve_simple_input_reference(self):
        data = "${inputs.data}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == "input_data"
    
    def test_resolve_simple_step_reference(self):
        data = "${steps.step2}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == "simple_output"
    
    def test_resolve_step_reference_with_field(self):
        data = "${steps.step1.output}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == "result1"
    
    def test_resolve_input_reference_with_field(self):
        data = "${inputs.config.setting}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == "test_value"
    
    def test_resolve_mixed_string(self):
        data = "Process ${inputs.data} with count ${steps.step1.count}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == "Process input_data with count 42"
    
    def test_resolve_dict(self):
        data = {
            "source": "${inputs.data}",
            "result": "${steps.step1.output}",
            "static": "unchanged"
        }
        
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == {
            "source": "input_data",
            "result": "result1",
            "static": "unchanged"
        }
    
    def test_resolve_list(self):
        data = ["${inputs.data}", "${steps.step2}", "static"]
        
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == ["input_data", "simple_output", "static"]
    
    def test_resolve_nested_structure(self):
        data = {
            "config": {
                "input": "${inputs.data}",
                "output": "${steps.step1.output}"
            },
            "list": ["${steps.step2}", "static"],
            "mixed": "Input: ${inputs.data}, Output: ${steps.step1.count}"
        }
        
        result = self.resolver.resolve_references(data, self.context)
        
        expected = {
            "config": {
                "input": "input_data",
                "output": "result1"
            },
            "list": ["simple_output", "static"],
            "mixed": "Input: input_data, Output: 42"
        }
        
        assert result == expected
    
    def test_resolve_nonexistent_reference(self):
        data = "${inputs.nonexistent}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result is None
    
    def test_resolve_nonexistent_field(self):
        data = "${steps.step1.nonexistent}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result is None
    
    def test_resolve_mixed_with_nonexistent(self):
        data = "Found: ${inputs.data}, Missing: ${inputs.nonexistent}"
        result = self.resolver.resolve_references(data, self.context)
        
        assert result == "Found: input_data, Missing: "
    
    def test_validate_references_valid(self):
        data = {
            "input": "${inputs.data}",
            "step": "${steps.step1.output}"
        }
        
        errors = self.resolver.validate_references(
            data, 
            available_inputs={"data", "config"},
            available_steps={"step1", "step2"}
        )
        
        assert len(errors) == 0
    
    def test_validate_references_unknown_input(self):
        data = "${inputs.unknown}"
        
        errors = self.resolver.validate_references(
            data,
            available_inputs={"data"},
            available_steps=set()
        )
        
        assert len(errors) == 1
        assert "unknown input" in errors[0]
    
    def test_validate_references_unknown_step(self):
        data = "${steps.unknown.output}"
        
        errors = self.resolver.validate_references(
            data,
            available_inputs=set(),
            available_steps={"step1"}
        )
        
        assert len(errors) == 1
        assert "unknown step" in errors[0]
    
    def test_validate_references_circular(self):
        data = "${steps.step1.output}"
        
        errors = self.resolver.validate_references(
            data,
            available_inputs=set(),
            available_steps={"step1"},
            current_step="step1"
        )
        
        assert len(errors) == 1
        assert "circular reference" in errors[0].lower()
    
    def test_validate_references_invalid_format(self):
        data = "${invalid.format}"
        
        errors = self.resolver.validate_references(
            data,
            available_inputs=set(),
            available_steps=set()
        )
        
        assert len(errors) == 1
        assert "invalid reference format" in errors[0].lower()


class TestConvenienceFunctions:
    """Test convenience functions."""
    
    def setup_method(self):
        self.context = ResolutionContext(
            inputs={"data": "test_input"},
            step_outputs={"step1": {"output": "test_output"}}
        )
    
    def test_resolve_refs(self):
        data = {"input": "${inputs.data}", "output": "${steps.step1.output}"}
        result = resolve_refs(data, self.context)
        
        assert result == {"input": "test_input", "output": "test_output"}
    
    def test_validate_refs(self):
        data = "${inputs.unknown}"
        errors = validate_refs(data, {"data"}, {"step1"})
        
        assert len(errors) == 1
        assert "unknown input" in errors[0]
    
    def test_extract_refs(self):
        data = {"input": "${inputs.data}", "step": "${steps.step1.output}"}
        refs = extract_refs(data)
        
        assert len(refs) == 2
        ref_targets = {ref.target for ref in refs}
        assert ref_targets == {"data", "step1"}


class TestEdgeCases:
    """Test edge cases and error conditions."""
    
    def setup_method(self):
        self.resolver = ReferenceResolver()
        self.context = ResolutionContext(inputs={}, step_outputs={})
    
    def test_empty_string(self):
        result = self.resolver.resolve_references("", self.context)
        assert result == ""
    
    def test_none_value(self):
        result = self.resolver.resolve_references(None, self.context)
        assert result is None
    
    def test_numeric_value(self):
        result = self.resolver.resolve_references(42, self.context)
        assert result == 42
    
    def test_boolean_value(self):
        result = self.resolver.resolve_references(True, self.context)
        assert result is True
    
    def test_malformed_reference(self):
        # Missing closing brace
        data = "${inputs.data"
        result = self.resolver.resolve_references(data, self.context)
        assert result == "${inputs.data"  # Should remain unchanged
    
    def test_nested_references_not_supported(self):
        # Nested references like ${inputs.${other.ref}} are not supported
        data = "${inputs.${other.ref}}"
        result = self.resolver.resolve_references(data, self.context)
        # Should treat as invalid reference format
        assert result == data  # Unchanged since it's malformed