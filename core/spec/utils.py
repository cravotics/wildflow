"""
Utility functions for working with WildFlow specs.
"""

from typing import List, Set, Dict, Any
from pathlib import Path

from .models import Spec, StepDef
from .parser import SpecParser, ValidationResult


def load_spec_from_file(file_path: str) -> ValidationResult:
    """
    Load and validate a spec from a YAML file.
    
    Args:
        file_path: Path to the YAML spec file
        
    Returns:
        ValidationResult with validation status and spec
    """
    parser = SpecParser()
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            yaml_content = f.read()
        
        return parser.validate_spec(yaml_content)
        
    except FileNotFoundError:
        return ValidationResult(
            is_valid=False,
            errors=[f"Spec file not found: {file_path}"]
        )
    except Exception as e:
        return ValidationResult(
            is_valid=False,
            errors=[f"Error reading spec file: {str(e)}"]
        )


def get_step_dependencies(spec: Spec) -> Dict[str, Set[str]]:
    """
    Extract step dependencies from a spec by analyzing reference patterns.
    
    Args:
        spec: Validated spec object
        
    Returns:
        Dictionary mapping step IDs to their dependencies
    """
    dependencies = {}
    
    for step in spec.steps:
        step_deps = set()
        
        # Analyze step inputs for references
        step_deps.update(_extract_step_references(step.with_))
        
        # Analyze invariants for references
        for invariant in step.invariants:
            step_deps.update(_extract_step_references_from_string(invariant))
        
        dependencies[step.id] = step_deps
    
    return dependencies


def get_input_dependencies(spec: Spec) -> Dict[str, Set[str]]:
    """
    Extract input dependencies from a spec.
    
    Args:
        spec: Validated spec object
        
    Returns:
        Dictionary mapping step IDs to their input dependencies
    """
    input_deps = {}
    
    for step in spec.steps:
        step_input_deps = set()
        
        # Analyze step inputs for input references
        step_input_deps.update(_extract_input_references(step.with_))
        
        input_deps[step.id] = step_input_deps
    
    return input_deps


def validate_references(spec: Spec) -> List[str]:
    """
    Validate that all references in the spec point to valid targets.
    
    Args:
        spec: Validated spec object
        
    Returns:
        List of validation error messages
    """
    errors = []
    
    # Get available step and input IDs
    step_ids = {step.id for step in spec.steps}
    input_ids = {inp.id for inp in spec.inputs}
    
    # Check step dependencies
    step_deps = get_step_dependencies(spec)
    for step_id, deps in step_deps.items():
        for dep in deps:
            if dep not in step_ids:
                errors.append(f"Step '{step_id}' references unknown step '{dep}'")
    
    # Check input dependencies
    input_deps = get_input_dependencies(spec)
    for step_id, deps in input_deps.items():
        for dep in deps:
            if dep not in input_ids:
                errors.append(f"Step '{step_id}' references unknown input '{dep}'")
    
    # Check artifact references
    for artifact in spec.artifacts:
        # Simple check for step references in artifact sources
        step_refs = _extract_step_references_from_string(artifact.from_)
        for ref in step_refs:
            if ref not in step_ids:
                errors.append(f"Artifact '{artifact.id}' references unknown step '{ref}'")
        
        input_refs = _extract_input_references_from_string(artifact.from_)
        for ref in input_refs:
            if ref not in input_ids:
                errors.append(f"Artifact '{artifact.id}' references unknown input '{ref}'")
    
    return errors


def _extract_step_references(data: Any) -> Set[str]:
    """Extract step references from nested data structure."""
    refs = set()
    
    if isinstance(data, str):
        refs.update(_extract_step_references_from_string(data))
    elif isinstance(data, dict):
        for value in data.values():
            refs.update(_extract_step_references(value))
    elif isinstance(data, list):
        for item in data:
            refs.update(_extract_step_references(item))
    
    return refs


def _extract_input_references(data: Any) -> Set[str]:
    """Extract input references from nested data structure."""
    refs = set()
    
    if isinstance(data, str):
        refs.update(_extract_input_references_from_string(data))
    elif isinstance(data, dict):
        for value in data.values():
            refs.update(_extract_input_references(value))
    elif isinstance(data, list):
        for item in data:
            refs.update(_extract_input_references(item))
    
    return refs


def _extract_step_references_from_string(text: str) -> Set[str]:
    """Extract step references from a string using pattern matching."""
    import re
    
    # Pattern: ${steps.step_id.field} or ${steps.step_id}
    pattern = r'\$\{steps\.([a-zA-Z_][a-zA-Z0-9_-]*)'
    matches = re.findall(pattern, text)
    return set(matches)


def _extract_input_references_from_string(text: str) -> Set[str]:
    """Extract input references from a string using pattern matching."""
    import re
    
    # Pattern: ${inputs.input_id} or ${inputs.input_id.field}
    pattern = r'\$\{inputs\.([a-zA-Z_][a-zA-Z0-9_-]*)'
    matches = re.findall(pattern, text)
    return set(matches)


def get_spec_summary(spec: Spec) -> Dict[str, Any]:
    """
    Generate a summary of the spec for display purposes.
    
    Args:
        spec: Validated spec object
        
    Returns:
        Dictionary with spec summary information
    """
    return {
        "version": spec.version,
        "project_name": spec.project.name,
        "owners": spec.project.owners,
        "budget": {
            "tokens": spec.project.budget.tokens,
            "dollars": spec.project.budget.dollars
        },
        "models": {
            "default": spec.models.default_model if spec.models else None,
            "overrides": spec.models.model_overrides if spec.models else {}
        },
        "storage": {
            "provider": spec.storage.provider.value if spec.storage else None,
            "bucket": spec.storage.bucket if spec.storage else None
        },
        "counts": {
            "inputs": len(spec.inputs),
            "steps": len(spec.steps),
            "artifacts": len(spec.artifacts),
            "llm_steps": len([s for s in spec.steps if s.uses.startswith("llm:")]),
            "python_steps": len([s for s in spec.steps if s.uses.startswith("python:")]),
            "mcp_steps": len([s for s in spec.steps if s.uses.startswith("mcp:")])
        },
        "approval_required": spec.project.policy.require_human_approval
    }