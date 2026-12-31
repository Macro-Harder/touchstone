"""Capture component, plan sections 4 and 7, Slice 2.

Component module in the plan module map: capture validates a
record input and appends it as a decision entry. It is called
through the service layer dispatch home, Service.capture.
"""
from touchstone.shapes import (
    OperationError,
)

def capture(service, record):
    from touchstone.service import KINDS, RECORD_FIELDS, _fact_value, _nfc, record_plain
    plain = record_plain(record)
    if plain is None:
        return OperationError(code="parse",
                              message="record input does not parse",
                              field="record")
    if "disposition" in plain:
        return OperationError(code="validation",
                              message="record carries a stored "
                                      "disposition field",
                              field="disposition")
    extra = set(plain) - RECORD_FIELDS
    if extra:
        name = sorted(extra)[0]
        return OperationError(code="parse",
                              message="unknown field %s" % name,
                              field=name)
    for name in ("record_id", "proposer_id", "facts", "standards",
                 "proposed_text", "proposed_reason", "proposed_kind",
                 "domain_name"):
        if name not in plain:
            return OperationError(code="parse",
                                  message="missing field %s" % name,
                                  field=name)
    if plain.get("proposed_kind") not in KINDS:
        return OperationError(code="validation",
                              message="proposed kind outside closed set",
                              field="proposed_kind")
    facts = plain.get("facts")
    if not isinstance(facts, list):
        return OperationError(code="parse", message="facts must be a list",
                              field="facts")
    for fact in facts:
        if not isinstance(fact, dict) or not fact.get("name"):
            return OperationError(code="validation",
                                  message="facts entry is unlabelled",
                                  field="facts")
        if _fact_value(fact.get("value")) is None:
            return OperationError(code="validation",
                                  message="facts entry value is not a fact value",
                                  field="facts")
    for pair in plain.get("standards") or []:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return OperationError(code="validation",
                                  message="standards entry is not an id and version pair",
                                  field="standards")
        if (_nfc(pair[0]), pair[1]) not in service.standards:
            return OperationError(
                code="validation",
                message="unresolved standard id %s version %s" % (pair[0], pair[1]),
                field="standards")
    for entry in service._decision_entries():
        if _nfc(entry.payload.get("record_id")) == _nfc(plain["record_id"]):
            return OperationError(code="validation",
                                  message="record id already present",
                                  field="record_id")
    try:
        appended = service.registry.append("decision", plain)
    except OperationError as err:
        return err
    return appended
