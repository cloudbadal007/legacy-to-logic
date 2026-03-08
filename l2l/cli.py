"""
L2L CLI - Legacy to Logic Command Line Interface

Transform legacy database schemas into AI-ready infrastructure.
"""

import asyncio
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table as RichTable

console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="l2l")
def cli():
    """Legacy-to-Logic: Transform legacy schemas into AI-ready infrastructure."""
    pass


@cli.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--dialect", "-d", default="postgres", 
              type=click.Choice(["postgres", "mysql", "oracle", "sqlite"]),
              help="SQL dialect")
def inspect(input_path: str, dialect: str):
    """Inspect a DDL file and show schema structure.
    
    Example:
        l2l inspect samples/sample_legacy_schema.sql --dialect oracle
    """
    from l2l.inspector import SchemaInspector
    
    console.print(f"\n[*] Inspecting [bold]{input_path}[/bold]...\n")
    
    inspector = SchemaInspector(dialect=dialect)
    
    with open(input_path) as f:
        schema = inspector.parse_string(f.read())
    
    console.print(f"Found [green]{schema.table_count}[/green] tables, "
                  f"[green]{schema.column_count}[/green] columns, "
                  f"[green]{schema.foreign_key_count}[/green] foreign keys\n")
    
    for table in schema.tables:
        t = RichTable(title=table.name, show_header=True)
        t.add_column("Column", style="cyan")
        t.add_column("Type")
        t.add_column("PK", justify="center")
        t.add_column("FK → Table", style="yellow")
        
        for col in table.columns:
            t.add_row(
                col.name,
                col.data_type.value,
                "✓" if col.is_primary_key else "",
                col.references_table or ""
            )
        
        console.print(t)
        console.print()


@cli.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--output", "-o", default="output", help="Output directory")
@click.option("--dialect", "-d", default="postgres",
              type=click.Choice(["postgres", "mysql", "oracle", "sqlite"]),
              help="SQL dialect")
def scan(input_path: str, output: str, dialect: str):
    """Scan schema and generate semantic ontology + MCP server.
    
    Example:
        l2l scan samples/sample_legacy_schema.sql --output ./my_output
    """
    asyncio.run(_scan_async(input_path, output, dialect))


async def _scan_async(input_path: str, output: str, dialect: str):
    """Async implementation of scan command."""
    from l2l.inspector import SchemaInspector
    from l2l.mapper import SemanticMapper
    from l2l.ontology import OWLGenerator
    from l2l.mcp import MCPServerBuilder
    
    output_dir = Path(output)
    output_dir.mkdir(exist_ok=True)
    
    # Step 1: Parse schema
    console.print(f"\n[*] Scanning schema...\n")
    inspector = SchemaInspector(dialect=dialect)
    
    with open(input_path) as f:
        schema = inspector.parse_string(f.read())
    
    console.print(f"   Found {schema.table_count} tables, "
                  f"{schema.column_count} columns, "
                  f"{schema.foreign_key_count} foreign keys\n")
    
    # Step 2: Semantic mapping
    console.print("[*] Inferring semantics...\n")
    mapper = SemanticMapper()
    mappings = await mapper.map_schema_with_progress(schema)
    
    for m in mappings[:5]:  # Show first 5
        console.print(f"   {m.original_name:25} → [green]{m.inferred_name}[/green] "
                      f"({m.confidence:.0%})")
    if len(mappings) > 5:
        console.print(f"   ... ({len(mappings) - 5} more mappings)\n")
    
    # Save mappings
    import json
    mappings_file = output_dir / "semantic_mappings.json"
    mappings_file.write_text(json.dumps([m.model_dump() for m in mappings], indent=2))
    console.print(f"   Mappings saved to {mappings_file}\n")
    
    # Step 3: Generate ontology
    console.print("[*] Generating ontology...\n")
    generator = OWLGenerator()
    graph = generator.generate(schema, mappings)
    
    ontology_file = output_dir / "domain.owl"
    generator.save(ontology_file)
    
    stats = generator.get_stats()
    console.print(f"   {stats['classes']} Classes, "
                  f"{stats['data_properties']} DataProperties, "
                  f"{stats['object_properties']} ObjectProperties")
    console.print(f"   Ontology saved to {ontology_file}\n")
    
    # Step 4: Generate MCP server
    console.print("[*] Generating MCP server...\n")
    builder = MCPServerBuilder(ontology_file, mappings_file)
    server_file = builder.generate_server(output_dir / "mcp_server.py")
    
    console.print(f"   Server saved to {server_file}\n")
    
    # Done!
    console.print("[bold green][OK] Your legacy data is now AI-ready![/bold green]\n")
    console.print("To use with Claude Desktop, add to your config:\n")
    console.print(f'''{{
  "mcpServers": {{
    "legacy-data": {{
      "command": "python",
      "args": ["{server_file.absolute()}"]
    }}
  }}
}}
''')


@cli.command()
@click.argument("output_dir", type=click.Path(exists=True))
@click.option("--port", "-p", default=3000, help="Server port")
def serve(output_dir: str, port: int):
    """Start MCP server from generated ontology.
    
    Example:
        l2l serve output/ --port 3000
    """
    output = Path(output_dir)
    server_path = output / "mcp_server.py"
    
    if not server_path.exists():
        console.print("[red]MCP server not found. Run 'l2l scan' first.[/red]")
        raise SystemExit(1)
    
    console.print(f"[green]MCP server ready at {server_path}[/green]\n")
    console.print("Run with:")
    console.print(f"  python {server_path}")


@cli.command()
@click.argument("action")
@click.option("--ontology", "-o", default=None, help="Path to ontology file (optional)")
@click.option("--rules", "-r", default=None, help="Path to custom rules file")
def validate(action: str, ontology: str | None, rules: str | None):
    """Validate an action against OntoGuard policies.
    
    Example:
        l2l validate "Approve payment of $50,000" -o output/domain.owl
    """
    from l2l.guard import OntoGuard

    ontology_path = Path(ontology) if ontology else None
    guard = OntoGuard(
        ontology_path=ontology_path,
        rules_path=Path(rules) if rules else None
    )
    
    explanation = guard.explain(action)
    console.print(explanation)
    
    result = guard.validate(action)
    if not result.allowed:
        raise SystemExit(1)


@cli.command()
@click.argument("ontology_path", type=click.Path(exists=True))
@click.option("--format", "-f", default="json",
              type=click.Choice(["json", "csv", "yaml"]),
              help="Export format")
@click.option("--output", "-o", default=None, help="Output file")
def export(ontology_path: str, format: str, output: str | None):
    """Export ontology mappings in various formats.
    
    Example:
        l2l export output/domain.owl --format csv -o mappings.csv
    """
    import json
    import csv

    ontology_path = Path(ontology_path)
    mappings_path = ontology_path.parent / "semantic_mappings.json"

    if not mappings_path.exists():
        console.print(f"[red]Mappings not found at {mappings_path}[/red]")
        console.print("Run 'l2l scan' first to generate semantic mappings.")
        raise SystemExit(1)

    with open(mappings_path) as f:
        mappings = json.load(f)

    if output:
        output_path = Path(output)
    else:
        ext = {"json": "json", "csv": "csv", "yaml": "yaml"}[format]
        output_path = ontology_path.parent / f"mappings_export.{ext}"

    if format == "json":
        output_path.write_text(json.dumps(mappings, indent=2))

    elif format == "csv":
        fieldnames = ["table_original", "table_inferred", "table_type", "col_original", "col_inferred", "description"]
        rows = []
        for m in mappings:
            cols = m.get("columns", [])
            if not cols:
                rows.append({
                    "table_original": m["original_name"],
                    "table_inferred": m["inferred_name"],
                    "table_type": m.get("entity_type", ""),
                    "col_original": "",
                    "col_inferred": "",
                    "description": m.get("description", ""),
                })
            else:
                for col in cols:
                    rows.append({
                        "table_original": m["original_name"],
                        "table_inferred": m["inferred_name"],
                        "table_type": m.get("entity_type", ""),
                        "col_original": col.get("original_name", col.get("original", "")),
                        "col_inferred": col.get("inferred_name", col.get("inferred", "")),
                        "description": col.get("description", ""),
                    })
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    elif format == "yaml":
        import yaml
        output_path.write_text(yaml.dump({"mappings": mappings}, default_flow_style=False, sort_keys=False))

    console.print(f"[green]Exported {len(mappings)} mappings to {output_path}[/green]")


def main():
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()
