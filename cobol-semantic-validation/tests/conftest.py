"""Shared fixtures for COBOL semantic validation tests."""

from __future__ import annotations

import pytest

from owl_generator import generate_hold_ontology
from semantic_extractor import HOLD_SEMANTICS_REGISTRY, HoldType


@pytest.fixture
def compliance_semantics():
    return HOLD_SEMANTICS_REGISTRY[HoldType.COMPLIANCE_HOLD]


@pytest.fixture
def budget_semantics():
    return HOLD_SEMANTICS_REGISTRY[HoldType.BUDGET_HOLD]


@pytest.fixture
def evidence_semantics():
    return HOLD_SEMANTICS_REGISTRY[HoldType.EVIDENCE_HOLD]


@pytest.fixture
def ontology_ttl():
    return generate_hold_ontology()


@pytest.fixture
def ontology_file(tmp_path, ontology_ttl):
    path = tmp_path / "test_ontology.ttl"
    path.write_text(ontology_ttl, encoding="utf-8")
    return str(path)
