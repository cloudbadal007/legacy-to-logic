"""Tests for semantic_extractor."""

from __future__ import annotations

import pytest

from semantic_extractor import (
    HoldType,
    HOLD_SEMANTICS_REGISTRY,
    disambiguate_hold_status,
    get_all_hold_types,
    get_blocked_actions,
    is_auto_releasing,
)


def test_disambiguate_compliance():
    s = disambiguate_hold_status("OH", "4200-FRAUD-CHECK")
    assert s is not None
    assert s.hold_type == HoldType.COMPLIANCE_HOLD


def test_disambiguate_budget():
    s = disambiguate_hold_status("OH", "3100-BUDGET-CAP")
    assert s is not None
    assert s.hold_type == HoldType.BUDGET_HOLD


def test_disambiguate_evidence():
    s = disambiguate_hold_status("OH", "5500-EVIDENCE-CHECK")
    assert s is not None
    assert s.hold_type == HoldType.EVIDENCE_HOLD


def test_disambiguate_non_oh():
    assert disambiguate_hold_status("AC", "4200-FRAUD-CHECK") is None


def test_disambiguate_unknown_paragraph():
    assert disambiguate_hold_status("OH", "9999-UNKNOWN") is None


def test_compliance_requires_legal_officer():
    s = HOLD_SEMANTICS_REGISTRY[HoldType.COMPLIANCE_HOLD]
    assert s.requires_authorization == "LegalOfficer"


def test_budget_auto_releases():
    s = HOLD_SEMANTICS_REGISTRY[HoldType.BUDGET_HOLD]
    assert s.auto_releases is True


def test_evidence_max_hold_days():
    s = HOLD_SEMANTICS_REGISTRY[HoldType.EVIDENCE_HOLD]
    assert s.max_hold_days == 30


def test_compliance_blocks_three_actions():
    actions = get_blocked_actions(HoldType.COMPLIANCE_HOLD)
    assert "payment_release" in actions
    assert "benefit_activation" in actions
    assert "case_closure" in actions


def test_budget_blocks_payment_only():
    actions = get_blocked_actions(HoldType.BUDGET_HOLD)
    assert actions == ["payment_release"]


def test_get_all_hold_types_count():
    assert len(get_all_hold_types()) == 3


def test_get_blocked_actions_budget():
    assert get_blocked_actions(HoldType.BUDGET_HOLD) == ["payment_release"]


def test_is_auto_releasing_only_budget():
    assert is_auto_releasing(HoldType.BUDGET_HOLD) is True
    assert is_auto_releasing(HoldType.COMPLIANCE_HOLD) is False
    assert is_auto_releasing(HoldType.EVIDENCE_HOLD) is False
