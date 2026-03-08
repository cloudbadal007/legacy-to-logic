"""
Schema Inspector Module

Parses DDL files using SQLGlot and extracts structured schema information.
"""

from pathlib import Path

from l2l.models import CleanSchema, Column, ColumnType, Table


# Map SQLGlot/SQL types to our ColumnType enum
TYPE_MAPPING = {
    # Integer types
    "INT": ColumnType.INTEGER,
    "INTEGER": ColumnType.INTEGER,
    "BIGINT": ColumnType.INTEGER,
    "SMALLINT": ColumnType.INTEGER,
    "TINYINT": ColumnType.INTEGER,
    "NUMBER": ColumnType.INTEGER,  # Oracle (also used for decimals)
    # String types
    "VARCHAR": ColumnType.STRING,
    "VARCHAR2": ColumnType.STRING,  # Oracle
    "CHAR": ColumnType.STRING,
    "TEXT": ColumnType.STRING,
    "CLOB": ColumnType.STRING,
    "NVARCHAR": ColumnType.STRING,
    "NCHAR": ColumnType.STRING,
    # Decimal types
    "DECIMAL": ColumnType.DECIMAL,
    "NUMERIC": ColumnType.DECIMAL,
    "FLOAT": ColumnType.DECIMAL,
    "DOUBLE": ColumnType.DECIMAL,
    "REAL": ColumnType.DECIMAL,
    "MONEY": ColumnType.DECIMAL,
    # Date/Time types
    "DATE": ColumnType.DATE,
    "DATETIME": ColumnType.DATETIME,
    "TIMESTAMP": ColumnType.DATETIME,
    "TIMESTAMPTZ": ColumnType.DATETIME,
    "TIMESTAMPLTZ": ColumnType.DATETIME,
    "TIME": ColumnType.DATETIME,
    # Boolean
    "BOOLEAN": ColumnType.BOOLEAN,
    "BOOL": ColumnType.BOOLEAN,
    "BIT": ColumnType.BOOLEAN,
    # Binary
    "BLOB": ColumnType.BLOB,
    "BYTEA": ColumnType.BLOB,
    "BINARY": ColumnType.BLOB,
    "VARBINARY": ColumnType.BLOB,
}


class SchemaInspector:
    """Parse DDL files and extract schema structure."""
    
    def __init__(self, dialect: str = "postgres"):
        """
        Initialize the schema inspector.
        
        Args:
            dialect: SQL dialect (postgres, mysql, oracle, sqlite)
        """
        self.dialect = dialect
    
    def parse_file(self, file_path: Path | str) -> CleanSchema:
        """
        Parse a DDL file and return structured schema.
        
        Args:
            file_path: Path to the DDL file
            
        Returns:
            CleanSchema with parsed tables and columns
        """
        with open(file_path) as f:
            return self.parse_string(f.read())
    
    def parse_string(self, ddl: str) -> CleanSchema:
        """
        Parse DDL string and return structured schema.
        
        Args:
            ddl: DDL SQL string
            
        Returns:
            CleanSchema with parsed tables and columns
        """
        # TODO: Implement using SQLGlot
        # This is a skeleton - see CURSOR_PROMPTS/01_SCHEMA_INSPECTOR.md for full implementation
        
        import sqlglot
        from sqlglot import exp
        
        tables = []
        foreign_keys = {}  # table.column -> (ref_table, ref_column)
        
        # Parse all statements
        try:
            statements = sqlglot.parse(ddl, read=self._map_dialect())
        except Exception as e:
            raise ValueError(f"Failed to parse DDL: {e}")
        
        for stmt in statements:
            if isinstance(stmt, exp.Create):
                table = self._extract_table(stmt)
                if table:
                    tables.append(table)
            elif isinstance(stmt, exp.Alter):
                # Handle ALTER TABLE ... ADD CONSTRAINT ... FOREIGN KEY
                fk_info = self._extract_alter_fk(stmt)
                if fk_info:
                    foreign_keys.update(fk_info)
        
        # Apply foreign key constraints from ALTER statements
        for table in tables:
            for col in table.columns:
                key = f"{table.name}.{col.name}"
                if key in foreign_keys:
                    col.is_foreign_key = True
                    col.references_table, col.references_column = foreign_keys[key]
        
        return CleanSchema(dialect=self.dialect, tables=tables)
    
    def _map_dialect(self) -> str:
        """Map our dialect names to SQLGlot dialect names."""
        mapping = {
            "postgres": "postgres",
            "mysql": "mysql",
            "oracle": "oracle",
            "sqlite": "sqlite",
        }
        return mapping.get(self.dialect, "postgres")
    
    def _extract_table(self, create_stmt: "exp.Create") -> Table | None:
        """Extract table information from CREATE TABLE statement."""
        from sqlglot import exp
        
        # SQLGlot wraps CREATE TABLE as Create(this=Schema(this=Table, expressions=[...]))
        table_expr = create_stmt.this
        if isinstance(table_expr, exp.Schema):
            table_expr = table_expr.this
        if not isinstance(table_expr, exp.Table):
            return None
        
        table_name = table_expr.name
        columns = []
        primary_keys = []
        
        # Get schema (column definitions) - from Create.this (Schema) or find
        schema = create_stmt.this if isinstance(create_stmt.this, exp.Schema) else create_stmt.find(exp.Schema)
        if not schema:
            return None
        
        for expr in schema.expressions:
            if isinstance(expr, exp.ColumnDef):
                col = self._extract_column(expr)
                if col:
                    columns.append(col)
                    if col.is_primary_key:
                        primary_keys.append(col.name)
            
            elif isinstance(expr, exp.PrimaryKey):
                # Handle PRIMARY KEY (col1, col2) constraint
                for col_expr in expr.expressions:
                    if hasattr(col_expr, 'name'):
                        pk_name = col_expr.name
                        # Mark the column as PK
                        for c in columns:
                            if c.name == pk_name:
                                c.is_primary_key = True
                                if pk_name not in primary_keys:
                                    primary_keys.append(pk_name)
            
            elif isinstance(expr, exp.ForeignKey):
                # Handle FOREIGN KEY constraint
                fk_cols = [c.name for c in expr.expressions if hasattr(c, 'name')]
                ref = expr.find(exp.Reference)
                if ref and fk_cols:
                    ref_table = ref.this.name if hasattr(ref.this, 'name') else str(ref.this)
                    ref_cols = [c.name for c in ref.expressions if hasattr(c, 'name')]
                    
                    for i, fk_col in enumerate(fk_cols):
                        for c in columns:
                            if c.name == fk_col:
                                c.is_foreign_key = True
                                c.references_table = ref_table
                                c.references_column = ref_cols[i] if i < len(ref_cols) else None
        
        return Table(name=table_name, columns=columns, primary_key=primary_keys)
    
    def _extract_column(self, col_def: "exp.ColumnDef") -> Column | None:
        """Extract column information from column definition."""
        from sqlglot import exp
        
        name = col_def.name
        
        # Get data type
        data_type = ColumnType.UNKNOWN
        dtype_expr = col_def.find(exp.DataType)
        if dtype_expr:
            type_name = dtype_expr.this.name if hasattr(dtype_expr.this, 'name') else str(dtype_expr.this)
            type_name = type_name.upper()
            data_type = TYPE_MAPPING.get(type_name, ColumnType.UNKNOWN)
            
            # Handle NUMBER with precision for Oracle
            if type_name == "NUMBER" and dtype_expr.expressions:
                # NUMBER(12,2) = decimal, NUMBER(10) = integer
                if len(dtype_expr.expressions) >= 2:
                    data_type = ColumnType.DECIMAL
        
        # Check constraints
        nullable = True
        is_primary_key = False
        is_foreign_key = False
        references_table = None
        references_column = None
        
        for constraint in col_def.find_all(exp.ColumnConstraint):
            kind_str = str(getattr(constraint, "kind", constraint) or "").upper()
            if "NOT NULL" in kind_str:
                nullable = False
            elif "PRIMARY" in kind_str:
                is_primary_key = True
                nullable = False
        
        # Check for inline REFERENCES
        ref = col_def.find(exp.Reference)
        if ref:
            is_foreign_key = True
            # ref.this can be Table (has .name) or Schema (has .this.this for table name)
            if hasattr(ref.this, "name") and ref.this.name:
                references_table = ref.this.name
            elif hasattr(ref.this, "this"):
                # Schema: ref.this.this is Identifier with .this = table name
                sub = ref.this.this
                references_table = getattr(sub, "name", None) or getattr(sub, "this", str(sub))
            if ref.expressions:
                first = ref.expressions[0]
                references_column = getattr(first, "name", None) or getattr(first, "this", str(first))
        
        return Column(
            name=name,
            data_type=data_type,
            nullable=nullable,
            is_primary_key=is_primary_key,
            is_foreign_key=is_foreign_key,
            references_table=references_table,
            references_column=references_column,
        )
    
    def _extract_alter_fk(self, alter_stmt: "exp.Alter") -> dict[str, tuple[str, str]] | None:
        """Extract foreign key info from ALTER TABLE statement."""
        from sqlglot import exp
        
        result = {}
        
        table_name = alter_stmt.this.name if hasattr(alter_stmt.this, 'name') else None
        if not table_name:
            return None
        
        for action in alter_stmt.find_all(exp.AddConstraint):
            fk = action.find(exp.ForeignKey)
            if fk:
                fk_cols = [c.name for c in fk.expressions if hasattr(c, 'name')]
                ref = fk.find(exp.Reference)
                if ref and fk_cols:
                    if hasattr(ref.this, "name") and ref.this.name:
                        ref_table = ref.this.name
                    elif hasattr(ref.this, "this"):
                        sub = ref.this.this
                        ref_table = getattr(sub, "name", None) or getattr(sub, "this", str(sub))
                    else:
                        ref_table = str(ref.this).split()[0] if str(ref.this) else ""
                    ref_cols = [getattr(c, "name", None) or getattr(c, "this", "") for c in ref.expressions]
                    for i, fk_col in enumerate(fk_cols):
                        ref_col = ref_cols[i] if i < len(ref_cols) else None
                        result[f"{table_name}.{fk_col}"] = (ref_table, ref_col)
        
        return result if result else None


# Convenience export
__all__ = ["SchemaInspector"]
