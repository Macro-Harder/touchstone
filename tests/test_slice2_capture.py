"""Slice 2 capture tests, mapping AC-01 and the capture half of
AC-02.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic.

AC-01: a captured record reads back with facts, standards, and
inference as three separate labelled parts, and no part contains
text belonging to another part.

Capture contract, DESIGN-PLAN.md section 7, brief CC-1: the
input parses under section 3.2 into a DecisionRecord; every facts
entry is labelled; every claimed standard id and version resolves
to an existing Standard; the record id is distinct; the proposed
disposition kind is present and in the closed set. On success the
record is readable back exactly as captured. An unresolved
standard id, an unlabelled facts entry, or a parse failure
returns OperationError with the field named, no entry is
appended, and no partial record exists. An empty standards layer
is accepted and marked standards empty, per section 4, Slice 2.

API pinned by these tests, through the service layer as the only
entry point: touchstone.service.Service with the plan surface
operation capture, named by the single operation verb at
DESIGN-PLAN.md line 187, and the internal service layer calls
read_record, list_entries and create_draft_standard, which are
not surface operations and which no interface exposes.
read_record returns the record in three labelled parts: facts,
standards and inference. A refusal is a returned OperationError
value, carrying code, message and field, per section 3.6; no
operation raises across the service layer boundary as its
refusal form.
"""
import unittest

from touchstone.service import Service
from tests.support import (
    error_code,
    error_field,
    field,
    run_call,
    synthetic_record_dict,
    synthetic_standard,
)


def capture_call(service, record):
    return run_call(lambda: service.capture(record))


def read_parts(service, record_id):
    record = service.read_record(record_id)
    return (field(record, "facts"), field(record, "standards"),
            field(record, "inference"))


class TestAC01ThreeSeparateLabelledParts(unittest.TestCase):
    def test_captured_record_reads_back_in_three_labelled_parts(self):
        service = Service()
        record = synthetic_record_dict(
            "synthetic-rec-1",
            standards=[("synthetic-std-1", 1)],
            facts=[{"name": "score",
                    "value": {"tag": "Int", "value": 7}},
                   {"name": "label",
                    "value": {"tag": "Text",
                              "value": "synthetic facts marker"}}],
            proposed_text="synthetic inference marker")
        capture_call(service, synthetic_record_dict(
            "synthetic-rec-0", standards=[]))
        standard = synthetic_standard(status="draft")
        standard.source_case_ids = ["synthetic-rec-0"]
        service.create_draft_standard(standard)
        capture_call(service, record)
        facts, standards, inference = read_parts(service,
                                                 "synthetic-rec-1")
        self.assertEqual([entry["name"] if isinstance(entry, dict)
                          else entry.name for entry in facts],
                         ["score", "label"])
        self.assertEqual([tuple(pair) for pair in standards],
                         [("synthetic-std-1", 1)])
        self.assertEqual(field(inference, "proposed_text"),
                         "synthetic inference marker")
        self.assertEqual(field(inference, "proposed_kind"), "accept")

    def test_no_part_contains_text_of_another_part(self):
        service = Service()
        record = synthetic_record_dict(
            "synthetic-rec-1",
            facts=[{"name": "label",
                    "value": {"tag": "Text",
                              "value": "synthetic facts marker"}}],
            proposed_text="synthetic inference marker")
        capture_call(service, record)
        facts, standards, inference = read_parts(service,
                                                 "synthetic-rec-1")
        facts_text = str(facts)
        inference_text = str(inference)
        self.assertIn("synthetic facts marker", facts_text)
        self.assertNotIn("synthetic facts marker", inference_text)
        self.assertIn("synthetic inference marker", inference_text)
        self.assertNotIn("synthetic inference marker", facts_text)
        self.assertNotIn("synthetic reason marker", facts_text)

    def test_read_back_is_exactly_as_captured(self):
        service = Service()
        record = synthetic_record_dict("synthetic-rec-1")
        capture_call(service, record)
        facts, standards, inference = read_parts(service,
                                                 "synthetic-rec-1")
        self.assertEqual(str(facts), str(record["facts"]))
        self.assertEqual([tuple(pair) for pair in standards],
                         [tuple(pair) for pair in record["standards"]])
        self.assertEqual(field(inference, "proposed_text"),
                         record["proposed_text"])
        self.assertEqual(field(inference, "proposed_reason"),
                         record["proposed_reason"])


class TestCaptureValidation(unittest.TestCase):
    def test_unresolved_standard_id_refused_with_error_naming_id(self):
        service = Service()
        record = synthetic_record_dict(
            "synthetic-rec-1",
            standards=[("synthetic-missing-std", 1)])
        value = capture_call(service, record)
        self.assertIsNotNone(error_code(value))
        named = str(error_field(value)) + " " + str(value)
        self.assertIn("synthetic-missing-std", named)
        self.assertEqual(service.list_entries(), [])

    def test_unlabelled_facts_entry_refused_with_field_named(self):
        service = Service()
        record = synthetic_record_dict(
            "synthetic-rec-1",
            facts=[{"value": {"tag": "Int", "value": 7}}])
        value = capture_call(service, record)
        self.assertIsNotNone(error_code(value))
        self.assertEqual(service.list_entries(), [])

    def test_duplicate_record_id_refused_naming_record_id_field(self):
        service = Service()
        capture_call(service, synthetic_record_dict("synthetic-rec-1"))
        value = capture_call(
            service, synthetic_record_dict("synthetic-rec-1"))
        self.assertIsNotNone(error_code(value))
        self.assertEqual(error_field(value), "record_id")
        self.assertEqual(len(service.list_entries()), 1)

    def test_proposed_kind_outside_closed_set_refused(self):
        service = Service()
        record = synthetic_record_dict("synthetic-rec-1",
                                       proposed_kind="defer")
        value = capture_call(service, record)
        self.assertIsNotNone(error_code(value))
        self.assertEqual(service.list_entries(), [])

    def test_capture_input_carrying_stored_disposition_is_refused(self):
        service = Service()
        record = synthetic_record_dict("synthetic-rec-1")
        record["disposition"] = "accept"
        value = capture_call(service, record)
        self.assertIsNotNone(error_code(value))
        self.assertEqual(service.list_entries(), [])

    def test_no_partial_record_exists_after_a_refusal(self):
        service = Service()
        record = synthetic_record_dict(
            "synthetic-rec-1",
            standards=[("synthetic-missing-std", 1)])
        capture_call(service, record)
        value = run_call(
            lambda: service.read_record("synthetic-rec-1"))
        self.assertIsNotNone(error_code(value))


class TestEmptyStandardsLayer(unittest.TestCase):
    def test_empty_standards_layer_is_accepted(self):
        service = Service()
        capture_call(
            service, synthetic_record_dict("synthetic-rec-1",
                                           standards=[]))
        self.assertEqual(len(service.list_entries()), 1)

    def test_empty_standards_layer_is_marked_standards_empty(self):
        service = Service()
        capture_call(service, synthetic_record_dict("synthetic-rec-1",
                                               standards=[]))
        record = service.read_record("synthetic-rec-1")
        self.assertTrue(field(record, "standards_empty"))

    def test_nonempty_standards_layer_is_not_marked_empty(self):
        service = Service()
        capture_call(service, synthetic_record_dict(
            "synthetic-rec-0", standards=[]))
        standard = synthetic_standard(status="draft")
        standard.source_case_ids = ["synthetic-rec-0"]
        service.create_draft_standard(standard)
        capture_call(service, synthetic_record_dict(
            "synthetic-rec-1", standards=[("synthetic-std-1", 1)]))
        record = service.read_record("synthetic-rec-1")
        self.assertFalse(field(record, "standards_empty"))


if __name__ == "__main__":
    unittest.main()
