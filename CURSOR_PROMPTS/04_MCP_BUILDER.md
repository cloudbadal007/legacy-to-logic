# Phase 4: MCP Server Builder

## Objective
Generate a production-ready MCP (Model Context Protocol) server that any AI agent can use to query the legacy database.

## Prerequisites
- Phase 1-3 complete
- `domain.owl` ontology file generated
- `semantic_mappings.json` available

## What to Build

Create `l2l/mcp/server_builder.py` that generates a standalone MCP server:

```python
class MCPServerBuilder:
    """Generate MCP server from ontology and schema."""
    
    def __init__(self, ontology_path: Path, mappings_path: Path):
        """Initialize with ontology and mappings."""
        pass
    
    def generate_server(self, output_path: Path):
        """Generate standalone MCP server Python file."""
        pass
```

## MCP Basics

MCP servers expose:
- **Tools**: Functions the agent can call
- **Resources**: Data the agent can read
- **Prompts**: Pre-defined prompt templates

For L2L, we'll create these tools:
1. `query_data` - Natural language to SQL queries
2. `get_context` - Explain any table or column
3. `list_entities` - Show available entities
4. `validate_action` - Check against OntoGuard rules

## Implementation Steps

### Step 1: Install MCP SDK

```bash
pip install mcp
```

### Step 2: Create the server template

The builder generates a standalone Python file:

```python
SERVER_TEMPLATE = '''#!/usr/bin/env python3
"""
L2L MCP Server - Auto-generated from legacy schema
Generated: {timestamp}
Ontology: {ontology_name}
"""

import asyncio
import json
from pathlib import Path
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

# Embedded ontology data
ONTOLOGY_DATA = {ontology_json}

# Embedded semantic mappings
MAPPINGS = {mappings_json}

# Create MCP server
server = Server("l2l-legacy-server")

@server.list_tools()
async def list_tools():
    """List available tools."""
    return [
        Tool(
            name="query_data",
            description="Query legacy data using natural language. The query will be translated to SQL using the semantic ontology.",
            inputSchema={{
                "type": "object",
                "properties": {{
                    "question": {{
                        "type": "string",
                        "description": "Natural language question about the data"
                    }}
                }},
                "required": ["question"]
            }}
        ),
        Tool(
            name="get_context",
            description="Get the business meaning and context for a table or column in the legacy database.",
            inputSchema={{
                "type": "object",
                "properties": {{
                    "entity_name": {{
                        "type": "string",
                        "description": "Original or inferred name of table/column"
                    }}
                }},
                "required": ["entity_name"]
            }}
        ),
        Tool(
            name="list_entities",
            description="List all available entities (tables) in the legacy database with their business meanings.",
            inputSchema={{
                "type": "object",
                "properties": {{}},
                "required": []
            }}
        ),
        Tool(
            name="validate_action",
            description="Validate a proposed action against business rules before execution.",
            inputSchema={{
                "type": "object",
                "properties": {{
                    "action": {{
                        "type": "string",
                        "description": "Description of the action to validate"
                    }}
                }},
                "required": ["action"]
            }}
        )
    ]

@server.call_tool()
async def call_tool(name: str, arguments: dict):
    """Handle tool calls."""
    
    if name == "query_data":
        return await handle_query(arguments["question"])
    
    elif name == "get_context":
        return handle_get_context(arguments["entity_name"])
    
    elif name == "list_entities":
        return handle_list_entities()
    
    elif name == "validate_action":
        return handle_validate(arguments["action"])
    
    else:
        return [TextContent(type="text", text=f"Unknown tool: {{name}}")]

async def handle_query(question: str):
    """Translate NL question to SQL and explain the mapping."""
    # Find relevant entities
    relevant = find_relevant_entities(question)
    
    # Build response explaining the mapping
    response = f"To answer: '{{question}}'\\n\\n"
    response += "I would query these legacy tables:\\n"
    
    for entity in relevant:
        original = entity.get("original_name", "unknown")
        inferred = entity.get("inferred_name", "unknown")
        response += f"  - {{original}} ({{inferred}}): {{entity.get('description', '')}}\\n"
    
    # Note: Actual SQL generation would require database connection
    response += "\\nNote: Connect a database to execute actual queries."
    
    return [TextContent(type="text", text=response)]

def handle_get_context(entity_name: str):
    """Get context for an entity."""
    # Search in mappings
    entity_lower = entity_name.lower()
    
    for mapping in MAPPINGS:
        if (mapping["original_name"].lower() == entity_lower or 
            mapping["inferred_name"].lower() == entity_lower):
            
            result = f"Entity: {{mapping['inferred_name']}}\\n"
            result += f"Original name: {{mapping['original_name']}}\\n"
            result += f"Type: {{mapping['entity_type']}}\\n"
            result += f"Description: {{mapping['description']}}\\n"
            result += f"Confidence: {{mapping['confidence']:.0%}}\\n\\n"
            result += "Columns:\\n"
            
            for col in mapping.get("columns", []):
                result += f"  - {{col['original']}} → {{col['inferred']}}: {{col['description']}}\\n"
            
            return [TextContent(type="text", text=result)]
    
    return [TextContent(type="text", text=f"Entity '{{entity_name}}' not found in ontology.")]

def handle_list_entities():
    """List all entities."""
    result = "Available entities in legacy database:\\n\\n"
    
    for mapping in MAPPINGS:
        result += f"• {{mapping['inferred_name']}} ({{mapping['original_name']}})\\n"
        result += f"  Type: {{mapping['entity_type']}} | {{mapping['description']}}\\n\\n"
    
    return [TextContent(type="text", text=result)]

def handle_validate(action: str):
    """Validate action against rules."""
    # Basic validation - full implementation in OntoGuard
    warnings = []
    
    # Check for dangerous patterns
    action_lower = action.lower()
    
    if "delete" in action_lower:
        warnings.append("DELETE operations require supervisor approval")
    
    if any(word in action_lower for word in ["$", "amount", "payment"]):
        # Check for large amounts
        import re
        amounts = re.findall(r'\\$?([\\d,]+)', action)
        for amt in amounts:
            value = int(amt.replace(",", ""))
            if value > 10000:
                warnings.append(f"Amount ${{value:,}} exceeds single-approval threshold ($10,000)")
    
    if warnings:
        result = "⚠️ Validation warnings:\\n\\n"
        for w in warnings:
            result += f"  • {{w}}\\n"
        result += "\\nAction requires additional approval before execution."
    else:
        result = "✅ Action validated. No policy violations detected."
    
    return [TextContent(type="text", text=result)]

def find_relevant_entities(question: str):
    """Find entities relevant to the question."""
    question_lower = question.lower()
    relevant = []
    
    for mapping in MAPPINGS:
        # Check if any keywords match
        keywords = [
            mapping["original_name"].lower(),
            mapping["inferred_name"].lower(),
            *[c["inferred"].lower() for c in mapping.get("columns", [])]
        ]
        
        if any(kw in question_lower for kw in keywords):
            relevant.append(mapping)
    
    # If nothing matched, return all transaction entities
    if not relevant:
        relevant = [m for m in MAPPINGS if m["entity_type"] == "transaction"][:5]
    
    return relevant[:5]  # Limit to 5

async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
'''
```

### Step 3: Implement the builder

```python
import json
from datetime import datetime
from pathlib import Path

class MCPServerBuilder:
    def __init__(self, ontology_path: Path, mappings_path: Path):
        self.ontology_path = ontology_path
        self.mappings_path = mappings_path
        
        # Load mappings
        with open(mappings_path) as f:
            self.mappings = json.load(f)
        
        # Load ontology (simplified - just for embedding)
        self.ontology_data = self._parse_ontology()
    
    def _parse_ontology(self) -> dict:
        """Parse OWL into simplified dict for embedding."""
        from rdflib import Graph, RDF, RDFS, OWL
        
        g = Graph()
        g.parse(self.ontology_path)
        
        # Extract basic structure
        classes = []
        for s, p, o in g.triples((None, RDF.type, OWL.Class)):
            label = g.value(s, RDFS.label)
            comment = g.value(s, RDFS.comment)
            classes.append({
                "uri": str(s),
                "label": str(label) if label else "",
                "description": str(comment) if comment else ""
            })
        
        return {"classes": classes}
    
    def generate_server(self, output_path: Path):
        """Generate the MCP server file."""
        
        # Format the template
        server_code = SERVER_TEMPLATE.format(
            timestamp=datetime.now().isoformat(),
            ontology_name=self.ontology_path.name,
            ontology_json=json.dumps(self.ontology_data, indent=2),
            mappings_json=json.dumps(self.mappings, indent=2)
        )
        
        # Write file
        output_path.write_text(server_code)
        
        # Make executable
        output_path.chmod(0o755)
        
        return output_path
```

### Step 4: Add serve command to CLI

```python
@cli.command()
@click.argument("output_dir", type=click.Path(exists=True))
@click.option("--port", default=3000, help="Server port")
def serve(output_dir: str, port: int):
    """Start MCP server from generated ontology."""
    from l2l.mcp import MCPServerBuilder
    
    output = Path(output_dir)
    ontology_path = output / "domain.owl"
    mappings_path = output / "semantic_mappings.json"
    server_path = output / "mcp_server.py"
    
    if not ontology_path.exists():
        console.print("[red]Ontology not found. Run 'l2l scan' first.[/red]")
        return
    
    # Generate server if not exists
    if not server_path.exists():
        console.print("Generating MCP server...")
        builder = MCPServerBuilder(ontology_path, mappings_path)
        builder.generate_server(server_path)
    
    console.print(f"[green]MCP server ready at {server_path}[/green]")
    console.print(f"\nTo use with Claude Desktop, add to config:")
    console.print(f'''
{{
  "mcpServers": {{
    "legacy-data": {{
      "command": "python",
      "args": ["{server_path.absolute()}"]
    }}
  }}
}}
''')
```

## Testing the MCP Server

### Manual test:

```bash
# Generate server
l2l scan samples/sample_legacy_schema.sql
l2l serve output/

# Test with MCP inspector
npx @anthropic-ai/mcp-inspector python output/mcp_server.py
```

### Automated test:

```python
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

@pytest.mark.asyncio
async def test_mcp_server_tools():
    server_params = StdioServerParameters(
        command="python",
        args=["output/mcp_server.py"]
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # List tools
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]
            
            assert "query_data" in tool_names
            assert "get_context" in tool_names
            assert "list_entities" in tool_names
            assert "validate_action" in tool_names
```

## Expected Output

```
$ l2l serve output/

Generating MCP server...
✅ MCP server ready at output/mcp_server.py

To use with Claude Desktop, add to config:
{
  "mcpServers": {
    "legacy-data": {
      "command": "python",
      "args": ["/path/to/output/mcp_server.py"]
    }
  }
}
```

## Integration with Claude Desktop

Once configured, users can:

```
User: What tables store eligibility information?

Claude: [uses list_entities tool]
The legacy database has these entities related to eligibility:
• SocialBenefitEligibility (TBL_ELIG_001X) - Stores eligibility determinations
• EligibilityRule (TBL_ELIG_RULE) - Business rules for eligibility
...

User: Tell me about TBL_ELIG_001X

Claude: [uses get_context tool]
Entity: SocialBenefitEligibility
Original name: TBL_ELIG_001X
Type: transaction
Description: Stores eligibility determinations for social benefit programs

Columns:
  - ID_ELIG → eligibilityId: Primary key
  - CD_CIT_STAT → citizenshipStatus: Citizenship status code
  - DT_EFF_FROM → effectiveFrom: Date eligibility begins
  - AMT_BENEFIT → benefitAmount: Monthly benefit amount
```

## Completion Criteria

- [ ] `MCPServerBuilder` class created
- [ ] Server template includes all 4 tools
- [ ] Generated server is standalone (no L2L dependency)
- [ ] `l2l serve` command works
- [ ] Server can be tested with MCP inspector
- [ ] Configuration output for Claude Desktop

## Next Phase

Once this works, proceed to `CURSOR_PROMPTS/05_ONTOGUARD_INTEGRATION.md`
