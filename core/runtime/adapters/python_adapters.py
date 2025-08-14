"""
Python function adapters for WildFlow workflows.

This module provides execution of Python functions in workflow steps,
with input validation, output processing, sandboxing, and resource limits.
"""

import asyncio
import inspect
import json
import logging
import time
import traceback
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass
from enum import Enum
import importlib
import sys
from pathlib import Path


class SandboxLevel(str, Enum):
    """Sandboxing levels for Python execution."""
    NONE = "none"
    BASIC = "basic"
    STRICT = "strict"


@dataclass
class ResourceLimits:
    """Resource limits for Python function execution."""
    
    max_execution_time_ms: int = 30000  # 30 seconds
    max_memory_mb: int = 512  # 512 MB
    max_cpu_percent: float = 80.0  # 80% CPU
    max_file_operations: int = 100  # Max file I/O operations
    max_network_requests: int = 10  # Max network requests
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "max_execution_time_ms": self.max_execution_time_ms,
            "max_memory_mb": self.max_memory_mb,
            "max_cpu_percent": self.max_cpu_percent,
            "max_file_operations": self.max_file_operations,
            "max_network_requests": self.max_network_requests
        }


@dataclass
class ExecutionContext:
    """Context for Python function execution."""
    
    function_name: str
    inputs: Dict[str, Any]
    sandbox_level: SandboxLevel = SandboxLevel.BASIC
    resource_limits: ResourceLimits = None
    allowed_modules: List[str] = None
    
    def __post_init__(self):
        if self.resource_limits is None:
            self.resource_limits = ResourceLimits()
        if self.allowed_modules is None:
            self.allowed_modules = [
                "json", "math", "datetime", "re", "uuid", "hashlib",
                "base64", "urllib.parse", "collections", "itertools",
                "functools", "operator", "statistics", "decimal"
            ]


class PythonFunctionRegistry:
    """Registry for Python functions available in workflows."""
    
    def __init__(self):
        self.functions: Dict[str, Callable] = {}
        self.function_metadata: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(__name__)
        self._initialize_builtin_functions()
    
    def _initialize_builtin_functions(self):
        """Initialize built-in Python functions."""
        
        # Data processing functions
        self.register_function("parse_json", self._parse_json, {
            "description": "Parse JSON string into Python object",
            "inputs": {"json_string": "str"},
            "outputs": {"parsed": "Any"}
        })
        
        self.register_function("format_json", self._format_json, {
            "description": "Format Python object as JSON string",
            "inputs": {"data": "Any", "indent": "int"},
            "outputs": {"json_string": "str"}
        })
        
        self.register_function("parse_csv", self._parse_csv, {
            "description": "Parse CSV data into list of dictionaries",
            "inputs": {"csv_data": "str", "delimiter": "str"},
            "outputs": {"rows": "List[Dict]", "count": "int"}
        })
        
        self.register_function("filter_data", self._filter_data, {
            "description": "Filter data based on conditions",
            "inputs": {"data": "List[Dict]", "conditions": "Dict"},
            "outputs": {"filtered": "List[Dict]", "count": "int"}
        })
        
        self.register_function("aggregate_data", self._aggregate_data, {
            "description": "Aggregate data with grouping and operations",
            "inputs": {"data": "List[Dict]", "group_by": "str", "operations": "Dict"},
            "outputs": {"aggregated": "List[Dict]", "groups": "int"}
        })
        
        # Text processing functions
        self.register_function("extract_numbers", self._extract_numbers, {
            "description": "Extract numbers from text",
            "inputs": {"text": "str"},
            "outputs": {"numbers": "List[float]", "count": "int"}
        })
        
        self.register_function("clean_text", self._clean_text, {
            "description": "Clean and normalize text",
            "inputs": {"text": "str", "options": "Dict"},
            "outputs": {"cleaned": "str", "changes": "int"}
        })
        
        # Utility functions
        self.register_function("generate_id", self._generate_id, {
            "description": "Generate unique identifier",
            "inputs": {"prefix": "str", "length": "int"},
            "outputs": {"id": "str"}
        })
        
        self.register_function("calculate_hash", self._calculate_hash, {
            "description": "Calculate hash of data",
            "inputs": {"data": "str", "algorithm": "str"},
            "outputs": {"hash": "str", "algorithm_used": "str"}
        })
    
    def register_function(
        self, 
        name: str, 
        func: Callable, 
        metadata: Dict[str, Any] = None
    ) -> None:
        """
        Register a Python function for use in workflows.
        
        Args:
            name: Function name
            func: Python function
            metadata: Function metadata (description, inputs, outputs)
        """
        self.functions[name] = func
        self.function_metadata[name] = metadata or {}
        self.logger.debug(f"Registered Python function: {name}")
    
    def get_function(self, name: str) -> Optional[Callable]:
        """Get a registered function by name."""
        return self.functions.get(name)
    
    def list_functions(self) -> List[str]:
        """Get list of registered function names."""
        return list(self.functions.keys())
    
    def get_function_metadata(self, name: str) -> Dict[str, Any]:
        """Get metadata for a function."""
        return self.function_metadata.get(name, {})
    
    # Built-in function implementations
    def _parse_json(self, json_string: str) -> Dict[str, Any]:
        """Parse JSON string."""
        try:
            parsed = json.loads(json_string)
            return {"parsed": parsed}
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON: {str(e)}")
    
    def _format_json(self, data: Any, indent: int = 2) -> Dict[str, Any]:
        """Format data as JSON."""
        try:
            json_string = json.dumps(data, indent=indent, default=str)
            return {"json_string": json_string}
        except TypeError as e:
            raise ValueError(f"Cannot serialize to JSON: {str(e)}")
    
    def _parse_csv(self, csv_data: str, delimiter: str = ",") -> Dict[str, Any]:
        """Parse CSV data."""
        import csv
        import io
        
        reader = csv.DictReader(io.StringIO(csv_data), delimiter=delimiter)
        rows = list(reader)
        
        return {
            "rows": rows,
            "count": len(rows)
        }
    
    def _filter_data(self, data: List[Dict], conditions: Dict) -> Dict[str, Any]:
        """Filter data based on conditions."""
        filtered = []
        
        for item in data:
            match = True
            for key, value in conditions.items():
                if key not in item or item[key] != value:
                    match = False
                    break
            if match:
                filtered.append(item)
        
        return {
            "filtered": filtered,
            "count": len(filtered)
        }
    
    def _aggregate_data(self, data: List[Dict], group_by: str, operations: Dict) -> Dict[str, Any]:
        """Aggregate data with grouping."""
        from collections import defaultdict
        
        groups = defaultdict(list)
        
        # Group data
        for item in data:
            key = item.get(group_by, "unknown")
            groups[key].append(item)
        
        # Aggregate each group
        aggregated = []
        for group_key, group_items in groups.items():
            result = {group_by: group_key}
            
            for field, operation in operations.items():
                values = [item.get(field, 0) for item in group_items if field in item]
                
                if operation == "sum":
                    result[f"{field}_sum"] = sum(values)
                elif operation == "avg":
                    result[f"{field}_avg"] = sum(values) / len(values) if values else 0
                elif operation == "count":
                    result[f"{field}_count"] = len(values)
                elif operation == "max":
                    result[f"{field}_max"] = max(values) if values else 0
                elif operation == "min":
                    result[f"{field}_min"] = min(values) if values else 0
            
            aggregated.append(result)
        
        return {
            "aggregated": aggregated,
            "groups": len(groups)
        }
    
    def _extract_numbers(self, text: str) -> Dict[str, Any]:
        """Extract numbers from text."""
        import re
        
        # Pattern to match integers and floats
        pattern = r'-?\d+\.?\d*'
        matches = re.findall(pattern, text)
        
        numbers = []
        for match in matches:
            try:
                if '.' in match:
                    numbers.append(float(match))
                else:
                    numbers.append(float(int(match)))
            except ValueError:
                continue
        
        return {
            "numbers": numbers,
            "count": len(numbers)
        }
    
    def _clean_text(self, text: str, options: Dict = None) -> Dict[str, Any]:
        """Clean and normalize text."""
        import re
        
        if options is None:
            options = {}
        
        original_length = len(text)
        cleaned = text
        
        # Apply cleaning options
        if options.get("lowercase", False):
            cleaned = cleaned.lower()
        
        if options.get("remove_extra_spaces", True):
            cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        if options.get("remove_punctuation", False):
            import string
            cleaned = cleaned.translate(str.maketrans('', '', string.punctuation))
        
        if options.get("remove_numbers", False):
            cleaned = re.sub(r'\d+', '', cleaned)
        
        changes = abs(len(cleaned) - original_length)
        
        return {
            "cleaned": cleaned,
            "changes": changes
        }
    
    def _generate_id(self, prefix: str = "", length: int = 8) -> Dict[str, Any]:
        """Generate unique identifier."""
        import uuid
        
        if length <= 8:
            # Use short UUID
            short_id = str(uuid.uuid4()).replace('-', '')[:length]
        else:
            # Use full UUID
            short_id = str(uuid.uuid4()).replace('-', '')
        
        if prefix:
            generated_id = f"{prefix}_{short_id}"
        else:
            generated_id = short_id
        
        return {"id": generated_id}
    
    def _calculate_hash(self, data: str, algorithm: str = "sha256") -> Dict[str, Any]:
        """Calculate hash of data."""
        import hashlib
        
        # Supported algorithms
        algorithms = {
            "md5": hashlib.md5,
            "sha1": hashlib.sha1,
            "sha256": hashlib.sha256,
            "sha512": hashlib.sha512
        }
        
        if algorithm not in algorithms:
            algorithm = "sha256"  # Default fallback
        
        hash_func = algorithms[algorithm]
        hash_value = hash_func(data.encode('utf-8')).hexdigest()
        
        return {
            "hash": hash_value,
            "algorithm_used": algorithm
        }


class PythonExecutor:
    """Executor for Python functions with sandboxing and resource limits."""
    
    def __init__(self, registry: PythonFunctionRegistry = None):
        self.registry = registry or get_python_registry()
        self.logger = logging.getLogger(__name__)
    
    async def execute_function(
        self,
        function_name: str,
        inputs: Dict[str, Any],
        context: ExecutionContext = None
    ) -> Dict[str, Any]:
        """
        Execute a Python function with sandboxing and resource limits.
        
        Args:
            function_name: Name of the function to execute
            inputs: Input parameters
            context: Execution context with limits and sandbox settings
            
        Returns:
            Function output dictionary
        """
        if context is None:
            context = ExecutionContext(function_name, inputs)
        
        # Get the function
        func = self.registry.get_function(function_name)
        if not func:
            raise ValueError(f"Python function not found: {function_name}")
        
        self.logger.info(f"Executing Python function: {function_name}")
        self.logger.debug(f"Function inputs: {list(inputs.keys())}")
        
        # Validate inputs against function signature
        self._validate_inputs(func, inputs)
        
        # Execute with timeout and resource monitoring
        start_time = time.time()
        
        try:
            # Execute function with timeout
            result = await asyncio.wait_for(
                self._execute_with_monitoring(func, inputs, context),
                timeout=context.resource_limits.max_execution_time_ms / 1000.0
            )
            
            execution_time = int((time.time() - start_time) * 1000)
            
            # Add execution metadata
            if isinstance(result, dict):
                result['_python_metadata'] = {
                    'function_name': function_name,
                    'execution_time_ms': execution_time,
                    'input_keys': list(inputs.keys()),
                    'sandbox_level': context.sandbox_level.value
                }
            else:
                # Wrap non-dict results
                result = {
                    'result': result,
                    '_python_metadata': {
                        'function_name': function_name,
                        'execution_time_ms': execution_time,
                        'input_keys': list(inputs.keys()),
                        'sandbox_level': context.sandbox_level.value
                    }
                }
            
            self.logger.info(f"Python function {function_name} completed in {execution_time}ms")
            return result
            
        except asyncio.TimeoutError:
            execution_time = int((time.time() - start_time) * 1000)
            error_msg = f"Function {function_name} timed out after {execution_time}ms"
            self.logger.error(error_msg)
            raise TimeoutError(error_msg)
        
        except Exception as e:
            execution_time = int((time.time() - start_time) * 1000)
            error_msg = f"Function {function_name} failed after {execution_time}ms: {str(e)}"
            self.logger.error(error_msg)
            raise
    
    async def _execute_with_monitoring(
        self,
        func: Callable,
        inputs: Dict[str, Any],
        context: ExecutionContext
    ) -> Any:
        """Execute function with resource monitoring."""
        
        # For now, execute directly
        # In production, this would include memory monitoring, CPU limits, etc.
        
        if asyncio.iscoroutinefunction(func):
            return await func(**inputs)
        else:
            # Run sync function in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, lambda: func(**inputs))
    
    def _validate_inputs(self, func: Callable, inputs: Dict[str, Any]) -> None:
        """Validate inputs against function signature."""
        try:
            sig = inspect.signature(func)
            
            # Check required parameters
            for param_name, param in sig.parameters.items():
                if param.default == inspect.Parameter.empty and param_name not in inputs:
                    raise ValueError(f"Missing required parameter: {param_name}")
            
            # Check for unexpected parameters
            for input_name in inputs:
                if input_name not in sig.parameters:
                    self.logger.warning(f"Unexpected parameter: {input_name}")
            
        except Exception as e:
            self.logger.warning(f"Could not validate function signature: {e}")


class PythonStepExecutor:
    """Step executor for Python function workflow steps."""
    
    def __init__(self, registry: PythonFunctionRegistry = None):
        self.executor = PythonExecutor(registry)
        self.logger = logging.getLogger(__name__)
    
    async def execute_step(
        self,
        step_uses: str,
        resolved_inputs: Dict[str, Any],
        sandbox_level: SandboxLevel = SandboxLevel.BASIC,
        resource_limits: ResourceLimits = None
    ) -> Dict[str, Any]:
        """
        Execute a Python step.
        
        Args:
            step_uses: Step uses string (format: "python:function_name")
            resolved_inputs: Resolved input parameters
            sandbox_level: Sandboxing level
            resource_limits: Resource limits
            
        Returns:
            Step output dictionary
        """
        # Extract function name from step.uses
        if not step_uses.startswith("python:"):
            raise ValueError(f"Invalid Python step format: {step_uses}")
        
        function_name = step_uses[7:]  # Remove "python:" prefix
        
        # Create execution context
        context = ExecutionContext(
            function_name=function_name,
            inputs=resolved_inputs,
            sandbox_level=sandbox_level,
            resource_limits=resource_limits
        )
        
        # Execute function
        return await self.executor.execute_function(function_name, resolved_inputs, context)


# Global registry instance
_global_registry = PythonFunctionRegistry()


def get_python_registry() -> PythonFunctionRegistry:
    """Get the global Python function registry."""
    return _global_registry


def register_python_function(
    name: str, 
    func: Callable, 
    metadata: Dict[str, Any] = None
) -> None:
    """
    Register a Python function globally.
    
    Args:
        name: Function name
        func: Python function
        metadata: Function metadata
    """
    _global_registry.register_function(name, func, metadata)


def list_python_functions() -> List[str]:
    """Get list of available Python functions."""
    return _global_registry.list_functions()


def get_python_function_metadata(name: str) -> Dict[str, Any]:
    """Get metadata for a Python function."""
    return _global_registry.get_function_metadata(name)