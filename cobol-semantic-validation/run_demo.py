"""
Interactive demo: COBOL hold disambiguation → OWL/SHACL → validation.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from owl_generator import generate_hold_ontology, save_ontology  # noqa: E402
from semantic_extractor import disambiguate_hold_status  # noqa: E402
from semantic_validator import validate_hold_release  # noqa: E402


def main() -> None:
    console = Console()
    console.print(
        Panel.fit(
            "[bold]COBOL Semantic Validation Demo[/bold]\n"
            "[dim]Companion code for: Anthropic Can Read Your COBOL. "
            "IBM Lost $31 Billion. I Built the Layer That Preserves the Meaning.[/dim]",
            border_style="cyan",
        )
    )

    console.print("\n[bold]STEP 1 — Semantic extraction[/bold]\n")
    for para in ("4200-FRAUD-CHECK", "3100-BUDGET-CAP", "5500-EVIDENCE-CHECK"):
        sem = disambiguate_hold_status("OH", para)
        table = Table(title=f'STATUS-CODE "OH" @ paragraph {para}')
        if sem:
            table.add_column("Field", style="cyan")
            table.add_column("Value")
            table.add_row("hold_type", sem.hold_type.value)
            table.add_row("description", sem.description)
            table.add_row("release_condition", sem.release_condition)
            table.add_row("source_paragraph", sem.source_paragraph)
            table.add_row("blocked_actions", ", ".join(sem.downstream_actions_blocked))
        else:
            table.add_column("Result")
            table.add_row("No semantics matched")
        console.print(table)

    console.print(
        '\n[bold]Summary:[/bold] Claude Code sees ONE value ("OH"). '
        "This layer sees [green]THREE[/green] meanings.\n"
    )

    console.print("[bold]STEP 2 — OWL + SHACL ontology[/bold]\n")
    ttl = generate_hold_ontology()
    out_path = _SCRIPT_DIR / "outputs" / "hold_ontology.ttl"
    save_ontology(ttl, str(out_path))
    from rdflib import Graph

    g = Graph()
    g.parse(data=ttl, format="turtle")
    console.print(f"[green][OK][/green] OWL + SHACL ontology generated: {out_path}")
    console.print(f"    Triples in ontology: {len(g)}\n")

    console.print("[bold]STEP 3 — Validation scenarios[/bold]\n")
    ont = str(out_path)

    def show_panel(title: str, res, expect_fail: bool | None) -> None:
        if expect_fail is True:
            style = "red" if not res.valid else "yellow"
            label = "[X] BLOCKED" if not res.valid else "[!] UNEXPECTED PASS"
        elif expect_fail is False:
            style = "green" if res.valid else "red"
            label = "[OK] ALLOWED" if res.valid else "[X] BLOCKED"
        else:
            style = "green" if res.valid else "yellow"
            label = "[OK] ALLOWED" if res.valid else "[!] REVIEW"
        body = f"{label}\n{res.recommendation}\n\nCOBOL: {res.original_cobol_reference}"
        if res.violations:
            body += "\n\n" + "\n".join(res.violations)
        console.print(Panel(body, title=title, border_style=style))

    r1 = validate_hold_release(
        "compliance_hold", None, 75000.00, "Fraud detected", ontology_path=ont
    )
    show_panel(
        "SCENARIO 1: ComplianceHold WITHOUT Legal sign-off",
        r1,
        expect_fail=True,
    )

    r2 = validate_hold_release(
        "compliance_hold",
        "Sarah Chen, Legal Officer",
        75000.00,
        "Cleared",
        ontology_path=ont,
    )
    show_panel(
        "SCENARIO 2: ComplianceHold WITH Legal sign-off",
        r2,
        expect_fail=False,
    )

    r3 = validate_hold_release(
        "budget_hold", None, 12000.00, None, ontology_path=ont
    )
    show_panel(
        "SCENARIO 3: BudgetHold (auto-release path)",
        r3,
        expect_fail=False,
    )

    r4 = validate_hold_release(
        "evidence_hold", None, 8000.00, "Docs pending", ontology_path=ont
    )
    show_panel("SCENARIO 4: EvidenceHold", r4, expect_fail=None)

    console.print(
        "\nThe original COBOL paragraph logic is now a portable OWL + SHACL contract.\n"
        "Any AI agent can load [bold]hold_ontology.ttl[/bold] and know what "
        "[bold]ComplianceHold[/bold] means — without reading the COBOL source.\n"
    )
    console.print(
        "[bold]Article:[/bold] https://medium.com/@cloudpankaj\n"
        "[bold]Repo:[/bold] https://github.com/cloudbadal007/legacy-to-logic"
    )


if __name__ == "__main__":
    main()
