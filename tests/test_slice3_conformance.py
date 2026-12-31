"""Slice 3 conformance tests, mapping AC-05.

Synthetic fixtures only. Every fixture in this file is synthetic, names
no domain and no curator, and is marked synthetic. Promoted Standard
values are fixture values built inside the test, in promoted status,
synthetic and marked synthetic, supplied directly to conformance as
inputs. No fixture value is promoted by an act and no fixture standing
is presented as a promotion or curator decision.

Verdict mapping pinned here, from DESIGN-PLAN.md section 2.6:
novel when no promoted Standard holds, or when the record standards
layer is empty (with the standards empty marking carried into the
result); conflict when at least one holding Standard outcome differs
from the proposed kind, or when two holding Standards give different
outcomes from each other; agree otherwise, when at least one Standard
holds and every holding outcome equals the proposed kind. Supporting
case ids are the source case ids of the holding Standards, in registry
order, with duplicates removed; where no Standard holds the list is
empty. A retired Standard takes no part in conformance.

Conformance contract pinned here, from DESIGN-PLAN.md section 7:
a ConformanceResult is recorded with its verdict, its supporting
case ids, and the registry order position of the standard set it
was computed against. The result is held in the recorded results
home at section 3.1 and is read back by its result id.

API pinned by these tests, under the surface naming at plan
line 187 in section 4:
  touchstone.service.Service: capture(record), the draft standard
    act create_draft_standard(standard) in the form the Slice 2
    tests pin for the manual act at section 2.6, and
    conformance(record_id, standards, position), the service
    layer operation named conformance, in the one pinned call
    form at records/STEP-13-call-form-pin.md: a Service instance
    as receiver, three positional arguments in that order, the
    first a record id text string naming a record captured in
    that service, the second a list of Standard values, the
    third the registry order position of the standard set the
    verdict is computed against. It returns a ConformanceResult
    carrying the fields result_id, record_id, verdict,
    supporting_case_ids, standards_empty and position, in the
    naming the Slice 0 shape tests pin for that shape.
  Read back form, as disposed in that same pin paper under
    F-AT02-R2-2: conformance_result(result_id) on the same
    service, returning the recorded ConformanceResult with that
    id. That read back is not one of the thirteen service layer
    operations at plan line 187 and is not added to that list:
    the plan at section 3.1 states that a recorded result is
    read back by its own id and fixes no call name for that
    read.
Whether conformance blocks a proposal stands NOT DECIDED under
N-016 at S6-C13; these tests test verdict recording only and no
blocking mode.
"""
import unittest

from touchstone.shapes import (
    FactValue,
    OperationError,
    Standard,
    StandardCondition,
)
from touchstone.service import Service

SYNTHETIC = "synthetic"


def integer(value):
    return FactValue(tag="Int", value=value)


def record_dict(facts, proposed_kind="accept", standards=None,
                record_id="synthetic-rec-1"):
    return {
        "record_id": record_id,
        "proposer_id": "synthetic-proposer",
        "facts": facts,
        "standards": list(standards if standards is not None
                          else [("synthetic-std-1", 1)]),
        "proposed_text": "synthetic proposed text",
        "proposed_reason": "synthetic reason",
        "proposed_kind": proposed_kind,
        "supersedes_id": None,
        "domain_name": SYNTHETIC,
    }


def score_fact(value):
    return {"name": "score", "value": {"tag": "Int", "value": value}}


def named_fact(name, value):
    return {"name": name, "value": {"tag": "Int", "value": value}}


def text_fact(name, value):
    return {"name": name, "value": {"tag": "Text", "value": value}}


def std(standard_id, outcome, source_case_ids, status="promoted", field_value=5):
    return Standard(
        standard_id=standard_id,
        version=1,
        conditions=[StandardCondition(field_name="score", comparison="ge",
                                      value=integer(field_value))],
        outcome=outcome,
        status=status,
        source_case_ids=list(source_case_ids),
    )


def service_with_record(facts, proposed_kind="accept", claimed=None,
                        record_id="synthetic-rec-1"):
    """A service holding one captured record, at a known position.

    Draft Standard fixtures are created first, in the Slice 2
    form, so a capture claiming those standard ids resolves.
    Returns the service and the registry position the service
    stands at after the capture, read from its last entry.
    """
    service = Service()
    seed = service.capture(record_dict(
        facts, standards=[], record_id="synthetic-rec-0"))
    if isinstance(seed, OperationError):
        raise AssertionError("seed capture was refused: %r" % (seed,))
    for standard_id in dict.fromkeys(
            pair[0] for pair in (claimed if claimed is not None
                                 else [("synthetic-std-1", 1)])):
        service.create_draft_standard(std(
            standard_id, "accept", ["synthetic-rec-0"], status="draft"))
    result = service.capture(record_dict(
        facts, proposed_kind=proposed_kind, standards=claimed,
        record_id=record_id))
    if isinstance(result, OperationError):
        raise AssertionError("capture was refused: %r" % (result,))
    entries = service.list_entries()
    return service, entries[-1].position


def run_conformance(facts, standards, proposed_kind="accept", claimed=None):
    service, position = service_with_record(
        facts, proposed_kind=proposed_kind, claimed=claimed)
    result = service.conformance(
        "synthetic-rec-1", list(standards), position)
    if isinstance(result, OperationError):
        raise AssertionError("conformance was refused: %r" % (result,))
    return service, position, result


class TestNovel(unittest.TestCase):
    def test_proposal_meeting_no_standard_conditions_returns_novel(self):
        _service, position, result = run_conformance(
            [score_fact(1)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])])
        self.assertEqual(result.verdict, "novel")
        self.assertEqual(list(result.supporting_case_ids), [])
        self.assertFalse(result.standards_empty)
        self.assertEqual(result.position, position)

    def test_absent_field_verdict_follows_section_2_6_mapping(self):
        _service, _position, result = run_conformance(
            [named_fact("other", 7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])])
        self.assertEqual(result.verdict, "novel")
        self.assertEqual(list(result.supporting_case_ids), [])
        self.assertFalse(result.standards_empty)

    def test_type_mismatch_verdict_follows_section_2_6_mapping(self):
        _service, _position, result = run_conformance(
            [text_fact("score", "seven")],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])])
        self.assertEqual(result.verdict, "novel")
        self.assertFalse(result.standards_empty)


class TestAgreeAndConflict(unittest.TestCase):
    def test_single_holding_standard_matching_proposed_kind_gives_agree(self):
        _service, _position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])],
            proposed_kind="accept")
        self.assertEqual(result.verdict, "agree")
        self.assertEqual(list(result.supporting_case_ids), ["synthetic-case-1"])
        self.assertFalse(result.standards_empty)

    def test_two_holding_standards_same_outcome_equal_to_proposed_give_agree(self):
        claimed = [("synthetic-std-1", 1), ("synthetic-std-2", 1)]
        _service, _position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"]),
             std("synthetic-std-2", "accept", ["synthetic-case-2"])],
            proposed_kind="accept", claimed=claimed)
        self.assertEqual(result.verdict, "agree")
        self.assertEqual(list(result.supporting_case_ids),
                         ["synthetic-case-1", "synthetic-case-2"])
        self.assertFalse(result.standards_empty)

    def test_two_holding_standards_different_outcomes_give_conflict(self):
        claimed = [("synthetic-std-1", 1), ("synthetic-std-2", 1)]
        _service, _position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"]),
             std("synthetic-std-2", "reject", ["synthetic-case-2"])],
            proposed_kind="accept", claimed=claimed)
        self.assertEqual(result.verdict, "conflict")
        self.assertFalse(result.standards_empty)

    def test_holding_outcome_differing_from_proposed_kind_gives_conflict(self):
        _service, _position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "reject", ["synthetic-case-1"])],
            proposed_kind="accept")
        self.assertEqual(result.verdict, "conflict")
        self.assertFalse(result.standards_empty)

    def test_supporting_case_ids_deduplicated(self):
        claimed = [("synthetic-std-1", 1), ("synthetic-std-2", 1)]
        _service, _position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"]),
             std("synthetic-std-2", "accept", ["synthetic-case-1"])],
            proposed_kind="accept", claimed=claimed)
        self.assertEqual(result.verdict, "agree")
        self.assertEqual(list(result.supporting_case_ids), ["synthetic-case-1"])
        self.assertFalse(result.standards_empty)


class TestEmptyStandardsLayer(unittest.TestCase):
    def test_empty_standards_layer_gives_novel_with_standards_empty_marking(self):
        service, position = service_with_record([score_fact(7)], claimed=[])
        result = service.conformance(
            "synthetic-rec-1",
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])],
            position)
        self.assertEqual(result.verdict, "novel")
        self.assertTrue(result.standards_empty)
        self.assertEqual(list(result.supporting_case_ids), [])
        self.assertEqual(result.position, position)


class TestRetiredStandard(unittest.TestCase):
    def test_retired_standard_takes_no_part_in_conformance(self):
        retired = std("synthetic-std-1", "reject", ["synthetic-case-1"], status="retired")
        _service, _position, result = run_conformance(
            [score_fact(7)], [retired], proposed_kind="accept")
        self.assertEqual(result.verdict, "novel")
        self.assertEqual(list(result.supporting_case_ids), [])
        self.assertFalse(result.standards_empty)

    def test_retired_standard_does_not_create_conflict_beside_holding_one(self):
        retired = std("synthetic-std-1", "reject", ["synthetic-case-1"], status="retired")
        holding = std("synthetic-std-2", "accept", ["synthetic-case-2"])
        claimed = [("synthetic-std-1", 1), ("synthetic-std-2", 1)]
        _service, _position, result = run_conformance(
            [score_fact(7)], [retired, holding],
            proposed_kind="accept", claimed=claimed)
        self.assertEqual(result.verdict, "agree")
        self.assertEqual(list(result.supporting_case_ids), ["synthetic-case-2"])
        self.assertFalse(result.standards_empty)

    def test_draft_standard_takes_no_part_in_conformance(self):
        draft = std("synthetic-std-1", "accept", ["synthetic-case-1"], status="draft")
        _service, _position, result = run_conformance([score_fact(7)], [draft])
        self.assertEqual(result.verdict, "novel")
        self.assertFalse(result.standards_empty)


class TestRecordedPosition(unittest.TestCase):
    def test_result_carries_position_of_standard_set_it_was_computed_against(self):
        _service, position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])],
            proposed_kind="accept")
        self.assertEqual(result.record_id, "synthetic-rec-1")
        self.assertEqual(result.position, position)

    def test_result_read_back_from_recorded_home_carries_same_position(self):
        service, position, result = run_conformance(
            [score_fact(7)],
            [std("synthetic-std-1", "accept", ["synthetic-case-1"])],
            proposed_kind="accept")
        read_back = service.conformance_result(result.result_id)
        self.assertEqual(read_back.result_id, result.result_id)
        self.assertEqual(read_back.verdict, result.verdict)
        self.assertEqual(list(read_back.supporting_case_ids),
                         list(result.supporting_case_ids))
        self.assertEqual(read_back.position, position)
        self.assertEqual(read_back.position, result.position)


if __name__ == "__main__":
    unittest.main()
