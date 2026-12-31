"""Conformance component, plan sections 2.6, 4 and 7, Slice 3.

Component module in the plan module map: conformance records
a verdict for a captured record against the promoted standards
given, under the section 2.6 mapping. It is called through
the service layer dispatch home, Service.conformance, in the
pinned call form service.conformance(record_id, standards,
position), all positional, and its recorded results are read
back by Service.conformance_result.
"""
from touchstone.shapes import (
    ConformanceResult, DecisionRecord, FactEntry, OperationError,
)

def conformance(service, record_id, standards, position, **extra):
    if extra:
        name = sorted(extra)[0]
        return OperationError(code="validation",
                              message="unknown field %s" % name,
                              field=name)
    plain = service._record_plain_by_id(record_id)
    if plain is None:
        return OperationError(code="validation",
                              message="unknown record %s" % record_id,
                              field="record_id")
    standards_empty = not plain.get("standards")
    supporting = []
    if standards_empty:
        verdict = "novel"
    else:
        record_value = service._decision_record_value(plain, position)
        if isinstance(record_value, OperationError):
            return record_value
        promoted = [standard for standard in standards or []
                    if getattr(standard, "status", None) == "promoted"]
        engine_results = service.engine(record_value, promoted)
        holding = [result for result in engine_results if result.held]
        if not holding:
            verdict = "novel"
        else:
            outcomes = [result.outcome for result in holding]
            proposed = plain.get("proposed_kind")
            if len(set(outcomes)) > 1 or any(
                    outcome != proposed for outcome in outcomes):
                verdict = "conflict"
            else:
                verdict = "agree"
            for result in holding:
                for case_id in result.standard.source_case_ids:
                    if case_id not in supporting:
                        supporting.append(case_id)
    service._result_counter += 1
    result = ConformanceResult(
        result_id="result-%s" % service._result_counter,
        record_id=record_id, verdict=verdict,
        supporting_case_ids=supporting,
        standards_empty=standards_empty, position=position)
    service.results[result.result_id] = result
    return result

def decision_record_value(service, plain, position):
    from touchstone.service import _fact_value
    facts = []
    for fact in plain.get("facts") or []:
        if isinstance(fact, FactEntry):
            facts.append(fact)
            continue
        if not isinstance(fact, dict):
            return OperationError(code="validation",
                                  message="facts entry is not a fact entry",
                                  field="facts")
        value = _fact_value(fact.get("value"))
        if value is None:
            return OperationError(code="validation",
                                  message="facts entry value is not a fact value",
                                  field="facts")
        facts.append(FactEntry(fact.get("name"), value))
    try:
        return DecisionRecord(
            record_id=plain.get("record_id"),
            proposer_id=plain.get("proposer_id"),
            facts=facts,
            standards=[tuple(pair) for pair in plain.get("standards") or []],
            proposed_text=plain.get("proposed_text"),
            proposed_reason=plain.get("proposed_reason"),
            proposed_kind=plain.get("proposed_kind"),
            supersedes_id=plain.get("supersedes_id"),
            position=position,
            domain_name=plain.get("domain_name"))
    except OperationError as err:
        return err

def conformance_result(service, result_id):
    result = service.results.get(result_id)
    if result is None:
        return OperationError(code="validation",
                              message="unknown conformance result %s" % result_id,
                              field="result_id")
    return result
