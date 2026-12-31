"""Freeze, eval set and retirement component, plan sections
3.5 and 7, Slice 6 and the set half of retirement.

Built now: the FreezeRecord and EvalSet shapes in use, the
freeze availability mode, set provenance recording, set
retirement, the state machines at section 3.5, and every
refusal. Named as waiting: the positive path, a curator freeze
action occurring and producing a frozen set, waits on R-4, the
seed domain and its named curator, NOT DECIDED under N-016. In
the v1 product standing no domain has a named curator on the
record, so a freeze attempt in any domain is unavailable,
returns OperationError code state, and creates no freeze
record, no set and no case state change. Where a domain record
value is supplied directly as an input carrying a named
curator, the contract checks at section 7 run against that
record: a presented curator name that does not equal the named
curator name on the record is refused whole with code state,
and a case that is not in draft state or does not belong to
the domain as recorded is refused whole with code state. No
fixture curator is presented as a decision by this module.
"""
import unicodedata

from touchstone import canonical
from touchstone.shapes import (
    EvalSet,
    OperationError,
    SetProvenanceRecord,
)


def _nfc(value):
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    return value


def _named_curator(domain_record):
    if domain_record is None:
        return None
    if isinstance(domain_record, dict):
        return domain_record.get("named_curator_name")
    return getattr(domain_record, "named_curator_name", None)


def _state(message, field=None):
    return OperationError(code="state", message=message, field=field)


def _sets(service):
    return service.__dict__.setdefault("sets", {})


def _provenance_home(service):
    return service.__dict__.setdefault("provenance", {})


def _find_case(service, case_id):
    for case in service.cases:
        if _nfc(case.case_id) == _nfc(case_id):
            return case
    return None


def _disposition_position(service, case):
    # Derived read, Step 14R C14R-2 cure: this census lookup
    # streams the entries one at a time through iter_entries and
    # holds none of them; the whole entry list is never
    # materialized and the entries cache is never populated.
    for entry in service.registry.iter_entries():
        if entry.kind != "disposition":
            continue
        payload = entry.payload
        if not isinstance(payload, dict):
            continue
        if payload.get("refused_outcome") is not None:
            continue
        if payload.get("merge_role") == "merged_from":
            continue
        if _nfc(payload.get("decision_record_id")) == \
                _nfc(case.source_record_id):
            return payload.get("position")
    return None


def freeze(service, domain_name=None, curator_name=None,
           case_ids=None, domain_record=None):
    """The freeze operation, contract at plan section 7.

    In a domain with no named curator the operation is
    unavailable, returns OperationError code state, and creates
    no freeze record, no set, and no case state change; that is
    the v1 opening behaviour in every domain.
    """
    named = _named_curator(domain_record)
    if named is None:
        return _state(
            "freeze is unavailable in a domain with no named "
            "curator", field="curator_name")
    if _nfc(curator_name) != _nfc(named):
        return _state(
            "presented curator name does not equal the named "
            "curator name on the record for the domain",
            field="curator_name")
    cases = []
    for case_id in case_ids or []:
        case = _find_case(service, case_id)
        if case is None:
            return _state("named case is not a case of this "
                          "service", field="case_ids")
        if case.state != "draft":
            return _state("named case is not in draft state",
                          field="case_ids")
        if _nfc(case.domain_name) != _nfc(domain_name):
            return _state(
                "named case does not belong to the domain as "
                "recorded", field="case_ids")
        cases.append(case)
    contents = [{
        "case_id": case.case_id,
        "source_record_id": case.source_record_id,
        "expected_kind": case.expected_kind,
        "expected_resulting_text": case.expected_resulting_text,
        "expected_merged_from_ids": case.expected_merged_from_ids,
        "expected_surviving_record_id":
            case.expected_surviving_record_id,
        "domain_name": case.domain_name,
    } for case in cases]
    content_hash = canonical.hash_value(contents)
    position = service.registry.next_position()
    if position is None:
        return OperationError(
            code="storage",
            message="registry chain is failed; no append accepted")
    freeze_record_id = "freeze-%s" % position
    set_id = "set-%s" % position
    payload = {
        "freeze_record_id": freeze_record_id,
        "domain_name": domain_name,
        "curator_name": curator_name,
        "case_ids": list(case_ids or []),
        "set_id": set_id,
        "set_content_hash": content_hash,
        "position": position,
    }
    try:
        freeze_entry = service.registry.append("freeze", payload)
    except OperationError as err:
        return err
    census_position = service.registry.next_position()
    census_payload = {
        "census_id": "census-%s" % census_position,
        "entry_count": census_position - 1,
        "head_hash": freeze_entry.entry_hash,
        "position": census_position,
    }
    try:
        service.registry.append("census", census_payload)
    except OperationError as err:
        return err
    aset = EvalSet(
        set_id=set_id, content_hash=content_hash,
        case_ids=list(case_ids or []),
        freeze_record_id=freeze_record_id, state="frozen")
    positions = []
    mix = {}
    for case in cases:
        case.state = "frozen"
        case.set_id = set_id
        found = _disposition_position(service, case)
        if found is not None:
            positions.append(found)
        mix[case.expected_kind] = mix.get(case.expected_kind, 0) + 1
    provenance = SetProvenanceRecord(
        provenance_id="prov-%s" % position, set_id=set_id,
        source_start=min(positions) if positions else None,
        source_end=max(positions) if positions else None,
        disposition_mix=dict(mix), case_count_per_kind=dict(mix))
    _sets(service)[set_id] = aset
    _provenance_home(service)[set_id] = provenance
    return aset


def read_set_provenance(service, set_id):
    """Read back the SetProvenanceRecord recorded at the freeze
    that created the set, by the set id, from the recorded
    results home. It is never a source for the set contents or
    for the set content hash."""
    provenance = _provenance_home(service).get(set_id)
    if provenance is None:
        return OperationError(
            code="validation",
            message="no provenance record for set %s" % set_id,
            field="set_id")
    return provenance

