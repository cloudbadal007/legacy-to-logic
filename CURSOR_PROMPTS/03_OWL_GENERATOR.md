# Phase 3: OWL Ontology Generator

## Objective
Convert semantic mappings into a formal OWL ontology that AI agents can use for reasoning.

## Prerequisites
- Phase 1 (Schema Inspector) complete
- Phase 2 (Semantic Mapper) complete
- `SemanticMapping` list available

## What to Build

Create `l2l/ontology/owl_generator.py` with:

```python
class OWLGenerator:
    """Generate OWL ontology from semantic mappings."""
    
    def __init__(self, namespace: str = "http://thecivicstack.com/ontology#"):
        """Initialize with ontology namespace."""
        pass
    
    def generate(
        self, 
        schema: CleanSchema, 
        mappings: list[SemanticMapping]
    ) -> rdflib.Graph:
        """Generate OWL ontology from schema and mappings."""
        pass
    
    def save(self, graph: rdflib.Graph, output_path: Path):
        """Save ontology to file."""
        pass
```

## Implementation Steps

### Step 1: Set up RDFLib graph

```python
from rdflib import Graph, Namespace, RDF, RDFS, OWL, XSD, Literal, URIRef
from rdflib.namespace import NamespaceManager

class OWLGenerator:
    def __init__(self, namespace: str = "http://thecivicstack.com/ontology#"):
        self.ns = Namespace(namespace)
        self.graph = Graph()
        
        # Bind common prefixes
        self.graph.bind("owl", OWL)
        self.graph.bind("rdfs", RDFS)
        self.graph.bind("xsd", XSD)
        self.graph.bind("l2l", self.ns)
        
        # Declare this as an OWL Ontology
        self.graph.add((URIRef(namespace[:-1]), RDF.type, OWL.Ontology))
```

### Step 2: Map column types to XSD types

```python
TYPE_TO_XSD = {
    ColumnType.STRING: XSD.string,
    ColumnType.INTEGER: XSD.integer,
    ColumnType.DECIMAL: XSD.decimal,
    ColumnType.DATE: XSD.date,
    ColumnType.DATETIME: XSD.dateTime,
    ColumnType.BOOLEAN: XSD.boolean,
    ColumnType.BLOB: XSD.base64Binary,
    ColumnType.UNKNOWN: XSD.string,
}
```

### Step 3: Generate OWL classes from tables

```python
def _add_class(self, mapping: SemanticMapping):
    """Add an OWL class for a table."""
    class_uri = self.ns[mapping.inferred_name]
    
    # Declare as OWL Class
    self.graph.add((class_uri, RDF.type, OWL.Class))
    
    # Add label (human-readable name)
    self.graph.add((class_uri, RDFS.label, Literal(mapping.inferred_name)))
    
    # Add description
    self.graph.add((class_uri, RDFS.comment, Literal(mapping.description)))
    
    # Add original name as annotation (for traceability)
    self.graph.add((
        class_uri, 
        self.ns.originalName, 
        Literal(mapping.original_name)
    ))
```

### Step 4: Generate data properties from columns

```python
def _add_data_properties(self, mapping: SemanticMapping, table: Table):
    """Add OWL data properties for columns."""
    class_uri = self.ns[mapping.inferred_name]
    
    for col_map, col in zip(mapping.columns, table.columns):
        if col.is_foreign_key:
            continue  # Handle as object property instead
        
        prop_uri = self.ns[f"{mapping.inferred_name}.{col_map.inferred}"]
        
        # Declare as DatatypeProperty
        self.graph.add((prop_uri, RDF.type, OWL.DatatypeProperty))
        
        # Set domain (which class this belongs to)
        self.graph.add((prop_uri, RDFS.domain, class_uri))
        
        # Set range (data type)
        xsd_type = TYPE_TO_XSD.get(col.data_type, XSD.string)
        self.graph.add((prop_uri, RDFS.range, xsd_type))
        
        # Add labels
        self.graph.add((prop_uri, RDFS.label, Literal(col_map.inferred)))
        self.graph.add((prop_uri, RDFS.comment, Literal(col_map.description)))
        
        # Add original name
        self.graph.add((prop_uri, self.ns.originalName, Literal(col.name)))
```

### Step 5: Generate object properties from foreign keys

```python
def _add_object_properties(
    self, 
    mapping: SemanticMapping, 
    table: Table,
    all_mappings: dict[str, SemanticMapping]  # original_name -> mapping
):
    """Add OWL object properties for foreign keys."""
    class_uri = self.ns[mapping.inferred_name]
    
    for col_map, col in zip(mapping.columns, table.columns):
        if not col.is_foreign_key:
            continue
        
        # Get the target class
        target_original = col.references_table
        target_mapping = all_mappings.get(target_original)
        
        if not target_mapping:
            continue  # Skip if target not found
        
        target_uri = self.ns[target_mapping.inferred_name]
        
        # Create relationship name
        rel_name = f"has{target_mapping.inferred_name}"
        prop_uri = self.ns[rel_name]
        
        # Declare as ObjectProperty
        self.graph.add((prop_uri, RDF.type, OWL.ObjectProperty))
        
        # Set domain and range
        self.graph.add((prop_uri, RDFS.domain, class_uri))
        self.graph.add((prop_uri, RDFS.range, target_uri))
        
        # Add label
        self.graph.add((prop_uri, RDFS.label, Literal(f"has {target_mapping.inferred_name}")))
```

### Step 6: Main generate method

```python
def generate(
    self, 
    schema: CleanSchema, 
    mappings: list[SemanticMapping]
) -> Graph:
    """Generate complete OWL ontology."""
    
    # Create lookup dict for mappings
    mapping_dict = {m.original_name: m for m in mappings}
    table_dict = {t.name: t for t in schema.tables}
    
    # First pass: Add all classes
    for mapping in mappings:
        self._add_class(mapping)
    
    # Second pass: Add properties
    for mapping in mappings:
        table = table_dict.get(mapping.original_name)
        if table:
            self._add_data_properties(mapping, table)
            self._add_object_properties(mapping, table, mapping_dict)
    
    return self.graph

def save(self, output_path: Path, format: str = "xml"):
    """Save ontology to file."""
    self.graph.serialize(destination=str(output_path), format=format)
```

## OWL Output Structure

The generated OWL will look like:

```xml
<?xml version="1.0" encoding="utf-8"?>
<rdf:RDF
   xmlns:l2l="http://thecivicstack.com/ontology#"
   xmlns:owl="http://www.w3.org/2002/07/owl#"
   xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
   xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
   xmlns:xsd="http://www.w3.org/2001/XMLSchema#">

  <!-- Ontology declaration -->
  <owl:Ontology rdf:about="http://thecivicstack.com/ontology"/>

  <!-- Class: SocialBenefitEligibility -->
  <owl:Class rdf:about="http://thecivicstack.com/ontology#SocialBenefitEligibility">
    <rdfs:label>SocialBenefitEligibility</rdfs:label>
    <rdfs:comment>Stores eligibility determinations for social benefit programs</rdfs:comment>
    <l2l:originalName>TBL_ELIG_001X</l2l:originalName>
  </owl:Class>

  <!-- Data Property: citizenshipStatus -->
  <owl:DatatypeProperty rdf:about="http://thecivicstack.com/ontology#SocialBenefitEligibility.citizenshipStatus">
    <rdfs:domain rdf:resource="http://thecivicstack.com/ontology#SocialBenefitEligibility"/>
    <rdfs:range rdf:resource="http://www.w3.org/2001/XMLSchema#string"/>
    <rdfs:label>citizenshipStatus</rdfs:label>
    <l2l:originalName>CD_CIT_STAT</l2l:originalName>
  </owl:DatatypeProperty>

  <!-- Object Property: hasCaseHeader -->
  <owl:ObjectProperty rdf:about="http://thecivicstack.com/ontology#hasCaseHeader">
    <rdfs:domain rdf:resource="http://thecivicstack.com/ontology#SocialBenefitEligibility"/>
    <rdfs:range rdf:resource="http://thecivicstack.com/ontology#CaseHeader"/>
    <rdfs:label>has CaseHeader</rdfs:label>
  </owl:ObjectProperty>

</rdf:RDF>
```

## Validation

Add ontology validation:

```python
def validate(self) -> list[str]:
    """Validate the generated ontology."""
    errors = []
    
    # Check all classes have labels
    for s, p, o in self.graph.triples((None, RDF.type, OWL.Class)):
        labels = list(self.graph.objects(s, RDFS.label))
        if not labels:
            errors.append(f"Class {s} missing label")
    
    # Check all properties have domain and range
    for prop_type in [OWL.DatatypeProperty, OWL.ObjectProperty]:
        for s, p, o in self.graph.triples((None, RDF.type, prop_type)):
            domains = list(self.graph.objects(s, RDFS.domain))
            ranges = list(self.graph.objects(s, RDFS.range))
            if not domains:
                errors.append(f"Property {s} missing domain")
            if not ranges:
                errors.append(f"Property {s} missing range")
    
    return errors
```

## Test Cases

```python
def test_generate_simple_ontology():
    schema = CleanSchema(
        dialect="postgres",
        tables=[
            Table(name="users", columns=[
                Column(name="id", data_type=ColumnType.INTEGER, is_primary_key=True),
                Column(name="name", data_type=ColumnType.STRING)
            ])
        ]
    )
    
    mappings = [
        SemanticMapping(
            original_name="users",
            inferred_name="User",
            description="Application users",
            confidence=0.95,
            entity_type="master",
            columns=[
                ColumnMapping(original="id", inferred="userId", description="Primary key"),
                ColumnMapping(original="name", inferred="userName", description="User name")
            ]
        )
    ]
    
    generator = OWLGenerator()
    graph = generator.generate(schema, mappings)
    
    # Check class exists
    user_class = generator.ns["User"]
    assert (user_class, RDF.type, OWL.Class) in graph
    
    # Check data property exists
    name_prop = generator.ns["User.userName"]
    assert (name_prop, RDF.type, OWL.DatatypeProperty) in graph
```

## CLI Integration

Update `l2l scan` to generate ontology:

```python
@cli.command()
async def scan(input_path: str, output: str):
    # ... previous code ...
    
    # Generate ontology
    console.print("\n📐 Generating ontology...")
    generator = OWLGenerator()
    graph = generator.generate(schema, mappings)
    
    # Validate
    errors = generator.validate()
    if errors:
        for err in errors:
            console.print(f"  [yellow]⚠ {err}[/yellow]")
    
    # Save
    ontology_file = output_dir / "domain.owl"
    generator.save(ontology_file)
    console.print(f"   Ontology saved to {ontology_file}")
    
    # Stats
    classes = len(list(graph.subjects(RDF.type, OWL.Class)))
    data_props = len(list(graph.subjects(RDF.type, OWL.DatatypeProperty)))
    obj_props = len(list(graph.subjects(RDF.type, OWL.ObjectProperty)))
    
    console.print(f"   {classes} Classes, {data_props} DataProperties, {obj_props} ObjectProperties")
```

## Expected Output

```
$ l2l scan samples/sample_legacy_schema.sql

🔍 Scanning schema...
   Found 47 tables, 312 columns, 23 foreign keys

🧠 Inferring semantics...
   ... (47 mappings)

📐 Generating ontology...
   47 Classes, 289 DataProperties, 23 ObjectProperties
   Ontology saved to output/domain.owl

✅ Legacy schema is now semantically mapped!
```

## Completion Criteria

- [ ] `OWLGenerator` class created
- [ ] Classes generated from tables
- [ ] DataProperties generated from columns
- [ ] ObjectProperties generated from foreign keys
- [ ] Original names preserved as annotations
- [ ] Ontology validates (no missing domains/ranges)
- [ ] OWL file saves correctly
- [ ] Can be opened in Protégé (manual test)

## Next Phase

Once this works, proceed to `CURSOR_PROMPTS/04_MCP_BUILDER.md`
