"""
Pydantic schemas for LLM agent outputs in WildFlow.

This module defines the output schemas that PydanticAI agents use
to ensure type-safe and validated responses from LLM interactions.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from enum import Enum


class ConfidenceLevel(str, Enum):
    """Confidence levels for LLM outputs."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SummaryOut(BaseModel):
    """Output schema for summarization agents."""
    
    text: str = Field(description="Main summary text")
    markdown: Optional[str] = Field(default=None, description="Summary in markdown format")
    toplines: List[str] = Field(default_factory=list, description="Key bullet points")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confidence score")
    word_count: Optional[int] = Field(default=None, description="Word count of summary")
    
    class Config:
        json_schema_extra = {
            "example": {
                "text": "Sales increased by 15% this quarter with strong performance in the tech sector.",
                "markdown": "# Sales Summary\n\n- **15% increase** this quarter\n- Strong tech sector performance",
                "toplines": ["Sales up 15%", "Tech sector strong", "Q4 outlook positive"],
                "confidence": 0.95,
                "word_count": 12
            }
        }


class EmailOut(BaseModel):
    """Output schema for email generation agents."""
    
    subject: str = Field(description="Email subject line")
    body: str = Field(description="Email body content")
    recipients: List[str] = Field(default_factory=list, description="Suggested recipients")
    priority: str = Field(default="normal", description="Email priority level")
    tone: str = Field(default="professional", description="Email tone")
    
    class Config:
        json_schema_extra = {
            "example": {
                "subject": "Daily Sales Report - Q4 2024",
                "body": "Dear team,\n\nHere's today's sales summary...",
                "recipients": ["team@company.com"],
                "priority": "normal",
                "tone": "professional"
            }
        }


class AnalysisOut(BaseModel):
    """Output schema for data analysis agents."""
    
    insights: List[str] = Field(description="Key insights from analysis")
    metrics: Dict[str, Union[int, float, str]] = Field(default_factory=dict, description="Quantitative metrics")
    recommendations: List[str] = Field(default_factory=list, description="Actionable recommendations")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Analysis confidence")
    data_quality: ConfidenceLevel = Field(default=ConfidenceLevel.MEDIUM, description="Input data quality assessment")
    
    class Config:
        json_schema_extra = {
            "example": {
                "insights": ["Revenue trend is positive", "Customer acquisition cost decreased"],
                "metrics": {"revenue_growth": 0.15, "cac_reduction": 0.08, "churn_rate": 0.02},
                "recommendations": ["Increase marketing spend", "Focus on retention"],
                "confidence": 0.88,
                "data_quality": "high"
            }
        }


class ClassificationOut(BaseModel):
    """Output schema for classification agents."""
    
    category: str = Field(description="Primary classification category")
    subcategory: Optional[str] = Field(default=None, description="Secondary classification")
    confidence: float = Field(ge=0.0, le=1.0, description="Classification confidence")
    alternatives: List[Dict[str, float]] = Field(default_factory=list, description="Alternative classifications with scores")
    reasoning: Optional[str] = Field(default=None, description="Explanation of classification")
    
    class Config:
        json_schema_extra = {
            "example": {
                "category": "customer_inquiry",
                "subcategory": "billing_question",
                "confidence": 0.92,
                "alternatives": [{"technical_support": 0.15}, {"general_inquiry": 0.08}],
                "reasoning": "Email mentions billing cycle and payment issues"
            }
        }


class TranslationOut(BaseModel):
    """Output schema for translation agents."""
    
    translated_text: str = Field(description="Translated text")
    source_language: str = Field(description="Detected source language")
    target_language: str = Field(description="Target language")
    confidence: float = Field(ge=0.0, le=1.0, description="Translation confidence")
    alternatives: List[str] = Field(default_factory=list, description="Alternative translations")
    
    class Config:
        json_schema_extra = {
            "example": {
                "translated_text": "Hello, how are you?",
                "source_language": "es",
                "target_language": "en",
                "confidence": 0.98,
                "alternatives": ["Hi, how are you doing?", "Hello, how do you do?"]
            }
        }


class ValidationOut(BaseModel):
    """Output schema for validation agents."""
    
    is_valid: bool = Field(description="Whether input passes validation")
    errors: List[str] = Field(default_factory=list, description="Validation errors found")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    score: float = Field(default=0.0, ge=0.0, le=1.0, description="Overall validation score")
    suggestions: List[str] = Field(default_factory=list, description="Improvement suggestions")
    
    class Config:
        json_schema_extra = {
            "example": {
                "is_valid": False,
                "errors": ["Missing required field: email"],
                "warnings": ["Phone number format unusual"],
                "score": 0.75,
                "suggestions": ["Add email field", "Verify phone format"]
            }
        }


class ExtractionOut(BaseModel):
    """Output schema for information extraction agents."""
    
    extracted_data: Dict[str, Any] = Field(description="Extracted structured data")
    entities: List[Dict[str, str]] = Field(default_factory=list, description="Named entities found")
    relationships: List[Dict[str, str]] = Field(default_factory=list, description="Relationships between entities")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Extraction confidence")
    source_spans: List[Dict[str, int]] = Field(default_factory=list, description="Source text spans for extracted data")
    
    class Config:
        json_schema_extra = {
            "example": {
                "extracted_data": {"name": "John Doe", "email": "john@example.com", "phone": "+1-555-0123"},
                "entities": [{"text": "John Doe", "type": "PERSON"}, {"text": "example.com", "type": "ORG"}],
                "relationships": [{"subject": "John Doe", "predicate": "works_at", "object": "example.com"}],
                "confidence": 0.91,
                "source_spans": [{"field": "name", "start": 0, "end": 8}]
            }
        }


class GenerationOut(BaseModel):
    """Output schema for content generation agents."""
    
    generated_content: str = Field(description="Generated content")
    content_type: str = Field(description="Type of content generated")
    style: str = Field(default="neutral", description="Content style/tone")
    word_count: int = Field(default=0, description="Word count of generated content")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    class Config:
        json_schema_extra = {
            "example": {
                "generated_content": "Welcome to our new product launch...",
                "content_type": "marketing_copy",
                "style": "enthusiastic",
                "word_count": 150,
                "metadata": {"target_audience": "tech_professionals", "campaign": "Q4_launch"}
            }
        }


# Registry of available schemas for dynamic lookup
SCHEMA_REGISTRY = {
    "SummaryOut": SummaryOut,
    "EmailOut": EmailOut,
    "AnalysisOut": AnalysisOut,
    "ClassificationOut": ClassificationOut,
    "TranslationOut": TranslationOut,
    "ValidationOut": ValidationOut,
    "ExtractionOut": ExtractionOut,
    "GenerationOut": GenerationOut,
    
    # Fully qualified names for spec references
    "core.runtime.adapters.schemas.SummaryOut": SummaryOut,
    "core.runtime.adapters.schemas.EmailOut": EmailOut,
    "core.runtime.adapters.schemas.AnalysisOut": AnalysisOut,
    "core.runtime.adapters.schemas.ClassificationOut": ClassificationOut,
    "core.runtime.adapters.schemas.TranslationOut": TranslationOut,
    "core.runtime.adapters.schemas.ValidationOut": ValidationOut,
    "core.runtime.adapters.schemas.ExtractionOut": ExtractionOut,
    "core.runtime.adapters.schemas.GenerationOut": GenerationOut,
}


def get_schema_class(schema_name: str) -> Optional[type]:
    """
    Get a schema class by name.
    
    Args:
        schema_name: Name of the schema class
        
    Returns:
        Schema class or None if not found
    """
    return SCHEMA_REGISTRY.get(schema_name)


def list_available_schemas() -> List[str]:
    """
    Get list of available schema names.
    
    Returns:
        List of schema names
    """
    return list(SCHEMA_REGISTRY.keys())