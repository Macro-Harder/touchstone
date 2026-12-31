"""Disposition component, plan sections 3.3, 4 and 7, Slice 2.

Component module in the plan module map: disposition records
one disposition act for a captured record, creates its draft
EvalCase, and records refusals in the section 2.5 form. It is
called through the service layer dispatch home,
Service.disposition.
"""
from touchstone.shapes import (
    OperationError,
)

def disposition(service, record_id, kind=None, operator_id=None,
                reason=None, resulting_text=None, merged_from_ids=None,
                merged_from_record_ids=None, **extra):
    from touchstone.service import KINDS
    if extra:
        name = sorted(extra)[0]
        return OperationError(code="validation",
                              message="unknown field %s" % name, field=name)
    if merged_from_ids is None:
        merged_from_ids = merged_from_record_ids
    plain = service._record_plain_by_id(record_id)
    if plain is None:
        return OperationError(code="validation",
                              message="unknown record %s" % record_id,
                              field="record_id")
    if kind not in KINDS:
        return OperationError(code="validation",
                              message="disposition kind outside closed set",
                              field="kind")
    if kind in ("edit", "merge") and resulting_text is None:
        return OperationError(code="validation",
                              message="resulting text required for %s" % kind,
                              field="resulting_text")
    if kind not in ("edit", "merge") and resulting_text is not None:
        return OperationError(code="validation",
                              message="resulting text only for edit or merge",
                              field="resulting_text")
    if service.get_disposition(record_id) is not None:
        service._append_refusal(record_id, kind, operator_id, reason,
                             resulting_text, merged_from_ids, None)
        return OperationError(code="state",
                              message="record already has a disposition",
                              field="record_id")
    if kind == "merge":
        if not merged_from_ids:
            return OperationError(code="validation",
                                  message="merge requires merged from ids",
                                  field="merged_from_ids")
        for merged_id in merged_from_ids:
            if service._record_plain_by_id(merged_id) is None:
                return OperationError(code="validation",
                                      message="unknown merged from record %s" % merged_id,
                                      field="merged_from_ids")
            if service._has_supersession(merged_id):
                service._append_refusal(record_id, "merge", operator_id,
                                     reason, resulting_text,
                                     merged_from_ids, "surviving")
                return OperationError(
                    code="validation",
                    message="merge naming a record that already carries a supersession is refused",
                    field="merged_from_ids")
            if service.get_disposition(merged_id) is not None:
                service._append_refusal(record_id, "merge", operator_id,
                                     reason, resulting_text,
                                     merged_from_ids, "surviving")
                return OperationError(code="state",
                                      message="merged from record already has a disposition",
                                      field="merged_from_ids")
        surviving_entry = service._append_disposition(
            record_id, "merge", operator_id, reason, None,
            resulting_text, list(merged_from_ids), "surviving")
        case = service._case_from_disposition(surviving_entry.payload)
        service.cases.append(case)
        for merged_id in merged_from_ids:
            service._append_disposition(
                merged_id, "merge", operator_id, reason, None,
                resulting_text, None, "merged_from")
            service._merged_into[merged_id] = record_id
        return case
    entry = service._append_disposition(record_id, kind, operator_id,
                                     reason, None, resulting_text,
                                     None, None)
    case = service._case_from_disposition(entry.payload)
    service.cases.append(case)
    return case

def _append_disposition(service, record_id, kind, operator_id, reason,
                        refused_outcome, resulting_text,
                        merged_from_ids, merge_role):
    position = service.registry.next_position()
    payload = {"disposition_id": "disp-%s" % position,
               "decision_record_id": record_id, "kind": kind,
               "operator_id": operator_id, "reason": reason,
               "refused_outcome": refused_outcome,
               "resulting_text": resulting_text,
               "merged_from_record_ids": merged_from_ids,
               "merge_role": merge_role, "position": position}
    return service.registry.append("disposition", payload)

def _append_refusal(service, record_id, refused_kind, operator_id, reason,
                    resulting_text, merged_from_ids, merge_role):
    return service._append_disposition(
        record_id, refused_kind, operator_id, reason, refused_kind,
        resulting_text if refused_kind in ("edit", "merge") else None,
        list(merged_from_ids) if (refused_kind == "merge" and merged_from_ids) else None,
        merge_role if refused_kind == "merge" else None)
