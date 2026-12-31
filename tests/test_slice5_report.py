"""Slice 5 surface report tests, mapping AC-09.

Synthetic fixtures only. Every fixture in this file is synthetic, names
no domain and no curator, and is marked synthetic.

Denominator rule pinned here, from DESIGN-PLAN.md section 2.1,
decision D8-1: the denominator for a stated registry order range is
the count of distinct DecisionRecords captured in that range. A
counted record is covered when it has a DispositionRecord, or when a
promoted Standard applies to it and its standards layer is not empty.
A record with an empty standards layer and no DispositionRecord is
uncovered. Uncovered count is the denominator minus the covered
count, and the uncovered proposal id list lists the counted records
that are not covered, in registry order. Version break annotations
name the event kind and the registry position at which it took
effect inside the stated range; the version break events are a
Standard promoted, a Standard retired, a Standard entering force in
a new version, a case frozen as a member of a set, or a set retired.

The promoted Standard limb is tested by the fixture route: a promoted
Standard value built inside the test, in promoted status, synthetic
and marked synthetic, supplied directly as an input, never promoted
by an act in v1.

API pinned by these tests, under the surface naming at plan
line 187 in section 4:
  touchstone.service.Service: capture(record),
    disposition(record_id, kind, operator_id, reason, ...),
    supersede(record_id, corrected_record), report(...) and
    retire(target_kind, target_id), the service layer operations
    named by those verbs, and the draft standard act
    create_draft_standard(standard) in the form the Slice 2
    tests pin for the manual act at section 2.6.
  A SurfaceReport carries the fields report_id, position,
    range_start, range_end, covered_count, uncovered_count,
    denominator, uncovered_proposal_ids and
    version_break_annotations, in the naming the Slice 0 shape
    tests pin for that shape, and every field in this file is
    read by that one name only. Each version break annotation
    carries the fields event_kind and position; those two names
    are the names this file pins, recorded in the Step 13 fix
    paper for this seat, because the plan at section 2.1 states
    that an annotation names the event kind and the registry
    position and fixes no field name for either, and the event
    kind value pinned for a Standard retirement is the value
    standard_retired.
  The report check in the wrong uncovered list test is a check
    in the test itself, in this stated form: a report taken again
    from the same service at the same position is compared with
    the copy under check, field by field, on its counts and on
    its uncovered proposal id list. No product check function is
    pinned by that test.
A refusal is a returned OperationError shaped value, per plan
section 3.6, and no test in this file accepts a raised exception
as a refusal form.
"""
import copy
import unittest

from touchstone.service import Service
from touchstone.shapes import FactValue, OperationError, Standard, StandardCondition

SYNTHETIC = "synthetic"


def synthetic_record(record_id, standards=None, facts=None):
    return {
        "record_id": record_id,
        "proposer_id": "synthetic-proposer",
        "facts": facts if facts is not None else
                 [{"name": "score", "value": {"tag": "Int", "value": 7}}],
        "standards": list(standards or []),
        "proposed_text": "synthetic proposed text",
        "proposed_reason": "synthetic reason",
        "proposed_kind": "accept",
        "supersedes_id": None,
        "domain_name": SYNTHETIC,
    }


def capture_ok(service, record):
    result = service.capture(record)
    if isinstance(result, OperationError):
        raise AssertionError("capture was refused: %r" % (result,))
    return result


def disposition_ok(service, record_id, **kwargs):
    result = service.disposition(record_id, **kwargs)
    if isinstance(result, OperationError):
        raise AssertionError("disposition was refused: %r" % (result,))
    return result


class TestReportFace(unittest.TestCase):
    def test_report_states_covered_uncovered_and_denominator_on_its_face(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        capture_ok(service, synthetic_record("synthetic-rec-2"))
        disposition_ok(service, "synthetic-rec-1", kind="accept",
                       operator_id="synthetic-operator", reason="synthetic")
        rep = service.report(position=3, range_start=1, range_end=3)
        self.assertEqual(rep.denominator, 2)
        self.assertEqual(rep.covered_count, 1)
        self.assertEqual(rep.uncovered_count, 1)
        self.assertEqual(rep.uncovered_count, rep.denominator - rep.covered_count)
        self.assertEqual(list(rep.uncovered_proposal_ids), ["synthetic-rec-2"])

    def test_report_annotates_each_version_break_in_its_range(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        disposition_ok(service, "synthetic-rec-1", kind="accept",
                       operator_id="synthetic-operator", reason="synthetic")
        standard = Standard(
            standard_id="synthetic-std-1", version=1,
            conditions=[StandardCondition(field_name="score", comparison="ge",
                                          value=FactValue(tag="Int", value=5))],
            outcome="accept", status="draft", source_case_ids=["synthetic-rec-1"])
        service.create_draft_standard(standard)
        retired = service.retire(target_kind="standard", target_id="synthetic-std-1")
        if isinstance(retired, OperationError):
            raise AssertionError("retirement was refused: %r" % (retired,))
        rep = service.report(position=3, range_start=1, range_end=3)
        annotations = rep.version_break_annotations
        kinds = [item.event_kind for item in annotations]
        self.assertIn("standard_retired", kinds)
        for item in annotations:
            self.assertIsNotNone(item.position)


class TestDenominatorRuleD8_1(unittest.TestCase):
    def test_captured_undispositioned_record_counts_and_is_uncovered(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        rep = service.report(position=1, range_start=1, range_end=1)
        self.assertEqual(rep.denominator, 1)
        self.assertEqual(rep.covered_count, 0)
        self.assertEqual(rep.uncovered_count, 1)

    def test_dispositioned_record_counts_and_is_covered(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        disposition_ok(service, "synthetic-rec-1", kind="reject",
                       operator_id="synthetic-operator", reason="synthetic")
        rep = service.report(position=2, range_start=1, range_end=2)
        self.assertEqual(rep.denominator, 1)
        self.assertEqual(rep.covered_count, 1)
        self.assertEqual(rep.uncovered_count, 0)

    def test_refused_at_capture_does_not_count(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        refused = synthetic_record("synthetic-rec-2", standards=[("synthetic-missing-std", 1)])
        result = service.capture(refused)
        self.assertIsInstance(result, OperationError)
        self.assertIsNotNone(result.code)
        self.assertIn("synthetic-missing-std", str(result.field) + " " + str(result))
        rep = service.report(position=1, range_start=1, range_end=1)
        self.assertEqual(rep.denominator, 1)
        self.assertNotIn("synthetic-rec-2", list(rep.uncovered_proposal_ids))

    def test_superseded_record_still_counts_once(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        corrected = synthetic_record("synthetic-rec-1")
        corrected["proposed_text"] = "synthetic corrected text"
        result = service.supersede("synthetic-rec-1", corrected)
        if isinstance(result, OperationError):
            raise AssertionError("supersession was refused: %r" % (result,))
        rep = service.report(position=2, range_start=1, range_end=2)
        self.assertEqual(rep.denominator, 1)

    def test_merged_from_record_counts_and_is_covered(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-survivor"))
        capture_ok(service, synthetic_record("synthetic-merged-from"))
        disposition_ok(
            service, "synthetic-survivor", kind="merge",
            operator_id="synthetic-operator", reason="synthetic",
            resulting_text="synthetic surviving text",
            merged_from_ids=["synthetic-merged-from"])
        rep = service.report(position=4, range_start=1, range_end=4)
        self.assertEqual(rep.denominator, 2)
        self.assertEqual(rep.covered_count, 2)
        self.assertEqual(rep.uncovered_count, 0)

    def test_counts_recompute_identically_on_repeat_run_at_same_position(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        capture_ok(service, synthetic_record("synthetic-rec-2"))
        disposition_ok(service, "synthetic-rec-1", kind="accept",
                       operator_id="synthetic-operator", reason="synthetic")
        first = service.report(position=3, range_start=1, range_end=3)
        second = service.report(position=3, range_start=1, range_end=3)
        self.assertEqual(first.position, second.position)
        for name in ("covered_count", "uncovered_count", "denominator"):
            self.assertEqual(getattr(first, name), getattr(second, name))
        self.assertEqual(list(first.uncovered_proposal_ids),
                         list(second.uncovered_proposal_ids))


class TestA10_03_08WrongUncoveredList(unittest.TestCase):
    def test_report_check_fails_on_wrong_uncovered_list_not_only_on_counts(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1"))
        capture_ok(service, synthetic_record("synthetic-rec-2"))
        disposition_ok(service, "synthetic-rec-1", kind="accept",
                       operator_id="synthetic-operator", reason="synthetic")
        rep = service.report(position=3, range_start=1, range_end=3)
        recomputed = service.report(position=3, range_start=1, range_end=3)
        self.assertEqual(recomputed.position, rep.position)
        self.assertEqual(list(recomputed.uncovered_proposal_ids),
                         list(rep.uncovered_proposal_ids))
        wrong = copy.deepcopy(rep)
        wrong.uncovered_proposal_ids = ["synthetic-rec-1"]
        self.assertEqual(wrong.covered_count, recomputed.covered_count)
        self.assertEqual(wrong.uncovered_count, recomputed.uncovered_count)
        self.assertEqual(wrong.denominator, recomputed.denominator)
        self.assertNotEqual(list(wrong.uncovered_proposal_ids),
                            list(recomputed.uncovered_proposal_ids))


class TestPromotedStandardLimbFixtureRoute(unittest.TestCase):
    def test_promoted_standard_fixture_makes_record_covered(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-0", standards=[]))
        draft = Standard(
            standard_id="synthetic-std-1", version=1,
            conditions=[StandardCondition(field_name="score", comparison="ge",
                                          value=FactValue(tag="Int", value=5))],
            outcome="accept", status="draft", source_case_ids=["synthetic-rec-0"])
        service.create_draft_standard(draft)
        capture_ok(service, synthetic_record(
            "synthetic-rec-1", standards=[("synthetic-std-1", 1)]))
        promoted = Standard(
            standard_id="synthetic-std-1", version=1,
            conditions=[StandardCondition(field_name="score", comparison="ge",
                                          value=FactValue(tag="Int", value=5))],
            outcome="accept", status="promoted", source_case_ids=["synthetic-case-1"])
        rep = service.report(position=2, range_start=2, range_end=2, standards=[promoted])
        self.assertEqual(rep.denominator, 1)
        self.assertEqual(rep.covered_count, 1)
        self.assertEqual(rep.uncovered_count, 0)

    def test_empty_standards_layer_record_is_uncovered_even_with_promoted_fixture(self):
        service = Service()
        capture_ok(service, synthetic_record("synthetic-rec-1", standards=[]))
        promoted = Standard(
            standard_id="synthetic-std-1", version=1,
            conditions=[StandardCondition(field_name="score", comparison="ge",
                                          value=FactValue(tag="Int", value=5))],
            outcome="accept", status="promoted", source_case_ids=["synthetic-case-1"])
        rep = service.report(position=1, range_start=1, range_end=1, standards=[promoted])
        self.assertEqual(rep.denominator, 1)
        self.assertEqual(rep.covered_count, 0)
        self.assertEqual(rep.uncovered_count, 1)


if __name__ == "__main__":
    unittest.main()
