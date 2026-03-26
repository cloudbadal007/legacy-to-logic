"""
Validate modernised operations against OWL + SHACL derived from COBOL semantics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import pyshacl
from rdflib import RDF, XSD, BNode, Graph, Literal, Namespace, URIRef

from owl_generator import DEFAULT_BASE_IRI

HOLD_TYPE_TO_CLASS = {
    "compliance_hold": "ComplianceHold",
    "budget_hold": "BudgetHold",
    "evidence_hold": "EvidenceHold",
}

COBOL_REFERENCES = {
    "compliance_hold": "PERFORM 4200-FRAUD-CHECK → 4210-LEGAL-SIGNOFF",
    "budget_hold": "PERFORM 3100-BUDGET-CAP",
    "evidence_hold": "PERFORM 5500-EVIDENCE-CHECK",
}


@dataclass
class ValidationResult:
    """Outcome of validating a hold release against SHACL + business rules."""

    valid: bool
    operation: str
    violations: list[str] = field(default_factory=list)
    original_cobol_reference: str = ""
    recommendation: str = ""


def validate_hold_release(
    hold_type: str,
    approved_by: str | None,
    claim_amount: float,
    hold_reason: str | None,
    ontology_path: str = "outputs/hold_ontology.ttl",
) -> ValidationResult:
    """Validate a hold release against SHACL constraints in the ontology."""
    op = f"release_hold:{hold_type}"

    if hold_type not in HOLD_TYPE_TO_CLASS:
        return ValidationResult(
            valid=False,
            operation=op,
            violations=[f"Unknown hold_type: {hold_type}"],
            original_cobol_reference="",
            recommendation="BLOCKED: Unknown hold type.",
        )

    cobol_ref = COBOL_REFERENCES[hold_type]
    path = Path(ontology_path)
    if not path.is_file():
        return ValidationResult(
            valid=False,
            operation=op,
            violations=[f"Ontology not found: {ontology_path}"],
            original_cobol_reference=cobol_ref,
            recommendation="BLOCKED: Missing ontology file.",
        )

    ontology_graph = Graph()
    ontology_graph.parse(path, format="turtle")

    base_iri = DEFAULT_BASE_IRI
    for s, _, _ in ontology_graph:
        if isinstance(s, URIRef):
            u = str(s)
            if u.endswith("ComplianceHold"):
                base_iri = u[: -len("ComplianceHold")]
                break
    ENT = Namespace(base_iri)
    claim_uri = ENT["release_validation_claim"]
    hold_node = BNode()

    data = Graph()
    data.bind("ent", ENT)

    data.add((claim_uri, RDF.type, ENT.Claim))
    data.add((claim_uri, ENT.claimAmount, Literal(Decimal(str(claim_amount)), datatype=XSD.decimal)))
    data.add((claim_uri, ENT.hasHoldStatus, hold_node))

    class_uri = ENT[HOLD_TYPE_TO_CLASS[hold_type]]
    data.add((hold_node, RDF.type, class_uri))

    if approved_by:
        data.add((hold_node, ENT.holdApprovedBy, Literal(approved_by)))
    if hold_reason:
        data.add((claim_uri, ENT.holdReason, Literal(hold_reason)))

    if hold_type == "evidence_hold":
        data.add((hold_node, ENT.maxHoldDays, Literal(30, datatype=XSD.integer)))

    try:
        conforms, _report_graph, results_text = pyshacl.validate(
            data_graph=data,
            shacl_graph=ontology_graph,
            ont_graph=ontology_graph,
            inference="rdfs",
            abort_on_first=False,
            allow_infos=True,
            allow_warnings=True,
        )
    except Exception as exc:
        return ValidationResult(
            valid=False,
            operation=op,
            violations=[f"SHACL validation error: {exc}"],
            original_cobol_reference=cobol_ref,
            recommendation="BLOCKED: Validator error.",
        )

    violations: list[str] = []
    if not conforms:
        text = (results_text or "").strip()
        if text:
            violations = [ln.strip() for ln in text.splitlines() if ln.strip()] or [text]
        else:
            violations = ["SHACL constraint violation"]

    valid = conforms and len(violations) == 0
    recommendation = (
        "Operation allowed: all SHACL constraints satisfied."
        if valid
        else "BLOCKED: SHACL or policy violations detected."
    )

    return ValidationResult(
        valid=valid,
        operation=op,
        violations=violations if not valid else [],
        original_cobol_reference=cobol_ref,
        recommendation=recommendation,
    )
