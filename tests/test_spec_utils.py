"""
Unit tests for WildFlow spec utilities.
"""

import pytest
from pathlib import Path
from core.spec.utils import (
    load_spec_from_file, get_step_dependencies, get_input_dependencies,
    validate_references, get_spec_summary
)
from core.spec.models import Spec


class TestSpecUtils:
    """Test spec utility functions."""
    
    def test_get_step_dependencies(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {
                    "id": "step1",
                    "uses": "python:process",
                    "with": {"data": "raw_data"}
                },
                {
                    "id": "step2",
                    "uses": "llm:summarize",
                    "with": {"text": "${steps.step1.output}"}
                },
                {
                    "id": "step3",
                    "uses": "llm:email",
                    "with": {
                        "summary": "${steps.step2.text}",
                        "data": "${steps.step1.processed_data}"
                    }
                }
            ]
        }
        
        spec = Spec(**spec_data)
        deps = get_step_dependencies(spec)
        
        assert deps["step1"] == set()
        assert deps["step2"] == {"step1"}
        assert deps["step3"] == {"step1", "step2"}
    
    def test_get_input_dependencies(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "inputs": [
                {"id": "data_file", "type": "inline", "content": "test"},
                {"id": "config", "type": "inline", "content": "config"}
            ],
            "steps": [
                {
                    "id": "step1",
                    "uses": "python:process",
                    "with": {"data": "${inputs.data_file}"}
                },
                {
                    "id": "step2",
                    "uses": "llm:summarize",
                    "with": {
                        "text": "${steps.step1.output}",
                        "config": "${inputs.config}"
                    }
                }
            ]
        }
        
        spec = Spec(**spec_data)
        deps = get_input_dependencies(spec)
        
        assert deps["step1"] == {"data_file"}
        assert deps["step2"] == {"config"}
    
    def test_validate_references_valid(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "inputs": [
                {"id": "input1", "type": "inline", "content": "test"}
            ],
            "steps": [
                {
                    "id": "step1",
                    "uses": "python:process",
                    "with": {"data": "${inputs.input1}"}
                },
                {
                    "id": "step2",
                    "uses": "llm:summarize",
                    "with": {"text": "${steps.step1.output}"}
                }
            ],
            "artifacts": [
                {"id": "result", "from": "${steps.step2.summary}"}
            ]
        }
        
        spec = Spec(**spec_data)
        errors = validate_references(spec)
        
        assert errors == []
    
    def test_validate_references_invalid_step(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {
                    "id": "step1",
                    "uses": "llm:summarize",
                    "with": {"text": "${steps.nonexistent.output}"}
                }
            ]
        }
        
        spec = Spec(**spec_data)
        errors = validate_references(spec)
        
        assert len(errors) > 0
        assert any("nonexistent" in error for error in errors)
    
    def test_validate_references_invalid_input(self):
        spec_data = {
            "version": "0.2",
            "project": {"name": "test", "owners": ["user@example.com"]},
            "steps": [
                {
                    "id": "step1",
                    "uses": "python:process",
                    "with": {"data": "${inputs.nonexistent}"}
                }
            ]
        }
        
        spec = Spec(**spec_data)
        errors = validate_references(spec)
        
        assert len(errors) > 0
        assert any("nonexistent" in error for error in errors)
    
    def test_get_spec_summary(self):
        spec_data = {
            "version": "0.2",
            "project": {
                "name": "test-project",
                "owners": ["user@example.com"],
                "budget": {"tokens": 1000, "dollars": 5.0},
                "policy": {"require_human_approval": ["step2"]}
            },
            "models": {
                "default_model": "gpt-4o-mini",
                "model_overrides": {"summarize": "gpt-4o"}
            },
            "storage": {
                "provider": "r2",
                "bucket": "test-bucket"
            },
            "inputs": [
                {"id": "input1", "type": "inline", "content": "test"}
            ],
            "steps": [
                {"id": "step1", "uses": "python:process"},
                {"id": "step2", "uses": "llm:summarize"},
                {"id": "step3", "uses": "mcp:gmail.send"}
            ],
            "artifacts": [
                {"id": "result", "from": "${steps.step2.output}"}
            ]
        }
        
        spec = Spec(**spec_data)
        summary = get_spec_summary(spec)
        
        assert summary["version"] == "0.2"
        assert summary["project_name"] == "test-project"
        assert summary["owners"] == ["user@example.com"]
        assert summary["budget"]["tokens"] == 1000
        assert summary["budget"]["dollars"] == 5.0
        assert summary["models"]["default"] == "gpt-4o-mini"
        assert summary["models"]["overrides"]["summarize"] == "gpt-4o"
        assert summary["storage"]["provider"] == "r2"
        assert summary["storage"]["bucket"] == "test-bucket"
        assert summary["counts"]["inputs"] == 1
        assert summary["counts"]["steps"] == 3
        assert summary["counts"]["artifacts"] == 1
        assert summary["counts"]["llm_steps"] == 1
        assert summary["counts"]["python_steps"] == 1
        assert summary["counts"]["mcp_steps"] == 1
        assert summary["approval_required"] == ["step2"]
    
    def test_load_spec_from_file_success(self, tmp_path):
        # Create a temporary spec file
        spec_content = """
version: "0.2"
project:
  name: "test-project"
  owners: ["user@example.com"]
steps:
  - id: "test_step"
    uses: "llm:summarize"
"""
        spec_file = tmp_path / "test_spec.yaml"
        spec_file.write_text(spec_content)
        
        result = load_spec_from_file(str(spec_file))
        
        assert result.is_valid
        assert result.spec is not None
        assert result.spec.project.name == "test-project"
    
    def test_load_spec_from_file_not_found(self):
        result = load_spec_from_file("nonexistent_file.yaml")
        
        assert not result.is_valid
        assert result.spec is None
        assert len(result.errors) > 0
        assert "not found" in result.errors[0].lower()
    
    def test_load_spec_from_file_invalid_yaml(self, tmp_path):
        # Create a temporary invalid spec file
        spec_content = """
version: "0.2"
project:
  name: "test-project"
  owners: []  # Invalid: empty owners
steps:
  - id: "test_step"
    uses: "llm:summarize"
"""
        spec_file = tmp_path / "invalid_spec.yaml"
        spec_file.write_text(spec_content)
        
        result = load_spec_from_file(str(spec_file))
        
        assert not result.is_valid
        assert result.spec is None
        assert len(result.errors) > 0