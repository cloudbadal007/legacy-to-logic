"""
Generate OWL ontology + SHACL shapes for COBOL-derived hold semantics.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import RDF, RDFS, OWL, XSD, BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import SH

# Default base IRI used across ontology and validator
DEFAULT_BASE_IRI = "http://legacy-to-logic.org/ontology#"


def generate_hold_ontology(base_iri: str = DEFAULT_BASE_IRI) -> str:
    """Build OWL + SHACL for hold types. Returns Turtle string."""
    g = Graph()
    ENT = Namespace(base_iri)
    g.bind("ent", ENT)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("xsd", XSD)
    g.bind("sh", SH)

    base_ontology = URIRef(base_iri.rstrip("#"))
    g.add((base_ontology, RDF.type, OWL.Ontology))
    g.add((base_ontology, RDFS.label, Literal("COBOL Hold Semantics Ontology")))

    # --- Classes ---
    hold_status = ENT.HoldStatus
    compliance = ENT.ComplianceHold
    budget = ENT.BudgetHold
    evidence = ENT.EvidenceHold
    claim = ENT.Claim

    g.add((hold_status, RDF.type, OWL.Class))
    g.add((hold_status, RDFS.label, Literal("Hold Status")))
    g.add(
        (
            hold_status,
            RDFS.comment,
            Literal(
                "Abstract parent for all hold types. "
                "Extracted from COBOL program CLAIM-PROC paragraph structure."
            ),
        )
    )

    for cls, label, comment, auto_rel, role in (
        (
            compliance,
            "Compliance Hold",
            "Legal/regulatory freeze. Requires Legal sign-off. Source: PERFORM 4200-FRAUD-CHECK",
            False,
            "LegalOfficer",
        ),
        (
            budget,
            "Budget Hold",
            "Quarterly budget cap reached. Auto-releases next quarter. Source: PERFORM 3100-BUDGET-CAP",
            True,
            "System",
        ),
        (
            evidence,
            "Evidence Hold",
            "Required documentation missing. Client notified. Source: PERFORM 5500-EVIDENCE-CHECK",
            False,
            "Caseworker",
        ),
    ):
        g.add((cls, RDF.type, OWL.Class))
        g.add((cls, RDFS.subClassOf, hold_status))
        g.add((cls, RDFS.label, Literal(label)))
        g.add((cls, RDFS.comment, Literal(comment)))
        g.add((cls, ENT.autoReleases, Literal(auto_rel, datatype=XSD.boolean)))
        g.add((cls, ENT.requiredRole, Literal(role)))

    g.add((claim, RDF.type, OWL.Class))
    g.add((claim, RDFS.label, Literal("Benefit claim")))

    # --- Object / datatype properties ---
    has_hold = ENT.hasHoldStatus
    hold_approved = ENT.holdApprovedBy
    hold_reason = ENT.holdReason
    claim_amt = ENT.claimAmount
    max_days = ENT.maxHoldDays

    g.add((has_hold, RDF.type, OWL.ObjectProperty))
    g.add((has_hold, RDFS.domain, claim))
    g.add((has_hold, RDFS.range, hold_status))

    for prop, dom, rng, label in (
        (hold_approved, hold_status, XSD.string, "Hold approved by"),
        (hold_reason, claim, XSD.string, "Hold reason on claim"),
        (claim_amt, claim, XSD.decimal, "Claim amount"),
        (max_days, hold_status, XSD.integer, "Maximum hold days"),
    ):
        g.add((prop, RDF.type, OWL.DatatypeProperty))
        g.add((prop, RDFS.domain, dom))
        g.add((prop, RDFS.range, rng))
        g.add((prop, RDFS.label, Literal(label)))

    # --- SHACL: ComplianceHoldShape ---
    shape_comp = ENT.ComplianceHoldShape
    g.add((shape_comp, RDF.type, SH.NodeShape))
    g.add((shape_comp, SH.targetClass, compliance))
    prop_comp = BNode()
    g.add((shape_comp, SH.property, prop_comp))
    g.add((prop_comp, SH.path, hold_approved))
    g.add((prop_comp, SH.minCount, Literal(1)))
    g.add(
        (
            prop_comp,
            SH.message,
            Literal(
                "ComplianceHold requires Legal approval before release. "
                "Original COBOL: PERFORM 4210-LEGAL-SIGNOFF."
            ),
        )
    )

    # --- SHACL: HighValueClaimShape (SPARQL: only claims > $50K need holdReason) ---
    shape_hv = ENT.HighValueClaimShape
    g.add((shape_hv, RDF.type, SH.NodeShape))
    g.add((shape_hv, SH.targetClass, claim))
    hv_sparql = BNode()
    g.add((shape_hv, SH.sparql, hv_sparql))
    g.add((hv_sparql, RDF.type, SH.SPARQLConstraint))
    g.add(
        (
            hv_sparql,
            SH.message,
            Literal(
                "Claims over $50K require holdReason when hold is active. "
                "Original COBOL: paragraph 6000-AUDIT-TRAIL."
            ),
        )
    )
    sparql_q = f"""
SELECT $this WHERE {{
    $this a <{claim}> .
    $this <{claim_amt}> ?amt .
    FILTER ( xsd:decimal(str(?amt)) > 50000 ) .
    FILTER NOT EXISTS {{ $this <{hold_reason}> ?r . }}
}}
"""
    g.add((hv_sparql, SH.select, Literal(sparql_q)))

    # --- SHACL: BudgetHoldShape (declarative target; no extra constraints) ---
    shape_budget = ENT.BudgetHoldShape
    g.add((shape_budget, RDF.type, SH.NodeShape))
    g.add((shape_budget, SH.targetClass, budget))

    # --- SHACL: EvidenceHoldShape ---
    shape_ev = ENT.EvidenceHoldShape
    g.add((shape_ev, RDF.type, SH.NodeShape))
    g.add((shape_ev, SH.targetClass, evidence))
    prop_ev = BNode()
    g.add((shape_ev, SH.property, prop_ev))
    g.add((prop_ev, SH.path, max_days))
    g.add((prop_ev, SH.maxInclusive, Literal(30)))
    g.add(
        (
            prop_ev,
            SH.message,
            Literal(
                "EvidenceHold auto-denies after 30 days. "
                "Original COBOL: paragraph 5500-EVIDENCE-CHECK 'IF HOLD-DAYS > 30'."
            ),
        )
    )

    return g.serialize(format="turtle")


def save_ontology(ttl_content: str, output_path: str = "outputs/hold_ontology.ttl") -> str:
    """Persist Turtle to disk. Creates parent directory if needed."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ttl_content, encoding="utf-8")
    return str(path.resolve())
