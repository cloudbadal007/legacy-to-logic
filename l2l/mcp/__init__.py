"""
MCP Server Builder Module

Generates standalone MCP servers from ontology and mappings.
"""

import json
from datetime import datetime
from pathlib import Path


# Template for generated MCP server
SERVER_TEMPLATE = '''#!/usr/bin/env python3
"""
L2L MCP Server - Auto-generated from legacy schema
Generated: {timestamp}
Ontology: {ontology_name}

Usage:
    python {filename}
    
Or add to Claude Desktop config:
    {{
      "mcpServers": {{
        "legacy-data": {{
          "command": "python",
          "args": ["{filepath}"]
        }}
      }}
    }}
"""

import asyncio
import json
import re
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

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
            description="Query legacy data using natural language. The query will be translated using the semantic ontology.",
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
    relevant = find_relevant_entities(question)
    
    response = f"To answer: '{{question}}'\\n\\n"
    response += "I would query these legacy tables:\\n\\n"
    
    for entity in relevant:
        original = entity.get("original_name", "unknown")
        inferred = entity.get("inferred_name", "unknown")
        response += f"**{{inferred}}** ({{original}})\\n"
        response += f"  {{entity.get('description', '')}}\\n\\n"
        
        # Show relevant columns
        if entity.get("columns"):
            response += "  Relevant columns:\\n"
            for col in entity["columns"][:5]:
                response += f"    - {{col['original_name']}} -> {{col['inferred_name']}}\\n"
            response += "\\n"
    
    response += "---\\n"
    response += "Note: Connect a database to execute actual queries."
    
    return [TextContent(type="text", text=response)]


def handle_get_context(entity_name: str):
    """Get context for an entity."""
    entity_lower = entity_name.lower()
    
    for mapping in MAPPINGS:
        if (mapping["original_name"].lower() == entity_lower or 
            mapping["inferred_name"].lower() == entity_lower):
            
            result = f"# {{mapping['inferred_name']}}\\n\\n"
            result += f"**Original name:** `{{mapping['original_name']}}`\\n"
            result += f"**Type:** {{mapping['entity_type']}}\\n"
            result += f"**Description:** {{mapping['description']}}\\n"
            result += f"**Confidence:** {{mapping['confidence']:.0%}}\\n\\n"
            
            if mapping.get("columns"):
                result += "## Columns\\n\\n"
                result += "| Original | Semantic Name | Description |\\n"
                result += "|----------|---------------|-------------|\\n"
                for col in mapping["columns"]:
                    result += f"| `{{col['original_name']}}` | {{col['inferred_name']}} | {{col['description']}} |\\n"
            
            return [TextContent(type="text", text=result)]
    
    # Try partial match
    matches = []
    for mapping in MAPPINGS:
        if entity_lower in mapping["original_name"].lower() or entity_lower in mapping["inferred_name"].lower():
            matches.append(mapping)
    
    if matches:
        result = f"No exact match for '{{entity_name}}'. Did you mean:\\n\\n"
        for m in matches[:5]:
            result += f"- **{{m['inferred_name']}}** (`{{m['original_name']}}`)\\n"
        return [TextContent(type="text", text=result)]
    
    return [TextContent(type="text", text=f"Entity '{{entity_name}}' not found in ontology.")]


def handle_list_entities():
    """List all entities."""
    result = "# Available Entities in Legacy Database\\n\\n"
    
    # Group by entity type
    by_type = {{"master": [], "transaction": [], "lookup": [], "junction": []}}
    for mapping in MAPPINGS:
        entity_type = mapping.get("entity_type", "master")
        if entity_type in by_type:
            by_type[entity_type].append(mapping)
        else:
            by_type["master"].append(mapping)
    
    type_labels = {{
        "master": "Master Data (Core Entities)",
        "transaction": "Transactions (Events)",
        "lookup": "Lookup Tables (Reference Data)",
        "junction": "Junction Tables (Relationships)"
    }}
    
    for entity_type, label in type_labels.items():
        entities = by_type[entity_type]
        if entities:
            result += f"## {{label}}\\n\\n"
            for m in entities:
                result += f"- **{{m['inferred_name']}}** (`{{m['original_name']}}`)\\n"
                result += f"  {{m['description']}}\\n\\n"
    
    return [TextContent(type="text", text=result)]


def handle_validate(action: str):
    """Validate action against rules."""
    warnings = []
    errors = []
    
    action_lower = action.lower()
    
    # Check for dangerous patterns
    if any(word in action_lower for word in ["delete", "drop", "truncate", "remove all"]):
        errors.append({{
            "rule": "DATA-001",
            "message": "Destructive operations require supervisor approval",
            "severity": "critical"
        }})
    
    # Check for large amounts
    amounts = re.findall(r'\\$?([\\d,]+)(?:\\.\\d{{2}})?', action)
    for amt_str in amounts:
        try:
            amount = int(amt_str.replace(",", ""))
            if amount > 10000:
                errors.append({{
                    "rule": "FIN-001",
                    "message": f"Amount ${{amount:,}} exceeds single-approval threshold ($10,000)",
                    "severity": "error"
                }})
        except ValueError:
            pass
    
    # Check for bulk operations
    if any(word in action_lower for word in ["all", "bulk", "batch", "every"]):
        warnings.append({{
            "rule": "FIN-002",
            "message": "Bulk operations require confirmation",
            "severity": "warning"
        }})
    
    # Check for PII access
    pii_fields = ["ssn", "social security", "tax id", "date of birth"]
    if any(field in action_lower for field in pii_fields):
        warnings.append({{
            "rule": "PII-001",
            "message": "PII access must be logged",
            "severity": "warning"
        }})
    
    # Build response
    if errors:
        result = "[X] **ACTION BLOCKED**\\n\\n"
        result += "The following policy violations were detected:\\n\\n"
        for e in errors:
            result += f"- **[{{e['rule']}}]** {{e['message']}}\\n"
        if warnings:
            result += "\\nAdditional warnings:\\n\\n"
            for w in warnings:
                result += f"- **[{{w['rule']}}]** {{w['message']}}\\n"
    elif warnings:
        result = "[!] **ACTION ALLOWED WITH WARNINGS**\\n\\n"
        for w in warnings:
            result += f"- **[{{w['rule']}}]** {{w['message']}}\\n"
    else:
        result = "[OK] **ACTION VALIDATED**\\n\\nNo policy violations detected."
    
    return [TextContent(type="text", text=result)]


def find_relevant_entities(question: str):
    """Find entities relevant to the question."""
    question_lower = question.lower()
    relevant = []
    
    for mapping in MAPPINGS:
        keywords = [
            mapping["original_name"].lower(),
            mapping["inferred_name"].lower(),
            mapping.get("description", "").lower(),
        ]
        keywords.extend([c["inferred_name"].lower() for c in mapping.get("columns", [])])
        
        if any(kw in question_lower for kw in keywords):
            relevant.append(mapping)
    
    # If nothing matched, return transaction entities
    if not relevant:
        relevant = [m for m in MAPPINGS if m.get("entity_type") == "transaction"][:3]
    
    return relevant[:5]


async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream, 
            write_stream, 
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
'''


class MCPServerBuilder:
    """Generate MCP server from ontology and mappings."""
    
    def __init__(self, ontology_path: Path, mappings_path: Path):
        """
        Initialize the MCP server builder.
        
        Args:
            ontology_path: Path to OWL ontology file
            mappings_path: Path to semantic mappings JSON
        """
        self.ontology_path = Path(ontology_path)
        self.mappings_path = Path(mappings_path)
        
        # Load mappings
        with open(mappings_path) as f:
            self.mappings = json.load(f)
    
    def generate_server(self, output_path: Path | str) -> Path:
        """
        Generate standalone MCP server file.
        
        Args:
            output_path: Path for the generated server file
            
        Returns:
            Path to the generated server file
        """
        output_path = Path(output_path)
        
        # Format the template (escape backslashes for Windows paths in docstring)
        filepath_str = str(output_path.absolute()).replace("\\", "\\\\")
        server_code = SERVER_TEMPLATE.format(
            timestamp=datetime.now().isoformat(),
            ontology_name=self.ontology_path.name,
            filename=output_path.name,
            filepath=filepath_str,
            mappings_json=json.dumps(self.mappings, indent=2)
        )
        
        # Write file (utf-8 for cross-platform unicode)
        output_path.write_text(server_code, encoding="utf-8")
        
        # Make executable
        output_path.chmod(0o755)
        
        return output_path


# Convenience export
__all__ = ["MCPServerBuilder"]
