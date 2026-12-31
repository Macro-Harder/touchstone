"""Shared synthetic fixture builders for the Touchstone test suite.

Synthetic fixtures only. Every builder in this module produces
synthetic values, names no domain and no curator, and marks its
values synthetic. The domain name value is the literal word
synthetic, which names no seed domain.

This module is the shared suite harness skeleton. Slice test
files build their inputs here so one synthetic vocabulary serves
every slice, and no slice file keeps a divergent local copy of a
shared helper.

API used from the product, per the DESIGN-PLAN.md section 4 module
map: touchstone.shapes holds the section 3 types, and
touchstone.service.Service is the only entry point the interfaces
call. Record inputs are plain dicts in the shared input format of
section 3.2, the form the other slice files in this suite use.
"""
import pathlib

from touchstone.shapes import (
    DecisionRecord,
    FactEntry,
    FactValue,
    Standard,
    StandardCondition,
)
from touchstone.service import Service

SYNTHETIC = "synthetic"
FIXTURES_DIR = pathlib.Path(__file__).parent / "fixtures"


def text(value):
    return FactValue(tag="Text", value=value)


def integer(value):
    return FactValue(tag="Int", value=value)


def boolean(value):
    return FactValue(tag="Bool", value=value)


def text_list(values):
    return FactValue(tag="TextList", value=list(values))


def synthetic_facts():
    """Synthetic facts layer, marked synthetic in its own text."""
    return [
        {"name": "score", "value": {"tag": "Int", "value": 7}},
        {"name": "label",
         "value": {"tag": "Text", "value": "synthetic facts marker"}},
    ]


def synthetic_record_dict(record_id="synthetic-rec-1", standards=None,
                          facts=None, proposed_kind="accept",
                          proposed_text="synthetic inference marker",
                          domain_name=SYNTHETIC):
    """One synthetic record input dict, marked synthetic.

    The dict carries facts, standards and inference parts as three
    separate parts and no stored disposition field, per section 3.1.
    The standards layer holds standard id and version pairs.
    """
    return {
        "record_id": record_id,
        "proposer_id": "synthetic-proposer",
        "facts": facts if facts is not None else synthetic_facts(),
        "standards": list(standards or []),
        "proposed_text": proposed_text,
        "proposed_reason": "synthetic reason marker",
        "proposed_kind": proposed_kind,
        "supersedes_id": None,
        "domain_name": domain_name,
    }


def synthetic_decision_record(record_id="synthetic-rec-1", standards=None,
                              proposed_kind="accept", position=1):
    """One synthetic DecisionRecord shape value, marked synthetic."""
    return DecisionRecord(
        record_id=record_id,
        proposer_id="synthetic-proposer",
        facts=[FactEntry("score", integer(7)),
               FactEntry("label", text("synthetic facts marker"))],
        standards=list(standards if standards is not None
                       else [("synthetic-std-1", 1)]),
        proposed_text="synthetic inference marker",
        proposed_reason="synthetic reason marker",
        proposed_kind=proposed_kind,
        supersedes_id=None,
        position=position,
        domain_name=SYNTHETIC,
    )


def synthetic_standard(standard_id="synthetic-std-1", status="promoted",
                       outcome="accept"):
    """One synthetic Standard value, marked synthetic.

    A promoted status here is a fixture value supplied directly as
    an input. No fixture value is promoted by an act and no fixture
    standing is presented as a promotion or curator decision.
    """
    return Standard(
        standard_id=standard_id,
        version=1,
        conditions=[StandardCondition(field_name="score",
                                      comparison="ge",
                                      value=integer(5))],
        outcome=outcome,
        status=status,
        source_case_ids=["synthetic-case-1"],
    )


def make_service(**kwargs):
    """A Service over a fresh registry, synthetic records only."""
    return Service(**kwargs)


def field(value, name):
    """Read one named field from a dict or an object value.

    The name is the one name the plan fixes for that field of that
    shape at section 3, or, where the plan fixes no name, the one
    name recorded as the suite pinned form in the Step 13 fix
    paper. No alternate name is accepted: a value
    carrying the field under another name does not satisfy a test
    that reads it through this helper.
    """
    if isinstance(value, dict) and name in value:
        return value[name]
    if hasattr(value, name):
        return getattr(value, name)
    raise AssertionError("field %r not found on %r" % (name, value))


def run_call(fn):
    """Run fn and return its result value.

    Section 3.6 fixes the single refusal form: a refusal is
    returned as an OperationError shaped value, and no operation
    raises an exception across the service layer boundary as its
    refusal form. This helper pins that form only. If fn raises,
    the test fails here, so a product that refuses by raising
    cannot pass a refusal test through this helper.
    """
    try:
        return fn()
    except Exception as exc:
        raise AssertionError(
            "operation raised %r across the service layer boundary; "
            "section 3.6 requires a returned OperationError value"
            % (exc,))


def error_code(err):
    if isinstance(err, dict):
        return err.get("code")
    return getattr(err, "code", None)


def error_field(err):
    if isinstance(err, dict):
        return err.get("field")
    return getattr(err, "field", None)


def entry_kind(entry):
    return field(entry, "kind")


def entry_payload(entry):
    return field(entry, "payload")


def entries_of_kind(service, kind):
    return [entry for entry in service.list_entries()
            if entry_kind(entry) == kind]
