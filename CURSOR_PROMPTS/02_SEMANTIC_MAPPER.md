# Phase 2: Semantic Mapper

## Objective
Build the semantic mapping module that uses Claude to infer business meaning from cryptic legacy names.

## Prerequisites
- Phase 1 (Schema Inspector) must be complete
- `CleanSchema` model must be working

## What to Build

Create `l2l/mapper/semantic_mapper.py` with:

```python
class SemanticMapper:
    """Use LLM to infer business meaning from schema names."""
    
    def __init__(self, api_key: str | None = None):
        """Initialize with Anthropic API key."""
        pass
    
    async def map_schema(self, schema: CleanSchema) -> list[SemanticMapping]:
        """Map all tables and columns to business concepts."""
        pass
    
    async def map_table(self, table: Table) -> SemanticMapping:
        """Map a single table to business concept."""
        pass
```

## Implementation Steps

### Step 1: Add SemanticMapping model

In `l2l/models.py`, add:

```python
class ColumnMapping(BaseModel):
    original_name: str
    inferred_name: str
    description: str
    
class SemanticMapping(BaseModel):
    original_name: str
    inferred_name: str
    description: str
    confidence: float
    entity_type: Literal["master", "transaction", "lookup", "junction"]
    columns: list[ColumnMapping]
```

### Step 2: Create the Claude prompt

```python
SEMANTIC_INFERENCE_PROMPT = """You are analyzing a legacy database schema to infer business meaning.
This schema comes from a government social services system (similar to Cúram/SPM).

Given this table definition:
{table_json}

Common legacy naming patterns:
- TBL_ prefix = table
- CD_ prefix = code/status field
- DT_ prefix = date field
- AMT_ prefix = amount/currency field
- FK_ prefix = foreign key
- ID_ prefix = identifier
- NM_ prefix = name field
- _HDR suffix = header/parent record
- _DTL suffix = detail/child record

Infer the business meaning. Respond ONLY with valid JSON:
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
- table_name should be PascalCase
- column inferred names should be camelCase
- confidence should be 0.0-1.0 based on how certain you are
- entity_type: master=core entities, transaction=events, lookup=reference data, junction=many-to-many
"""
```

### Step 3: Implement async Claude calls

```python
import anthropic
from anthropic import AsyncAnthropic

class SemanticMapper:
    def __init__(self, api_key: str | None = None):
        self.client = AsyncAnthropic(api_key=api_key)
    
    async def map_table(self, table: Table) -> SemanticMapping:
        table_json = table.model_dump_json(indent=2)
        
        response = await self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{
                "role": "user",
                "content": SEMANTIC_INFERENCE_PROMPT.format(table_json=table_json)
            }]
        )
        
        # Parse JSON from response
        result = json.loads(response.content[0].text)
        
        return SemanticMapping(
            original_name=table.name,
            inferred_name=result["table_name"],
            description=result["description"],
            confidence=result["confidence"],
            entity_type=result["entity_type"],
            columns=[ColumnMapping(**c) for c in result["columns"]]
        )
```

### Step 4: Add batching and caching

For large schemas, batch API calls and cache results:

```python
import asyncio
from pathlib import Path
import hashlib

class SemanticMapper:
    def __init__(self, api_key: str | None = None, cache_dir: Path | None = None):
        self.client = AsyncAnthropic(api_key=api_key)
        self.cache_dir = cache_dir or Path(".l2l_cache")
        self.cache_dir.mkdir(exist_ok=True)
    
    def _cache_key(self, table: Table) -> str:
        """Generate cache key from table definition."""
        content = table.model_dump_json()
        return hashlib.md5(content.encode()).hexdigest()
    
    def _get_cached(self, table: Table) -> SemanticMapping | None:
        """Check if mapping exists in cache."""
        cache_file = self.cache_dir / f"{self._cache_key(table)}.json"
        if cache_file.exists():
            return SemanticMapping.model_validate_json(cache_file.read_text())
        return None
    
    def _save_cache(self, table: Table, mapping: SemanticMapping):
        """Save mapping to cache."""
        cache_file = self.cache_dir / f"{self._cache_key(table)}.json"
        cache_file.write_text(mapping.model_dump_json())
    
    async def map_schema(self, schema: CleanSchema) -> list[SemanticMapping]:
        """Map all tables, using cache when available."""
        mappings = []
        uncached_tables = []
        
        # Check cache first
        for table in schema.tables:
            cached = self._get_cached(table)
            if cached:
                mappings.append(cached)
            else:
                uncached_tables.append(table)
        
        # Batch API calls for uncached (max 5 concurrent)
        if uncached_tables:
            semaphore = asyncio.Semaphore(5)
            
            async def map_with_semaphore(table):
                async with semaphore:
                    mapping = await self.map_table(table)
                    self._save_cache(table, mapping)
                    return mapping
            
            new_mappings = await asyncio.gather(
                *[map_with_semaphore(t) for t in uncached_tables]
            )
            mappings.extend(new_mappings)
        
        return mappings
```

### Step 5: Add progress display

Use Rich for progress:

```python
from rich.progress import Progress, SpinnerColumn, TextColumn

async def map_schema_with_progress(self, schema: CleanSchema) -> list[SemanticMapping]:
    """Map schema with progress display."""
    from rich.console import Console
    console = Console()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Inferring semantics...", total=len(schema.tables))
        
        mappings = []
        for table in schema.tables:
            progress.update(task, description=f"Mapping {table.name}...")
            mapping = await self.map_table(table)
            mappings.append(mapping)
            progress.advance(task)
        
        return mappings
```

## Error Handling

Handle common Claude response issues:

```python
async def map_table(self, table: Table) -> SemanticMapping:
    try:
        response = await self.client.messages.create(...)
        result = json.loads(response.content[0].text)
    except json.JSONDecodeError:
        # Claude sometimes adds markdown formatting
        text = response.content[0].text
        # Strip markdown code blocks
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        result = json.loads(text)
    except anthropic.RateLimitError:
        # Wait and retry
        await asyncio.sleep(60)
        return await self.map_table(table)
```

## Test Cases

Create `tests/test_mapper.py`:

```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_map_simple_table():
    # Mock Claude response
    mock_response = {
        "table_name": "EligibilityRecord",
        "description": "Stores benefit eligibility determinations",
        "entity_type": "transaction",
        "confidence": 0.9,
        "columns": [
            {"original": "ID_ELIG", "inferred": "eligibilityId", "description": "Primary key"}
        ]
    }
    
    with patch.object(SemanticMapper, 'map_table', new_callable=AsyncMock) as mock:
        mock.return_value = SemanticMapping(**mock_response, original_name="TBL_ELIG_001X")
        
        mapper = SemanticMapper()
        result = await mapper.map_table(sample_table)
        
        assert result.inferred_name == "EligibilityRecord"
        assert result.entity_type == "transaction"
```

## CLI Integration

Add mapping output to the scan command:

```python
@cli.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--output", "-o", default="output", help="Output directory")
async def scan(input_path: str, output: str):
    """Scan schema and generate semantic mappings."""
    from l2l.inspector import SchemaInspector
    from l2l.mapper import SemanticMapper
    
    console = Console()
    output_dir = Path(output)
    output_dir.mkdir(exist_ok=True)
    
    # Parse schema
    inspector = SchemaInspector()
    with open(input_path) as f:
        schema = inspector.parse_string(f.read())
    
    console.print(f"Found {len(schema.tables)} tables")
    
    # Map semantics
    mapper = SemanticMapper()
    mappings = await mapper.map_schema_with_progress(schema)
    
    # Display results
    for m in mappings:
        console.print(f"  {m.original_name} → [green]{m.inferred_name}[/green] ({m.confidence:.0%})")
    
    # Save mappings
    mappings_file = output_dir / "semantic_mappings.json"
    mappings_file.write_text(json.dumps([m.model_dump() for m in mappings], indent=2))
    console.print(f"\nMappings saved to {mappings_file}")
```

## Expected Output

```
$ l2l scan samples/sample_legacy_schema.sql

🔍 Scanning schema...
   Found 47 tables, 312 columns, 23 foreign keys

🧠 Inferring semantics...
   TBL_ELIG_001X    → SocialBenefitEligibility (89%)
   CD_CIT_STAT      → CitizenshipStatus (92%)
   SPM_CASE_HDR     → CaseHeader (95%)
   SPM_CASE_DTL     → CaseDetail (94%)
   TBL_PRSN_ADDR    → PersonAddress (91%)
   ... (42 more mappings)

✅ Mappings saved to output/semantic_mappings.json
```

## Completion Criteria

- [ ] `SemanticMapping` model created
- [ ] Claude API integration working
- [ ] Caching implemented to avoid redundant calls
- [ ] Progress display with Rich
- [ ] Error handling for API issues
- [ ] `l2l scan` shows semantic mappings
- [ ] Mappings saved to JSON file

## Cost Estimate

For a 50-table schema:
- ~50 API calls
- ~1000 tokens per call (input + output)
- ~50K tokens total
- Cost: ~$0.15-0.25 with Claude Sonnet

## Next Phase

Once this works, proceed to `CURSOR_PROMPTS/03_OWL_GENERATOR.md`
