"""Standards engine component, plan sections 2.6, 3.2 and 4.

Component module in the plan module map: the engine holds no
state of its own and is a pure function of the record and the
standards given. It is called through the service layer
dispatch home, Service.engine, in the pinned call form
service.engine(record, standards), both positional.
"""
from typing import Any, Optional, Tuple

from touchstone.shapes import (
    DecisionRecord, FactEntry, OperationError, Standard,
)


def evaluate_condition(facts_by_name: Any, condition: Any) -> Tuple[bool, Optional[str]]:
    """Return (held, reason). Section 3.2 semantics, total."""
    fact = facts_by_name.get(condition.field_name)
    if fact is None:
        return (False, "missing_field")
    value = condition.value
    comparison = condition.comparison
    if comparison in ("eq", "ne"):
        if fact.tag != value.tag:
            return (False, "type_mismatch")
        held = fact == value
        return (held if comparison == "eq" else not held, None)
    if comparison in ("lt", "le", "gt", "ge"):
        if fact.tag != "Int" or value.tag != "Int":
            return (False, "type_mismatch")
        if comparison == "lt":
            return (fact.value < value.value, None)
        if comparison == "le":
            return (fact.value <= value.value, None)
        if comparison == "gt":
            return (fact.value > value.value, None)
        return (fact.value >= value.value, None)
    if comparison == "in_list":
        if value.tag != "TextList" or fact.tag != "Text":
            return (False, "type_mismatch")
        return (fact.value in value.value, None)
    if comparison == "text_contains":
        if fact.tag != "Text" or value.tag != "Text":
            return (False, "type_mismatch")
        return (value.value in fact.value, None)
    return (False, "type_mismatch")

class ConditionResult:
    """One condition outcome of the standards engine, section 3.2."""

    def __init__(self, held, reason):
        self.held = held
        self.reason = reason

class EngineResult:
    """One Standard outcome of the standards engine, section 3.2."""

    def __init__(self, standard, held, outcome, condition_results):
        self.standard = standard
        self.held = held
        self.outcome = outcome
        self.condition_results = list(condition_results)

def engine(service, record, standards, **extra):
    if extra:
        name = sorted(extra)[0]
        return OperationError(code="validation",
                              message="unknown field %s" % name,
                              field=name)
    if not isinstance(record, DecisionRecord):
        return OperationError(code="validation",
                              message="engine requires a DecisionRecord value",
                              field="record")
    facts_by_name = {}
    for fact in record.facts or []:
        if isinstance(fact, FactEntry):
            facts_by_name[fact.name] = fact.value
    results = []
    for standard in standards or []:
        condition_results = []
        held_all = True
        for condition in standard.conditions:
            held, reason = evaluate_condition(facts_by_name, condition)
            if held:
                reason = None
            condition_results.append(ConditionResult(held=held, reason=reason))
            if not held:
                held_all = False
        results.append(EngineResult(standard=standard, held=held_all,
                                    outcome=standard.outcome,
                                    condition_results=condition_results))
    return results
