"""
Unit tests for Python function adapters.
"""

import pytest
import asyncio
from core.runtime.adapters.python_adapters import (
    PythonFunctionRegistry, PythonExecutor, PythonStepExecutor,
    ExecutionContext, ResourceLimits, SandboxLevel,
    register_python_function, list_python_functions, get_python_function_metadata
)


class TestResourceLimits:
    """Test ResourceLimits functionality."""
    
    def test_default_limits(self):
        limits = ResourceLimits()
        
        assert limits.max_execution_time_ms == 30000
        assert limits.max_memory_mb == 512
        assert limits.max_cpu_percent == 80.0
        assert limits.max_file_operations == 100
        assert limits.max_network_requests == 10
    
    def test_custom_limits(self):
        limits = ResourceLimits(
            max_execution_time_ms=5000,
            max_memory_mb=256,
            max_cpu_percent=50.0
        )
        
        assert limits.max_execution_time_ms == 5000
        assert limits.max_memory_mb == 256
        assert limits.max_cpu_percent == 50.0
    
    def test_to_dict(self):
        limits = ResourceLimits()
        limits_dict = limits.to_dict()
        
        assert isinstance(limits_dict, dict)
        assert "max_execution_time_ms" in limits_dict
        assert limits_dict["max_execution_time_ms"] == 30000


class TestExecutionContext:
    """Test ExecutionContext functionality."""
    
    def test_default_context(self):
        context = ExecutionContext("test_func", {"input": "value"})
        
        assert context.function_name == "test_func"
        assert context.inputs == {"input": "value"}
        assert context.sandbox_level == SandboxLevel.BASIC
        assert isinstance(context.resource_limits, ResourceLimits)
        assert isinstance(context.allowed_modules, list)
        assert "json" in context.allowed_modules
    
    def test_custom_context(self):
        limits = ResourceLimits(max_execution_time_ms=1000)
        context = ExecutionContext(
            "custom_func",
            {"data": "test"},
            sandbox_level=SandboxLevel.STRICT,
            resource_limits=limits,
            allowed_modules=["json", "math"]
        )
        
        assert context.sandbox_level == SandboxLevel.STRICT
        assert context.resource_limits.max_execution_time_ms == 1000
        assert context.allowed_modules == ["json", "math"]


class TestPythonFunctionRegistry:
    """Test PythonFunctionRegistry functionality."""
    
    def setup_method(self):
        self.registry = PythonFunctionRegistry()
    
    def test_builtin_functions_registered(self):
        functions = self.registry.list_functions()
        
        # Check that built-in functions are registered
        assert "parse_json" in functions
        assert "format_json" in functions
        assert "parse_csv" in functions
        assert "filter_data" in functions
        assert "extract_numbers" in functions
        assert "clean_text" in functions
        assert "generate_id" in functions
        assert "calculate_hash" in functions
    
    def test_register_custom_function(self):
        def custom_add(a: int, b: int) -> int:
            return a + b
        
        metadata = {
            "description": "Add two numbers",
            "inputs": {"a": "int", "b": "int"},
            "outputs": {"result": "int"}
        }
        
        self.registry.register_function("add", custom_add, metadata)
        
        # Check function is registered
        assert "add" in self.registry.list_functions()
        assert self.registry.get_function("add") == custom_add
        assert self.registry.get_function_metadata("add") == metadata
    
    def test_get_nonexistent_function(self):
        func = self.registry.get_function("nonexistent")
        assert func is None
        
        metadata = self.registry.get_function_metadata("nonexistent")
        assert metadata == {}
    
    def test_parse_json_function(self):
        result = self.registry._parse_json('{"key": "value", "number": 42}')
        
        assert "parsed" in result
        assert result["parsed"]["key"] == "value"
        assert result["parsed"]["number"] == 42
    
    def test_parse_json_invalid(self):
        with pytest.raises(ValueError, match="Invalid JSON"):
            self.registry._parse_json('{"invalid": json}')
    
    def test_format_json_function(self):
        data = {"key": "value", "list": [1, 2, 3]}
        result = self.registry._format_json(data, indent=2)
        
        assert "json_string" in result
        assert '"key": "value"' in result["json_string"]
        assert '"list": [' in result["json_string"]
    
    def test_parse_csv_function(self):
        csv_data = "name,age,city\nJohn,25,NYC\nJane,30,LA"
        result = self.registry._parse_csv(csv_data)
        
        assert "rows" in result
        assert "count" in result
        assert result["count"] == 2
        assert result["rows"][0]["name"] == "John"
        assert result["rows"][1]["age"] == "30"
    
    def test_filter_data_function(self):
        data = [
            {"name": "John", "age": 25, "city": "NYC"},
            {"name": "Jane", "age": 30, "city": "LA"},
            {"name": "Bob", "age": 25, "city": "NYC"}
        ]
        conditions = {"age": 25}
        
        result = self.registry._filter_data(data, conditions)
        
        assert "filtered" in result
        assert "count" in result
        assert result["count"] == 2
        assert all(item["age"] == 25 for item in result["filtered"])
    
    def test_aggregate_data_function(self):
        data = [
            {"category": "A", "value": 10},
            {"category": "A", "value": 20},
            {"category": "B", "value": 15},
            {"category": "B", "value": 25}
        ]
        operations = {"value": "sum"}
        
        result = self.registry._aggregate_data(data, "category", operations)
        
        assert "aggregated" in result
        assert "groups" in result
        assert result["groups"] == 2
        
        # Find category A result
        cat_a = next(item for item in result["aggregated"] if item["category"] == "A")
        assert cat_a["value_sum"] == 30
    
    def test_extract_numbers_function(self):
        text = "The price is $19.99 and quantity is 5 items"
        result = self.registry._extract_numbers(text)
        
        assert "numbers" in result
        assert "count" in result
        assert result["count"] == 2
        assert 19.99 in result["numbers"]
        assert 5.0 in result["numbers"]
    
    def test_clean_text_function(self):
        text = "  Hello   World!!!  123  "
        options = {
            "lowercase": True,
            "remove_extra_spaces": True,
            "remove_punctuation": True,
            "remove_numbers": True
        }
        
        result = self.registry._clean_text(text, options)
        
        assert "cleaned" in result
        assert "changes" in result
        assert result["cleaned"] == "hello world"
        assert result["changes"] > 0
    
    def test_generate_id_function(self):
        result = self.registry._generate_id("test", 8)
        
        assert "id" in result
        assert result["id"].startswith("test_")
        assert len(result["id"]) == 13  # "test_" + 8 chars
    
    def test_calculate_hash_function(self):
        result = self.registry._calculate_hash("test data", "sha256")
        
        assert "hash" in result
        assert "algorithm_used" in result
        assert result["algorithm_used"] == "sha256"
        assert len(result["hash"]) == 64  # SHA256 hex length


class TestPythonExecutor:
    """Test PythonExecutor functionality."""
    
    def setup_method(self):
        self.executor = PythonExecutor()
    
    @pytest.mark.asyncio
    async def test_execute_builtin_function(self):
        inputs = {"json_string": '{"test": "value"}'}
        
        result = await self.executor.execute_function("parse_json", inputs)
        
        assert "parsed" in result
        assert "_python_metadata" in result
        assert result["parsed"]["test"] == "value"
        assert result["_python_metadata"]["function_name"] == "parse_json"
        assert "execution_time_ms" in result["_python_metadata"]
    
    @pytest.mark.asyncio
    async def test_execute_with_custom_context(self):
        context = ExecutionContext(
            "parse_json",
            {"json_string": '{"key": "value"}'},
            sandbox_level=SandboxLevel.STRICT
        )
        
        result = await self.executor.execute_function("parse_json", context.inputs, context)
        
        assert result["_python_metadata"]["sandbox_level"] == "strict"
    
    @pytest.mark.asyncio
    async def test_execute_nonexistent_function(self):
        with pytest.raises(ValueError, match="Python function not found"):
            await self.executor.execute_function("nonexistent", {})
    
    @pytest.mark.asyncio
    async def test_execute_with_timeout(self):
        # Register a slow function for testing
        def slow_function():
            import time
            time.sleep(2)  # Sleep for 2 seconds
            return {"result": "done"}
        
        self.executor.registry.register_function("slow", slow_function)
        
        # Set short timeout
        context = ExecutionContext(
            "slow",
            {},
            resource_limits=ResourceLimits(max_execution_time_ms=100)  # 100ms timeout
        )
        
        with pytest.raises(TimeoutError):
            await self.executor.execute_function("slow", {}, context)
    
    @pytest.mark.asyncio
    async def test_execute_async_function(self):
        # Register an async function
        async def async_add(a: int, b: int) -> Dict[str, int]:
            await asyncio.sleep(0.01)  # Small delay
            return {"sum": a + b}
        
        self.executor.registry.register_function("async_add", async_add)
        
        result = await self.executor.execute_function("async_add", {"a": 5, "b": 3})
        
        assert "sum" in result
        assert result["sum"] == 8
        assert "_python_metadata" in result
    
    @pytest.mark.asyncio
    async def test_execute_function_with_error(self):
        # Register a function that raises an error
        def error_function():
            raise ValueError("Test error")
        
        self.executor.registry.register_function("error", error_function)
        
        with pytest.raises(ValueError, match="Test error"):
            await self.executor.execute_function("error", {})


class TestPythonStepExecutor:
    """Test PythonStepExecutor functionality."""
    
    def setup_method(self):
        self.step_executor = PythonStepExecutor()
    
    @pytest.mark.asyncio
    async def test_execute_python_step(self):
        step_uses = "python:parse_json"
        inputs = {"json_string": '{"test": "data"}'}
        
        result = await self.step_executor.execute_step(step_uses, inputs)
        
        assert "parsed" in result
        assert "_python_metadata" in result
        assert result["parsed"]["test"] == "data"
        assert result["_python_metadata"]["function_name"] == "parse_json"
    
    @pytest.mark.asyncio
    async def test_execute_with_custom_limits(self):
        step_uses = "python:generate_id"
        inputs = {"prefix": "test", "length": 6}
        limits = ResourceLimits(max_execution_time_ms=5000)
        
        result = await self.step_executor.execute_step(
            step_uses, inputs, resource_limits=limits
        )
        
        assert "id" in result
        assert result["id"].startswith("test_")
    
    @pytest.mark.asyncio
    async def test_invalid_step_format(self):
        with pytest.raises(ValueError, match="Invalid Python step format"):
            await self.step_executor.execute_step("llm:not_python", {})
    
    @pytest.mark.asyncio
    async def test_execute_data_processing_workflow(self):
        # Test a multi-step data processing workflow
        
        # Step 1: Parse CSV data
        csv_data = "name,score,category\nAlice,85,A\nBob,92,B\nCharlie,78,A"
        parse_result = await self.step_executor.execute_step(
            "python:parse_csv",
            {"csv_data": csv_data}
        )
        
        assert parse_result["count"] == 3
        
        # Step 2: Filter data
        filter_result = await self.step_executor.execute_step(
            "python:filter_data",
            {"data": parse_result["rows"], "conditions": {"category": "A"}}
        )
        
        assert filter_result["count"] == 2
        
        # Step 3: Aggregate data
        aggregate_result = await self.step_executor.execute_step(
            "python:aggregate_data",
            {
                "data": parse_result["rows"],
                "group_by": "category",
                "operations": {"score": "avg"}
            }
        )
        
        assert aggregate_result["groups"] == 2


class TestGlobalFunctions:
    """Test global function registration and access."""
    
    def test_register_global_function(self):
        def multiply(a: int, b: int) -> int:
            return a * b
        
        metadata = {"description": "Multiply two numbers"}
        
        register_python_function("multiply", multiply, metadata)
        
        # Check function is registered globally
        functions = list_python_functions()
        assert "multiply" in functions
        
        # Check metadata
        func_metadata = get_python_function_metadata("multiply")
        assert func_metadata["description"] == "Multiply two numbers"
    
    def test_list_functions(self):
        functions = list_python_functions()
        
        assert isinstance(functions, list)
        assert len(functions) > 0
        assert "parse_json" in functions
        assert "format_json" in functions


class TestComplexDataProcessing:
    """Test complex data processing scenarios."""
    
    def setup_method(self):
        self.executor = PythonExecutor()
    
    @pytest.mark.asyncio
    async def test_json_processing_pipeline(self):
        # Test JSON processing pipeline
        
        # Step 1: Parse JSON
        json_data = '{"users": [{"name": "Alice", "age": 25}, {"name": "Bob", "age": 30}]}'
        parse_result = await self.executor.execute_function(
            "parse_json",
            {"json_string": json_data}
        )
        
        users = parse_result["parsed"]["users"]
        assert len(users) == 2
        
        # Step 2: Filter users
        filter_result = await self.executor.execute_function(
            "filter_data",
            {"data": users, "conditions": {"age": 25}}
        )
        
        assert filter_result["count"] == 1
        assert filter_result["filtered"][0]["name"] == "Alice"
        
        # Step 3: Format back to JSON
        format_result = await self.executor.execute_function(
            "format_json",
            {"data": filter_result["filtered"], "indent": 2}
        )
        
        assert '"name": "Alice"' in format_result["json_string"]
    
    @pytest.mark.asyncio
    async def test_text_processing_pipeline(self):
        # Test text processing pipeline
        
        text = "  The PRICE is $19.99 and we have 5 items!!!  "
        
        # Step 1: Clean text
        clean_result = await self.executor.execute_function(
            "clean_text",
            {
                "text": text,
                "options": {
                    "lowercase": True,
                    "remove_extra_spaces": True,
                    "remove_punctuation": False
                }
            }
        )
        
        cleaned_text = clean_result["cleaned"]
        assert cleaned_text.startswith("the price")
        
        # Step 2: Extract numbers
        numbers_result = await self.executor.execute_function(
            "extract_numbers",
            {"text": cleaned_text}
        )
        
        assert numbers_result["count"] == 2
        assert 19.99 in numbers_result["numbers"]
        assert 5.0 in numbers_result["numbers"]