"""
YAML spec parsing and validation for WildFlow.

This module provides functionality to parse YAML specifications into validated
Pydantic models with detailed error reporting including line numbers.
"""

import yaml
from typing import Dict, Any, List, Optional, Tuple
from pydantic import ValidationError
from dataclasses import dataclass

from .models import Spec


@dataclass
class ValidationResult:
    """Result of spec validation."""
    
    is_valid: bool
    spec: Optional[Spec] = None
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []


@dataclass
class ParseError:
    """Detailed parse error with location information."""
    
    message: str
    line: Optional[int] = None
    column: Optional[int] = None
    field_path: Optional[str] = None


class SpecParser:
    """Parser for WildFlow YAML specifications."""
    
    def __init__(self):
        self.yaml_loader = yaml.SafeLoader
    
    def parse_yaml(self, yaml_content: str) -> Tuple[Optional[Dict[str, Any]], List[ParseError]]:
        """
        Parse YAML content into a dictionary.
        
        Args:
            yaml_content: Raw YAML string
            
        Returns:
            Tuple of (parsed_dict, errors)
        """
        errors = []
        
        try:
            # Parse YAML with line number tracking
            parsed = yaml.safe_load(yaml_content)
            if parsed is None:
                errors.append(ParseError("Empty YAML document"))
                return None, errors
                
            if not isinstance(parsed, dict):
                errors.append(ParseError("YAML document must be a dictionary"))
                return None, errors
                
            return parsed, errors
            
        except yaml.YAMLError as e:
            error_msg = str(e)
            line = None
            column = None
            
            # Extract line/column info if available
            if hasattr(e, 'problem_mark') and e.problem_mark:
                line = e.problem_mark.line + 1  # Convert to 1-based
                column = e.problem_mark.column + 1
                error_msg = f"YAML syntax error: {e.problem}"
            
            errors.append(ParseError(
                message=error_msg,
                line=line,
                column=column
            ))
            return None, errors
    
    def validate_spec(self, yaml_content: str) -> ValidationResult:
        """
        Validate a YAML spec against the Pydantic model.
        
        Args:
            yaml_content: Raw YAML string
            
        Returns:
            ValidationResult with validation status and errors
        """
        # First parse YAML
        parsed_dict, parse_errors = self.parse_yaml(yaml_content)
        
        if parse_errors:
            return ValidationResult(
                is_valid=False,
                errors=[error.message for error in parse_errors]
            )
        
        if parsed_dict is None:
            return ValidationResult(
                is_valid=False,
                errors=["Failed to parse YAML content"]
            )
        
        # Then validate against Pydantic model
        try:
            spec = Spec(**parsed_dict)
            return ValidationResult(
                is_valid=True,
                spec=spec
            )
            
        except ValidationError as e:
            errors = self._format_validation_errors(e, yaml_content)
            return ValidationResult(
                is_valid=False,
                errors=errors
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                errors=[f"Unexpected validation error: {str(e)}"]
            )
    
    def _format_validation_errors(self, validation_error: ValidationError, yaml_content: str) -> List[str]:
        """
        Format Pydantic validation errors with helpful context.
        
        Args:
            validation_error: Pydantic ValidationError
            yaml_content: Original YAML content for line number lookup
            
        Returns:
            List of formatted error messages
        """
        errors = []
        yaml_lines = yaml_content.split('\n')
        
        for error in validation_error.errors():
            field_path = '.'.join(str(loc) for loc in error['loc'])
            message = error['msg']
            error_type = error['type']
            
            # Try to find approximate line number for the field
            line_num = self._find_field_line(field_path, yaml_lines)
            
            if line_num:
                error_msg = f"Line {line_num}: {field_path} - {message}"
            else:
                error_msg = f"{field_path} - {message}"
            
            # Add additional context for common errors
            if error_type == 'missing':
                error_msg += " (required field is missing)"
            elif error_type == 'value_error':
                error_msg += f" (validation failed)"
            elif error_type == 'type_error':
                expected_type = error.get('ctx', {}).get('expected_type', 'unknown')
                error_msg += f" (expected {expected_type})"
            
            errors.append(error_msg)
        
        return errors
    
    def _find_field_line(self, field_path: str, yaml_lines: List[str]) -> Optional[int]:
        """
        Attempt to find the line number for a field path in YAML.
        
        This is a best-effort approach since we don't have perfect
        mapping from Pydantic field paths to YAML line numbers.
        
        Args:
            field_path: Dot-separated field path (e.g., "project.name")
            yaml_lines: Lines of the original YAML
            
        Returns:
            Line number (1-based) or None if not found
        """
        if not field_path or not yaml_lines:
            return None
        
        # Split the field path
        path_parts = field_path.split('.')
        
        # Look for the deepest field we can find
        for i, line in enumerate(yaml_lines, 1):
            line_stripped = line.strip()
            
            # Skip comments and empty lines
            if not line_stripped or line_stripped.startswith('#'):
                continue
            
            # Look for field names in the path
            for part in reversed(path_parts):  # Start with deepest field
                if part.isdigit():  # Skip array indices
                    continue
                    
                # Check if this line contains the field
                if f"{part}:" in line or f'"{part}":' in line or f"'{part}':" in line:
                    return i
        
        return None
    
    def get_llm_steps_without_schema(self, spec: Spec) -> List[str]:
        """
        Get list of LLM steps that don't have schemas defined.
        
        Args:
            spec: Validated spec object
            
        Returns:
            List of step IDs that use llm: prefix but lack schema
        """
        llm_steps_without_schema = []
        
        for step in spec.steps:
            if step.uses.startswith('llm:') and not step.schema:
                llm_steps_without_schema.append(step.id)
        
        return llm_steps_without_schema