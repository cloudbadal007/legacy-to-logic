"""
COBOL semantic extraction: map paragraph-level control flow to business meaning.

The same literal status code (e.g. STATUS-CODE = 'OH') can mean different holds
depending on which paragraph set it — this module disambiguates that.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class HoldType(str, Enum):
    """Kinds of on-hold semantics derived from COBOL paragraph sets."""

    COMPLIANCE_HOLD = "compliance_hold"
    BUDGET_HOLD = "budget_hold"
    EVIDENCE_HOLD = "evidence_hold"


@dataclass(frozen=True)
class HoldSemantics:
    """Full semantic definition of one hold type."""

    hold_type: HoldType
    description: str
    release_condition: str
    requires_authorization: str
    auto_releases: bool
    max_hold_days: int | None
    downstream_actions_blocked: list[str]
    source_paragraph: str


HOLD_SEMANTICS_REGISTRY: dict[HoldType, HoldSemantics] = {
    HoldType.COMPLIANCE_HOLD: HoldSemantics(
        hold_type=HoldType.COMPLIANCE_HOLD,
        description="Legal/regulatory freeze pending compliance review",
        release_condition="Legal officer sign-off required",
        requires_authorization="LegalOfficer",
        auto_releases=False,
        max_hold_days=None,
        downstream_actions_blocked=[
            "payment_release",
            "benefit_activation",
            "case_closure",
        ],
        source_paragraph="PERFORM 4200-FRAUD-CHECK",
    ),
    HoldType.BUDGET_HOLD: HoldSemantics(
        hold_type=HoldType.BUDGET_HOLD,
        description="Quarterly budget cap reached for benefit category",
        release_condition="Auto-releases on first business day of next quarter",
        requires_authorization="System",
        auto_releases=True,
        max_hold_days=90,
        downstream_actions_blocked=["payment_release"],
        source_paragraph="PERFORM 3100-BUDGET-CAP",
    ),
    HoldType.EVIDENCE_HOLD: HoldSemantics(
        hold_type=HoldType.EVIDENCE_HOLD,
        description="Required documentation missing from client",
        release_condition="Evidence submitted and verified by caseworker",
        requires_authorization="Caseworker",
        auto_releases=False,
        max_hold_days=30,
        downstream_actions_blocked=["payment_release", "benefit_activation"],
        source_paragraph="PERFORM 5500-EVIDENCE-CHECK",
    ),
}

# Paragraph name fragments → hold type (normalized matching)
_PARAGRAPH_TO_HOLD: dict[str, HoldType] = {
    "4200-FRAUD-CHECK": HoldType.COMPLIANCE_HOLD,
    "3100-BUDGET-CAP": HoldType.BUDGET_HOLD,
    "5500-EVIDENCE-CHECK": HoldType.EVIDENCE_HOLD,
}


def _normalize_paragraph(paragraph: str) -> str:
    p = paragraph.strip().upper()
    if p.startswith("PERFORM "):
        p = p[len("PERFORM ") :].strip()
    return p


def disambiguate_hold_status(status_code: str, calling_paragraph: str) -> HoldSemantics | None:
    """Given a status code and the COBOL paragraph that set it, return semantics.

    Returns None if status is not on-hold ('OH') or paragraph is not recognized.
    """
    if (status_code or "").strip().upper() != "OH":
        return None

    norm = _normalize_paragraph(calling_paragraph)
    for key, hold_type in _PARAGRAPH_TO_HOLD.items():
        if key in norm or norm in key:
            return HOLD_SEMANTICS_REGISTRY[hold_type]
    return None


def get_all_hold_types() -> list[HoldSemantics]:
    """Return all registered hold type definitions."""
    return list(HOLD_SEMANTICS_REGISTRY.values())


def get_blocked_actions(hold_type: HoldType) -> list[str]:
    """Return downstream actions blocked by this hold type."""
    return list(HOLD_SEMANTICS_REGISTRY[hold_type].downstream_actions_blocked)


def is_auto_releasing(hold_type: HoldType) -> bool:
    """Return True if this hold type auto-releases without manual intervention."""
    return HOLD_SEMANTICS_REGISTRY[hold_type].auto_releases
