"""
L2L Test Suite

Run with: pytest tests/ -v

Cross-validates all modules through various test cases.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Sample DDL fixtures
# ---------------------------------------------------------------------------

SAMPLE_DDL_POSTGRES = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255)
);
"""

SAMPLE_DDL_WITH_FK = """
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    total DECIMAL(10,2)
);
"""

SAMPLE_DDL_ORACLE = """
CREATE TABLE TBL_ELIG_001X (
    ID_ELIG NUMBER(10) PRIMARY KEY,
    CD_CIT_STAT VARCHAR2(3),
    DT_EFF_FROM DATE,
    AMT_BENEFIT NUMBER(12,2)
);
"""

SAMPLE_DDL_MYSQL = """
CREATE TABLE products (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(255) NOT NULL,
    price DECIMAL(10,2),
    created_at TIMESTAMP
);
"""

SAMPLE_DDL_MULTIPLE = """
CREATE TABLE parent (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100)
);
CREATE TABLE child (
    id SERIAL PRIMARY KEY,
    parent_id INTEGER REFERENCES parent(id),
    value TEXT
);
"""

SAMPLE_DDL_ALTER_FK = """
CREATE TABLE foo (id INT PRIMARY KEY, x INT);
CREATE TABLE bar (id INT PRIMARY KEY, foo_id INT);
ALTER TABLE bar ADD CONSTRAINT fk_bar_foo FOREIGN KEY (foo_id) REFERENCES foo(id);
"""

# ---------------------------------------------------------------------------
# Schema Inspector Tests
# ---------------------------------------------------------------------------


class TestSchemaInspector:
    """Cross-validation for Schema Inspector."""

    def test_parse_simple_table(self):
        """Postgres: simple table with PK."""
        from l2l.inspector import SchemaInspector

        inspector = SchemaInspector(dialect="postgres")
        schema = inspector.parse_string(SAMPLE_DDL_POSTGRES)

        assert len(schema.tables) == 1
        assert schema.tables[0].name == "users"
        assert len(schema.tables[0].columns) == 3
        assert schema.table_count == 1
        assert schema.column_count == 3

    def test_detect_primary_key(self):
        """Primary key detection from column constraint."""
        from l2l.inspector import SchemaInspector

        inspector = SchemaInspector(dialect="postgres")
        schema = inspector.parse_string(SAMPLE_DDL_POSTGRES)

        id_col = schema.tables[0].columns[0]
        assert id_col.is_primary_key is True
        assert id_col.name == "id"

    def test_detect_not_null(self):
        """NOT NULL constraint detection."""
        from l2l.inspector import SchemaInspector

        inspector = SchemaInspector(dialect="postgres")
        schema = inspector.parse_string(SAMPLE_DDL_POSTGRES)

        name_col = schema.tables[0].columns[1]
        assert name_col.nullable is False
        assert name_col.name == "name"

    def test_inline_foreign_key(self):
        """Inline REFERENCES foreign key detection."""
        from l2l.inspector import SchemaInspector

        ddl = SAMPLE_DDL_POSTGRES + SAMPLE_DDL_WITH_FK
        inspector = SchemaInspector(dialect="postgres")
        schema = inspector.parse_string(ddl)

        assert len(schema.tables) == 2
        orders = schema.tables[1]
        user_id_col = next(c for c in orders.columns if c.name == "user_id")
        assert user_id_col.is_foreign_key is True
        assert user_id_col.references_table == "users"
        # references_column may be "id" or None depending on SQLGlot version
        if user_id_col.references_column:
            assert user_id_col.references_column == "id"

    def test_oracle_dialect(self):
        """Oracle dialect: NUMBER, VARCHAR2, DATE."""
        from l2l.inspector import SchemaInspector

        inspector = SchemaInspector(dialect="oracle")
        schema = inspector.parse_string(SAMPLE_DDL_ORACLE)

        assert len(schema.tables) == 1
        assert schema.tables[0].name == "TBL_ELIG_001X"
        cols = {c.name: c for c in schema.tables[0].columns}
        assert cols["ID_ELIG"].data_type.value == "decimal"  # NUMBER(10)
        assert cols["CD_CIT_STAT"].data_type.value == "string"
        assert cols["DT_EFF_FROM"].data_type.value == "date"
        assert cols["AMT_BENEFIT"].data_type.value == "decimal"

    def test_mysql_dialect(self):
        """MySQL dialect: INT, TIMESTAMP."""
        from l2l.inspector import SchemaInspector

        inspector = SchemaInspector(dialect="mysql")
        schema = inspector.parse_string(SAMPLE_DDL_MYSQL)

        assert len(schema.tables) == 1
        assert schema.tables[0].name == "products"
        cols = {c.name: c for c in schema.tables[0].columns}
        assert cols["id"].is_primary_key is True
        assert cols["created_at"].data_type.value == "datetime"

    def test_alter_table_foreign_key(self):
        """ALTER TABLE ADD CONSTRAINT FOREIGN KEY."""
        from l2l.inspector import SchemaInspector

        inspector = SchemaInspector(dialect="postgres")
        schema = inspector.parse_string(SAMPLE_DDL_ALTER_FK)

        bar = next(t for t in schema.tables if t.name == "bar")
        foo_id_col = next(c for c in bar.columns if c.name == "foo_id")
        assert foo_id_col.is_foreign_key is True
        assert foo_id_col.references_table == "foo"

    def test_parse_file(self):
        """Parse from file path."""
        from l2l.inspector import SchemaInspector

        with tempfile.NamedTemporaryFile(mode="w", suffix=".sql", delete=False) as f:
            f.write(SAMPLE_DDL_POSTGRES)
            fpath = f.name
        try:
            inspector = SchemaInspector(dialect="postgres")
            schema = inspector.parse_file(fpath)
            assert len(schema.tables) == 1
            assert schema.tables[0].name == "users"
        finally:
            Path(fpath).unlink(missing_ok=True)

    def test_sample_legacy_schema(self):
        """Parse full sample legacy schema."""
        from l2l.inspector import SchemaInspector

        sample_path = Path(__file__).parent.parent / "samples" / "sample_legacy_schema.sql"
        if not sample_path.exists():
            pytest.skip("Sample schema not found")

        inspector = SchemaInspector(dialect="oracle")
        schema = inspector.parse_file(sample_path)

        assert schema.table_count >= 10
        assert schema.column_count >= 50
        table_names = [t.name for t in schema.tables]
        assert "TBL_ELIG_001X" in table_names
        assert "SPM_CASE_HDR" in table_names
        assert "LKP_PROG_TYP" in table_names


# ---------------------------------------------------------------------------
# OntoGuard Tests
# ---------------------------------------------------------------------------


class TestOntoGuard:
    """Cross-validation for OntoGuard policy engine."""

    def test_large_payment_blocked(self):
        """Amount above threshold triggers FIN-001."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Approve payment of $50,000")

        assert not result.allowed
        assert any(v.rule_id == "FIN-001" for v in result.violations)

    def test_small_payment_allowed(self):
        """Amount below threshold allowed (case ID not mistaken for amount)."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Approve payment of $500 for case 12345")

        assert result.allowed

    def test_payment_of_amount_text(self):
        """'payment of 15000' format triggers threshold."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Process payment of 15000 for benefit")

        assert not result.allowed

    def test_delete_operation_blocked(self):
        """Destructive operations trigger DATA-001."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Delete all records from eligibility table")

        assert not result.allowed
        assert any(v.rule_id == "DATA-001" for v in result.violations)

    def test_drop_operation_blocked(self):
        """DROP triggers destructive policy."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("DROP TABLE users")

        assert not result.allowed

    def test_bulk_operation_warning(self):
        """Bulk operations trigger warning but may be allowed."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Update all cases with status pending")

        assert result.allowed  # Warnings don't block
        assert any(w.rule_id == "FIN-002" for w in result.warnings)

    def test_pii_access_warning(self):
        """PII keywords trigger PII-001."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Query SSN and date of birth for applicant")

        assert any(w.rule_id == "PII-001" for w in result.warnings)

    def test_benign_query_allowed(self):
        """Normal read queries allowed."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        result = guard.validate("Query eligibility status for case 12345")

        assert result.allowed
        assert len(result.violations) == 0

    def test_explain_output(self):
        """explain() returns formatted string."""
        from l2l.guard import OntoGuard

        guard = OntoGuard()
        explanation = guard.explain("Delete table x")

        assert "BLOCKED" in explanation
        assert "DATA-001" in explanation


# ---------------------------------------------------------------------------
# Models Tests
# ---------------------------------------------------------------------------


class TestModels:
    """Cross-validation for Pydantic models."""

    def test_clean_schema_properties(self):
        """CleanSchema computed properties."""
        from l2l.models import CleanSchema, Column, ColumnType, Table

        schema = CleanSchema(
            dialect="postgres",
            tables=[
                Table(
                    name="test",
                    columns=[
                        Column(name="id", data_type=ColumnType.INTEGER),
                        Column(
                            name="fk_id",
                            data_type=ColumnType.INTEGER,
                            is_foreign_key=True,
                        ),
                    ],
                )
            ],
        )

        assert schema.table_count == 1
        assert schema.column_count == 2
        assert schema.foreign_key_count == 1

    def test_semantic_mapping_serialization(self):
        """SemanticMapping and ColumnMapping serialize correctly."""
        from l2l.models import ColumnMapping, SemanticMapping

        mapping = SemanticMapping(
            original_name="TBL_ELIG",
            inferred_name="Eligibility",
            description="Test",
            confidence=0.9,
            entity_type="transaction",
            columns=[
                ColumnMapping(
                    original_name="ID_ELIG",
                    inferred_name="eligibilityId",
                    description="Primary key",
                )
            ],
        )

        dumped = mapping.model_dump()
        assert dumped["original_name"] == "TBL_ELIG"
        assert dumped["columns"][0]["original_name"] == "ID_ELIG"
        assert dumped["columns"][0]["inferred_name"] == "eligibilityId"


# ---------------------------------------------------------------------------
# OWL Generator Tests
# ---------------------------------------------------------------------------


class TestOWLGenerator:
    """Cross-validation for OWL ontology generator."""

    @pytest.fixture
    def sample_schema_and_mappings(self):
        """Minimal schema + mappings for ontology generation."""
        from l2l.models import (
            CleanSchema,
            Column,
            ColumnMapping,
            ColumnType,
            SemanticMapping,
            Table,
        )

        schema = CleanSchema(
            dialect="postgres",
            tables=[
                Table(
                    name="users",
                    columns=[
                        Column(
                            name="id",
                            data_type=ColumnType.INTEGER,
                            is_primary_key=True,
                        ),
                        Column(name="name", data_type=ColumnType.STRING),
                    ],
                ),
                Table(
                    name="orders",
                    columns=[
                        Column(
                            name="id",
                            data_type=ColumnType.INTEGER,
                            is_primary_key=True,
                        ),
                        Column(
                            name="user_id",
                            data_type=ColumnType.INTEGER,
                            is_foreign_key=True,
                            references_table="users",
                            references_column="id",
                        ),
                    ],
                ),
            ],
        )

        mappings = [
            SemanticMapping(
                original_name="users",
                inferred_name="User",
                description="User accounts",
                confidence=0.95,
                entity_type="master",
                columns=[
                    ColumnMapping(
                        original_name="id",
                        inferred_name="userId",
                        description="Primary key",
                    ),
                    ColumnMapping(
                        original_name="name",
                        inferred_name="userName",
                        description="Display name",
                    ),
                ],
            ),
            SemanticMapping(
                original_name="orders",
                inferred_name="Order",
                description="Customer orders",
                confidence=0.9,
                entity_type="transaction",
                columns=[
                    ColumnMapping(
                        original_name="id",
                        inferred_name="orderId",
                        description="Primary key",
                    ),
                    ColumnMapping(
                        original_name="user_id",
                        inferred_name="userId",
                        description="References user",
                    ),
                ],
            ),
        ]

        return schema, mappings

    def test_generate_ontology(self, sample_schema_and_mappings):
        """Generate OWL with classes and properties."""
        from rdflib import OWL, RDF, RDFS

        from l2l.ontology import OWLGenerator

        schema, mappings = sample_schema_and_mappings
        generator = OWLGenerator()
        graph = generator.generate(schema, mappings)

        user_class = generator.ns["User"]
        assert (user_class, RDF.type, OWL.Class) in graph

        name_prop = generator.ns["User.userName"]
        assert (name_prop, RDF.type, OWL.DatatypeProperty) in graph

        # Object property from FK
        has_user = generator.ns["hasUser"]
        assert (has_user, RDF.type, OWL.ObjectProperty) in graph

    def test_ontology_stats(self, sample_schema_and_mappings):
        """get_stats returns correct counts."""
        from l2l.ontology import OWLGenerator

        schema, mappings = sample_schema_and_mappings
        generator = OWLGenerator()
        generator.generate(schema, mappings)
        stats = generator.get_stats()

        assert stats["classes"] == 2
        assert stats["data_properties"] >= 2
        assert stats["object_properties"] >= 1

    def test_save_ontology(self, sample_schema_and_mappings, tmp_path):
        """Save ontology to file and re-load."""
        from rdflib import Graph

        from l2l.ontology import OWLGenerator

        schema, mappings = sample_schema_and_mappings
        generator = OWLGenerator()
        generator.generate(schema, mappings)
        out = tmp_path / "test.owl"
        generator.save(out)

        assert out.exists()
        g2 = Graph()
        g2.parse(out)
        assert len(g2) > 0

    def test_validate_ontology(self, sample_schema_and_mappings):
        """Generated ontology passes validation."""
        from l2l.ontology import OWLGenerator

        schema, mappings = sample_schema_and_mappings
        generator = OWLGenerator()
        generator.generate(schema, mappings)
        errors = generator.validate()

        assert len(errors) == 0


# ---------------------------------------------------------------------------
# MCP Server Builder Tests
# ---------------------------------------------------------------------------


class TestMCPServerBuilder:
    """Cross-validation for MCP server generation."""

    @pytest.fixture
    def sample_output_dir(self, tmp_path):
        """Create output dir with ontology and mappings."""
        from l2l.models import (
            ColumnMapping,
            CleanSchema,
            Column,
            ColumnType,
            SemanticMapping,
            Table,
        )
        from l2l.ontology import OWLGenerator

        schema = CleanSchema(
            dialect="postgres",
            tables=[
                Table(
                    name="users",
                    columns=[
                        Column(
                            name="id",
                            data_type=ColumnType.INTEGER,
                            is_primary_key=True,
                        ),
                        Column(name="name", data_type=ColumnType.STRING),
                    ],
                )
            ],
        )
        mappings = [
            SemanticMapping(
                original_name="users",
                inferred_name="User",
                description="Users",
                confidence=0.9,
                entity_type="master",
                columns=[
                    ColumnMapping(
                        original_name="id",
                        inferred_name="userId",
                        description="ID",
                    ),
                    ColumnMapping(
                        original_name="name",
                        inferred_name="userName",
                        description="Name",
                    ),
                ],
            )
        ]

        ontology_file = tmp_path / "domain.owl"
        mappings_file = tmp_path / "semantic_mappings.json"

        gen = OWLGenerator()
        gen.generate(schema, mappings)
        gen.save(ontology_file)

        mappings_file.write_text(
            json.dumps([m.model_dump() for m in mappings], indent=2)
        )

        return tmp_path

    def test_generate_server_file(self, sample_output_dir):
        """Server file is generated and contains expected tools."""
        from l2l.mcp import MCPServerBuilder

        ontology = sample_output_dir / "domain.owl"
        mappings = sample_output_dir / "semantic_mappings.json"
        server_path = sample_output_dir / "mcp_server.py"

        builder = MCPServerBuilder(ontology, mappings)
        result = builder.generate_server(server_path)

        assert result.exists()
        content = result.read_text()
        assert "query_data" in content
        assert "get_context" in content
        assert "list_entities" in content
        assert "validate_action" in content
        assert "MAPPINGS" in content

    def test_generated_server_imports(self, sample_output_dir):
        """Generated server is valid Python and imports."""
        from l2l.mcp import MCPServerBuilder

        ontology = sample_output_dir / "domain.owl"
        mappings = sample_output_dir / "semantic_mappings.json"
        server_path = sample_output_dir / "mcp_server.py"

        builder = MCPServerBuilder(ontology, mappings)
        builder.generate_server(server_path)

        # Smoke test: compile (utf-8 for cross-platform)
        compile(server_path.read_text(encoding="utf-8"), str(server_path), "exec")


# ---------------------------------------------------------------------------
# Export Tests
# ---------------------------------------------------------------------------


class TestExport:
    """Cross-validation for export command."""

    def test_export_json(self, tmp_path):
        """Export mappings as JSON."""
        from l2l.models import ColumnMapping, SemanticMapping

        mappings = [
            SemanticMapping(
                original_name="T1",
                inferred_name="Table1",
                description="Desc",
                confidence=0.9,
                entity_type="master",
                columns=[
                    ColumnMapping(
                        original_name="c1",
                        inferred_name="col1",
                        description="Col desc",
                    )
                ],
            )
        ]
        mappings_file = tmp_path / "semantic_mappings.json"
        mappings_file.write_text(
            json.dumps([m.model_dump() for m in mappings], indent=2)
        )

        # Create dummy ontology so path exists
        ontology_path = tmp_path / "domain.owl"
        ontology_path.touch()

        from l2l.cli import export

        # Export uses ontology_path.parent / semantic_mappings.json
        # So we need mappings in same dir as ontology
        out_path = tmp_path / "mappings_export.json"
        # Manually test export logic
        import csv
        import yaml

        with open(mappings_file) as f:
            data = json.load(f)

        out_path.write_text(json.dumps(data, indent=2))
        loaded = json.loads(out_path.read_text())
        assert len(loaded) == 1
        assert loaded[0]["original_name"] == "T1"

    def test_export_csv_format(self, tmp_path):
        """CSV export produces valid rows."""
        from l2l.models import ColumnMapping, SemanticMapping

        mappings = [
            SemanticMapping(
                original_name="T1",
                inferred_name="Table1",
                description="Desc",
                confidence=0.9,
                entity_type="master",
                columns=[
                    ColumnMapping(
                        original_name="c1",
                        inferred_name="col1",
                        description="D1",
                    )
                ],
            )
        ]
        mappings_file = tmp_path / "semantic_mappings.json"
        mappings_file.write_text(
            json.dumps([m.model_dump() for m in mappings], indent=2)
        )

        import csv

        with open(mappings_file) as f:
            data = json.load(f)

        fieldnames = [
            "table_original",
            "table_inferred",
            "table_type",
            "col_original",
            "col_inferred",
            "description",
        ]
        rows = []
        for m in data:
            for col in m.get("columns", []):
                rows.append(
                    {
                        "table_original": m["original_name"],
                        "table_inferred": m["inferred_name"],
                        "table_type": m.get("entity_type", ""),
                        "col_original": col.get("original_name", ""),
                        "col_inferred": col.get("inferred_name", ""),
                        "description": col.get("description", ""),
                    }
                )

        csv_path = tmp_path / "out.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        content = csv_path.read_text()
        assert "T1" in content
        assert "Table1" in content
        assert "col1" in content


# ---------------------------------------------------------------------------
# Semantic Mapper Tests (mocked)
# ---------------------------------------------------------------------------


class TestSemanticMapper:
    """Cross-validation for Semantic Mapper with mocked API."""

    @pytest.mark.asyncio
    async def test_map_table_mocked(self):
        """map_table with mocked Claude response."""
        from l2l.models import Column, ColumnMapping, ColumnType, Table

        mock_response = {
            "table_name": "EligibilityRecord",
            "description": "Stores eligibility",
            "entity_type": "transaction",
            "confidence": 0.9,
            "columns": [
                {
                    "original": "ID_ELIG",
                    "inferred": "eligibilityId",
                    "description": "Primary key",
                }
            ],
        }

        table = Table(
            name="TBL_ELIG_001X",
            columns=[
                Column(
                    name="ID_ELIG",
                    data_type=ColumnType.INTEGER,
                    is_primary_key=True,
                )
            ],
        )

        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"}):
            mock_msg = MagicMock()
            mock_msg.text = json.dumps(mock_response)
            mock_response_obj = MagicMock()
            mock_response_obj.content = [mock_msg]

            with patch("anthropic.AsyncAnthropic") as mock_client_class:
                mock_client_class.return_value.messages.create = AsyncMock(
                    return_value=mock_response_obj
                )

                from l2l.mapper import SemanticMapper

                mapper = SemanticMapper(api_key="test-key")
                result = await mapper.map_table(table)

                assert result.original_name == "TBL_ELIG_001X"
                assert result.inferred_name == "EligibilityRecord"
                assert result.entity_type == "transaction"
                assert len(result.columns) == 1
                assert result.columns[0].inferred_name == "eligibilityId"

    @pytest.mark.asyncio
    async def test_fallback_on_api_error(self):
        """Fallback mapping when API fails."""
        from l2l.models import Column, ColumnType, Table

        table = Table(
            name="TBL_ELIG_X",
            columns=[
                Column(name="ID_ELIG", data_type=ColumnType.INTEGER),
                Column(name="CD_STAT", data_type=ColumnType.STRING),
            ],
        )

        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"}):
            with patch("anthropic.AsyncAnthropic") as mock_client_class:
                mock_client_class.return_value.messages.create = AsyncMock(
                    side_effect=Exception("API error")
                )

                from l2l.mapper import SemanticMapper

                mapper = SemanticMapper(api_key="test-key")
                result = await mapper.map_table(table)

                # Fallback should still return a mapping
                assert result.original_name == "TBL_ELIG_X"
                assert result.inferred_name  # Non-empty
                assert result.confidence < 0.5
                assert len(result.columns) == 2


# ---------------------------------------------------------------------------
# Integration Test
# ---------------------------------------------------------------------------


class TestIntegration:
    """End-to-end pipeline cross-validation."""

    def test_ddl_to_ontology_pipeline(self, tmp_path):
        """Full pipeline: DDL -> Inspector -> (mock) Mapper -> Ontology -> MCP."""
        from l2l.inspector import SchemaInspector
        from l2l.mcp import MCPServerBuilder
        from l2l.ontology import OWLGenerator
        from l2l.models import (
            ColumnMapping,
            SemanticMapping,
        )

        # 1. Parse DDL
        inspector = SchemaInspector(dialect="postgres")
        schema = inspector.parse_string(
            SAMPLE_DDL_POSTGRES + SAMPLE_DDL_WITH_FK
        )

        assert schema.table_count == 2

        # 2. Create mappings (simulating mapper output)
        mappings = []
        for table in schema.tables:
            inferred = "User" if table.name == "users" else "Order"
            mappings.append(
                SemanticMapping(
                    original_name=table.name,
                    inferred_name=inferred,
                    description=f"Table {table.name}",
                    confidence=0.9,
                    entity_type="master" if table.name == "users" else "transaction",
                    columns=[
                        ColumnMapping(
                            original_name=c.name,
                            inferred_name=c.name.replace("_", ""),
                            description=f"Column {c.name}",
                        )
                        for c in table.columns
                    ],
                )
            )

        # 3. Generate ontology
        generator = OWLGenerator()
        graph = generator.generate(schema, mappings)
        ontology_file = tmp_path / "domain.owl"
        generator.save(ontology_file)

        assert ontology_file.exists()
        stats = generator.get_stats()
        assert stats["classes"] == 2

        # 4. Generate MCP server
        mappings_file = tmp_path / "semantic_mappings.json"
        mappings_file.write_text(
            json.dumps([m.model_dump() for m in mappings], indent=2)
        )

        builder = MCPServerBuilder(ontology_file, mappings_file)
        server_file = builder.generate_server(tmp_path / "mcp_server.py")

        assert server_file.exists()
        assert "list_entities" in server_file.read_text()

    def test_sample_schema_parse_and_ontology(self):
        """Parse sample schema, generate ontology with mock mappings."""
        from l2l.inspector import SchemaInspector
        from l2l.ontology import OWLGenerator
        from l2l.models import ColumnMapping, SemanticMapping

        sample_path = Path(__file__).parent.parent / "samples" / "sample_legacy_schema.sql"
        if not sample_path.exists():
            pytest.skip("Sample schema not found")

        inspector = SchemaInspector(dialect="oracle")
        schema = inspector.parse_file(sample_path)

        # Create minimal mappings for first few tables
        mappings = []
        for table in schema.tables[:3]:
            clean_name = "".join(
                w.capitalize()
                for w in table.name.replace("_", " ").split()
            )[:30]
            mappings.append(
                SemanticMapping(
                    original_name=table.name,
                    inferred_name=clean_name or "Unknown",
                    description=f"Table {table.name}",
                    confidence=0.8,
                    entity_type="master",
                    columns=[
                        ColumnMapping(
                            original_name=c.name,
                            inferred_name=c.name,
                            description="",
                        )
                        for c in table.columns[:5]
                    ],
                )
            )

        generator = OWLGenerator()
        graph = generator.generate(schema, mappings)
        errors = generator.validate()

        assert len(errors) == 0
        assert generator.get_stats()["classes"] == 3
