# Phase 1: Schema Inspector

## Objective
Build the schema inspection module that parses DDL files and extracts structured information.

## What to Build

Create `l2l/inspector/schema_parser.py` with:

```python
class SchemaInspector:
    """Parse DDL files and extract schema structure."""
    
    def __init__(self, dialect: str = "postgres"):
        """Initialize with SQL dialect."""
        pass
    
    def parse_file(self, file_path: Path) -> CleanSchema:
        """Parse a DDL file and return structured schema."""
        pass
    
    def parse_string(self, ddl: str) -> CleanSchema:
        """Parse DDL string and return structured schema."""
        pass
```

## Implementation Steps

### Step 1: Create the models first

In `l2l/models.py`, define:
- `ColumnType` enum
- `Column` model
- `Table` model  
- `CleanSchema` model

### Step 2: Implement SQLGlot parsing

```python
import sqlglot
from sqlglot import exp

def parse_ddl(ddl: str, dialect: str) -> list[Table]:
    """Use SQLGlot to parse DDL statements."""
    
    statements = sqlglot.parse(ddl, read=dialect)
    tables = []
    
    for stmt in statements:
        if isinstance(stmt, exp.Create):
            # Extract table info
            table = extract_table_info(stmt)
            tables.append(table)
    
    return tables
```

### Step 3: Extract column information

For each column, extract:
- Name
- Data type (map to ColumnType enum)
- Nullable constraint
- Primary key status
- Foreign key references

### Step 4: Handle foreign keys

SQLGlot represents FKs differently than inline column definitions. Handle both:
- Inline: `col_id INTEGER REFERENCES other_table(id)`
- Separate: `FOREIGN KEY (col_id) REFERENCES other_table(id)`

## Test Cases

Create `tests/test_inspector.py`:

```python
def test_parse_simple_table():
    ddl = """
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        email VARCHAR(255)
    );
    """
    inspector = SchemaInspector(dialect="postgres")
    schema = inspector.parse_string(ddl)
    
    assert len(schema.tables) == 1
    assert schema.tables[0].name == "users"
    assert len(schema.tables[0].columns) == 3

def test_parse_with_foreign_key():
    ddl = """
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        user_id INTEGER REFERENCES users(id),
        total DECIMAL(10,2)
    );
    """
    inspector = SchemaInspector(dialect="postgres")
    schema = inspector.parse_string(ddl)
    
    user_id_col = schema.tables[0].columns[1]
    assert user_id_col.is_foreign_key == True
    assert user_id_col.references_table == "users"
```

## SQLGlot Data Type Mapping

Map SQLGlot types to our ColumnType enum:

```python
TYPE_MAPPING = {
    "INT": ColumnType.INTEGER,
    "INTEGER": ColumnType.INTEGER,
    "BIGINT": ColumnType.INTEGER,
    "SMALLINT": ColumnType.INTEGER,
    "NUMBER": ColumnType.INTEGER,  # Oracle
    "VARCHAR": ColumnType.STRING,
    "VARCHAR2": ColumnType.STRING,  # Oracle
    "CHAR": ColumnType.STRING,
    "TEXT": ColumnType.STRING,
    "DECIMAL": ColumnType.DECIMAL,
    "NUMERIC": ColumnType.DECIMAL,
    "FLOAT": ColumnType.DECIMAL,
    "DOUBLE": ColumnType.DECIMAL,
    "DATE": ColumnType.DATE,
    "DATETIME": ColumnType.DATETIME,
    "TIMESTAMP": ColumnType.DATETIME,
    "BOOLEAN": ColumnType.BOOLEAN,
    "BOOL": ColumnType.BOOLEAN,
    "BLOB": ColumnType.BLOB,
    "CLOB": ColumnType.BLOB,
}
```

## CLI Integration

Add the `inspect` command to `l2l/cli.py`:

```python
@cli.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--dialect", default="postgres", help="SQL dialect")
def inspect(input_path: str, dialect: str):
    """Inspect a DDL file and show schema structure."""
    from l2l.inspector import SchemaInspector
    from rich.console import Console
    from rich.table import Table
    
    console = Console()
    inspector = SchemaInspector(dialect=dialect)
    
    with open(input_path) as f:
        schema = inspector.parse_string(f.read())
    
    for table in schema.tables:
        t = Table(title=table.name)
        t.add_column("Column")
        t.add_column("Type")
        t.add_column("PK")
        t.add_column("FK")
        
        for col in table.columns:
            t.add_row(
                col.name,
                col.data_type.value,
                "✓" if col.is_primary_key else "",
                col.references_table or ""
            )
        
        console.print(t)
```

## Expected Output

When running `l2l inspect samples/sample_legacy_schema.sql`:

```
                    TBL_ELIG_001X                     
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━┳━━━━━━━━━━━━━━━━━━━┓
┃ Column         ┃ Type     ┃ PK ┃ FK                ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━╇━━━━━━━━━━━━━━━━━━━┩
│ ID_ELIG        │ integer  │ ✓  │                   │
│ CD_CIT_STAT    │ string   │    │                   │
│ FK_CASE_ID     │ integer  │    │ TBL_CASE_HDR      │
│ DT_EFF_FROM    │ date     │    │                   │
│ AMT_BENEFIT    │ decimal  │    │                   │
└────────────────┴──────────┴────┴───────────────────┘
```

## Completion Criteria

- [ ] `l2l/models.py` created with all Pydantic models
- [ ] `l2l/inspector/schema_parser.py` parses DDL using SQLGlot
- [ ] Foreign keys are correctly identified
- [ ] `l2l inspect` CLI command works
- [ ] Tests pass for Postgres dialect
- [ ] Sample DDL file parses correctly

## Next Phase

Once this works, proceed to `CURSOR_PROMPTS/02_SEMANTIC_MAPPER.md`
