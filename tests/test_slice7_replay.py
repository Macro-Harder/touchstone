"""Slice 7 replay tests, mapping AC-11 and the AC-04 determinism half.

Synthetic set values only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic. Set values
are fixture values built inside the test, supplied directly to replay
as inputs. No fixture standing is presented as a curator decision.

Fixture provenance, named: every fixture value in this file is built
inline by the helpers below, in this file, from synthetic literals.

Scoring rule pinned here, from DESIGN-PLAN.md section 2.4, decision
D8-4 as revised, applied in order, first failing step fixing the
result:
  1. a candidate that raises, reaches the timeout bound of 30 seconds
     per case, or produces no output scores error, with the timeout
     as its reason where the bound is reached;
  2. a raw return not convertible into the CandidateOutput form,
     including a kind outside the closed kind set and a resulting
     text present for accept or reject or absent for edit or merge,
     scores error and is never scored as a mismatch;
  3. a kind differing from the expected kind scores mismatch;
  4. for edit and merge, a resulting text differing from the expected
     text scores mismatch; text comparison is exact equality of the
     canonical encoding under section 3.4, with no case folding, no
     whitespace trimming and no similarity measure; Unicode NFC
     normalisation under section 3.4 is the only normalisation
     applied, so texts differing only in Unicode composition form
     score match;
  5. for merge, merged from decision record ids compared as a set, or
     the surviving record id, differing from the expected values
     scores mismatch (Step 12 finding A12-03-01);
  6. otherwise the result is match.
Steps 1 and 2 are the named tests under Step 12 finding A12-03-02.

API pinned by these tests, from sections 2.4, 3.1 and 3.2:
  touchstone.shapes: EvalCase, EvalSet, CandidateOutput, in the
    field names the Slice 0 shape tests pin (expected_resulting_text,
    expected_merged_from_ids, expected_surviving_record_id on a case;
    resulting_text, merged_from_record_ids, surviving_record_id on
    an output; case_ids on a set)
  touchstone.replay: score_case(case, raw_return) returning a result
    value carrying result (one of match, mismatch, error) and reason;
    run_replay(candidate, eval_set, cases) returning a ReplayRun
    carrying results (each row carrying case_id, result and reason),
    the summary counts under the pinned names match_count,
    mismatch_count and error_count, the set hash under set_hash and
    timeout_per_case equal to 30; compare_baselines(run_a, run_b)
    returning a comparison value whose valid field is True where the
    set hashes are identical and False where they differ, the single
    determinate form these tests pin.
A candidate is a callable taking one EvalCase and returning a raw
return: a CandidateOutput, a dict of that form, or any other value.

Timeout form pinned here: the suite carries no real 31 second sleep.
The timeout test sets a small bound through the same code path the
named value uses, by the timeout_per_case argument of run_replay,
whose default is the plan named value 30, and checks the cut off
itself: a candidate that sleeps 1.0 seconds under a 0.2 second bound
is cut off, the run finishing in less time than the candidate sleep,
with the case scored error for the timeout reason. A separate test
pins the default bound value 30 on a run that carries it.
"""
import time
import unicodedata
import unittest

from touchstone.shapes import CandidateOutput, EvalCase, EvalSet
from touchstone import replay

SYNTHETIC = "synthetic"


def field(value, name):
    """Read the one named field from a dict or an object value."""
    if isinstance(value, dict):
        return value[name]
    return getattr(value, name)


def make_case(case_id, kind="accept", text=None, merged_from=None,
              surviving=None, domain_name=SYNTHETIC):
    return EvalCase(
        case_id=case_id,
        source_record_id="synthetic-rec-" + case_id,
        expected_kind=kind,
        expected_resulting_text=text,
        expected_merged_from_ids=list(merged_from) if merged_from else None,
        expected_surviving_record_id=surviving,
        set_id="synthetic-set-1",
        state="frozen",
        domain_name=domain_name,
    )


def make_set(cases, set_hash="a" * 64):
    return EvalSet(
        set_id="synthetic-set-1",
        content_hash=set_hash,
        case_ids=[c.case_id for c in cases],
        freeze_record_id="synthetic-freeze-1",
        state="frozen",
    )


def output(kind, text=None, merged_from=None, surviving=None):
    return CandidateOutput(
        kind=kind,
        resulting_text=text,
        merged_from_record_ids=list(merged_from) if merged_from else None,
        surviving_record_id=surviving,
    )


def per_case(run):
    return [(row.case_id, row.result) for row in run.results]


class TestCandidateErrorOnOneCase(unittest.TestCase):
    def test_error_case_scores_error_run_completes_error_count_matches(self):
        cases = [make_case("c1"), make_case("c2"), make_case("c3")]

        def candidate(case):
            if case.case_id == "c2":
                raise ValueError("synthetic candidate failure")
            return output("accept")

        run = replay.run_replay(candidate, make_set(cases), cases)
        rows = dict(per_case(run))
        self.assertEqual(rows["c2"], "error")
        self.assertEqual(rows["c1"], "match")
        self.assertEqual(rows["c3"], "match")
        errors = sum(1 for _, r in per_case(run) if r == "error")
        self.assertEqual(run.error_count, errors)
        self.assertEqual(errors, 1)
        total = run.match_count + run.mismatch_count + run.error_count
        self.assertEqual(total, 3)


class TestDeterminismOnSyntheticSetValues(unittest.TestCase):
    def test_two_runs_same_candidate_same_set_hash_identical_results(self):
        cases = [make_case("c1"), make_case("c2", kind="edit", text="alpha")]

        def candidate(case):
            if case.expected_kind == "edit":
                return output("edit", text="alpha")
            return output("accept")

        aset = make_set(cases)
        first = replay.run_replay(candidate, aset, cases)
        second = replay.run_replay(candidate, aset, cases)
        self.assertEqual(per_case(first), per_case(second))
        self.assertEqual(first.set_hash, second.set_hash)


class TestScoringRuleD8_4(unittest.TestCase):
    def test_kind_mismatch_gives_mismatch(self):
        scored = replay.score_case(make_case("c1", kind="accept"),
                                   output("reject"))
        self.assertEqual(scored.result, "mismatch")

    def test_edit_text_differing_by_one_character_gives_mismatch(self):
        scored = replay.score_case(
            make_case("c1", kind="edit", text="alpha"),
            output("edit", text="alphb"))
        self.assertEqual(scored.result, "mismatch")

    def test_edit_text_differing_only_in_letter_case_gives_mismatch(self):
        scored = replay.score_case(
            make_case("c1", kind="edit", text="alpha"),
            output("edit", text="Alpha"))
        self.assertEqual(scored.result, "mismatch")

    def test_edit_text_differing_only_in_unicode_composition_gives_match(self):
        composed = unicodedata.normalize("NFC", "café")
        decomposed = unicodedata.normalize("NFD", "café")
        self.assertNotEqual(composed, decomposed)
        scored = replay.score_case(
            make_case("c1", kind="edit", text=composed),
            output("edit", text=decomposed))
        self.assertEqual(scored.result, "match")

    def test_resulting_text_present_for_accept_gives_error(self):
        scored = replay.score_case(
            make_case("c1", kind="accept"),
            {"kind": "accept", "resulting_text": "synthetic text"})
        self.assertEqual(scored.result, "error")

    def test_candidate_raising_gives_error_and_run_completes(self):
        cases = [make_case("c1"), make_case("c2")]

        def candidate(case):
            raise RuntimeError("synthetic raise")

        run = replay.run_replay(candidate, make_set(cases), cases)
        self.assertEqual([r for _, r in per_case(run)], ["error", "error"])
        self.assertEqual(run.error_count, 2)

    def test_merge_cases_compare_against_surviving_record_text(self):
        case = make_case("c1", kind="merge", text="synthetic surviving text",
                         merged_from=["synthetic-rec-a"], surviving="synthetic-rec-s")
        good = replay.score_case(case, output(
            "merge", text="synthetic surviving text",
            merged_from=["synthetic-rec-a"], surviving="synthetic-rec-s"))
        self.assertEqual(good.result, "match")
        bad = replay.score_case(case, output(
            "merge", text="synthetic other text",
            merged_from=["synthetic-rec-a"], surviving="synthetic-rec-s"))
        self.assertEqual(bad.result, "mismatch")


class TestMergeStep5NamedTestsA12_03_01(unittest.TestCase):
    def setUp(self):
        self.case = make_case(
            "c1", kind="merge", text="synthetic surviving text",
            merged_from=["synthetic-rec-a", "synthetic-rec-b"],
            surviving="synthetic-rec-s")

    def test_merged_from_ids_differing_as_a_set_score_mismatch(self):
        scored = replay.score_case(self.case, output(
            "merge", text="synthetic surviving text",
            merged_from=["synthetic-rec-a", "synthetic-rec-x"],
            surviving="synthetic-rec-s"))
        self.assertEqual(scored.result, "mismatch")

    def test_merged_from_ids_in_another_order_score_match(self):
        scored = replay.score_case(self.case, output(
            "merge", text="synthetic surviving text",
            merged_from=["synthetic-rec-b", "synthetic-rec-a"],
            surviving="synthetic-rec-s"))
        self.assertEqual(scored.result, "match")

    def test_surviving_record_id_differing_scores_mismatch(self):
        scored = replay.score_case(self.case, output(
            "merge", text="synthetic surviving text",
            merged_from=["synthetic-rec-a", "synthetic-rec-b"],
            surviving="synthetic-rec-other"))
        self.assertEqual(scored.result, "mismatch")


class TestSteps1And2NamedTestsA12_03_02(unittest.TestCase):
    def test_candidate_reaching_timeout_bound_scores_error_with_timeout_reason(self):
        cases = [make_case("c1")]

        def slow(case):
            time.sleep(1.0)
            return output("accept")

        started = time.monotonic()
        run = replay.run_replay(slow, make_set(cases), cases,
                                timeout_per_case=0.2)
        elapsed = time.monotonic() - started
        self.assertEqual(run.results[0].result, "error")
        self.assertIn("timeout", str(run.results[0].reason).lower())
        self.assertEqual(run.timeout_per_case, 0.2)
        self.assertLess(elapsed, 0.9)

    def test_default_timeout_bound_is_the_plan_named_value_30(self):
        cases = [make_case("c1")]
        run = replay.run_replay(lambda case: output("accept"),
                                make_set(cases), cases)
        self.assertEqual(run.timeout_per_case, 30)

    def test_candidate_producing_no_output_scores_error(self):
        scored = replay.score_case(make_case("c1"), None)
        self.assertEqual(scored.result, "error")

    def test_raw_return_not_convertible_scores_error_never_mismatch(self):
        scored = replay.score_case(make_case("c1"), "a plain string")
        self.assertEqual(scored.result, "error")

    def test_raw_return_with_kind_outside_closed_set_scores_error(self):
        scored = replay.score_case(
            make_case("c1"), {"kind": "synthetic-unknown-kind"})
        self.assertEqual(scored.result, "error")
        self.assertNotEqual(scored.result, "mismatch")


class TestBaselineComparison(unittest.TestCase):
    def _run(self, set_hash, kind="accept"):
        cases = [make_case("c1")]
        return replay.run_replay(lambda case: output(kind),
                                 make_set(cases, set_hash=set_hash), cases)

    def test_comparison_produced_only_where_set_hashes_are_identical(self):
        first = self._run("a" * 64)
        second = self._run("a" * 64)
        comparison = replay.compare_baselines(first, second)
        self.assertIsNotNone(comparison)
        self.assertTrue(comparison.valid)

    def test_comparison_refused_or_marked_invalid_where_hashes_differ(self):
        first = self._run("a" * 64)
        second = self._run("b" * 64)
        comparison = replay.compare_baselines(first, second)
        self.assertIsNotNone(comparison)
        self.assertFalse(comparison.valid)



if __name__ == "__main__":
    unittest.main()
