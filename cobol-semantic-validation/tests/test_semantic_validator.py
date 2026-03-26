"""Tests for semantic_validator."""

from __future__ import annotations

import pytest

from semantic_validator import COBOL_REFERENCES, validate_hold_release


def test_compliance_without_approval_blocked(ontology_file):
    r = validate_hold_release(
        "compliance_hold", None, 75000.0, "Fraud detected", ontology_path=ontology_file
    )
    assert r.valid is False
    assert r.original_cobol_reference == COBOL_REFERENCES["compliance_hold"]


def test_compliance_with_approval_allowed(ontology_file):
    r = validate_hold_release(
        "compliance_hold",
        "Sarah Chen, Legal Officer",
        75000.0,
        "Cleared",
        ontology_path=ontology_file,
    )
    assert r.valid is True
    assert "allowed" in r.recommendation.lower() or "satisfied" in r.recommendation.lower()


def test_budget_without_approval_allowed(ontology_file):
    r = validate_hold_release(
        "budget_hold", None, 12000.0, None, ontology_path=ontology_file
    )
    assert r.valid is True


def test_evidence_hold_runs(ontology_file):
    r = validate_hold_release(
        "evidence_hold", None, 8000.0, "Pending docs", ontology_path=ontology_file
    )
    assert isinstance(r.valid, bool)
    assert "5500" in r.original_cobol_reference or "EVIDENCE" in r.original_cobol_reference.upper()


def test_unknown_hold_type():
    r = validate_hold_release(
        "unknown_hold", None, 100.0, None, ontology_path="nonexistent.ttl"
    )
    assert r.valid is False
    assert "Unknown" in "".join(r.violations) or "Unknown" in r.recommendation


def test_violations_mention_cobol(ontology_file):
    r = validate_hold_release(
        "compliance_hold", None, 5000.0, "x", ontology_path=ontology_file
    )
    assert r.valid is False
    text = " ".join(r.violations) + r.recommendation + r.original_cobol_reference
    assert "4200" in text or "4210" in text or "PERFORM" in text or "Compliance" in text


def test_cobol_reference_field(ontology_file):
    r = validate_hold_release(
        "budget_hold", None, 100.0, None, ontology_path=ontology_file
    )
    assert r.original_cobol_reference == COBOL_REFERENCES["budget_hold"]


def test_recommendation_blocked_on_failure(ontology_file):
    r = validate_hold_release(
        "compliance_hold", None, 1000.0, "r", ontology_path=ontology_file
    )
    assert r.valid is False
    assert "BLOCKED" in r.recommendation.upper()


def test_recommendation_allowed_on_success(ontology_file):
    r = validate_hold_release(
        "budget_hold", None, 8000.0, None, ontology_path=ontology_file
    )
    assert r.valid is True
    assert "allowed" in r.recommendation.lower() or "satisfied" in r.recommendation.lower()


def test_high_claim_without_hold_reason(ontology_file):
    r = validate_hold_release(
        "budget_hold", None, 60000.0, None, ontology_path=ontology_file
    )
    assert r.valid is False
