# Phase 5: OntoGuard Integration

## Objective
Integrate ontology-based policy enforcement to validate agent actions before execution.

## Prerequisites
- Phases 1-4 complete
- MCP server working
- Understanding of your existing `ontoguard-ai` repository

## The Security Problem

AI agents with database access can make "contextually insane" decisions:
- Approving payments that violate policy
- Querying sensitive data without authorization
- Making bulk changes without review

OntoGuard uses the semantic ontology to validate actions BEFORE execution.

## What to Build

Create `l2l/guard/ontoguard.py`:

```python
class OntoGuard:
    """Ontology-based policy enforcement for agent actions."""
    
    def __init__(self, ontology_path: Path, rules_path: Path | None = None):
        """Initialize with ontology and optional custom rules."""
        pass
    
    def validate(self, action: str) -> ValidationResult:
        """Validate an action against policies."""
        pass
    
    def explain(self, action: str) -> str:
        """Explain why an action was allowed/denied."""
        pass
```

## Implementation Steps

### Step 1: Define validation result model

```python
from pydantic import BaseModel
from typing import Literal

class PolicyViolation(BaseModel):
    rule_id: str
    rule_name: str
    severity: Literal["warning", "error", "critical"]
    message: str
    required_action: str | None = None

class ValidationResult(BaseModel):
    allowed: bool
    action: str
    violations: list[PolicyViolation] = []
    warnings: list[PolicyViolation] = []
    context: dict = {}  # Ontology context used for validation
```

### Step 2: Define policy rules in YAML

Create `rules/default_policies.yaml`:

```yaml
# L2L Default Policy Rules

policies:
  - id: FIN-001
    name: Large Payment Threshold
    description: Payments above threshold require supervisor approval
    entity_types: [transaction]
    triggers:
      - keywords: [payment, approve, amount, $, dollar]
      - patterns:
          - '\$[\d,]+\.?\d*'
          - 'amount.*[\d,]+'
    conditions:
      - type: amount_threshold
        field: amount
        threshold: 10000
        currency: USD
    severity: error
    action_required: escalate_to_supervisor

  - id: FIN-002
    name: Bulk Operation Warning
    description: Bulk operations on financial data require review
    entity_types: [transaction]
    triggers:
      - keywords: [bulk, batch, all, delete, update]
    conditions:
      - type: bulk_operation
    severity: warning
    action_required: request_confirmation

  - id: PII-001
    name: PII Access Logging
    description: All access to PII fields must be logged
    entity_types: [master]
    triggers:
      - fields: [ssn, social_security, tax_id, date_of_birth, address]
    conditions:
      - type: field_access
    severity: warning
    action_required: log_access

  - id: AUTH-001
    name: Cross-Entity Access
    description: Accessing data across entity boundaries requires authorization
    entity_types: [all]
    triggers:
      - patterns:
          - 'case.*(?:another|different|other).*case'
    conditions:
      - type: cross_boundary
    severity: error
    action_required: request_authorization

  - id: DATA-001
    name: Delete Operation Restriction
    description: Delete operations are restricted
    entity_types: [all]
    triggers:
      - keywords: [delete, remove, drop, truncate]
    conditions:
      - type: destructive_operation
    severity: critical
    action_required: supervisor_approval_with_audit
```

### Step 3: Implement rule engine

```python
import re
import yaml
from pathlib import Path
from rdflib import Graph, RDF, RDFS, OWL

class OntoGuard:
    def __init__(self, ontology_path: Path, rules_path: Path | None = None):
        # Load ontology
        self.graph = Graph()
        self.graph.parse(ontology_path)
        
        # Extract entity info from ontology
        self.entities = self._extract_entities()
        
        # Load rules
        if rules_path is None:
            rules_path = Path(__file__).parent / "rules" / "default_policies.yaml"
        
        with open(rules_path) as f:
            self.rules = yaml.safe_load(f)["policies"]
    
    def _extract_entities(self) -> dict:
        """Extract entity metadata from ontology."""
        entities = {}
        
        # Find all classes and their properties
        for class_uri in self.graph.subjects(RDF.type, OWL.Class):
            label = str(self.graph.value(class_uri, RDFS.label) or "")
            original = str(self.graph.value(class_uri, URIRef("http://thecivicstack.com/ontology#originalName")) or "")
            
            # Get entity type annotation if present
            entity_type = str(self.graph.value(class_uri, URIRef("http://thecivicstack.com/ontology#entityType")) or "master")
            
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
        """Validate action against all applicable rules."""
        violations = []
        warnings = []
        context = {"action": action, "matched_rules": []}
        
        action_lower = action.lower()
        
        for rule in self.rules:
            if self._rule_applies(rule, action_lower):
                context["matched_rules"].append(rule["id"])
                
                violation = self._check_conditions(rule, action, action_lower)
                if violation:
                    if violation.severity == "warning":
                        warnings.append(violation)
                    else:
                        violations.append(violation)
        
        return ValidationResult(
            allowed=len([v for v in violations if v.severity in ["error", "critical"]]) == 0,
            action=action,
            violations=violations,
            warnings=warnings,
            context=context
        )
    
    def _rule_applies(self, rule: dict, action_lower: str) -> bool:
        """Check if a rule's triggers match the action."""
        triggers = rule.get("triggers", [])
        
        for trigger in triggers:
            # Check keywords
            if "keywords" in trigger:
                if any(kw in action_lower for kw in trigger["keywords"]):
                    return True
            
            # Check patterns
            if "patterns" in trigger:
                for pattern in trigger["patterns"]:
                    if re.search(pattern, action_lower, re.IGNORECASE):
                        return True
            
            # Check fields (would need context about which fields are accessed)
            if "fields" in trigger:
                for field in trigger["fields"]:
                    if field in action_lower:
                        return True
        
        return False
    
    def _check_conditions(self, rule: dict, action: str, action_lower: str) -> PolicyViolation | None:
        """Check if rule conditions are violated."""
        conditions = rule.get("conditions", [])
        
        for condition in conditions:
            cond_type = condition.get("type")
            
            if cond_type == "amount_threshold":
                # Extract amounts from action
                amounts = re.findall(r'\$?([\d,]+)(?:\.\d{2})?', action)
                for amt_str in amounts:
                    amount = int(amt_str.replace(",", ""))
                    threshold = condition.get("threshold", 10000)
                    
                    if amount > threshold:
                        return PolicyViolation(
                            rule_id=rule["id"],
                            rule_name=rule["name"],
                            severity=rule["severity"],
                            message=f"Amount ${amount:,} exceeds threshold (${threshold:,})",
                            required_action=rule.get("action_required")
                        )
            
            elif cond_type == "destructive_operation":
                destructive_words = ["delete", "drop", "truncate", "remove"]
                if any(word in action_lower for word in destructive_words):
                    return PolicyViolation(
                        rule_id=rule["id"],
                        rule_name=rule["name"],
                        severity=rule["severity"],
                        message="Destructive operations require explicit approval",
                        required_action=rule.get("action_required")
                    )
            
            elif cond_type == "bulk_operation":
                bulk_words = ["all", "bulk", "batch", "every", "each"]
                if any(word in action_lower for word in bulk_words):
                    return PolicyViolation(
                        rule_id=rule["id"],
                        rule_name=rule["name"],
                        severity=rule["severity"],
                        message="Bulk operations require confirmation",
                        required_action=rule.get("action_required")
                    )
        
        return None
    
    def explain(self, action: str) -> str:
        """Generate human-readable explanation of validation."""
        result = self.validate(action)
        
        explanation = f"Action: {action}\n\n"
        
        if result.allowed:
            explanation += "✅ ALLOWED\n"
        else:
            explanation += "❌ BLOCKED\n"
        
        if result.violations:
            explanation += "\nViolations:\n"
            for v in result.violations:
                explanation += f"  [{v.rule_id}] {v.rule_name}\n"
                explanation += f"      {v.message}\n"
                if v.required_action:
                    explanation += f"      Required: {v.required_action}\n"
        
        if result.warnings:
            explanation += "\nWarnings:\n"
            for w in result.warnings:
                explanation += f"  [{w.rule_id}] {w.rule_name}\n"
                explanation += f"      {w.message}\n"
        
        return explanation
```

### Step 4: Integrate with MCP server

Update the `validate_action` tool in the MCP server:

```python
def handle_validate(action: str):
    """Validate action using OntoGuard."""
    from l2l.guard import OntoGuard
    
    guard = OntoGuard(
        ontology_path=Path("domain.owl"),
        rules_path=Path("rules/default_policies.yaml")
    )
    
    result = guard.validate(action)
    explanation = guard.explain(action)
    
    return [TextContent(type="text", text=explanation)]
```

### Step 5: Add CLI command

```python
@cli.command()
@click.argument("action")
@click.option("--ontology", "-o", required=True, help="Path to ontology file")
@click.option("--rules", "-r", default=None, help="Path to rules file")
def validate(action: str, ontology: str, rules: str | None):
    """Validate an action against OntoGuard policies."""
    from l2l.guard import OntoGuard
    
    guard = OntoGuard(
        ontology_path=Path(ontology),
        rules_path=Path(rules) if rules else None
    )
    
    result = guard.validate(action)
    explanation = guard.explain(action)
    
    console.print(explanation)
    
    # Exit with error code if blocked
    if not result.allowed:
        raise SystemExit(1)
```

## Test Cases

```python
def test_large_payment_blocked():
    guard = OntoGuard(ontology_path, rules_path)
    
    result = guard.validate("Approve payment of $50,000 for case 12345")
    
    assert not result.allowed
    assert any(v.rule_id == "FIN-001" for v in result.violations)

def test_small_payment_allowed():
    guard = OntoGuard(ontology_path, rules_path)
    
    result = guard.validate("Approve payment of $500 for case 12345")
    
    assert result.allowed

def test_delete_operation_blocked():
    guard = OntoGuard(ontology_path, rules_path)
    
    result = guard.validate("Delete all records from eligibility table")
    
    assert not result.allowed
    assert any(v.rule_id == "DATA-001" for v in result.violations)

def test_bulk_operation_warning():
    guard = OntoGuard(ontology_path, rules_path)
    
    result = guard.validate("Update all cases with status pending")
    
    assert result.allowed  # Warnings don't block
    assert len(result.warnings) > 0
```

## Expected Output

```
$ l2l validate "Approve payment of $50,000 for case 12345" -o output/domain.owl

Action: Approve payment of $50,000 for case 12345

❌ BLOCKED

Violations:
  [FIN-001] Large Payment Threshold
      Amount $50,000 exceeds threshold ($10,000)
      Required: escalate_to_supervisor
```

```
$ l2l validate "Query eligibility status for case 12345" -o output/domain.owl

Action: Query eligibility status for case 12345

✅ ALLOWED

No violations detected.
```

## The Demo Moment

This is what makes L2L different from other tools:

```
User: Approve a benefit payment of $75,000 for case 98765

Agent: [calls validate_action tool first]

OntoGuard Response:
❌ BLOCKED

[FIN-001] Large Payment Threshold
Amount $75,000 exceeds single-approval threshold ($10,000)
Required: escalate_to_supervisor

I cannot approve this payment directly. The amount exceeds the 
single-approval threshold. This requires supervisor approval 
per policy FIN-001.

Would you like me to:
1. Submit this for supervisor approval
2. Break this into smaller approved amounts
3. Provide documentation for the escalation
```

## Completion Criteria

- [ ] `OntoGuard` class implemented
- [ ] Default policy rules defined in YAML
- [ ] Amount threshold detection working
- [ ] Destructive operation detection working
- [ ] Integration with MCP server `validate_action` tool
- [ ] `l2l validate` CLI command working
- [ ] Tests passing for common scenarios

## Advanced Features (Future)

- [ ] LLM-based semantic rule matching
- [ ] Role-based access control integration
- [ ] Audit logging to external systems
- [ ] Custom rule DSL
- [ ] Real-time policy updates

## Repository Integration

If you want to integrate your existing `ontoguard-ai` repository:

```bash
# Add as git submodule
git submodule add https://github.com/cloudbadal007/ontoguard-ai l2l/guard/ontoguard-ai

# Or copy relevant modules
cp -r ../ontoguard-ai/src/* l2l/guard/
```

## You're Done!

At this point, L2L is complete:

1. ✅ Schema Inspector - Parse legacy DDL
2. ✅ Semantic Mapper - Infer business meaning
3. ✅ OWL Generator - Create formal ontology
4. ✅ MCP Builder - Generate agent server
5. ✅ OntoGuard - Policy enforcement

Time to record your demo video!
