"""
Reference resolution system for WildFlow workflows.

This module handles the resolution of ${...} references in step inputs,
supporting nested references, input/step output resolution, and validation
for undefined references and circular dependencies.
"""

import re
from typing import Any, Dict, List, Set, Optional, Union, Tuple
from dataclasses import dataclass
from enum import Enum


class ReferenceType(str, Enum):
    """Types of references supported."""
    INPUT = "input"
    STEP = "step"
    LITERAL = "literal"
    UNKNOWN = "unknown"


@dataclass
class Reference:
    """Represents a parsed reference."""
    
    type: ReferenceType
    source: str  # "inputs" or "steps"
    target: str  # input_id or step_id
    field: Optional[str] = None  # field path like "output.data"
    raw: str = ""  # original reference string
    
    def __str__(self) -> str:
        if self.field:
            return f"${{{self.source}.{self.target}.{self.field}}}"
        else:
            return f"${{{self.source}.{self.target}}}"


@dataclass
class ResolutionContext:
    """Context for reference resolution."""
    
    inputs: Dict[str, Any]
    step_outputs: Dict[str, Any]
    current_step: Optional[str] = None
    
    def get_input(self, input_id: str, field: Optional[str] = None) -> Any:
        """Get input value by ID and optional field path."""
        if input_id not in self.inputs:
            return None
        
        input_value = self.inputs[input_id]
        
        if field is None:
            return input_value
        
        # Navigate field path
        return self._get_nested_value(input_value, field)
    
    def get_step_output(self, step_id: str, field: Optional[str] = None) -> Any:
        """Get step output value by ID and optional field path."""
        if step_id not in self.step_outputs:
            return None
        
        output = self.step_outputs[step_id]
        
        if field is None:
            return output
        
        # Navigate field path
        return self._get_nested_value(output, field)
    
    def _get_nested_value(self, data: Any, field_path: str) -> Any:
        """Get nested value from data using dot notation."""
        if not field_path:
            return data
        
        parts = field_path.split('.')
        current = data
        
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif hasattr(current, part):
                current = getattr(current, part)
            else:
                return None
            
            if current is None:
                return None
        
        return current


class ReferenceParser:
    """Parses references from strings and data structures."""
    
    def __init__(self):
        # Pattern to match ${inputs.id} or ${steps.id.field}
        self.reference_pattern = re.compile(r'\$\{([^}]+)\}')
        self.input_pattern = re.compile(r'^inputs\.([a-zA-Z_][a-zA-Z0-9_-]*)(?:\.(.+))?$')
        self.step_pattern = re.compile(r'^steps\.([a-zA-Z_][a-zA-Z0-9_-]*)(?:\.(.+))?$')
    
    def parse_reference(self, ref_string: str) -> Reference:
        """
        Parse a single reference string.
        
        Args:
            ref_string: Reference string like "inputs.data" or "steps.step1.output"
            
        Returns:
            Parsed Reference object
        """
        # Try input pattern
        input_match = self.input_pattern.match(ref_string)
        if input_match:
            return Reference(
                type=ReferenceType.INPUT,
                source="inputs",
                target=input_match.group(1),
                field=input_match.group(2),
                raw=f"${{{ref_string}}}"
            )
        
        # Try step pattern
        step_match = self.step_pattern.match(ref_string)
        if step_match:
            return Reference(
                type=ReferenceType.STEP,
                source="steps",
                target=step_match.group(1),
                field=step_match.group(2),
                raw=f"${{{ref_string}}}"
            )
        
        # Unknown reference
        return Reference(
            type=ReferenceType.UNKNOWN,
            source="",
            target="",
            raw=f"${{{ref_string}}}"
        )
    
    def find_references(self, text: str) -> List[Reference]:
        """
        Find all references in a text string.
        
        Args:
            text: Text to search for references
            
        Returns:
            List of found references
        """
        references = []
        
        for match in self.reference_pattern.finditer(text):
            ref_content = match.group(1)
            reference = self.parse_reference(ref_content)
            references.append(reference)
        
        return references
    
    def extract_references(self, data: Any) -> List[Reference]:
        """
        Extract all references from nested data structure.
        
        Args:
            data: Data structure to search (dict, list, str, etc.)
            
        Returns:
            List of all found references
        """
        references = []
        
        if isinstance(data, str):
            references.extend(self.find_references(data))
        elif isinstance(data, dict):
            for value in data.values():
                references.extend(self.extract_references(value))
        elif isinstance(data, list):
            for item in data:
                references.extend(self.extract_references(item))
        
        return references


class ReferenceResolver:
    """Resolves references in data structures."""
    
    def __init__(self):
        self.parser = ReferenceParser()
    
    def resolve_references(self, data: Any, context: ResolutionContext) -> Any:
        """
        Resolve all references in a data structure.
        
        Args:
            data: Data structure containing references
            context: Resolution context with inputs and step outputs
            
        Returns:
            Data structure with references resolved
        """
        if isinstance(data, str):
            return self._resolve_string_references(data, context)
        elif isinstance(data, dict):
            return {
                key: self.resolve_references(value, context)
                for key, value in data.items()
            }
        elif isinstance(data, list):
            return [
                self.resolve_references(item, context)
                for item in data
            ]
        else:
            return data
    
    def _resolve_string_references(self, text: str, context: ResolutionContext) -> Any:
        """
        Resolve references in a string.
        
        If the string contains only a single reference, return the resolved value directly.
        If it contains multiple references or mixed content, return a string with substitutions.
        
        Args:
            text: String potentially containing references
            context: Resolution context
            
        Returns:
            Resolved value (could be any type)
        """
        references = self.parser.find_references(text)
        
        if not references:
            return text
        
        # If the entire string is a single reference, return the resolved value directly
        if len(references) == 1 and text.strip() == references[0].raw:
            return self._resolve_reference(references[0], context)
        
        # Multiple references or mixed content - do string substitution
        result = text
        for ref in references:
            resolved_value = self._resolve_reference(ref, context)
            # Convert to string for substitution
            str_value = str(resolved_value) if resolved_value is not None else ""
            result = result.replace(ref.raw, str_value)
        
        return result
    
    def _resolve_reference(self, reference: Reference, context: ResolutionContext) -> Any:
        """
        Resolve a single reference.
        
        Args:
            reference: Reference to resolve
            context: Resolution context
            
        Returns:
            Resolved value or None if not found
        """
        if reference.type == ReferenceType.INPUT:
            return context.get_input(reference.target, reference.field)
        elif reference.type == ReferenceType.STEP:
            return context.get_step_output(reference.target, reference.field)
        else:
            # Unknown reference type
            return None
    
    def validate_references(
        self, 
        data: Any, 
        available_inputs: Set[str], 
        available_steps: Set[str],
        current_step: Optional[str] = None
    ) -> List[str]:
        """
        Validate that all references point to available inputs or steps.
        
        Args:
            data: Data structure to validate
            available_inputs: Set of available input IDs
            available_steps: Set of available step IDs
            current_step: Current step ID (for circular dependency detection)
            
        Returns:
            List of validation error messages
        """
        errors = []
        references = self.parser.extract_references(data)
        
        for ref in references:
            if ref.type == ReferenceType.INPUT:
                if ref.target not in available_inputs:
                    errors.append(f"Reference to unknown input: {ref.raw}")
            elif ref.type == ReferenceType.STEP:
                if ref.target not in available_steps:
                    errors.append(f"Reference to unknown step: {ref.raw}")
                elif current_step and ref.target == current_step:
                    errors.append(f"Circular reference detected: step '{current_step}' references itself")
            elif ref.type == ReferenceType.UNKNOWN:
                errors.append(f"Invalid reference format: {ref.raw}")
        
        return errors


def resolve_refs(data: Any, context: ResolutionContext) -> Any:
    """
    Convenience function to resolve references in data.
    
    Args:
        data: Data structure containing references
        context: Resolution context
        
    Returns:
        Data structure with references resolved
    """
    resolver = ReferenceResolver()
    return resolver.resolve_references(data, context)


def validate_refs(
    data: Any,
    available_inputs: Set[str],
    available_steps: Set[str],
    current_step: Optional[str] = None
) -> List[str]:
    """
    Convenience function to validate references.
    
    Args:
        data: Data structure to validate
        available_inputs: Set of available input IDs
        available_steps: Set of available step IDs
        current_step: Current step ID
        
    Returns:
        List of validation error messages
    """
    resolver = ReferenceResolver()
    return resolver.validate_references(data, available_inputs, available_steps, current_step)


def extract_refs(data: Any) -> List[Reference]:
    """
    Convenience function to extract all references from data.
    
    Args:
        data: Data structure to search
        
    Returns:
        List of found references
    """
    parser = ReferenceParser()
    return parser.extract_references(data)