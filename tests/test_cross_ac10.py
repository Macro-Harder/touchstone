"""Cross slice tests for AC-10.

AC-10: no headline or gating number in the product output is
produced by LLM judge scoring or by embedding similarity scoring,
and no record is promoted automatically under any threshold. The
check traces each gating number to the deterministic scoring at
DESIGN-PLAN.md section 2.4, and checks automatic promotion against
the gate mode at section 3.5, which in v1 is the one mode closed.

Standing of the scan limb, stated in its provable form: the source
scan in this file is a partial check, not a proof. It catches a
scoring shortcut that announces itself in an import line, a named
call or a file name in the modules it lists; a scorer that does
not announce itself that way is not caught by the scan, and no
test here claims it is. The behavioural limb below is the other
half of the check: a case set whose deterministic score is known
by hand, checked end to end through replay and the gate, with the
expected numbers written as literals in the test.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic. Fixture
provenance, named: every fixture value in this file is built inline
by the helpers below, in this file, from synthetic literals.

API pinned by these tests: the scoring path modules of the
touchstone package (replay, runner, gate, engine, conformance,
canonical); touchstone.replay.run_replay as in the Slice 7 tests,
returning a run whose rows stand under results and whose counts
stand under match_count, mismatch_count and error_count;
touchstone.service.Service with the one operation call promote, as
in the Slice 8 tests, which records verdict refuse in the closed
mode whatever score or threshold an attempt presents; and
touchstone.gate.GATE_MODE equal to closed.
"""
import re
import unittest
from pathlib import Path

import touchstone
from touchstone.shapes import CandidateOutput, EvalCase, EvalSet
from touchstone import gate, replay
from touchstone.service import Service

SYNTHETIC = "synthetic"
SCORING_MODULES = ("replay", "runner", "gate", "engine",
                   "conformance", "canonical")


def package_sources():
    package_dir = Path(touchstone.__file__).resolve().parent
    return {path.name: path.read_text(encoding="utf-8")
            for path in sorted(package_dir.rglob("*.py"))}


def make_case(case_id, kind="accept", text=None):
    return EvalCase(
        case_id=case_id, source_record_id="synthetic-rec-" + case_id,
        expected_kind=kind, expected_resulting_text=text,
        expected_merged_from_ids=None, expected_surviving_record_id=None,
        set_id="synthetic-set-1", state="frozen", domain_name=SYNTHETIC)


def make_set(cases):
    return EvalSet(
        set_id="synthetic-set-1", content_hash="a" * 64,
        case_ids=[c.case_id for c in cases],
        freeze_record_id="synthetic-freeze-1", state="frozen")


class TestNoLlmJudgeOrEmbeddingScoring(unittest.TestCase):
    def test_scoring_path_scan_is_a_partial_check_for_announced_shortcuts(self):
        sources = package_sources()
        for module in SCORING_MODULES:
            self.assertIn(module + ".py", sources,
                          "scoring module %s missing" % module)
            src = sources[module + ".py"]
            for line in src.splitlines():
                code = line.split("#", 1)[0]
                self.assertIsNone(
                    re.search(r"\b(import|from)\b[^#\n]*"
                              r"(llm|embedding|openai|judge)", code,
                              flags=re.IGNORECASE),
                    "%s imports a scoring shortcut: %s" % (module, line))
                self.assertIsNone(
                    re.search(r"\b\w*(llm_judge|embedding_similarity|"
                              r"similarity_score|judge_score)\w*\s*\(",
                              code, flags=re.IGNORECASE),
                    "%s calls a scoring shortcut: %s" % (module, line))
        for name in sources:
            self.assertNotIn("llm", name.lower())
            self.assertNotIn("embedding", name.lower())

    def test_scoring_numbers_trace_to_deterministic_section_2_4_scoring(self):
        cases = [make_case("c1"), make_case("c2")]
        aset = make_set(cases)
        run = replay.run_replay(
            lambda case: CandidateOutput(
                kind="accept", resulting_text=None,
                merged_from_record_ids=None, surviving_record_id=None),
            aset, cases)
        recomputed = {
            "match": sum(1 for r in run.results if r.result == "match"),
            "mismatch": sum(1 for r in run.results
                            if r.result == "mismatch"),
            "error": sum(1 for r in run.results if r.result == "error"),
        }
        self.assertEqual(run.match_count, recomputed["match"])
        self.assertEqual(run.mismatch_count, recomputed["mismatch"])
        self.assertEqual(run.error_count, recomputed["error"])
        again = replay.run_replay(
            lambda case: CandidateOutput(
                kind="accept", resulting_text=None,
                merged_from_record_ids=None, surviving_record_id=None),
            aset, cases)
        self.assertEqual(
            [(r.case_id, r.result) for r in run.results],
            [(r.case_id, r.result) for r in again.results])


class TestDeterministicScoreKnownByHandThroughReplayAndGate(unittest.TestCase):
    def test_hand_scored_case_set_end_to_end_through_replay_and_gate(self):
        cases = [
            make_case("c1", kind="accept"),
            make_case("c2", kind="edit", text="alpha"),
            make_case("c3", kind="accept"),
            make_case("c4", kind="accept"),
        ]

        def candidate(case):
            if case.case_id == "c1":
                return CandidateOutput(
                    kind="accept", resulting_text=None,
                    merged_from_record_ids=None, surviving_record_id=None)
            if case.case_id == "c2":
                return CandidateOutput(
                    kind="edit", resulting_text="alpha",
                    merged_from_record_ids=None, surviving_record_id=None)
            if case.case_id == "c3":
                return CandidateOutput(
                    kind="reject", resulting_text=None,
                    merged_from_record_ids=None, surviving_record_id=None)
            raise RuntimeError("synthetic candidate failure")

        run = replay.run_replay(candidate, make_set(cases), cases)
        self.assertEqual(
            [(r.case_id, r.result) for r in run.results],
            [("c1", "match"), ("c2", "match"),
             ("c3", "mismatch"), ("c4", "error")])
        self.assertEqual(run.match_count, 2)
        self.assertEqual(run.mismatch_count, 1)
        self.assertEqual(run.error_count, 1)
        service = Service()
        record = service.promote(
            "candidate", candidate_id="synthetic-candidate-1",
            replay_run_id=run.run_id, reviewer_id="synthetic-reviewer")
        self.assertEqual(record.verdict, "refuse")


class TestNoAutomaticPromotionUnderAnyThreshold(unittest.TestCase):
    def test_no_threshold_promotes_a_record_in_the_closed_gate_mode(self):
        self.assertEqual(gate.GATE_MODE, "closed")
        for threshold in (0, 0.5, 1.0, 100):
            service = Service()
            record = service.promote(
                "candidate", candidate_id="synthetic-candidate-1",
                replay_run_id="synthetic-run-1",
                reviewer_id="synthetic-reviewer", threshold=threshold)
            self.assertEqual(record.verdict, "refuse",
                             "threshold %r promoted" % (threshold,))
            standard_record = service.promote(
                "standard", standard_id="synthetic-std-1",
                replay_run_id="synthetic-run-1",
                review_record_id="synthetic-review-1",
                reviewer_id="synthetic-reviewer", threshold=threshold)
            self.assertEqual(standard_record.verdict, "refuse",
                             "threshold %r promoted" % (threshold,))


if __name__ == "__main__":
    unittest.main()
