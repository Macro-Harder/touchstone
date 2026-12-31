"""Slice 2 disposition tests, mapping the shape and refusal
halves of AC-02.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic.

The mapped sentences, from DESIGN-PLAN.md section 5, Slice 2:
each of accept, edit, merge, reject in the execution path
produces a draft EvalCase naming its source record; a merge
produces one case from the surviving record and none from any
merged from record; a second disposition on one record is refused
and the refusal is recorded; a merge attempt naming a record that
already carries a supersession is refused, the refusal recorded
as a disposition kind entry carrying the refused outcome field in
its merge form, that entry creates no EvalCase, and the derived
disposition read at section 3.3 does not count that entry as a
disposition of any record it names; a later disposition naming a
merged from record is refused as a second disposition; facts
correction by supersession leaves the original record unchanged
and a verdict computed on uncorrected facts stands with its
registry position.

Section 3.3: the disposition shown on a DecisionRecord is a
derived read, computed by finding the disposition entry for that
record whose refused outcome field is absent. The earliest and
only such entry governs. The none yet state is the absence of a
disposition entry, not a stored value.

API pinned by these tests, through the service layer as the only
entry point: touchstone.service.Service with the plan surface
operations capture, disposition and supersede, named by the
single operation verbs at DESIGN-PLAN.md line 187, and the
internal service layer calls list_entries, list_cases and
get_disposition, the derived disposition read of section 3.3,
returning the governing DispositionRecord or None where no
disposition entry stands. The plan surface operation
conformance, as the service call
service.conformance(record_id, standards, position) in the
pinned form at records/STEP-13-call-form-pin.md, is used for
the verdict standing test.
"""
import unittest

from touchstone.service import Service
from tests.support import (
    entries_of_kind,
    entry_kind,
    entry_payload,
    error_code,
    field,
    run_call,
    synthetic_record_dict,
    synthetic_standard,
)

OPERATOR = "synthetic-operator"


def service_with(*record_ids):
    service = Service()
    for record_id in record_ids:
        service.capture(synthetic_record_dict(record_id))
    return service


def disposition_call(service, record_id, kind, **kwargs):
    kwargs.setdefault("operator_id", OPERATOR)
    kwargs.setdefault("reason", "synthetic reason")
    return run_call(lambda: service.disposition(
        record_id, kind=kind, **kwargs))


class TestEachKindProducesADraftCase(unittest.TestCase):
    def test_accept_produces_draft_case_naming_source_record(self):
        service = service_with("synthetic-rec-1")
        case = disposition_call(service, "synthetic-rec-1", "accept")
        self.assertEqual(field(case, "source_record_id"),
                         "synthetic-rec-1")
        self.assertEqual(field(case, "state"), "draft")
        self.assertEqual(field(case, "expected_kind"), "accept")

    def test_edit_produces_draft_case_with_resulting_text(self):
        service = service_with("synthetic-rec-1")
        case = disposition_call(
            service, "synthetic-rec-1", "edit",
            resulting_text="synthetic edited text")
        self.assertEqual(field(case, "expected_kind"), "edit")
        self.assertEqual(field(case, "expected_resulting_text"),
                         "synthetic edited text")
        self.assertEqual(field(case, "state"), "draft")

    def test_reject_produces_draft_case_naming_source_record(self):
        service = service_with("synthetic-rec-1")
        case = disposition_call(service, "synthetic-rec-1", "reject")
        self.assertEqual(field(case, "expected_kind"), "reject")
        self.assertEqual(field(case, "state"), "draft")

    def test_merge_produces_one_case_from_surviving_record(self):
        service = service_with("synthetic-survivor",
                               "synthetic-merged-from")
        case = disposition_call(
            service, "synthetic-survivor", "merge",
            resulting_text="synthetic surviving text",
            merged_from_ids=["synthetic-merged-from"])
        self.assertEqual(field(case, "source_record_id"),
                         "synthetic-survivor")
        self.assertEqual(field(case, "expected_kind"), "merge")

    def test_merge_produces_no_case_from_merged_from_record(self):
        service = service_with("synthetic-survivor",
                               "synthetic-merged-from")
        disposition_call(service, "synthetic-survivor", "merge",
                    resulting_text="synthetic surviving text",
                    merged_from_ids=["synthetic-merged-from"])
        cases = service.list_cases()
        self.assertEqual(len(cases), 1)
        sources = [field(case, "source_record_id") for case in cases]
        self.assertNotIn("synthetic-merged-from", sources)

    def test_merged_from_record_carries_its_own_merge_disposition(self):
        service = service_with("synthetic-survivor",
                               "synthetic-merged-from")
        disposition_call(service, "synthetic-survivor", "merge",
                    resulting_text="synthetic surviving text",
                    merged_from_ids=["synthetic-merged-from"])
        derived = service.get_disposition("synthetic-merged-from")
        self.assertIsNotNone(derived)
        self.assertEqual(field(derived, "kind"), "merge")
        self.assertEqual(field(derived, "merge_role"), "merged_from")


class TestSecondDispositionRefusal(unittest.TestCase):
    def test_second_disposition_is_refused_with_state_code(self):
        service = service_with("synthetic-rec-1")
        disposition_call(service, "synthetic-rec-1", "accept")
        value = disposition_call(service, "synthetic-rec-1",
                                    "reject")
        self.assertEqual(error_code(value), "state")

    def test_second_disposition_refusal_is_recorded(self):
        service = service_with("synthetic-rec-1")
        disposition_call(service, "synthetic-rec-1", "accept")
        before = len(service.list_entries())
        disposition_call(service, "synthetic-rec-1", "reject")
        entries = service.list_entries()
        self.assertEqual(len(entries), before + 1)
        refusal = entries[-1]
        self.assertEqual(entry_kind(refusal), "disposition")
        self.assertEqual(field(entry_payload(refusal),
                               "refused_outcome"), "reject")

    def test_refusal_entry_creates_no_eval_case(self):
        service = service_with("synthetic-rec-1")
        disposition_call(service, "synthetic-rec-1", "accept")
        disposition_call(service, "synthetic-rec-1", "reject")
        self.assertEqual(len(service.list_cases()), 1)

    def test_derived_read_still_shows_the_first_disposition(self):
        service = service_with("synthetic-rec-1")
        disposition_call(service, "synthetic-rec-1", "accept")
        disposition_call(service, "synthetic-rec-1", "reject")
        derived = service.get_disposition("synthetic-rec-1")
        self.assertEqual(field(derived, "kind"), "accept")

    def test_no_disposition_entry_means_none_yet(self):
        service = service_with("synthetic-rec-1")
        self.assertIsNone(service.get_disposition("synthetic-rec-1"))

    def test_later_disposition_on_merged_from_record_is_refused(self):
        service = service_with("synthetic-survivor",
                               "synthetic-merged-from")
        disposition_call(service, "synthetic-survivor", "merge",
                    resulting_text="synthetic surviving text",
                    merged_from_ids=["synthetic-merged-from"])
        value = disposition_call(service, "synthetic-merged-from",
                                    "accept")
        self.assertEqual(error_code(value), "state")
        refusal = service.list_entries()[-1]
        self.assertEqual(entry_kind(refusal), "disposition")
        self.assertEqual(field(entry_payload(refusal),
                               "refused_outcome"), "accept")


class TestRefusedMergeOnSupersededRecord(unittest.TestCase):
    """Decision D8-8 and the R10-1 recording home: a merge naming
    a record that already carries a supersession is refused, and
    the refusal is recorded as a disposition kind entry carrying
    the refused outcome field in its merge form."""

    def build(self):
        service = service_with("synthetic-survivor",
                               "synthetic-target")
        corrected = synthetic_record_dict("synthetic-target")
        corrected["proposed_text"] = "synthetic corrected text"
        service.supersede("synthetic-target", corrected)
        return service

    def test_merge_naming_superseded_record_is_refused(self):
        service = self.build()
        value = disposition_call(
            service, "synthetic-survivor", "merge",
            resulting_text="synthetic surviving text",
            merged_from_ids=["synthetic-target"])
        self.assertIsNotNone(error_code(value))

    def test_refusal_recorded_as_disposition_entry_in_merge_form(self):
        service = self.build()
        disposition_call(service, "synthetic-survivor", "merge",
                    resulting_text="synthetic surviving text",
                    merged_from_ids=["synthetic-target"])
        refusal = service.list_entries()[-1]
        self.assertEqual(entry_kind(refusal), "disposition")
        self.assertEqual(field(entry_payload(refusal),
                               "refused_outcome"), "merge")

    def test_refused_merge_entry_creates_no_eval_case(self):
        service = self.build()
        disposition_call(service, "synthetic-survivor", "merge",
                    resulting_text="synthetic surviving text",
                    merged_from_ids=["synthetic-target"])
        self.assertEqual(service.list_cases(), [])

    def test_derived_read_does_not_count_the_refused_merge_entry(self):
        service = self.build()
        disposition_call(service, "synthetic-survivor", "merge",
                    resulting_text="synthetic surviving text",
                    merged_from_ids=["synthetic-target"])
        self.assertIsNone(service.get_disposition("synthetic-survivor"))
        self.assertIsNone(service.get_disposition("synthetic-target"))


class TestSupersessionFactsCorrection(unittest.TestCase):
    def test_supersession_leaves_the_original_record_unchanged(self):
        service = service_with("synthetic-rec-1")
        before = service.list_entries()
        corrected = synthetic_record_dict("synthetic-rec-1")
        corrected["proposed_text"] = "synthetic corrected text"
        service.supersede("synthetic-rec-1", corrected)
        entries = service.list_entries()
        self.assertEqual(entry_payload(entries[0]),
                         entry_payload(before[0]))
        self.assertEqual([entry_kind(e) for e in entries],
                         ["decision", "supersession"])

    def test_verdict_on_uncorrected_facts_stands_with_its_position(self):
        service = service_with("synthetic-rec-1")
        standard = synthetic_standard(status="promoted")
        position = field(service.list_entries()[-1], "position")
        verdict = service.conformance("synthetic-rec-1", [standard], position)
        position_before = field(verdict, "position")
        verdict_before = field(verdict, "verdict")
        corrected = synthetic_record_dict("synthetic-rec-1")
        corrected["proposed_text"] = "synthetic corrected text"
        service.supersede("synthetic-rec-1", corrected)
        self.assertEqual(field(verdict, "verdict"), verdict_before)
        self.assertEqual(field(verdict, "position"), position_before)


if __name__ == "__main__":
    unittest.main()
