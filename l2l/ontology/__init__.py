"""
OWL Ontology Generator Module

Converts semantic mappings into formal OWL ontology for AI reasoning.
"""

from pathlib import Path

from rdflib import Graph, Namespace, RDF, RDFS, OWL, XSD, Literal, URIRef
from rdflib.namespace import NamespaceManager

from l2l.models import CleanSchema, ColumnType, SemanticMapping


# Map column types to XSD types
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


class OWLGenerator:
    """Generate OWL ontology from semantic mappings."""
    
    def __init__(self, namespace: str = "http://thecivicstack.com/ontology#"):
        """
        Initialize the OWL generator.
        
        Args:
            namespace: Base namespace URI for the ontology
        """
        self.namespace_uri = namespace
        self.ns = Namespace(namespace)
        self.graph = Graph()
        
        # Bind common prefixes
        self.graph.bind("owl", OWL)
        self.graph.bind("rdfs", RDFS)
        self.graph.bind("xsd", XSD)
        self.graph.bind("l2l", self.ns)
        
        # Declare this as an OWL Ontology
        ontology_uri = URIRef(namespace.rstrip("#"))
        self.graph.add((ontology_uri, RDF.type, OWL.Ontology))
        self.graph.add((ontology_uri, RDFS.label, Literal("Legacy-to-Logic Generated Ontology")))
        self.graph.add((ontology_uri, RDFS.comment, Literal("Auto-generated ontology from legacy database schema")))
    
    def generate(
        self, 
        schema: CleanSchema, 
        mappings: list[SemanticMapping]
    ) -> Graph:
        """
        Generate OWL ontology from schema and mappings.
        
        Args:
            schema: Parsed database schema
            mappings: Semantic mappings for tables
            
        Returns:
            RDFLib Graph containing the ontology
        """
        # Create lookup dicts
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
    
    def _add_class(self, mapping: SemanticMapping):
        """Add an OWL class for a table."""
        class_uri = self.ns[mapping.inferred_name]
        
        # Declare as OWL Class
        self.graph.add((class_uri, RDF.type, OWL.Class))
        
        # Add labels and descriptions
        self.graph.add((class_uri, RDFS.label, Literal(mapping.inferred_name)))
        self.graph.add((class_uri, RDFS.comment, Literal(mapping.description)))
        
        # Add original name as annotation (for traceability)
        self.graph.add((class_uri, self.ns.originalName, Literal(mapping.original_name)))
        
        # Add entity type
        self.graph.add((class_uri, self.ns.entityType, Literal(mapping.entity_type)))
        
        # Add confidence score
        self.graph.add((class_uri, self.ns.confidence, Literal(mapping.confidence)))
    
    def _add_data_properties(self, mapping: SemanticMapping, table):
        """Add OWL data properties for columns."""
        class_uri = self.ns[mapping.inferred_name]
        
        # Create column mapping lookup
        col_mapping_dict = {cm.original_name: cm for cm in mapping.columns}
        
        for col in table.columns:
            # Skip foreign keys (handled as object properties)
            if col.is_foreign_key:
                continue
            
            # Get semantic mapping for this column
            col_map = col_mapping_dict.get(col.name)
            if not col_map:
                continue
            
            # Create property URI
            prop_uri = self.ns[f"{mapping.inferred_name}.{col_map.inferred_name}"]
            
            # Declare as DatatypeProperty
            self.graph.add((prop_uri, RDF.type, OWL.DatatypeProperty))
            
            # Set domain (which class this belongs to)
            self.graph.add((prop_uri, RDFS.domain, class_uri))
            
            # Set range (data type)
            xsd_type = TYPE_TO_XSD.get(col.data_type, XSD.string)
            self.graph.add((prop_uri, RDFS.range, xsd_type))
            
            # Add labels
            self.graph.add((prop_uri, RDFS.label, Literal(col_map.inferred_name)))
            self.graph.add((prop_uri, RDFS.comment, Literal(col_map.description)))
            
            # Add original name
            self.graph.add((prop_uri, self.ns.originalName, Literal(col.name)))
    
    def _add_object_properties(
        self, 
        mapping: SemanticMapping, 
        table,
        all_mappings: dict[str, SemanticMapping]
    ):
        """Add OWL object properties for foreign keys."""
        class_uri = self.ns[mapping.inferred_name]
        
        for col in table.columns:
            if not col.is_foreign_key or not col.references_table:
                continue
            
            # Get the target class mapping
            target_mapping = all_mappings.get(col.references_table)
            if not target_mapping:
                continue
            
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
            
            # Add original column name for reference
            self.graph.add((prop_uri, self.ns.originalColumn, Literal(col.name)))
    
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
    
    def get_stats(self) -> dict:
        """Get statistics about the generated ontology."""
        classes = len(list(self.graph.subjects(RDF.type, OWL.Class)))
        data_props = len(list(self.graph.subjects(RDF.type, OWL.DatatypeProperty)))
        obj_props = len(list(self.graph.subjects(RDF.type, OWL.ObjectProperty)))
        
        return {
            "classes": classes,
            "data_properties": data_props,
            "object_properties": obj_props,
            "total_triples": len(self.graph),
        }
    
    def save(self, output_path: Path | str, format: str = "xml"):
        """
        Save ontology to file.
        
        Args:
            output_path: Path to save the ontology
            format: Serialization format (xml, turtle, n3, etc.)
        """
        self.graph.serialize(destination=str(output_path), format=format)


# Convenience export
__all__ = ["OWLGenerator"]
