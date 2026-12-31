"""Cross slice tests for AC-12, in its true form.

AC-12 stated in its true form, per Contrarian finding C3R-10 and
brief section 10: Boundaries 1 and 2 are tested as record shape
tests on record kind and act attempted; Boundary 3 is tested on
the absence of a freeze or retirement record for the attempt;
Boundaries 4 to 7 are untestable in v1, because no crossing is
defined where no power is assigned and refusals there are
unrecorded with no record kind named, so they are reported as
untestable in v1 in those words; and identity is reported as
unproven, because v1 id strings are unauthenticated presented id
strings. This file never presents AC-12 as seven boundaries
tested and never presents it as a security test.

The Boundary 4 to 7 and identity standing is carried where the
plan carries it: in tests/mapping.py and in the step record, as a
reported standing with no test. This file contains no product
facing test for that standing and pins no product reporting
function for it.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic. Fixture
provenance, named: every fixture value in this file is built inline
by the helpers below, in this file, from synthetic literals.

API pinned by these tests, in the plan surface names of
DESIGN-PLAN.md line 187:
  touchstone.shapes: DecisionRecord (which carries no stored
    disposition field), ENTRY_KINDS, the closed registry entry
    kind set, CandidatePromotionRecord and
    StandardPromotionRecord as two separate shapes
  touchstone.service.Service: the operation calls capture,
    disposition, freeze and retire, as in the Slice 2 and Slice 6
    tests; a refusal is a returned OperationError value carrying
    its code, per section 3.6, and no operation raises an exception
    across the service layer boundary as its refusal form, so a
    raised refusal fails these tests. The refusal codes pinned
    here are validation for a capture or disposition attempt whose
    form the plan refuses whole, and state for a freeze or set
    retirement attempt in a domain with no named curator.
"""
import unittest

from touchstone.service import Service
from touchstone.shapes import (
    CandidatePromotionRecord,
    DecisionRecord,
    ENTRY_KINDS,
    OperationError,
    StandardPromotionRecord,
)

SYNTHETIC = "synthetic"


def synthetic_record(record_id, **extra):
    record = {
        "record_id": record_id,
        "proposer_id": "synthetic-proposer",
        "facts": [{"name": "score", "value": {"tag": "Int", "value": 7}}],
        "standards": [],
        "proposed_text": "synthetic proposed text",
        "proposed_reason": "synthetic reason",
        "proposed_kind": "accept",
        "supersedes_id": None,
        "domain_name": SYNTHETIC,
    }
    record.update(extra)
    return record


def assert_refused(case, fn, code):
    """Pin the single refusal form of section 3.6: a returned
    OperationError value with the named code."""
    value = fn()
    case.assertIsInstance(value, OperationError)
    case.assertEqual(value.code, code)
    return value


def entry_kinds(service):
    return [entry.kind for entry in service.list_entries()]


class TestBoundary1RecordShape(unittest.TestCase):
    """Boundary 1, proposer and registry: a proposer submission is
    a DecisionRecord with its three layers; it carries no
    disposition, and no act through the capture path writes a
    disposition, a freeze or a promotion."""

    def test_decision_record_shape_carries_no_stored_disposition(self):
        try:
            DecisionRecord(
                record_id="synthetic-rec-1",
                proposer_id="synthetic-proposer",
                facts=[], standards=[],
                proposed_text="synthetic proposed text",
                proposed_reason="synthetic reason",
                proposed_kind="accept", supersedes_id=None, position=1,
                domain_name=SYNTHETIC, disposition="accept")
        except OperationError:
            return
        self.fail("DecisionRecord accepted a stored disposition field")

    def test_capture_attempt_carrying_a_disposition_is_refused_whole(self):
        service = Service()
        assert_refused(self, lambda: service.capture(
            synthetic_record("synthetic-rec-1", disposition="accept")),
            "validation")
        self.assertEqual(entry_kinds(service), [])

    def test_entry_kinds_keep_the_acts_apart(self):
        for kind in ("decision", "disposition", "freeze", "promotion",
                     "retirement"):
            self.assertIn(kind, ENTRY_KINDS)


class TestBoundary2RecordShape(unittest.TestCase):
    """Boundary 2, operator and gate: the operator side may
    disposition and record Standard retirement; a disposition act
    naming a freeze or a promotion kind is refused on the act
    attempted, and no freeze or promotion record is created."""

    def test_disposition_attempt_with_freeze_kind_is_refused(self):
        service = Service()
        service.capture(synthetic_record("synthetic-rec-1"))
        assert_refused(self, lambda: service.disposition(
            "synthetic-rec-1", kind="freeze",
            operator_id="synthetic-operator", reason="synthetic"),
            "validation")
        self.assertNotIn("freeze", entry_kinds(service))

    def test_disposition_attempt_with_promote_kind_is_refused(self):
        service = Service()
        service.capture(synthetic_record("synthetic-rec-1"))
        assert_refused(self, lambda: service.disposition(
            "synthetic-rec-1", kind="promote",
            operator_id="synthetic-operator", reason="synthetic"),
            "validation")
        self.assertNotIn("promotion", entry_kinds(service))

    def test_promotion_records_are_two_separate_shapes(self):
        self.assertIsNot(CandidatePromotionRecord, StandardPromotionRecord)


class TestBoundary3AbsenceOfRecord(unittest.TestCase):
    """Boundary 3, curator and freeze: in a domain with no named
    curator, which is the v1 opening state of every domain, a
    freeze attempt and a set retirement attempt create no freeze
    record and no retirement record for the attempt."""

    def test_freeze_attempt_creates_no_freeze_record(self):
        service = Service()
        assert_refused(self, lambda: service.freeze(
            domain_name=SYNTHETIC, curator_name="synthetic-curator-a",
            case_ids=["synthetic-case-1"]), "state")
        self.assertNotIn("freeze", entry_kinds(service))

    def test_set_retirement_attempt_creates_no_retirement_record(self):
        service = Service()
        assert_refused(self, lambda: service.retire(
            target_kind="set", set_id="synthetic-set-1",
            curator_name="synthetic-curator-a"), "state")
        self.assertNotIn("retirement", entry_kinds(service))


if __name__ == "__main__":
    unittest.main()
