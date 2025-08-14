"""
Core Pydantic models for WildFlow YAML spec schema v0.2.

These models define the structure and validation rules for WildFlow specifications,
supporting project metadata, budget constraints, models configuration, storage settings,
inputs, steps, and artifacts.
"""

from pydantic import BaseModel, Field, HttpUrl, ConfigDict, field_validator
from typing import List, Dict, Literal, Optional, Any, Union
from enum import Enum


class Budget(BaseModel):
    """Budget constraints for workflow execution."""
    
    tokens: int = Field(default=0, ge=0, description="Maximum tokens allowed")
    dollars: float = Field(default=0.0, ge=0.0, description="Maximum cost in dollars")


class Policy(BaseModel):
    """Execution policies and constraints."""
    
    require_human_approval: List[str] = Field(
        default_factory=list,
        description="Step IDs that require human approval"
    )


class Project(BaseModel):
    """Project metadata and configuration."""
    
    name: str = Field(description="Project name")
    owners: List[str] = Field(description="List of project owners (emails)")
    budget: Budget = Field(default_factory=Budget, description="Budget constraints")
    policy: Policy = Field(default_factory=Policy, description="Execution policies")
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Project name cannot be empty")
        return v.strip()
    
    @field_validator('owners')
    @classmethod
    def validate_owners(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("At least one owner is required")
        return v


class Models(BaseModel):
    """LLM model configuration."""
    
    default_model: str = Field(description="Default model for LLM steps")
    model_overrides: Dict[str, str] = Field(
        default_factory=dict,
        description="Model overrides for specific agents"
    )
    
    @field_validator('default_model')
    @classmethod
    def validate_default_model(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Default model cannot be empty")
        return v.strip()


class StorageProvider(str, Enum):
    """Supported storage providers."""
    
    R2 = "r2"
    AWS_S3 = "aws_s3"
    MINIO = "minio"


class StorageCfg(BaseModel):
    """Storage backend configuration."""
    
    provider: StorageProvider = Field(default=StorageProvider.R2)
    bucket: str = Field(description="Storage bucket name")
    endpoint: Optional[str] = Field(default=None, description="Custom endpoint URL")
    region: Optional[str] = Field(default=None, description="Storage region")
    
    @field_validator('bucket')
    @classmethod
    def validate_bucket(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Bucket name cannot be empty")
        return v.strip()


class InputType(str, Enum):
    """Supported input types."""
    
    HTTP = "http"
    GITHUB_FILE = "github_file"
    GDRIVE_FILE = "gdrive_file"
    INLINE = "inline"


class InputDef(BaseModel):
    """Input definition for workflow."""
    
    id: str = Field(description="Input identifier")
    type: InputType = Field(description="Input type")
    uri: Optional[HttpUrl] = Field(default=None, description="HTTP URI for http type")
    repo: Optional[str] = Field(default=None, description="GitHub repository")
    path: Optional[str] = Field(default=None, description="File path")
    content: Optional[str] = Field(default=None, description="Inline content")
    
    @field_validator('id')
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Input ID cannot be empty")
        # Validate ID format (alphanumeric + underscore)
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError("Input ID must contain only alphanumeric characters, hyphens, and underscores")
        return v.strip()
    
    def model_post_init(self, __context: Any) -> None:
        """Validate input configuration based on type."""
        if self.type == InputType.HTTP and not self.uri:
            raise ValueError("HTTP input type requires uri field")
        elif self.type == InputType.GITHUB_FILE and (not self.repo or not self.path):
            raise ValueError("GitHub file input type requires repo and path fields")
        elif self.type == InputType.GDRIVE_FILE and not self.path:
            raise ValueError("Google Drive file input type requires path field")
        elif self.type == InputType.INLINE and not self.content:
            raise ValueError("Inline input type requires content field")


class StepDef(BaseModel):
    """Step definition in workflow."""
    
    model_config = ConfigDict(populate_by_name=True)
    
    id: str = Field(description="Step identifier")
    uses: str = Field(description="Tool/adapter to use (llm:, python:, mcp:)")
    schema_: Optional[str] = Field(default=None, alias="schema", description="Output schema reference")
    with_: Dict[str, Any] = Field(
        default_factory=dict,
        alias="with",
        description="Step inputs and parameters"
    )
    invariants: List[str] = Field(
        default_factory=list,
        description="Validation invariants for step output"
    )
    approvals: Dict[str, Any] = Field(
        default_factory=dict,
        description="Approval requirements"
    )
    
    @field_validator('id')
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Step ID cannot be empty")
        # Validate ID format (alphanumeric + underscore)
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError("Step ID must contain only alphanumeric characters, hyphens, and underscores")
        return v.strip()
    
    @field_validator('uses')
    @classmethod
    def validate_uses(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Step 'uses' cannot be empty")
        
        # Validate format: prefix:name
        if ':' not in v:
            raise ValueError("Step 'uses' must be in format 'prefix:name'")
        
        prefix, name = v.split(':', 1)
        if prefix not in ['llm', 'python', 'mcp']:
            raise ValueError("Step 'uses' prefix must be one of: llm, python, mcp")
        
        if not name.strip():
            raise ValueError("Step 'uses' name cannot be empty")
        
        return v.strip()


class ArtifactDef(BaseModel):
    """Artifact definition for workflow output."""
    
    model_config = ConfigDict(populate_by_name=True)
    
    id: str = Field(description="Artifact identifier")
    from_: str = Field(alias="from", description="Source reference for artifact")
    
    @field_validator('id')
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Artifact ID cannot be empty")
        # Validate ID format (alphanumeric + underscore)
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError("Artifact ID must contain only alphanumeric characters, hyphens, and underscores")
        return v.strip()
    
    @field_validator('from_')
    @classmethod
    def validate_from(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Artifact 'from' reference cannot be empty")
        return v.strip()


class Spec(BaseModel):
    """Complete WildFlow specification model."""
    
    model_config = ConfigDict(populate_by_name=True)
    
    version: str = Field(description="Spec version")
    project: Project = Field(description="Project configuration")
    models: Optional[Models] = Field(default=None, description="Model configuration")
    storage: Optional[StorageCfg] = Field(default=None, description="Storage configuration")
    inputs: List[InputDef] = Field(default_factory=list, description="Workflow inputs")
    steps: List[StepDef] = Field(description="Workflow steps")
    artifacts: List[ArtifactDef] = Field(default_factory=list, description="Workflow artifacts")
    
    @field_validator('version')
    @classmethod
    def validate_version(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Version cannot be empty")
        # For now, only support v0.2
        if v.strip() != "0.2":
            raise ValueError("Only version '0.2' is currently supported")
        return v.strip()
    
    @field_validator('steps')
    @classmethod
    def validate_steps(cls, v: List[StepDef]) -> List[StepDef]:
        if not v:
            raise ValueError("At least one step is required")
        
        # Check for duplicate step IDs
        step_ids = [step.id for step in v]
        if len(step_ids) != len(set(step_ids)):
            raise ValueError("Step IDs must be unique")
        
        return v
    
    @field_validator('inputs')
    @classmethod
    def validate_inputs(cls, v: List[InputDef]) -> List[InputDef]:
        # Check for duplicate input IDs
        if v:
            input_ids = [inp.id for inp in v]
            if len(input_ids) != len(set(input_ids)):
                raise ValueError("Input IDs must be unique")
        return v
    
    @field_validator('artifacts')
    @classmethod
    def validate_artifacts(cls, v: List[ArtifactDef]) -> List[ArtifactDef]:
        # Check for duplicate artifact IDs
        if v:
            artifact_ids = [art.id for art in v]
            if len(artifact_ids) != len(set(artifact_ids)):
                raise ValueError("Artifact IDs must be unique")
        return v