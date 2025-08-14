"""
Unit tests for WildFlow spec models.
"""

import pytest
from pydantic import ValidationError

from core.spec.models import (
    Budget, Policy, Project, Models, StorageCfg, StorageProvider,
    InputDef, InputType, StepDef, ArtifactDef, Spec
)


class TestBudget:
    """Test Budget model."""
    
    def test_valid_budget(self):
        budget = Budget(tokens=1000, dollars=5.0)
        assert budget.tokens == 1000
        assert budget.dollars == 5.0
    
    def test_default_budget(self):
        budget = Budget()
        assert budget.tokens == 0
        assert budget.dollars == 0.0
    
    def test_negative_tokens_invalid(self):
        with pytest.raises(ValidationError):
            Budget(tokens=-1)
    
    def test_negative_dollars_invalid(self):
        with pytest.raises(ValidationError):
            Budget(dollars=-1.0)


class TestProject:
    """Test Project model."""
    
    def test_valid_project(self):
        project = Project(
            name="test-project",
            owners=["user@example.com"]
        )
        assert project.name == "test-project"
        assert project.owners == ["user@example.com"]
        assert isinstance(project.budget, Budget)
        assert isinstance(project.policy, Policy)
    
    def test_empty_name_invalid(self):
        with pytest.raises(ValidationError):
            Project(name="", owners=["user@example.com"])
    
    def test_whitespace_name_trimmed(self):
        project = Project(name="  test  ", owners=["user@example.com"])
        assert project.name == "test"
    
    def test_empty_owners_invalid(self):
        with pytest.raises(ValidationError):
            Project(name="test", owners=[])


class TestModels:
    """Test Models model."""
    
    def test_valid_models(self):
        models = Models(
            default_model="gpt-4o-mini",
            model_overrides={"summarize": "gpt-4o"}
        )
        assert models.default_model == "gpt-4o-mini"
        assert models.model_overrides == {"summarize": "gpt-4o"}
    
    def test_empty_default_model_invalid(self):
        with pytest.raises(ValidationError):
            Models(default_model="")


class TestStorageCfg:
    """Test StorageCfg model."""
    
    def test_valid_storage(self):
        storage = StorageCfg(
            provider=StorageProvider.R2,
            bucket="test-bucket",
            endpoint="https://example.com",
            region="us-east-1"
        )
        assert storage.provider == StorageProvider.R2
        assert storage.bucket == "test-bucket"
        assert storage.endpoint == "https://example.com"
        assert storage.region == "us-east-1"
    
    def test_default_provider(self):
        storage = StorageCfg(bucket="test-bucket")
        assert storage.provider == StorageProvider.R2
    
    def test_empty_bucket_invalid(self):
        with pytest.raises(ValidationError):
            StorageCfg(bucket="")


class TestInputDef:
    """Test InputDef model."""
    
    def test_valid_http_input(self):
        input_def = InputDef(
            id="test_input",
            type=InputType.HTTP,
            uri="https://example.com/data.csv"
        )
        assert input_def.id == "test_input"
        assert input_def.type == InputType.HTTP
        assert str(input_def.uri) == "https://example.com/data.csv"
    
    def test_valid_github_input(self):
        input_def = InputDef(
            id="github_input",
            type=InputType.GITHUB_FILE,
            repo="org/repo",
            path="data/file.txt"
        )
        assert input_def.id == "github_input"
        assert input_def.type == InputType.GITHUB_FILE
        assert input_def.repo == "org/repo"
        assert input_def.path == "data/file.txt"
    
    def test_valid_inline_input(self):
        input_def = InputDef(
            id="inline_input",
            type=InputType.INLINE,
            content="test content"
        )
        assert input_def.id == "inline_input"
        assert input_def.type == InputType.INLINE
        assert input_def.content == "test content"
    
    def test_empty_id_invalid(self):
        with pytest.raises(ValidationError):
            InputDef(id="", type=InputType.HTTP, uri="https://example.com")
    
    def test_invalid_id_characters(self):
        with pytest.raises(ValidationError):
            InputDef(id="test@input", type=InputType.HTTP, uri="https://example.com")
    
    def test_http_without_uri_invalid(self):
        with pytest.raises(ValidationError):
            InputDef(id="test", type=InputType.HTTP)
    
    def test_github_without_repo_invalid(self):
        with pytest.raises(ValidationError):
            InputDef(id="test", type=InputType.GITHUB_FILE, path="file.txt")
    
    def test_inline_without_content_invalid(self):
        with pytest.raises(ValidationError):
            InputDef(id="test", type=InputType.INLINE)


class TestStepDef:
    """Test StepDef model."""
    
    def test_valid_llm_step(self):
        step = StepDef(
            id="test_step",
            uses="llm:summarize",
            schema="SummaryOut",
            **{"with": {"text": "input text"}}
        )
        assert step.id == "test_step"
        assert step.uses == "llm:summarize"
        assert step.schema == "SummaryOut"
        assert step.with_ == {"text": "input text"}
    
    def test_valid_python_step(self):
        step = StepDef(
            id="python_step",
            uses="python:process_data",
            **{"with": {"data": "input"}}
        )
        assert step.id == "python_step"
        assert step.uses == "python:process_data"
        assert step.with_ == {"data": "input"}
    
    def test_valid_mcp_step(self):
        step = StepDef(
            id="mcp_step",
            uses="mcp:gmail.send",
            **{"with": {"to": "user@example.com"}}
        )
        assert step.id == "mcp_step"
        assert step.uses == "mcp:gmail.send"
        assert step.with_ == {"to": "user@example.com"}
    
    def test_empty_id_invalid(self):
        with pytest.raises(ValidationError):
            StepDef(id="", uses="llm:test")
    
    def test_invalid_uses_format(self):
        with pytest.raises(ValidationError):
            StepDef(id="test", uses="invalid_format")
    
    def test_invalid_uses_prefix(self):
        with pytest.raises(ValidationError):
            StepDef(id="test", uses="invalid:test")
    
    def test_empty_uses_name(self):
        with pytest.raises(ValidationError):
            StepDef(id="test", uses="llm:")


class TestArtifactDef:
    """Test ArtifactDef model."""
    
    def test_valid_artifact(self):
        artifact = ArtifactDef(
            id="test_artifact",
            **{"from": "${steps.summarize.output}"}
        )
        assert artifact.id == "test_artifact"
        assert artifact.from_ == "${steps.summarize.output}"
    
    def test_empty_id_invalid(self):
        with pytest.raises(ValidationError):
            ArtifactDef(id="", **{"from": "test"})
    
    def test_empty_from_invalid(self):
        with pytest.raises(ValidationError):
            ArtifactDef(id="test", **{"from": ""})


class TestSpec:
    """Test complete Spec model."""
    
    def test_valid_minimal_spec(self):
        spec_data = {
            "version": "0.2",
            "project": {
                "name": "test-project",
                "owners": ["user@example.com"]
            },
            "steps": [
                {
                    "id": "test_step",
                    "uses": "llm:summarize"
                }
            ]
        }
        spec = Spec(**spec_data)
        assert spec.version == "0.2"
        assert spec.project.name == "test-project"
        assert len(spec.steps) == 1
        assert spec.steps[0].id == "test_step"
    
    def test_valid_complete_spec(self):
        spec_data = {
            "version": "0.2",
            "project": {
                "name": "daily-report",
                "owners": ["user@example.com"],
                "budget": {"tokens": 100000, "dollars": 2.0},
                "policy": {"require_human_approval": ["publish_report"]}
            },
            "models": {
                "default_model": "gpt-4o-mini",
                "model_overrides": {"summarize": "gpt-4o"}
            },
            "storage": {
                "provider": "r2",
                "bucket": "wildflow-artifacts"
            },
            "inputs": [
                {
                    "id": "sales_csv",
                    "type": "http",
                    "uri": "https://example.com/sales.csv"
                }
            ],
            "steps": [
                {
                    "id": "summarize",
                    "uses": "llm:summarize",
                    "schema": "SummaryOut",
                    "with": {"text": "${inputs.sales_csv}"}
                }
            ],
            "artifacts": [
                {
                    "id": "report",
                    "from": "${steps.summarize.output}"
                }
            ]
        }
        spec = Spec(**spec_data)
        assert spec.version == "0.2"
        assert spec.project.name == "daily-report"
        assert spec.models.default_model == "gpt-4o-mini"
        assert spec.storage.provider == StorageProvider.R2
        assert len(spec.inputs) == 1
        assert len(spec.steps) == 1
        assert len(spec.artifacts) == 1
    
    def test_invalid_version(self):
        with pytest.raises(ValidationError):
            Spec(
                version="1.0",
                project={"name": "test", "owners": ["user@example.com"]},
                steps=[{"id": "test", "uses": "llm:test"}]
            )
    
    def test_empty_steps_invalid(self):
        with pytest.raises(ValidationError):
            Spec(
                version="0.2",
                project={"name": "test", "owners": ["user@example.com"]},
                steps=[]
            )
    
    def test_duplicate_step_ids_invalid(self):
        with pytest.raises(ValidationError):
            Spec(
                version="0.2",
                project={"name": "test", "owners": ["user@example.com"]},
                steps=[
                    {"id": "duplicate", "uses": "llm:test1"},
                    {"id": "duplicate", "uses": "llm:test2"}
                ]
            )
    
    def test_duplicate_input_ids_invalid(self):
        with pytest.raises(ValidationError):
            Spec(
                version="0.2",
                project={"name": "test", "owners": ["user@example.com"]},
                inputs=[
                    {"id": "duplicate", "type": "inline", "content": "test1"},
                    {"id": "duplicate", "type": "inline", "content": "test2"}
                ],
                steps=[{"id": "test", "uses": "llm:test"}]
            )
    
    def test_duplicate_artifact_ids_invalid(self):
        with pytest.raises(ValidationError):
            Spec(
                version="0.2",
                project={"name": "test", "owners": ["user@example.com"]},
                steps=[{"id": "test", "uses": "llm:test"}],
                artifacts=[
                    {"id": "duplicate", "from": "test1"},
                    {"id": "duplicate", "from": "test2"}
                ]
            )