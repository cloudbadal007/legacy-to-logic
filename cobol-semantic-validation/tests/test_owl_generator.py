"""Tests for owl_generator."""

from __future__ import annotations

from pathlib import Path

import pytest
from rdflib import RDF, RDFS, OWL, Graph, Namespace
from rdflib.namespace import SH

from owl_generator import DEFAULT_BASE_IRI, generate_hold_ontology, save_ontology


def test_generate_non_empty():
    ttl = generate_hold_ontology()
    assert ttl and len(ttl) > 100


def test_valid_turtle():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    assert len(g) > 0


def test_contains_hold_status():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.HoldStatus, RDF.type, OWL.Class) in g


def test_compliance_subclass_hold_status():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.ComplianceHold, RDFS.subClassOf, ENT.HoldStatus) in g


def test_budget_subclass():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.BudgetHold, RDFS.subClassOf, ENT.HoldStatus) in g


def test_evidence_subclass():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.EvidenceHold, RDFS.subClassOf, ENT.HoldStatus) in g


def test_hold_approved_by_property():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.holdApprovedBy, RDF.type, OWL.DatatypeProperty) in g


def test_compliance_hold_shape_exists():
    g = Graph()
    g.parse(data=generate_hold_ontology(), format="turtle")
    ENT = Namespace(DEFAULT_BASE_IRI)
    assert (ENT.ComplianceHoldShape, RDF.type, SH.NodeShape) in g


def test_compliance_shape_requires_hold_approved_by():
    ttl = generate_hold_ontology()
    assert "ComplianceHoldShape" in ttl
    assert "holdApprovedBy" in ttl
    assert "minCount" in ttl.lower() or "sh:minCount" in ttl


def test_evidence_shape_max_hold_days():
    ttl = generate_hold_ontology()
    assert "EvidenceHoldShape" in ttl
    assert "maxInclusive" in ttl or "sh:maxInclusive" in ttl
    assert "30" in ttl


def test_shacl_message_mentions_cobol():
    ttl = generate_hold_ontology()
    assert "4200" in ttl or "5500" in ttl or "6000" in ttl or "PERFORM" in ttl


def test_save_ontology(tmp_path):
    ttl = generate_hold_ontology()
    p = tmp_path / "out.ttl"
    path = save_ontology(ttl, str(p))
    assert Path(path).exists()
    g = Graph()
    g.parse(path, format="turtle")
    assert len(g) > 0


def test_custom_base_iri_in_output():
    base = "http://example.org/custom#"
    ttl = generate_hold_ontology(base_iri=base)
    assert base.split("#")[0] in ttl
    assert "ComplianceHold" in ttl
