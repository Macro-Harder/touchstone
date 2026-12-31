"""Surface report component, plan sections 2.1, 4 and 7,
Slice 5.

Component module in the plan module map: the report counts
captured records over a stated registry order range under
decision D8-1. It is called through the service layer
dispatch home, Service.report.
"""
from touchstone.shapes import (
    OperationError, SurfaceReport,
)

class VersionBreakAnnotation:
    """One version break annotation of a SurfaceReport, section 2.1."""

    def __init__(self, event_kind, position):
        self.event_kind = event_kind
        self.position = position

def report(service, range_start=None, range_end=None, position=None,
           standards=None, **extra):
    from touchstone.service import _nfc
    if extra:
        name = sorted(extra)[0]
        return OperationError(code="validation",
                              message="unknown field %s" % name,
                              field=name)
    if position is None:
        return OperationError(code="validation",
                              message="report position is not stated",
                              field="position")
    start = 1 if range_start is None else range_start
    end = position if range_end is None else range_end
    # Derived read, Step 14R C14R-2 cure: the counted and
    # annotation passes stream only the stated range through
    # iter_range, in registry order, up to the report position;
    # the whole entry list is never materialized and the entries
    # cache is never populated by this read.
    effective_end = min(end, position)
    counted = []
    seen = set()
    for entry in service.registry.iter_range(start, effective_end):
        if entry.kind != "decision" or not isinstance(entry.payload, dict):
            continue
        if not (start <= entry.position <= end):
            continue
        record_id = entry.payload.get("record_id")
        key = _nfc(record_id)
        if key in seen:
            continue
        seen.add(key)
        counted.append((entry.position, record_id, entry.payload))
    covered = []
    uncovered = []
    for _capture_position, record_id, plain in counted:
        if service._has_disposition_at(record_id, position):
            covered.append(record_id)
            continue
        if plain.get("standards") and standards and service._promoted_applies(
                plain, standards, position):
            covered.append(record_id)
            continue
        uncovered.append(record_id)
    annotations = []
    for entry in service.registry.iter_range(start, effective_end):
        event_kind = None
        if entry.kind == "retirement" and isinstance(entry.payload, dict):
            if entry.payload.get("target_kind") == "standard":
                event_kind = "standard_retired"
            elif entry.payload.get("target_kind") == "set":
                event_kind = "set_retired"
        elif entry.kind == "freeze":
            event_kind = "case_frozen"
        elif entry.kind == "promotion" and isinstance(entry.payload, dict):
            if entry.payload.get("verdict") == "promote" and \
                    entry.payload.get("subject") == "standard":
                event_kind = "standard_promoted"
        if event_kind is not None:
            annotations.append(VersionBreakAnnotation(
                event_kind=event_kind, position=entry.position))
    service._result_counter += 1
    result = SurfaceReport(
        report_id="report-%s" % service._result_counter,
        position=position, range_start=start, range_end=end,
        covered_count=len(covered), uncovered_count=len(uncovered),
        denominator=len(counted),
        uncovered_proposal_ids=uncovered,
        version_break_annotations=annotations)
    service.results[result.report_id] = result
    return result

def has_disposition_at(service, record_id, position):
    from touchstone.service import _nfc
    for entry in service.registry.iter_entries():
        if entry.position > position:
            break
        if entry.kind != "disposition" or not isinstance(entry.payload, dict):
            continue
        payload = entry.payload
        if payload.get("refused_outcome") is not None:
            continue
        if _nfc(payload.get("decision_record_id")) == _nfc(record_id):
            return True
    return False

def promoted_applies(service, plain, standards, position):
    from touchstone.service import _nfc
    record_value = service._decision_record_value(plain, position)
    if isinstance(record_value, OperationError):
        return False
    claimed = set()
    for pair in plain.get("standards") or []:
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            claimed.add((_nfc(pair[0]), pair[1]))
    promoted = [standard for standard in standards
                if getattr(standard, "status", None) == "promoted"
                and (_nfc(standard.standard_id), standard.version) in claimed]
    if not promoted:
        return False
    results = service.engine(record_value, promoted)
    return any(result.held for result in results)
