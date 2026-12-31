"""Slice 0 shape construction tests.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic.

These tests pin the definitions of DESIGN-PLAN.md section 3 as
code facing definitions, so no later slice invents them: the
shapes of section 3.1, the shapes named at section 3.2, the
disposition representation at section 3.3, the transition sets at
section 3.5, the one operation error type at section 3.6, the
entry kind reconciliation of decision D8-5 at section 2.5, and
the comparison semantics definitions of section 3.2.

API pinned by these tests, from the section 4 module map:
  touchstone.shapes: DecisionRecord, DispositionRecord,
    RegistryEntry, EvalCase, EvalSet, ReplayRun, Standard,
    SetProvenanceRecord, CandidatePromotionRecord,
    StandardPromotionRecord, FactEntry, FactValue,
    StandardCondition, CandidateRef, CandidateOutput,
    RawCandidateReturn, SupersessionRecord, RetirementRecord,
    CensusRecord, FreezeRecord, GatedReviewRecord,
    SystemNoticeRecord, VerificationResult, ConformanceResult,
    SurfaceReport, ExportBundle, OperationError, and the closed
    set constants ENTRY_KINDS, DISPOSITION_KINDS,
    FACT_VALUE_TAGS, COMPARISONS and OPERATION_ERROR_CODES.
Construction refusals raise OperationError, the one operation
error type of section 3.6.
"""
import unittest

from touchstone.shapes import (
    CandidateOutput,
    CandidatePromotionRecord,
    CandidateRef,
    CensusRecord,
    ConformanceResult,
    DecisionRecord,
    DispositionRecord,
    EvalCase,
    EvalSet,
    ExportBundle,
    FactEntry,
    FactValue,
    FreezeRecord,
    GatedReviewRecord,
    OperationError,
    RegistryEntry,
    ReplayRun,
    RetirementRecord,
    SetProvenanceRecord,
    Standard,
    StandardCondition,
    StandardPromotionRecord,
    SupersessionRecord,
    SurfaceReport,
    SystemNoticeRecord,
    VerificationResult,
)
from touchstone import shapes
from tests.support import (
    SYNTHETIC,
    boolean,
    integer,
    synthetic_decision_record,
    synthetic_standard,
    text,
    text_list,
)

GENESIS = "0" * 64


def make_disposition_fixture(**overrides):
    values = {
        "disposition_id": "synthetic-disp-1",
        "decision_record_id": "synthetic-rec-1",
        "kind": "accept",
        "operator_id": "synthetic-operator",
        "reason": "synthetic reason",
        "refused_outcome": None,
        "resulting_text": None,
        "merged_from_record_ids": None,
        "merge_role": None,
        "position": 2,
    }
    values.update(overrides)
    return DispositionRecord(**values)


class TestDecisionRecordShape(unittest.TestCase):
    def test_decision_record_constructs_with_three_separate_layers(self):
        record = synthetic_decision_record()
        self.assertEqual(record.record_id, "synthetic-rec-1")
        self.assertEqual([entry.name for entry in record.facts],
                         ["score", "label"])
        self.assertEqual(list(record.standards),
                         [("synthetic-std-1", 1)])
        self.assertEqual(record.proposed_text,
                         "synthetic inference marker")
        self.assertEqual(record.proposed_kind, "accept")
        self.assertEqual(record.domain_name, SYNTHETIC)

    def test_decision_record_carries_no_stored_disposition(self):
        record = synthetic_decision_record()
        self.assertFalse(hasattr(record, "disposition"))

    def test_decision_record_construction_with_disposition_is_refused(self):
        with self.assertRaises(OperationError):
            DecisionRecord(
                record_id="synthetic-rec-1",
                proposer_id="synthetic-proposer",
                facts=[], standards=[],
                proposed_text="synthetic inference marker",
                proposed_reason="synthetic reason",
                proposed_kind="accept", supersedes_id=None,
                position=1, domain_name=SYNTHETIC,
                disposition="accept")

    def test_proposed_kind_outside_closed_set_is_refused(self):
        with self.assertRaises(OperationError):
            synthetic_decision_record(proposed_kind="defer")

    def test_each_proposed_kind_in_closed_set_constructs(self):
        for kind in ("accept", "edit", "merge", "reject"):
            record = synthetic_decision_record(proposed_kind=kind)
            self.assertEqual(record.proposed_kind, kind)


class TestFactValueSemantics(unittest.TestCase):
    """Comparison semantics definitions of section 3.2.

    Every FactValue carries its kind as an explicit tag, stored
    and compared as part of the value, and every comparison checks
    the tag before any payload, so a Bool value and an Int value
    never compare equal, and a Text value and an Int value never
    compare equal. No coercion between types is performed.
    """

    def test_bool_and_int_with_same_payload_never_compare_equal(self):
        self.assertNotEqual(boolean(True), integer(1))
        self.assertNotEqual(boolean(False), integer(0))

    def test_text_and_int_never_compare_equal(self):
        self.assertNotEqual(text("7"), integer(7))

    def test_same_tag_and_payload_compare_equal(self):
        self.assertEqual(integer(7), integer(7))
        self.assertEqual(text("synthetic"), text("synthetic"))
        self.assertEqual(boolean(True), boolean(True))

    def test_text_list_compares_element_by_element_in_order(self):
        self.assertEqual(text_list(["a", "b"]), text_list(["a", "b"]))
        self.assertNotEqual(text_list(["a", "b"]), text_list(["b", "a"]))
        self.assertNotEqual(text_list(["a"]), text_list(["a", "b"]))

    def test_fact_value_tag_outside_closed_set_is_refused(self):
        with self.assertRaises(OperationError):
            FactValue(tag="Float", value=1.5)

    def test_fact_value_tags_are_the_closed_set(self):
        self.assertEqual(set(shapes.FACT_VALUE_TAGS),
                         {"Text", "Int", "Bool", "TextList"})

    def test_fact_entry_is_a_name_and_a_fact_value(self):
        entry = FactEntry("score", integer(7))
        self.assertEqual(entry.name, "score")
        self.assertEqual(entry.value, integer(7))


class TestStandardConditionDefinitions(unittest.TestCase):
    def test_comparison_closed_set_is_the_section_3_2_set(self):
        self.assertEqual(set(shapes.COMPARISONS),
                         {"eq", "ne", "lt", "le", "gt", "ge",
                          "in_list", "text_contains"})

    def test_condition_outside_comparison_set_is_refused(self):
        with self.assertRaises(OperationError):
            StandardCondition(field_name="score",
                              comparison="approx",
                              value=integer(7))

    def test_condition_constructs_with_field_comparison_value(self):
        cond = StandardCondition(field_name="score", comparison="ge",
                                 value=integer(5))
        self.assertEqual(cond.field_name, "score")
        self.assertEqual(cond.comparison, "ge")
        self.assertEqual(cond.value, integer(5))


class TestStandardShape(unittest.TestCase):
    def test_standard_with_empty_condition_list_is_refused(self):
        with self.assertRaises(OperationError):
            Standard(standard_id="synthetic-std-1", version=1,
                     conditions=[], outcome="accept",
                     status="draft",
                     source_case_ids=["synthetic-case-1"])

    def test_standard_status_outside_closed_set_is_refused(self):
        with self.assertRaises(OperationError):
            synthetic_standard(status="active")

    def test_standard_constructs_in_each_status(self):
        for status in ("draft", "promoted", "retired"):
            std = synthetic_standard(status=status)
            self.assertEqual(std.status, status)


class TestDispositionRecordShape(unittest.TestCase):
    """The disposition representation of sections 3.1 and 3.3."""

    def test_disposition_kinds_are_the_closed_set(self):
        self.assertEqual(set(shapes.DISPOSITION_KINDS),
                         {"accept", "edit", "merge", "reject"})

    def test_kind_outside_closed_set_is_refused(self):
        with self.assertRaises(OperationError):
            make_disposition_fixture(kind="defer")

    def test_resulting_text_present_for_edit_and_absent_for_accept(self):
        edited = make_disposition_fixture(kind="edit",
                             resulting_text="synthetic edited text")
        self.assertEqual(edited.resulting_text,
                         "synthetic edited text")
        with self.assertRaises(OperationError):
            make_disposition_fixture(kind="accept",
                        resulting_text="synthetic edited text")
        with self.assertRaises(OperationError):
            make_disposition_fixture(kind="edit", resulting_text=None)

    def test_refused_outcome_marks_a_refusal_entry(self):
        refusal = make_disposition_fixture(refused_outcome="reject")
        self.assertEqual(refusal.refused_outcome, "reject")
        ordinary = make_disposition_fixture()
        self.assertIsNone(ordinary.refused_outcome)

    def test_merge_role_only_where_kind_is_merge(self):
        surviving = make_disposition_fixture(
            kind="merge", resulting_text="synthetic surviving text",
            merged_from_record_ids=["synthetic-rec-2"],
            merge_role="surviving")
        self.assertEqual(surviving.merge_role, "surviving")
        with self.assertRaises(OperationError):
            make_disposition_fixture(kind="accept", merge_role="surviving")

    def test_merged_from_record_carries_its_own_merge_disposition(self):
        merged_from = make_disposition_fixture(
            decision_record_id="synthetic-rec-2", kind="merge",
            resulting_text="synthetic surviving text",
            merged_from_record_ids=None, merge_role="merged_from")
        self.assertEqual(merged_from.merge_role, "merged_from")
        self.assertIsNone(merged_from.merged_from_record_ids)
        self.assertEqual(merged_from.resulting_text,
                         "synthetic surviving text")


class TestEntryKindReconciliation(unittest.TestCase):
    """Decision D8-5: the nine kind set, with the system_notice
    literal kind value in the canonical encoding."""

    EXPECTED = {"decision", "disposition", "supersession",
                "promotion", "retirement", "census", "freeze",
                "review", "system_notice"}

    def test_entry_kinds_are_exactly_the_nine_kind_set(self):
        self.assertEqual(set(shapes.ENTRY_KINDS), self.EXPECTED)

    def test_system_notice_literal_kind_value(self):
        self.assertIn("system_notice", shapes.ENTRY_KINDS)

    def test_registry_entry_constructs_for_each_kind(self):
        for kind in sorted(self.EXPECTED):
            entry = RegistryEntry(
                entry_id="1", kind=kind, payload={},
                payload_hash=GENESIS, prev_hash=GENESIS, position=1)
            self.assertEqual(entry.kind, kind)

    def test_registry_entry_kind_outside_set_is_refused(self):
        with self.assertRaises(OperationError):
            RegistryEntry(entry_id="1", kind="refusal", payload={},
                          payload_hash=GENESIS, prev_hash=GENESIS,
                          position=1)

    def test_no_separate_refusal_kind_exists(self):
        self.assertNotIn("refusal", shapes.ENTRY_KINDS)
        self.assertNotIn("refused", shapes.ENTRY_KINDS)


class TestEvalCaseAndSetShapes(unittest.TestCase):
    def test_eval_case_states_are_draft_frozen_retired(self):
        for state in ("draft", "frozen", "retired"):
            case = EvalCase(
                case_id="synthetic-case-1",
                source_record_id="synthetic-rec-1",
                expected_kind="accept", expected_resulting_text=None,
                expected_merged_from_ids=None,
                expected_surviving_record_id=None, set_id=None,
                state=state, domain_name=SYNTHETIC)
            self.assertEqual(case.state, state)

    def test_eval_case_state_outside_set_is_refused(self):
        with self.assertRaises(OperationError):
            EvalCase(case_id="synthetic-case-1",
                     source_record_id="synthetic-rec-1",
                     expected_kind="accept",
                     expected_resulting_text=None,
                     expected_merged_from_ids=None,
                     expected_surviving_record_id=None, set_id=None,
                     state="open", domain_name=SYNTHETIC)

    def test_eval_set_only_frozen_or_retired(self):
        for state in ("frozen", "retired"):
            value = EvalSet(set_id="synthetic-set-1",
                            content_hash=GENESIS,
                            case_ids=["synthetic-case-1"],
                            freeze_record_id="synthetic-freeze-1",
                            state=state)
            self.assertEqual(value.state, state)
        for state in ("draft", "open", "building", "partial"):
            with self.assertRaises(OperationError):
                EvalSet(set_id="synthetic-set-1", content_hash=GENESIS,
                        case_ids=[], freeze_record_id="synthetic-freeze-1",
                        state=state)


class TestRemainingSection3Shapes(unittest.TestCase):
    def test_replay_run_shape_and_timeout_value(self):
        run = ReplayRun(
            run_id="synthetic-run-1",
            candidate=CandidateRef(candidate_id="synthetic-cand-1",
                                   version="1",
                                   locator="synthetic_module:run"),
            set_id="synthetic-set-1", set_hash=GENESIS,
            results=[], timeout_per_case=30)
        self.assertEqual(run.timeout_per_case, 30)

    def test_candidate_output_text_rule(self):
        out = CandidateOutput(kind="accept", resulting_text=None,
                              merged_from_record_ids=None,
                              surviving_record_id=None)
        self.assertEqual(out.kind, "accept")
        with self.assertRaises(OperationError):
            CandidateOutput(kind="accept",
                            resulting_text="synthetic text",
                            merged_from_record_ids=None,
                            surviving_record_id=None)

    def test_census_record_shape(self):
        census = CensusRecord(census_id="synthetic-census-1",
                              entry_count=3, head_hash=GENESIS,
                              position=4)
        self.assertEqual(census.entry_count, 3)

    def test_freeze_record_shape(self):
        freeze = FreezeRecord(
            freeze_record_id="synthetic-freeze-1",
            domain_name=SYNTHETIC, curator_name="synthetic name",
            case_ids=["synthetic-case-1"], set_id="synthetic-set-1",
            set_content_hash=GENESIS, position=5)
        self.assertEqual(freeze.set_id, "synthetic-set-1")

    def test_gated_review_record_carries_no_verdict(self):
        review = GatedReviewRecord(
            review_record_id="synthetic-review-1",
            draft_standard_id="synthetic-std-1",
            replay_run_id="synthetic-run-1",
            reviewer_id="synthetic-reviewer",
            evidence_summary="synthetic evidence", position=6)
        self.assertFalse(hasattr(review, "verdict"))

    def test_promotion_records_are_two_separate_shapes(self):
        candidate = CandidatePromotionRecord(
            promotion_id="synthetic-promo-1",
            subject_id="synthetic-cand-1",
            replay_run_id="synthetic-run-1",
            reviewer_id="synthetic-reviewer", verdict="refuse",
            reason="synthetic reason")
        standard = StandardPromotionRecord(
            promotion_id="synthetic-promo-2",
            subject_id="synthetic-std-1",
            replay_run_id="synthetic-run-1",
            reviewer_id="synthetic-reviewer", verdict="refuse",
            reason="synthetic reason",
            gated_review_record_id="synthetic-review-1")
        self.assertIsNot(type(candidate), type(standard))
        with self.assertRaises(OperationError):
            CandidatePromotionRecord(
                promotion_id="synthetic-promo-3",
                subject_id="synthetic-cand-1",
                replay_run_id="synthetic-run-1",
                reviewer_id="synthetic-reviewer", verdict="maybe",
                reason="synthetic reason")

    def test_supersession_and_retirement_payload_shapes(self):
        supersession = SupersessionRecord(
            target_entry_id="1", target_record_id="synthetic-rec-1",
            corrected_record=synthetic_decision_record())
        self.assertEqual(supersession.target_record_id,
                         "synthetic-rec-1")
        retirement = RetirementRecord(target_kind="standard",
                                      target_id="synthetic-std-1")
        self.assertEqual(retirement.target_kind, "standard")
        with self.assertRaises(OperationError):
            RetirementRecord(target_kind="record",
                             target_id="synthetic-rec-1")

    def test_system_notice_record_shape(self):
        notice = SystemNoticeRecord(
            notice_id="synthetic-notice-1",
            fault_description="synthetic fault",
            position=3, affected_start=None, affected_end=None)
        self.assertEqual(notice.notice_id, "synthetic-notice-1")

    def test_set_provenance_record_shape(self):
        provenance = SetProvenanceRecord(
            provenance_id="synthetic-prov-1",
            set_id="synthetic-set-1", source_start=1, source_end=4,
            disposition_mix={"accept": 1}, case_count_per_kind={"accept": 1})
        self.assertEqual(provenance.set_id, "synthetic-set-1")

    def test_verification_result_levels_and_outcomes(self):
        result = VerificationResult(
            result_id=None, level="full", range_start=None,
            range_end=None, outcome="unverified",
            first_failing_entry_id=None, census_id=None)
        self.assertEqual(result.outcome, "unverified")
        with self.assertRaises(OperationError):
            VerificationResult(
                result_id=None, level="whole", range_start=None,
                range_end=None, outcome="pass",
                first_failing_entry_id=None, census_id=None)
        with self.assertRaises(OperationError):
            VerificationResult(
                result_id=None, level="full", range_start=None,
                range_end=None, outcome="valid",
                first_failing_entry_id=None, census_id=None)

    def test_conformance_result_verdicts(self):
        for verdict in ("agree", "conflict", "novel"):
            result = ConformanceResult(
                result_id="synthetic-result-1",
                record_id="synthetic-rec-1", verdict=verdict,
                supporting_case_ids=[], standards_empty=False,
                position=1)
            self.assertEqual(result.verdict, verdict)
        with self.assertRaises(OperationError):
            ConformanceResult(
                result_id="synthetic-result-1",
                record_id="synthetic-rec-1", verdict="pass",
                supporting_case_ids=[], standards_empty=False,
                position=1)

    def test_report_and_export_shapes(self):
        report = SurfaceReport(
            report_id="synthetic-report-1", position=2,
            range_start=1, range_end=2, covered_count=1,
            uncovered_count=1, denominator=2,
            uncovered_proposal_ids=["synthetic-rec-2"],
            version_break_annotations=[])
        self.assertEqual(report.denominator, 2)
        bundle = ExportBundle(
            bundle_id="synthetic-bundle-1", range_start=1,
            range_end=2, entry_count=2, head_hash=GENESIS,
            format_version="TEF-1", manifest_hash=GENESIS,
            bundle_hash=GENESIS)
        self.assertEqual(bundle.format_version, "TEF-1")


class TestOperationErrorType(unittest.TestCase):
    """Section 3.6: one operation error type for every refusal."""

    def test_error_codes_are_the_closed_set(self):
        self.assertEqual(set(shapes.OPERATION_ERROR_CODES),
                         {"validation", "boundary", "state", "parse",
                          "storage", "unknown_version"})

    def test_operation_error_carries_code_message_field_position(self):
        err = OperationError(code="validation",
                             message="synthetic refusal",
                             field="record_id", position=3)
        self.assertEqual(err.code, "validation")
        self.assertEqual(err.field, "record_id")
        self.assertEqual(err.position, 3)
        self.assertEqual(str(err), "synthetic refusal")

    def test_operation_error_code_outside_set_is_refused(self):
        with self.assertRaises(Exception):
            OperationError(code="other", message="synthetic refusal",
                           field=None, position=None)

    def test_boundary_and_validation_differ_only_in_code(self):
        boundary = OperationError(code="boundary",
                                  message="synthetic refusal",
                                  field=None, position=None)
        validation = OperationError(code="validation",
                                    message="synthetic refusal",
                                    field=None, position=None)
        self.assertIs(type(boundary), type(validation))
        self.assertNotEqual(boundary.code, validation.code)


if __name__ == "__main__":
    unittest.main()
