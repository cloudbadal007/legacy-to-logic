"""
OntoGuard Module

Ontology-based policy enforcement for AI agent actions.
"""

import re
from pathlib import Path
from typing import Any

import yaml
from rdflib import Graph, RDF, OWL, RDFS, URIRef

from l2l.models import PolicyViolation, ValidationResult


# Default policies if no rules file provided
DEFAULT_POLICIES = {
    "policies": [
        {
            "id": "FIN-001",
            "name": "Large Payment Threshold",
            "description": "Payments above threshold require supervisor approval",
            "triggers": {
                "keywords": ["payment", "approve", "amount", "$", "dollar", "pay"]
            },
            "conditions": [
                {"type": "amount_threshold", "threshold": 10000}
            ],
            "severity": "error",
            "action_required": "escalate_to_supervisor"
        },
        {
            "id": "FIN-002",
            "name": "Bulk Operation Warning",
            "description": "Bulk operations on financial data require review",
            "triggers": {
                "keywords": ["bulk", "batch", "all", "every", "each", "mass"]
            },
            "conditions": [
                {"type": "bulk_operation"}
            ],
            "severity": "warning",
            "action_required": "request_confirmation"
        },
        {
            "id": "DATA-001",
            "name": "Delete Operation Restriction",
            "description": "Delete operations are restricted",
            "triggers": {
                "keywords": ["delete", "remove", "drop", "truncate", "purge"]
            },
            "conditions": [
                {"type": "destructive_operation"}
            ],
            "severity": "critical",
            "action_required": "supervisor_approval_with_audit"
        },
        {
            "id": "PII-001",
            "name": "PII Access Logging",
            "description": "All access to PII fields must be logged",
            "triggers": {
                "keywords": ["ssn", "social security", "tax id", "date of birth", "dob", "address"]
            },
            "conditions": [
                {"type": "pii_access"}
            ],
            "severity": "warning",
            "action_required": "log_access"
        },
        {
            "id": "AUTH-001",
            "name": "Cross-Case Access",
            "description": "Accessing data across case boundaries requires authorization",
            "triggers": {
                "patterns": [
                    r"case.*(?:another|different|other).*case",
                    r"access.*different.*record"
                ]
            },
            "conditions": [
                {"type": "cross_boundary"}
            ],
            "severity": "error",
            "action_required": "request_authorization"
        }
    ]
}


class OntoGuard:
    """Ontology-based policy enforcement for agent actions."""
    
    def __init__(
        self, 
        ontology_path: Path | None = None, 
        rules_path: Path | None = None
    ):
        """
        Initialize OntoGuard.
        
        Args:
            ontology_path: Path to OWL ontology file (optional)
            rules_path: Path to custom rules YAML file (optional)
        """
        # Load ontology if provided
        self.graph = None
        self.entities = {}
        if ontology_path and Path(ontology_path).exists():
            self.graph = Graph()
            self.graph.parse(ontology_path)
            self.entities = self._extract_entities()
        
        # Load rules
        if rules_path and Path(rules_path).exists():
            with open(rules_path) as f:
                self.policies = yaml.safe_load(f)["policies"]
        else:
            self.policies = DEFAULT_POLICIES["policies"]
    
    def _extract_entities(self) -> dict[str, dict]:
        """Extract entity metadata from ontology."""
        entities = {}
        
        if not self.graph:
            return entities
        
        ns = "http://thecivicstack.com/ontology#"
        
        for class_uri in self.graph.subjects(RDF.type, OWL.Class):
            label = str(self.graph.value(class_uri, RDFS.label) or "")
            original = str(self.graph.value(class_uri, URIRef(f"{ns}originalName")) or "")
            entity_type = str(self.graph.value(class_uri, URIRef(f"{ns}entityType")) or "master")
            
            if label:
                entities[label.lower()] = {
                    "uri": str(class_uri),
                    "label": label,
                    "original": original,
                    "entity_type": entity_type
                }
                
                if original:
                    entities[original.lower()] = entities[label.lower()]
        
        return entities
    
    def validate(self, action: str) -> ValidationResult:
        """
        Validate action against all applicable rules.
        
        Args:
            action: Description of the action to validate
            
        Returns:
            ValidationResult with violations and warnings
        """
        violations = []
        warnings = []
        context = {
            "action": action, 
            "matched_rules": [],
            "entities_referenced": []
        }
        
        action_lower = action.lower()
        
        # Check for entity references
        for entity_name, entity_info in self.entities.items():
            if entity_name in action_lower:
                context["entities_referenced"].append(entity_info)
        
        # Check each policy
        for policy in self.policies:
            if self._rule_triggers(policy, action_lower):
                context["matched_rules"].append(policy["id"])
                
                violation = self._check_conditions(policy, action, action_lower)
                if violation:
                    if violation.severity == "warning":
                        warnings.append(violation)
                    else:
                        violations.append(violation)
        
        # Determine if action is allowed
        has_blocking = any(v.severity in ["error", "critical"] for v in violations)
        
        return ValidationResult(
            allowed=not has_blocking,
            action=action,
            violations=violations,
            warnings=warnings,
            context=context
        )
    
    def _rule_triggers(self, policy: dict, action_lower: str) -> bool:
        """Check if a policy's triggers match the action."""
        triggers = policy.get("triggers", {})
        
        # Check keywords
        keywords = triggers.get("keywords", [])
        if any(kw.lower() in action_lower for kw in keywords):
            return True
        
        # Check regex patterns
        patterns = triggers.get("patterns", [])
        for pattern in patterns:
            if re.search(pattern, action_lower, re.IGNORECASE):
                return True
        
        return False
    
    def _check_conditions(
        self, 
        policy: dict, 
        action: str, 
        action_lower: str
    ) -> PolicyViolation | None:
        """Check if policy conditions are violated."""
        conditions = policy.get("conditions", [])
        
        for condition in conditions:
            cond_type = condition.get("type")
            
            if cond_type == "amount_threshold":
                # Extract only explicit monetary amounts ($X or "payment of X") - not case IDs
                matches = re.findall(r'\$([\d,]+)(?:\.\d{2})?|(?:amount|payment|pay)\s+(?:of\s+)?\$?([\d,]+)', action, re.I)
                parsed = []
                for m in matches:
                    amt_str = m[0] or m[1] if isinstance(m, tuple) else m
                    if amt_str:
                        parsed.append(int(amt_str.replace(",", "")))
                threshold = condition.get("threshold", 10000)
                
                for amount in parsed:
                    if amount > threshold:
                        return PolicyViolation(
                            rule_id=policy["id"],
                            rule_name=policy["name"],
                            severity=policy["severity"],
                            message=f"Amount ${amount:,} exceeds threshold (${threshold:,})",
                            required_action=policy.get("action_required")
                        )
            
            elif cond_type == "destructive_operation":
                destructive_words = ["delete", "drop", "truncate", "remove", "purge"]
                if any(word in action_lower for word in destructive_words):
                    return PolicyViolation(
                        rule_id=policy["id"],
                        rule_name=policy["name"],
                        severity=policy["severity"],
                        message="Destructive operations require explicit approval",
                        required_action=policy.get("action_required")
                    )
            
            elif cond_type == "bulk_operation":
                bulk_words = ["all", "bulk", "batch", "every", "each", "mass"]
                if any(word in action_lower for word in bulk_words):
                    return PolicyViolation(
                        rule_id=policy["id"],
                        rule_name=policy["name"],
                        severity=policy["severity"],
                        message="Bulk operations require confirmation",
                        required_action=policy.get("action_required")
                    )
            
            elif cond_type == "pii_access":
                return PolicyViolation(
                    rule_id=policy["id"],
                    rule_name=policy["name"],
                    severity=policy["severity"],
                    message="PII access must be logged and audited",
                    required_action=policy.get("action_required")
                )
            
            elif cond_type == "cross_boundary":
                return PolicyViolation(
                    rule_id=policy["id"],
                    rule_name=policy["name"],
                    severity=policy["severity"],
                    message="Cross-boundary data access requires authorization",
                    required_action=policy.get("action_required")
                )
        
        return None
    
    def explain(self, action: str) -> str:
        """
        Generate human-readable explanation of validation.
        
        Args:
            action: Action to explain
            
        Returns:
            Formatted explanation string
        """
        result = self.validate(action)
        
        lines = [
            f"Action: {action}",
            "",
        ]
        
        if result.allowed:
            lines.append("✅ ALLOWED")
        else:
            lines.append("❌ BLOCKED")
        
        if result.violations:
            lines.append("")
            lines.append("Violations:")
            for v in result.violations:
                lines.append(f"  [{v.rule_id}] {v.rule_name}")
                lines.append(f"      Severity: {v.severity}")
                lines.append(f"      {v.message}")
                if v.required_action:
                    lines.append(f"      Required: {v.required_action}")
        
        if result.warnings:
            lines.append("")
            lines.append("Warnings:")
            for w in result.warnings:
                lines.append(f"  [{w.rule_id}] {w.rule_name}")
                lines.append(f"      {w.message}")
        
        if result.context.get("entities_referenced"):
            lines.append("")
            lines.append("Entities referenced:")
            for e in result.context["entities_referenced"]:
                lines.append(f"  - {e['label']} ({e['entity_type']})")
        
        return "\n".join(lines)


# Convenience export
__all__ = ["OntoGuard"]
