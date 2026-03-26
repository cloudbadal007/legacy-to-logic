"""End-to-end pipeline tests."""

from __future__ import annotations

import pyshacl
from rdflib import RDF, Graph, Namespace
from rdflib.namespace import SH

from owl_generator import DEFAULT_BASE_IRI, generate_hold_ontology, save_ontology
from semantic_extractor import HoldType, disambiguate_hold_status
from semantic_validator import validate_hold_release


def test_full_pipeline_end_to_end(tmp_path):
    assert (
        disambiguate_hold_status("OH", "4200-FRAUD-CHECK").hold_type
        == HoldType.COMPLIANCE_HOLD
    )
    assert (
        disambiguate_hold_status("OH", "3100-BUDGET-CAP").hold_type == HoldType.BUDGET_HOLD
    )
    assert (
        disambiguate_hold_status("OH", "5500-EVIDENCE-CHECK").hold_type
        == HoldType.EVIDENCE_HOLD
    )

    ttl = generate_hold_ontology()
    ont_path = tmp_path / "hold.ttl"
    save_ontology(ttl, str(ont_path))

    blocked = validate_hold_release(
        "compliance_hold", None, 75000.0, "x", ontology_path=str(ont_path)
    )
    assert blocked.valid is False

    allowed = validate_hold_release(
        "compliance_hold",
        "Legal Officer",
        75000.0,
        "Cleared",
        ontology_path=str(ont_path),
    )
    assert allowed.valid is True

    budget_ok = validate_hold_release(
        "budget_hold", None, 12000.0, None, ontology_path=str(ont_path)
    )
    assert budget_ok.valid is True

    g2 = Graph()
    g2.parse(str(ont_path), format="turtle")
    assert len(g2) > 0

    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.ComplianceHoldShape, RDF.type, SH.NodeShape) in g2


def test_ontology_roundtrip_with_pyshacl(tmp_path):
    ttl = generate_hold_ontology()
    p = tmp_path / "round.ttl"
    save_ontology(ttl, str(p))
    data = Graph()
    shacl = Graph()
    shacl.parse(str(p), format="turtle")
    conforms, _, text = pyshacl.validate(
        data,
        shacl_graph=shacl,
        ont_graph=shacl,
        inference="rdfs",
        allow_warnings=True,
    )
    assert conforms is True
    assert isinstance(text, str)


def test_all_hold_subclasses_have_shacl_shape(ontology_ttl):
    g = Graph()
    g.parse(data=ontology_ttl, format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    targets = {
        o for _s, _p, o in g.triples((None, SH.targetClass, None)) if o is not None
    }
    assert ENT.ComplianceHold in targets
    assert ENT.BudgetHold in targets
    assert ENT.EvidenceHold in targets
