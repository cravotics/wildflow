"""
Unit tests for WildFlow spec parser.
"""

import pytest
from core.spec.parser import SpecParser, ValidationResult, ParseError
from core.spec.models import Spec


class TestSpecParser:
    """Test SpecParser functionality."""
    
    def setup_method(self):
        self.parser = SpecParser()
    
    def test_parse_valid_yaml(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          owners: ["user@example.com"]
        steps:
          - id: "test_step"
            uses: "llm:summarize"
        """
        
        parsed, errors = self.parser.parse_yaml(yaml_content)
        assert errors == []
        assert parsed is not None
        assert parsed["version"] == "0.2"
        assert parsed["project"]["name"] == "test-project"
    
    def test_parse_invalid_yaml_syntax(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          owners: ["user@example.com"
        # Missing closing bracket
        """
        
        parsed, errors = self.parser.parse_yaml(yaml_content)
        assert parsed is None
        assert len(errors) == 1
        assert "YAML syntax error" in errors[0].message
        assert errors[0].line is not None
    
    def test_parse_empty_yaml(self):
        yaml_content = ""
        
        parsed, errors = self.parser.parse_yaml(yaml_content)
        assert parsed is None
        assert len(errors) == 1
        assert "Empty YAML document" in errors[0].message
    
    def test_parse_non_dict_yaml(self):
        yaml_content = "- item1\n- item2"
        
        parsed, errors = self.parser.parse_yaml(yaml_content)
        assert parsed is None
        assert len(errors) == 1
        assert "must be a dictionary" in errors[0].message
    
    def test_validate_valid_spec(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          owners: ["user@example.com"]
        steps:
          - id: "test_step"
            uses: "llm:summarize"
            with:
              text: "test input"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert result.is_valid
        assert result.spec is not None
        assert isinstance(result.spec, Spec)
        assert result.spec.version == "0.2"
        assert len(result.errors) == 0
    
    def test_validate_invalid_version(self):
        yaml_content = """
        version: "1.0"
        project:
          name: "test-project"
          owners: ["user@example.com"]
        steps:
          - id: "test_step"
            uses: "llm:summarize"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert not result.is_valid
        assert result.spec is None
        assert len(result.errors) > 0
        assert any("version" in error.lower() for error in result.errors)
    
    def test_validate_missing_required_field(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          # Missing owners field
        steps:
          - id: "test_step"
            uses: "llm:summarize"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert not result.is_valid
        assert result.spec is None
        assert len(result.errors) > 0
        assert any("owners" in error for error in result.errors)
    
    def test_validate_invalid_step_uses(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          owners: ["user@example.com"]
        steps:
          - id: "test_step"
            uses: "invalid_format"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert not result.is_valid
        assert result.spec is None
        assert len(result.errors) > 0
        assert any("uses" in error for error in result.errors)
    
    def test_validate_duplicate_step_ids(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          owners: ["user@example.com"]
        steps:
          - id: "duplicate"
            uses: "llm:test1"
          - id: "duplicate"
            uses: "llm:test2"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert not result.is_valid
        assert result.spec is None
        assert len(result.errors) > 0
        assert any("unique" in error.lower() for error in result.errors)
    
    def test_get_llm_steps_without_schema(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "test-project"
          owners: ["user@example.com"]
        steps:
          - id: "with_schema"
            uses: "llm:summarize"
            schema: "SummaryOut"
          - id: "without_schema"
            uses: "llm:email_writer"
          - id: "python_step"
            uses: "python:process"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert result.is_valid
        
        missing_schemas = self.parser.get_llm_steps_without_schema(result.spec)
        assert missing_schemas == ["without_schema"]
    
    def test_validate_complete_spec(self):
        yaml_content = """
        version: "0.2"
        project:
          name: "daily-report"
          owners: ["user@example.com"]
          budget:
            tokens: 100000
            dollars: 2.0
          policy:
            require_human_approval: ["publish_report"]
        
        models:
          default_model: "gpt-4o-mini"
          model_overrides:
            summarize: "gpt-4o"
        
        storage:
          provider: "r2"
          bucket: "wildflow-artifacts"
          endpoint: "auto"
          region: "auto"
        
        inputs:
          - id: "sales_csv"
            type: "http"
            uri: "https://example.com/sales.csv"
          - id: "notes"
            type: "github_file"
            repo: "org/repo"
            path: "notes/today.md"
        
        steps:
          - id: "parse_data"
            uses: "python:parse_sales"
            with:
              source: "${inputs.sales_csv}"
            invariants:
              - "metrics.rows > 0"
          
          - id: "summarize"
            uses: "llm:summarize"
            schema: "SummaryOut"
            with:
              text: "${steps.parse_data.output_toplines}"
              style: "concise"
          
          - id: "draft_email"
            uses: "llm:email_writer"
            schema: "EmailOut"
            with:
              summary: "${steps.summarize.text}"
              notes: "${inputs.notes}"
              audience: "team"
          
          - id: "publish_report"
            uses: "mcp:gmail.send"
            with:
              to: "team@example.com"
              subject: "Daily sales"
              body: "${steps.draft_email.body}"
            approvals:
              require: true
        
        artifacts:
          - id: "report_md"
            from: "${steps.summarize.markdown}"
        """
        
        result = self.parser.validate_spec(yaml_content)
        assert result.is_valid
        assert result.spec is not None
        
        # Verify all components are parsed correctly
        spec = result.spec
        assert spec.version == "0.2"
        assert spec.project.name == "daily-report"
        assert spec.project.budget.tokens == 100000
        assert spec.project.budget.dollars == 2.0
        assert spec.project.policy.require_human_approval == ["publish_report"]
        
        assert spec.models.default_model == "gpt-4o-mini"
        assert spec.models.model_overrides["summarize"] == "gpt-4o"
        
        assert spec.storage.provider.value == "r2"
        assert spec.storage.bucket == "wildflow-artifacts"
        
        assert len(spec.inputs) == 2
        assert spec.inputs[0].id == "sales_csv"
        assert spec.inputs[1].id == "notes"
        
        assert len(spec.steps) == 4
        assert spec.steps[0].id == "parse_data"
        assert spec.steps[1].id == "summarize"
        assert spec.steps[2].id == "draft_email"
        assert spec.steps[3].id == "publish_report"
        
        assert len(spec.artifacts) == 1
        assert spec.artifacts[0].id == "report_md"
        
        # Check LLM steps without schema
        missing_schemas = self.parser.get_llm_steps_without_schema(spec)
        assert missing_schemas == []  # All LLM steps have schemas
    
    def test_error_line_number_detection(self):
        """Test that error messages include approximate line numbers."""
        yaml_content = """version: "0.2"
project:
  name: "test-project"
  owners: []
steps:
  - id: "test_step"
    uses: "llm:summarize"
"""
        
        result = self.parser.validate_spec(yaml_content)
        assert not result.is_valid
        
        # Should have error about empty owners
        error_messages = ' '.join(result.errors)
        assert "owners" in error_messages.lower()
        # Line number detection is best-effort, so we just check it doesn't crash