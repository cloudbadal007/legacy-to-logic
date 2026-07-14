# Legacy-to-Logic (L2L)

**Transform legacy databases into AI-ready infrastructure in 60 seconds.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![GitHub stars](https://img.shields.io/github/stars/cloudbadal007/legacy-to-logic?style=social)](https://github.com/cloudbadal007/legacy-to-logic)

---

## Get Involved

| Action | Link |
|--------|------|
| **Star** | [Star this repo](https://github.com/cloudbadal007/legacy-to-logic) — Help others discover L2L |
| **Ask a Question** | [Open a Discussion](https://github.com/cloudbadal007/legacy-to-logic/discussions) or [Create an Issue](https://github.com/cloudbadal007/legacy-to-logic/issues/new/choose) |
| **Report a Bug** | [Create a Bug Report](https://github.com/cloudbadal007/legacy-to-logic/issues/new?template=bug_report.md) |
| **Suggest a Feature** | [Request a Feature](https://github.com/cloudbadal007/legacy-to-logic/issues/new?template=feature_request.md) |
| **Contribute** | [See CONTRIBUTING.md](CONTRIBUTING.md) — Code, docs, or feedback welcome |
| **Sponsor** | [Support the project](SPONSOR.md) — Keep L2L free and maintained |

---

## The Problem

Billions of rows of mission-critical data are trapped in legacy databases (Oracle, DB2, Postgres) used by governments and enterprises. These systems have:

- Cryptic table names (`TBL_ELIG_001X`, `TBL_STAT_V6`)
- No documentation
- Complex business rules embedded in stored procedures
- No way for modern AI agents to understand them

Building custom integrations takes weeks. AI agents without context make "contextually insane" decisions.

## The Solution

L2L is a CLI tool that:

1. **Scans** your legacy schema (DDL or live connection)
2. **Infers** business meaning using LLMs
3. **Generates** a formal OWL ontology
4. **Spins up** an MCP server that any AI agent can query
5. **Validates** every action against your business rules (OntoGuard)

```bash
# Point at your legacy schema
l2l scan schema.sql

# Your data is now AI-ready
# MCP server running at localhost:3000
# Ontology exported to output/domain.owl
```

## Why This Matters in 2026

| Challenge | L2L Solution |
|-----------|--------------|
| 46% of orgs struggle with AI integration | Auto-generate MCP servers |
| AI agents make "contextually insane" decisions | Ontology-grounded validation |
| Weeks of "glue code" development | 60-second schema-to-server |
| No governance over agent actions | OntoGuard policy enforcement |

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Legacy Schema  │────▶│ Schema Inspector│────▶│  Clean Schema   │
│  (DDL/SQL)      │     │                 │     │  (JSON)         │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                                                         ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   MCP Server    │◀────│  OWL Generator  │◀────│ Semantic Mapper │
│  (Ready to use) │     │                 │     │  (LLM-powered)  │
└────────┬────────┘     └─────────────────┘     └─────────────────┘
         │
         ▼
┌─────────────────┐
│   OntoGuard     │  ◀── Validates every agent action
│  (Policy Layer) │      against business rules
└─────────────────┘
```

## COBOL Semantic Validation

Companion code for [Anthropic Can Read Your COBOL. IBM Lost $31 Billion. I Built the Layer That Preserves the Meaning.](https://medium.com/@cloudpankaj)

Claude Code can translate COBOL syntax. This module checks that modernised code still matches the original **business semantics** using OWL ontologies and SHACL constraints (status codes like `"OH"` disambiguated by paragraph, portable rules for agents).

```bash
cd cobol-semantic-validation
pip install -r requirements.txt
python run_demo.py
```

See [cobol-semantic-validation/README.md](cobol-semantic-validation/README.md) for full documentation and tests.

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/legacy-to-logic.git
cd legacy-to-logic

# Install dependencies
pip install -e .

# Set your API key
export ANTHROPIC_API_KEY=your_key_here
```

### Basic Usage

```bash
# Scan a DDL file
l2l scan samples/sample_legacy_schema.sql

# Scan with custom output directory
l2l scan schema.sql --output ./my_ontology

# Generate MCP server only (if ontology exists)
l2l serve output/domain.owl --port 3000

# Validate a query against OntoGuard rules
l2l validate "Approve payment of $50,000 for case 12345"
```

### Example Output

```
$ l2l scan samples/sample_legacy_schema.sql

🔍 Scanning schema...
   Found 47 tables, 312 columns, 23 foreign keys

🧠 Inferring semantics...
   TBL_ELIG_001X    → SocialBenefitEligibility
   CD_CIT_STAT      → CitizenshipStatus
   TBL_CASE_HDR     → CaseHeader
   ... (44 more mappings)

📐 Generating ontology...
   Created 47 Classes, 23 ObjectProperties, 289 DataProperties
   Exported to: output/domain.owl

🚀 Starting MCP server...
   Server running at: http://localhost:3000
   
   Available tools:
   - query_data: Natural language queries against legacy DB
   - get_context: Explain any table or column
   - validate_action: Check action against business rules

✅ Your legacy data is now AI-ready!
```

## Components

### 1. Schema Inspector (`l2l/inspector/`)
Parses DDL files or connects to live databases to extract structure.

### 2. Semantic Mapper (`l2l/mapper/`)
Uses Claude to infer business meaning from cryptic legacy names.

### 3. OWL Generator (`l2l/ontology/`)
Creates formal ontology using RDFLib for reasoning and validation.

### 4. MCP Server Builder (`l2l/mcp/`)
Generates production-ready MCP servers compatible with any agent.

### 5. OntoGuard (`l2l/guard/`)
Policy enforcement layer that validates agent actions against rules.

## Configuration

Create `l2l.yaml` in your project root:

```yaml
# LLM Configuration
llm:
  provider: anthropic  # or openai, local
  model: claude-sonnet-4-20250514
  
# Schema Inspector
inspector:
  dialect: postgres  # oracle, db2, mysql, sqlite
  
# Semantic Mapper
mapper:
  confidence_threshold: 0.7
  include_descriptions: true
  
# MCP Server
mcp:
  port: 3000
  enable_caching: true
  
# OntoGuard
guard:
  strict_mode: true
  log_violations: true
  rules_path: ./rules/
```

## OntoGuard: The Safety Layer

Unlike other schema-to-AI tools, L2L includes OntoGuard — an ontology-based firewall that prevents "contextually insane" agent actions.

```python
# Example: Agent attempts to approve large payment
action = "Approve payment of $50,000 for case 12345"

result = ontoguard.validate(action)
# {
#   "allowed": false,
#   "reason": "Payment exceeds single-approval threshold ($10,000)",
#   "rule": "POLICY-FIN-003",
#   "required_action": "Escalate to supervisor approval"
# }
```

## Use Cases

### Government Legacy Modernization
Point L2L at a legacy welfare-eligibility database and make it queryable by caseworker AI assistants.

### Enterprise Data Democratization
Let business analysts query decades-old Oracle databases using natural language.

### AI Agent Development
Build agents that understand your domain without weeks of custom integration.

### Compliance & Audit
Every query and action is logged with ontology context for full traceability.

## Roadmap

- [x] DDL parsing (Postgres, MySQL)
- [x] Semantic mapping via Claude
- [x] OWL ontology generation
- [x] Basic MCP server generation
- [ ] Oracle/DB2 dialect support
- [ ] Live database connection
- [ ] OntoGuard rule editor UI
- [ ] Multi-agent orchestration
- [ ] Schema drift detection

## Contributing

**Star • Ask • Report • Suggest • Contribute**

We welcome all forms of contribution:
- **Star** the repo to help others find L2L
- **Ask questions** via [Discussions](https://github.com/cloudbadal007/legacy-to-logic/discussions) or [Issues](https://github.com/cloudbadal007/legacy-to-logic/issues/new/choose)
- **Report bugs** or **suggest features** via [Issues](https://github.com/cloudbadal007/legacy-to-logic/issues)
- **Contribute code** — See [CONTRIBUTING.md](CONTRIBUTING.md)

## Support & Community

- **Questions?** → [SUPPORT.md](SUPPORT.md) | [Discussions](https://github.com/cloudbadal007/legacy-to-logic/discussions)
- **Sponsor** → [SPONSOR.md](SPONSOR.md)
- **Security** → [SECURITY.md](SECURITY.md)
- **Code of Conduct** → [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## License

MIT License - see [LICENSE](LICENSE) for details.

## Author

**Pankaj Kumar** — Enterprise AI Architect

- LinkedIn: [pankaj-kumar](https://linkedin.com/in/pankaj-kumar-551b52a)
- Medium: [@cloudpankaj](https://medium.com/@cloudpankaj)

---

*Making legacy data AI-ready — with guardrails built in.*
