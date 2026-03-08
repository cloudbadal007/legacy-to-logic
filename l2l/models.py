"""
L2L Data Models

Pydantic models for schema representation, semantic mappings, and validation.
"""

from enum import Enum
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ColumnType(str, Enum):
    """Database column types mapped to semantic categories."""
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    DATE = "date"
    DATETIME = "datetime"
    BOOLEAN = "boolean"
    BLOB = "blob"
    UNKNOWN = "unknown"


class Column(BaseModel):
    """Represents a database column."""
    name: str
    data_type: ColumnType = ColumnType.UNKNOWN
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references_table: str | None = None
    references_column: str | None = None


class Table(BaseModel):
    """Represents a database table."""
    name: str
    columns: list[Column] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)


class CleanSchema(BaseModel):
    """Parsed and cleaned database schema."""
    dialect: str = "postgres"
    tables: list[Table] = Field(default_factory=list)
    
    @property
    def table_count(self) -> int:
        return len(self.tables)
    
    @property
    def column_count(self) -> int:
        return sum(len(t.columns) for t in self.tables)
    
    @property
    def foreign_key_count(self) -> int:
        return sum(
            1 for t in self.tables 
            for c in t.columns 
            if c.is_foreign_key
        )


class ColumnMapping(BaseModel):
    """Semantic mapping for a single column."""
    model_config = ConfigDict(populate_by_name=True)
    original_name: str = Field(alias="original")
    inferred_name: str = Field(alias="inferred")
    description: str = ""


class SemanticMapping(BaseModel):
    """Semantic mapping for a table and its columns."""
    original_name: str
    inferred_name: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    entity_type: Literal["master", "transaction", "lookup", "junction"]
    columns: list[ColumnMapping] = Field(default_factory=list)


class DomainOntology(BaseModel):
    """Metadata about the generated ontology."""
    namespace: str = "http://thecivicstack.com/ontology#"
    class_count: int = 0
    object_property_count: int = 0
    data_property_count: int = 0
    source_schema: str = ""


# OntoGuard Models

class PolicyViolation(BaseModel):
    """Represents a policy rule violation."""
    rule_id: str
    rule_name: str
    severity: Literal["warning", "error", "critical"]
    message: str
    required_action: str | None = None


class ValidationResult(BaseModel):
    """Result of OntoGuard validation."""
    allowed: bool
    action: str
    violations: list[PolicyViolation] = Field(default_factory=list)
    warnings: list[PolicyViolation] = Field(default_factory=list)
    context: dict = Field(default_factory=dict)
    
    @property
    def has_errors(self) -> bool:
        return any(v.severity in ["error", "critical"] for v in self.violations)
    
    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0
