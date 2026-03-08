"""
Legacy-to-Logic (L2L)

Transform legacy database schemas into AI-ready infrastructure in 60 seconds.
"""

__version__ = "0.1.0"
__author__ = "Pankaj Kumar"
__email__ = "pankaj@thecivicstack.com"

from l2l.models import (
    CleanSchema,
    Column,
    ColumnMapping,
    ColumnType,
    DomainOntology,
    PolicyViolation,
    SemanticMapping,
    Table,
    ValidationResult,
)

__all__ = [
    "CleanSchema",
    "Column",
    "ColumnMapping",
    "ColumnType",
    "DomainOntology",
    "PolicyViolation",
    "SemanticMapping",
    "Table",
    "ValidationResult",
]
