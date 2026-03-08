# Legacy-to-Logic Architecture

## Overview

L2L transforms legacy database schemas into AI-ready infrastructure by:
1. Parsing DDL to extract schema structure
2. Using LLMs to infer semantic meaning
3. Generating formal OWL ontologies
4. Creating MCP servers for agent access
5. Enforcing policies via OntoGuard

## Data Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                           INPUT                                      │
│  DDL File (.sql)  OR  Database Connection String                     │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SCHEMA INSPECTOR                                  │
│  • Parse DDL using SQLGlot                                          │
│  • Extract tables, columns, types                                   │
│  • Identify primary/foreign keys                                    │
│  • Output: CleanSchema (Pydantic model)                             │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SEMANTIC MAPPER                                   │
│  • Send table definitions to Claude                                 │
│  • Infer business meaning from cryptic names                        │
│  • Cache results to avoid redundant API calls                       │
│  • Output: List[SemanticMapping]                                    │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    OWL GENERATOR                                     │
│  • Convert mappings to OWL ontology                                 │
│  • Classes for tables                                               │
│  • DataProperties for columns                                       │
│  • ObjectProperties for relationships                               │
│  • Output: RDF/XML ontology file                                    │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    MCP SERVER BUILDER                                │
│  • Generate standalone Python server                                │
│  • Embed ontology and mappings                                      │
│  • Expose tools: query_data, get_context, validate_action           │
│  • Output: mcp_server.py (executable)                               │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         OUTPUT                                       │
│  • output/domain.owl        - Formal ontology                       │
│  • output/mappings.json     - Semantic mappings                     │
│  • output/mcp_server.py     - Ready-to-use MCP server               │
└─────────────────────────────────────────────────────────────────────┘
```

## Module Structure

```
l2l/
├── __init__.py          # Package exports
├── models.py            # Pydantic data models
├── cli.py               # Click CLI commands
├── inspector/
│   └── __init__.py      # SchemaInspector class
├── mapper/
│   └── __init__.py      # SemanticMapper class
├── ontology/
│   └── __init__.py      # OWLGenerator class
├── mcp/
│   └── __init__.py      # MCPServerBuilder class
└── guard/
    └── __init__.py      # OntoGuard class
```

## Key Data Models

### CleanSchema
```python
class CleanSchema(BaseModel):
    dialect: str
    tables: list[Table]
```

### SemanticMapping
```python
class SemanticMapping(BaseModel):
    original_name: str      # TBL_ELIG_001X
    inferred_name: str      # SocialBenefitEligibility
    description: str        # Stores eligibility determinations
    confidence: float       # 0.89
    entity_type: str        # "transaction"
    columns: list[ColumnMapping]
```

### ValidationResult
```python
class ValidationResult(BaseModel):
    allowed: bool
    action: str
    violations: list[PolicyViolation]
    warnings: list[PolicyViolation]
```

## MCP Tools

The generated MCP server exposes these tools:

| Tool | Purpose |
|------|---------|
| `query_data` | Translate natural language to SQL using ontology |
| `get_context` | Explain business meaning of any table/column |
| `list_entities` | Show all available entities grouped by type |
| `validate_action` | Check action against OntoGuard policies |

## OntoGuard Policy Engine

Policies are defined in YAML:

```yaml
policies:
  - id: FIN-001
    name: Large Payment Threshold
    triggers:
      keywords: [payment, approve, amount]
    conditions:
      - type: amount_threshold
        threshold: 10000
    severity: error
    action_required: escalate_to_supervisor
```

Severity levels:
- `warning` - Logged but allowed
- `error` - Blocked, requires approval
- `critical` - Blocked, requires supervisor + audit

## Performance Considerations

### Caching
- Semantic mappings are cached by table content hash
- Cache lives in `.l2l_cache/` directory
- Avoids redundant API calls on re-runs

### Batching
- API calls limited to 5 concurrent requests
- Prevents rate limiting issues

### Generated Server
- Mappings embedded in server (no runtime DB needed)
- Server is standalone (no L2L dependency)
- Can be deployed independently

## Security Model

1. **OntoGuard** validates all agent actions before execution
2. **Ontology context** ensures agents understand data semantics
3. **Audit logging** tracks all validation decisions
4. **Policy escalation** routes sensitive actions to humans

## Extension Points

### Custom Rules
Add rules to `rules/custom_policies.yaml`

### Additional Dialects
Extend `TYPE_MAPPING` in inspector module

### Custom MCP Tools
Modify `SERVER_TEMPLATE` in mcp module

### Alternative LLMs
Swap `AsyncAnthropic` for other providers in mapper module
