"""
Semantic Mapper Module

Uses Claude to infer business meaning from cryptic legacy schema names.
"""

import asyncio
import json
import hashlib
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from l2l.models import CleanSchema, ColumnMapping, SemanticMapping, Table

console = Console()


SEMANTIC_INFERENCE_PROMPT = """You are analyzing a legacy database schema to infer business meaning.
This schema comes from a government social services system (similar to Cúram/SPM).

Given this table definition:
{table_json}

Common legacy naming patterns:
- TBL_ prefix = table
- SPM_ prefix = Social Program Management
- CD_ prefix = code/status field
- DT_ prefix = date field
- AMT_ prefix = amount/currency field
- FK_ prefix = foreign key
- ID_ prefix = identifier
- NM_ prefix = name field
- NO_ prefix = number (like SSN, phone)
- TX_ prefix = text/description field
- IND_ prefix = indicator/boolean
- PCT_ prefix = percentage
- _HDR suffix = header/parent record
- _DTL suffix = detail/child record
- _MST suffix = master record
- LKP_ prefix = lookup table

Infer the business meaning. Respond ONLY with valid JSON (no markdown):
{{
    "table_name": "HumanReadableTableName",
    "description": "One sentence describing what this table stores",
    "entity_type": "master|transaction|lookup|junction",
    "confidence": 0.85,
    "columns": [
        {{
            "original": "CD_CIT_STAT",
            "inferred": "citizenshipStatus",
            "description": "Citizenship status code for the individual"
        }}
    ]
}}

Rules:
- table_name should be PascalCase (e.g., SocialBenefitEligibility)
- column inferred names should be camelCase (e.g., effectiveFromDate)
- confidence should be 0.0-1.0 based on certainty
- entity_type: master=core entities (Person, Worker), transaction=events (Payment, Eligibility), lookup=reference data (StatusCodes), junction=many-to-many"""


class SemanticMapper:
    """Use LLM to infer business meaning from schema names."""
    
    def __init__(self, api_key: str | None = None, cache_dir: Path | None = None):
        """
        Initialize the semantic mapper.
        
        Args:
            api_key: Anthropic API key (uses ANTHROPIC_API_KEY env var if not provided)
            cache_dir: Directory for caching API responses
        """
        import os
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set. Provide api_key or set environment variable.")
        
        self.cache_dir = cache_dir or Path(".l2l_cache")
        self.cache_dir.mkdir(exist_ok=True)
    
    async def map_schema(self, schema: CleanSchema) -> list[SemanticMapping]:
        """
        Map all tables in schema to business concepts.
        
        Args:
            schema: Parsed database schema
            
        Returns:
            List of semantic mappings for each table
        """
        mappings = []
        uncached_tables = []
        
        # Check cache first
        for table in schema.tables:
            cached = self._get_cached(table)
            if cached:
                mappings.append(cached)
            else:
                uncached_tables.append(table)
        
        # Process uncached tables
        if uncached_tables:
            semaphore = asyncio.Semaphore(5)  # Max 5 concurrent requests
            
            async def map_with_semaphore(table: Table) -> SemanticMapping:
                async with semaphore:
                    mapping = await self.map_table(table)
                    self._save_cache(table, mapping)
                    return mapping
            
            new_mappings = await asyncio.gather(
                *[map_with_semaphore(t) for t in uncached_tables]
            )
            mappings.extend(new_mappings)
        
        return mappings
    
    async def map_schema_with_progress(self, schema: CleanSchema) -> list[SemanticMapping]:
        """Map schema with progress display."""
        mappings = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Mapping tables...", total=len(schema.tables))
            
            for table in schema.tables:
                progress.update(task, description=f"Mapping {table.name}...")
                
                # Check cache
                cached = self._get_cached(table)
                if cached:
                    mappings.append(cached)
                else:
                    mapping = await self.map_table(table)
                    self._save_cache(table, mapping)
                    mappings.append(mapping)
                
                progress.advance(task)
        
        return mappings
    
    async def map_table(self, table: Table) -> SemanticMapping:
        """
        Map a single table to business concept.
        
        Args:
            table: Table to map
            
        Returns:
            Semantic mapping for the table
        """
        from anthropic import AsyncAnthropic
        
        client = AsyncAnthropic(api_key=self.api_key)
        
        # Prepare table JSON
        table_json = table.model_dump_json(indent=2)
        
        try:
            response = await client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1024,
                messages=[{
                    "role": "user",
                    "content": SEMANTIC_INFERENCE_PROMPT.format(table_json=table_json)
                }]
            )
            
            # Parse response
            text = response.content[0].text
            
            # Handle potential markdown formatting
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            
            result = json.loads(text.strip())
            
            return SemanticMapping(
                original_name=table.name,
                inferred_name=result["table_name"],
                description=result["description"],
                confidence=result["confidence"],
                entity_type=result["entity_type"],
                columns=[
                    ColumnMapping(
                        original_name=c["original"],
                        inferred_name=c["inferred"],
                        description=c["description"]
                    )
                    for c in result.get("columns", [])
                ]
            )
        
        except Exception as e:
            # Fallback: Return a basic mapping
            console.print(f"[yellow]Warning: Could not map {table.name}: {e}[/yellow]")
            return SemanticMapping(
                original_name=table.name,
                inferred_name=self._fallback_name(table.name),
                description=f"Legacy table: {table.name}",
                confidence=0.3,
                entity_type="master",
                columns=[
                    ColumnMapping(
                        original_name=c.name,
                        inferred_name=self._fallback_name(c.name, is_column=True),
                        description=f"Column: {c.name}"
                    )
                    for c in table.columns
                ]
            )
    
    def _fallback_name(self, name: str, is_column: bool = False) -> str:
        """Generate fallback name when API fails."""
        # Remove common prefixes
        prefixes = ["TBL_", "SPM_", "LKP_", "CD_", "DT_", "AMT_", "ID_", "NM_", "NO_", "TX_", "IND_", "FK_"]
        clean = name
        for prefix in prefixes:
            if clean.upper().startswith(prefix):
                clean = clean[len(prefix):]
                break
        
        # Convert to camelCase or PascalCase
        parts = clean.lower().split("_")
        if is_column:
            return parts[0] + "".join(p.capitalize() for p in parts[1:])
        else:
            return "".join(p.capitalize() for p in parts)
    
    def _cache_key(self, table: Table) -> str:
        """Generate cache key from table definition."""
        content = table.model_dump_json()
        return hashlib.md5(content.encode()).hexdigest()
    
    def _get_cached(self, table: Table) -> SemanticMapping | None:
        """Check if mapping exists in cache."""
        cache_file = self.cache_dir / f"{self._cache_key(table)}.json"
        if cache_file.exists():
            try:
                return SemanticMapping.model_validate_json(cache_file.read_text())
            except Exception:
                return None
        return None
    
    def _save_cache(self, table: Table, mapping: SemanticMapping):
        """Save mapping to cache."""
        cache_file = self.cache_dir / f"{self._cache_key(table)}.json"
        cache_file.write_text(mapping.model_dump_json(indent=2))


# Convenience export
__all__ = ["SemanticMapper"]
