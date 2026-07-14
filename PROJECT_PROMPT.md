# Legacy-to-Logic (L2L) - Consolidated Project Prompt

> **Purpose:** This document extracts and consolidates all prompts from `.cursorrules` and `CURSOR_PROMPTS/` to help create and complete the project from the current location.

---

## Executive Summary

**Legacy-to-Logic (L2L)** is a Python CLI tool that transforms legacy database schemas into AI-ready infrastructure. It generates semantic ontologies and MCP (Model Context Protocol) servers from cryptic legacy schemas.

### Core Architecture

```
DDL/SQL Input → Schema Inspector → Semantic Mapper → OWL Generator → MCP Server
                                                            ↓
                                                      OntoGuard (Policy Layer)
```

---

## Tech Stack (MUST USE)

| Component | Technology |
|-----------|------------|
| Language | Python 3.11+ (type hints required) |
| CLI | Click (not argparse) |
| Output | Rich (no print()) |
| SQL Parsing | SQLGlot (NOT raw regex) |
| Ontology | RDFLib |
| MCP | MCP SDK |
| LLM | Anthropic SDK (Claude) |
| Validation | Pydantic |

---

## Build Order

1. `l2l/models.py` - Pydantic models
2. `l2l/inspector/` - Schema parsing
3. `l2l/mapper/` - Semantic inference
4. `l2l/ontology/` - OWL generation
5. `l2l/mcp/` - MCP server
6. `l2l/guard/` - OntoGuard
7. `l2l/cli.py` - Wire it all together

---

## CLI Commands

```bash
# Main scan - full pipeline
l2l scan <input_path> [--output DIR] [--dialect postgres|mysql|oracle]

# Inspect schema only (no API calls)
l2l inspect <input_path>

# Serve generated MCP server
l2l serve <output_dir> [--port 3000]

# Validate action against policies
l2l validate "<action_text>" [--ontology PATH] [--rules PATH]

# Export mappings
l2l export <ontology_path> --format json|csv|yaml [--output FILE]
```

---

## Module Specifications

### 1. Schema Inspector (`l2l/inspector/`)

**Input:** DDL file (Postgres, MySQL, Oracle)  
**Output:** `CleanSchema` (tables, columns, FKs)

- Use SQLGlot for parsing (never regex)
- Extract: tables, columns, data types, constraints, foreign keys
- Support inline and ALTER TABLE foreign keys
- Type mapping: NUMBER→integer/decimal, VARCHAR2→string, etc.

### 2. Semantic Mapper (`l2l/mapper/`)

**Input:** CleanSchema  
**Output:** List[SemanticMapping]

- Call Claude to infer business meaning
- Cache in `.l2l_cache/` by table content hash
- Batch: max 5 concurrent API calls
- Progress display with Rich
- Fallback mapping when API fails

### 3. OWL Generator (`l2l/ontology/`)

**Input:** CleanSchema + SemanticMapping list  
**Output:** domain.owl (RDF/XML)

- Classes = tables
- DataProperties = columns (non-FK)
- ObjectProperties = foreign keys
- Preserve original names as annotations
- Validate: all classes/props have domain+range

### 4. MCP Server Builder (`l2l/mcp/`)

**Input:** domain.owl + semantic_mappings.json  
**Output:** mcp_server.py (standalone)

**Tools:**
- `query_data` - NL to SQL using ontology
- `get_context` - Explain table/column meaning
- `list_entities` - List all entities by type
- `validate_action` - OntoGuard policy check

### 5. OntoGuard (`l2l/guard/`)

**Input:** Action string + optional ontology + rules  
**Output:** ValidationResult (allowed/blocked + violations)

**Default Policies:**
- FIN-001: Large payment threshold ($10k)
- FIN-002: Bulk operation warning
- DATA-001: Delete operation block
- PII-001: PII access logging
- AUTH-001: Cross-boundary access

---

## Pydantic Models

```python
# Core
ColumnType, Column, Table, CleanSchema
ColumnMapping, SemanticMapping, DomainOntology

# OntoGuard
PolicyViolation, ValidationResult
```

---

## LLM Prompt (Semantic Inference)

```
You are analyzing a legacy database schema to infer business meaning.
Schema from a government social services / welfare-eligibility system.

Given: {table_json}

Naming patterns: TBL_, CD_, DT_, AMT_, FK_, ID_, NM_, _HDR, _DTL

Respond ONLY with valid JSON:
{
  "table_name": "PascalCase",
  "description": "...",
  "entity_type": "master|transaction|lookup|junction",
  "confidence": 0.0-1.0,
  "columns": [{"original": "...", "inferred": "camelCase", "description": "..."}]
}
```

---

## Code Standards

- Black formatting (100 chars)
- Type hints on ALL functions
- Google-style docstrings
- Custom exceptions in `l2l/exceptions.py`
- Async for LLM/MCP, sync wrappers for CLI

---

## Testing

- Unit tests per module
- Mock LLM calls (no API in tests)
- Integration: DDL → Ontology → MCP
- Sample schemas in `samples/`

---

## Completion Checklist

| Phase | Status | Notes |
|-------|--------|-------|
| Models | ✅ | Complete |
| Inspector | ✅ | SQLGlot, FKs |
| Mapper | ✅ | Claude, cache |
| Ontology | ✅ | OWL classes/props |
| MCP Builder | ✅ | 4 tools |
| OntoGuard | ✅ | Default policies |
| CLI | ✅ | All commands |
| Export | ⚠️ | Implement |
| Tests | ⚠️ | Add mapper/ontology |

---

## Quick Start (from current location)

```bash
# 1. Install
pip install -e .

# 2. Set API key (for scan)
set ANTHROPIC_API_KEY=your_key

# 3. Inspect (no API)
l2l inspect samples/sample_legacy_schema.sql --dialect oracle

# 4. Full scan (requires API key)
l2l scan samples/sample_legacy_schema.sql --output output --dialect oracle

# 5. Validate action
l2l validate "Approve payment of $50,000" -o output/domain.owl

# 6. Run tests
pytest tests/ -v
```

---

## File Reference

| File | Purpose |
|------|---------|
| `.cursorrules` | Main project rules |
| `CURSOR_PROMPTS/01_SCHEMA_INSPECTOR.md` | Phase 1 details |
| `CURSOR_PROMPTS/02_SEMANTIC_MAPPER.md` | Phase 2 details |
| `CURSOR_PROMPTS/03_OWL_GENERATOR.md` | Phase 3 details |
| `CURSOR_PROMPTS/04_MCP_BUILDER.md` | Phase 4 details |
| `CURSOR_PROMPTS/05_ONTOGUARD_INTEGRATION.md` | Phase 5 details |
| `docs/ARCHITECTURE.md` | Architecture overview |
