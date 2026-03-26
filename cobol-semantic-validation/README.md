# COBOL Semantic Validation

**The layer between "Claude Code translated the code" and "the translated code means the same thing as the original."**

> Companion code for the Medium article:
> [Anthropic Can Read Your COBOL. IBM Lost $31 Billion. I Built the Layer That Preserves the Meaning.](https://medium.com/@cloudpankaj)

## The Problem

On February 23, 2026, Anthropic's Claude Code announcement impacted IBM's stock heavily. Claude Code can analyse COBOL — mapping dependencies, documenting workflows, translating syntax.

But it can't answer this question:

> When `STATUS-CODE = "OH"` is set by three different COBOL paragraphs, and each paragraph means a completely different type of hold (legal freeze, budget cap, missing documents) — how does the modernised Python service know which one it is?

This module answers that question.

## Architecture

```
COBOL Source → [Claude Code: Analyse] → Dependency Map
                                             ↓
           → [Semantic Extractor] → Business Meaning Map
                                             ↓
           → [OWL Generator] → Portable Ontology + SHACL
                                             ↓
           → [Semantic Validator] → [OK] SAFE or [X] BLOCKED
```

## Quick Start

```bash
cd cobol-semantic-validation
pip install -r requirements.txt
python run_demo.py
```

## What You'll See

```
SCENARIO 1: Release ComplianceHold WITHOUT Legal sign-off
  → [X] BLOCKED: ComplianceHold requires Legal approval.
  → COBOL Ref: PERFORM 4200-FRAUD-CHECK → 4210-LEGAL-SIGNOFF

SCENARIO 2: Release ComplianceHold WITH Legal sign-off
  → [OK] ALLOWED: All SHACL constraints satisfied.

SCENARIO 3: Release BudgetHold (auto-release)
  → [OK] ALLOWED: BudgetHold does not require holdApprovedBy.
```

## Files

| File | Purpose |
|------|---------|
| `semantic_extractor.py` | Maps COBOL paragraphs to business meaning |
| `owl_generator.py` | Converts semantics to OWL + SHACL (Turtle) |
| `semantic_validator.py` | Validates operations against SHACL constraints |
| `run_demo.py` | Runs the full pipeline with coloured output |
| `outputs/hold_ontology.ttl` | Generated ontology (after running demo) |

## Running Tests

From repo root (with dev dependencies) or this folder:

```bash
pip install -r requirements.txt
pip install pytest pytest-cov
pytest tests/ -v
pytest tests/ --cov=. --cov-report=html
```

From repository root:

```bash
pytest cobol-semantic-validation/tests/ -v
```

## The OntoLLM Pattern

This module implements the **OntoLLM** pattern — the neuro-symbolic fusion of LLMs with formal ontologies. Research in *Expert Systems with Applications* (Feb 2026) shows this pattern achieves **91–93% precision** vs. 63–71% for baseline LLM systems.

Claude Code is the neural half. This module is the symbolic half. Together, they're the complete stack.

## Related

- [Full article on Medium](https://medium.com/@cloudpankaj)
- [Agentic Mesh Blueprint](https://github.com/cloudbadal007/agentic-mesh-blueprint)
- [OntoGuard AI](https://github.com/cloudbadal007/ontoguard-ai)
- [Ontology MCP Self-Healing](https://github.com/cloudbadal007/ontology-mcp-self-healing)

## License

MIT
