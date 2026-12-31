"""Slice 3 engine tests, mapping AC-05.

Synthetic fixtures only. Every fixture in this file is synthetic, names
no domain and no curator, and is marked synthetic. Promoted Standard
values are fixture values built inside the test, in promoted status,
synthetic and marked synthetic, supplied directly to the engine as
inputs. No fixture value is promoted by an act and no fixture standing
is presented as a promotion or curator decision.

API pinned by these tests, from DESIGN-PLAN.md sections 2.6, 3.1
and 3.2 and the surface naming at plan line 187 in section 4:
  touchstone.shapes: FactValue, FactEntry, StandardCondition,
    Standard, DecisionRecord
  touchstone.service.Service: engine(record, standards), the
    service layer operation named engine, in the one pinned
    call form at records/STEP-13-call-form-pin.md: a Service
    instance as receiver, two positional arguments in that
    order, the first a DecisionRecord value and not a record id
    and not a record dict, the second a list of Standard
    values, and no position argument and no keyword arguments,
    returning one result per Standard supplied. Each result carries the fields
    standard, held, outcome and condition_results, in that naming,
    and each condition result carries held and reason, where
    reason is None when the condition held and otherwise one of
    missing_field or type_mismatch. These result field names are
    the names this file pins, recorded in the Step 13 fix paper
    for this seat, because the plan states the engine outcome in
    words at section 3.2 and fixes no other field name for it.
"""
import unittest

from touchstone.shapes import (
    DecisionRecord,
    FactEntry,
    FactValue,
    Standard,
    StandardCondition,
)
from touchstone.service import Service

SYNTHETIC = "synthetic"


def text(value):
    return FactValue(tag="Text", value=value)


def integer(value):
    return FactValue(tag="Int", value=value)


def boolean(value):
    return FactValue(tag="Bool", value=value)


def text_list(values):
    return FactValue(tag="TextList", value=list(values))


def record(facts, proposed_kind="accept", standards=None, record_id="synthetic-rec-1"):
    return DecisionRecord(
        record_id=record_id,
        proposer_id="synthetic-proposer",
        facts=facts,
        standards=list(standards or []),
        proposed_text="synthetic proposed text",
        proposed_reason="synthetic reason",
        proposed_kind=proposed_kind,
        supersedes_id=None,
        position=1,
        domain_name=SYNTHETIC,
    )


def condition(field_name, comparison, value):
    return StandardCondition(field_name=field_name, comparison=comparison, value=value)


def promoted_standard(conditions, outcome="accept", standard_id="synthetic-std-1",
                      source_case_ids=("synthetic-case-1",)):
    return Standard(
        standard_id=standard_id,
        version=1,
        conditions=list(conditions),
        outcome=outcome,
        status="promoted",
        source_case_ids=list(source_case_ids),
    )


def eval_conditions(facts, cond):
    """Run one condition through the engine operation.

    The condition is wrapped in one promoted Standard fixture, the
    engine result for that Standard is taken, and its single
    condition result is returned.
    """
    std = promoted_standard([cond])
    results = Service().engine(record(facts), [std])
    return results[0].condition_results[0]


class TestStandardAllConditionsHold(unittest.TestCase):
    def test_standard_whose_conditions_all_hold_returns_its_outcome(self):
        facts = [FactEntry("score", integer(7)), FactEntry("label", text("alpha"))]
        std = promoted_standard(
            [condition("score", "ge", integer(5)), condition("label", "eq", text("alpha"))],
            outcome="edit",
        )
        results = Service().engine(record(facts), [std])
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].held)
        self.assertEqual(results[0].outcome, "edit")
        self.assertEqual(results[0].standard.standard_id, "synthetic-std-1")

    def test_standard_with_one_failing_condition_does_not_hold(self):
        facts = [FactEntry("score", integer(3))]
        std = promoted_standard([condition("score", "ge", integer(5))], outcome="edit")
        results = Service().engine(record(facts), [std])
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0].held)


class TestAbsentFieldAndTypeMismatch(unittest.TestCase):
    def test_absent_field_is_not_held_with_reason_missing_field(self):
        result = eval_conditions([FactEntry("score", integer(7))],
                                 condition("absent_field", "eq", integer(7)))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "missing_field")

    def test_absent_field_is_never_an_error(self):
        std = promoted_standard([condition("absent_field", "eq", integer(1))])
        results = Service().engine(record([]), [std])
        self.assertFalse(results[0].held)

    def test_type_mismatch_is_not_held_with_reason_type_mismatch(self):
        result = eval_conditions([FactEntry("score", text("seven"))],
                                 condition("score", "ge", integer(5)))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")

    def test_text_ordering_comparison_is_type_mismatch(self):
        result = eval_conditions([FactEntry("label", text("beta"))],
                                 condition("label", "lt", text("alpha")))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")


class TestTwinFixturesPerComparison(unittest.TestCase):
    """Each pair differs in one field only: the fact value."""

    def check_twin(self, comparison, cond_value, holding_fact, failing_fact):
        held = eval_conditions([FactEntry("f", holding_fact)], condition("f", comparison, cond_value))
        not_held = eval_conditions([FactEntry("f", failing_fact)], condition("f", comparison, cond_value))
        self.assertTrue(held.held, comparison)
        self.assertFalse(not_held.held, comparison)

    def test_twin_eq(self):
        self.check_twin("eq", text("alpha"), text("alpha"), text("beta"))

    def test_twin_ne(self):
        self.check_twin("ne", text("alpha"), text("beta"), text("alpha"))

    def test_twin_lt(self):
        self.check_twin("lt", integer(10), integer(9), integer(10))

    def test_twin_le(self):
        self.check_twin("le", integer(10), integer(10), integer(11))

    def test_twin_gt(self):
        self.check_twin("gt", integer(10), integer(11), integer(10))

    def test_twin_ge(self):
        self.check_twin("ge", integer(10), integer(10), integer(9))

    def test_twin_in_list(self):
        self.check_twin("in_list", text_list(["alpha", "beta"]), text("beta"), text("gamma"))

    def test_twin_text_contains(self):
        self.check_twin("text_contains", text("alp"), text("alpha"), text("beta"))

    def test_twin_eq_text_list_order_matters(self):
        held = eval_conditions([FactEntry("f", text_list(["a", "b"]))],
                               condition("f", "eq", text_list(["a", "b"])))
        reversed_result = eval_conditions([FactEntry("f", text_list(["b", "a"]))],
                                          condition("f", "eq", text_list(["a", "b"])))
        self.assertTrue(held.held)
        self.assertFalse(reversed_result.held)


class TestTaggedRepresentationTwins(unittest.TestCase):
    """Pairs differ only in the FactValue tag, per section 3.2 R10-5."""

    def test_twin_bool_against_int_never_equal_under_eq(self):
        bool_side = eval_conditions([FactEntry("f", boolean(True))], condition("f", "eq", integer(1)))
        int_side = eval_conditions([FactEntry("f", integer(1))], condition("f", "eq", integer(1)))
        self.assertTrue(int_side.held)
        self.assertFalse(bool_side.held)
        self.assertEqual(bool_side.reason, "type_mismatch")

    def test_twin_bool_against_int_condition_side(self):
        result = eval_conditions([FactEntry("f", integer(1))], condition("f", "eq", boolean(True)))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")

    def test_twin_text_against_int_never_equal_under_eq(self):
        text_side = eval_conditions([FactEntry("f", text("1"))], condition("f", "eq", integer(1)))
        int_side = eval_conditions([FactEntry("f", integer(1))], condition("f", "eq", integer(1)))
        self.assertTrue(int_side.held)
        self.assertFalse(text_side.held)
        self.assertEqual(text_side.reason, "type_mismatch")

    def test_twin_text_against_int_condition_side(self):
        result = eval_conditions([FactEntry("f", integer(1))], condition("f", "eq", text("1")))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")


class TestInListAndTextContainsRequirements(unittest.TestCase):
    def test_in_list_requires_text_list_condition_value(self):
        result = eval_conditions([FactEntry("f", text("alpha"))],
                                 condition("f", "in_list", text("alpha")))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")

    def test_in_list_requires_text_fact(self):
        result = eval_conditions([FactEntry("f", integer(1))],
                                 condition("f", "in_list", text_list(["alpha"])))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")

    def test_text_contains_requires_text_on_both_sides(self):
        result = eval_conditions([FactEntry("f", integer(12))],
                                 condition("f", "text_contains", text("1")))
        self.assertFalse(result.held)
        self.assertEqual(result.reason, "type_mismatch")


if __name__ == "__main__":
    unittest.main()
