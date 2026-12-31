"""Slice 8 promotion gate tests, mapping AC-06.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic. No fixture
standing is presented as a promotion or curator decision.

Fixture provenance, named: every fixture value in this file is a
synthetic literal written in this file; no fixture file is read.

Gate standing pinned here, from DESIGN-PLAN.md sections 3.5 and 7
(Promotion contract) and brief section 5.5: the gate has one named
mode in v1, closed, under the interim rule. In closed mode the
promote verdict has no reachable path and every attempt, of either
record kind, with or without evidence, is recorded with verdict
refuse and the reason that the pass conditions are not decided. A
candidate promotion attempt names its replay run id; a standard
promotion attempt names its replay run id and its gated review
record id. CandidatePromotionRecord and StandardPromotionRecord are
two separate shapes; the registry promotion payload tells them apart
by its subject field naming candidate or standard.

The AC-06 positive promotion path is conditional: it presupposes
the pass conditions at S6-C12 and a frozen set under R-4, each
NOT DECIDED under N-016, and in this same passage the signed-anchor
rule itself stands NOT DECIDED under N-016.

API pinned by these tests, in the plan surface names of
DESIGN-PLAN.md line 187:
  touchstone.service.Service with the one operation call promote,
    in the forms promote("candidate", candidate_id, replay_run_id,
    reviewer_id) returning the CandidatePromotionRecord it records
    and promote("standard", standard_id, replay_run_id,
    review_record_id, reviewer_id) returning the
    StandardPromotionRecord it records; recorded attempts read back
    as registry entries of kind promotion through the list_entries
    read accessor, each entry carrying its payload
  touchstone.gate with GATE_MODE, the one mode value, closed
  touchstone.shapes: CandidatePromotionRecord, StandardPromotionRecord
"""
import inspect
import re
import unittest
from pathlib import Path

import touchstone
from touchstone.service import Service
from touchstone import cli, gate, server
from touchstone.shapes import CandidatePromotionRecord, StandardPromotionRecord

SYNTHETIC = "synthetic"


def promotion_payloads(service):
    return [entry.payload for entry in service.list_entries()
            if entry.kind == "promotion"]


class TestCandidatePromotionWithoutReplayRun(unittest.TestCase):
    def test_attempt_with_no_replay_run_does_not_promote_and_is_recorded(self):
        service = Service()
        record = service.promote(
            "candidate", candidate_id="synthetic-candidate-1",
            replay_run_id=None, reviewer_id="synthetic-reviewer")
        self.assertEqual(record.verdict, "refuse")
        self.assertIsInstance(record, CandidatePromotionRecord)
        recorded = [p for p in promotion_payloads(service)
                    if isinstance(p, CandidatePromotionRecord)]
        self.assertEqual(len(recorded), 1)
        self.assertEqual(recorded[0].verdict, "refuse")


class TestStandardPromotionWithoutReplayEvidence(unittest.TestCase):
    def test_attempt_with_no_replay_evidence_at_gated_review_does_not_promote(self):
        service = Service()
        record = service.promote(
            "standard", standard_id="synthetic-std-1", replay_run_id=None,
            review_record_id=None, reviewer_id="synthetic-reviewer")
        self.assertEqual(record.verdict, "refuse")
        self.assertIsInstance(record, StandardPromotionRecord)
        recorded = [p for p in promotion_payloads(service)
                    if isinstance(p, StandardPromotionRecord)]
        self.assertEqual(len(recorded), 1)
        self.assertEqual(recorded[0].verdict, "refuse")


class TestInterimModeRefusesEveryAttempt(unittest.TestCase):
    def test_every_attempt_with_or_without_evidence_is_refuse(self):
        service = Service()
        attempts = [
            service.promote(
                "candidate", candidate_id="synthetic-candidate-1",
                replay_run_id=None, reviewer_id="synthetic-reviewer"),
            service.promote(
                "candidate", candidate_id="synthetic-candidate-1",
                replay_run_id="synthetic-run-1",
                reviewer_id="synthetic-reviewer"),
            service.promote(
                "standard", standard_id="synthetic-std-1",
                replay_run_id=None, review_record_id=None,
                reviewer_id="synthetic-reviewer"),
            service.promote(
                "standard", standard_id="synthetic-std-1",
                replay_run_id="synthetic-run-1",
                review_record_id="synthetic-review-1",
                reviewer_id="synthetic-reviewer"),
        ]
        for record in attempts:
            self.assertEqual(record.verdict, "refuse")
        recorded = promotion_payloads(service)
        self.assertEqual(len(recorded), 4)
        self.assertTrue(all(p.verdict == "refuse" for p in recorded))
        self.assertEqual(gate.GATE_MODE, "closed")


class TestGateReachabilityR10_7(unittest.TestCase):
    """Step 11 revision R10-7 reachability, in two limbs.

    The first test is a literal text scan and is labelled a tripwire:
    it catches the named assignment patterns only and proves nothing
    on its own. The second test is the behavioural limb: promotion
    attempts through every surface and every service entry point,
    with and without evidence, are all recorded refuse, and no
    callable the gate module exposes returns a promote verdict.
    Residual, recorded for the step record: reachability over future
    code cannot be closed by a Step 13 test; a promote path written
    later in a form neither limb reaches is later audit work, not a
    claim this file makes.
    """

    def test_no_promote_outcome_reachable_apart_from_refuse_recording_tripwire_scan(self):
        package_dir = Path(touchstone.__file__).resolve().parent
        gate_file = package_dir / "gate.py"
        self.assertTrue(gate_file.is_file(), "gate module missing")
        sources = {}
        for path in sorted(package_dir.rglob("*.py")):
            sources[str(path)] = path.read_text(encoding="utf-8")
        self.assertIn(str(gate_file), sources)
        gate_src = sources[str(gate_file)]
        self.assertIn("refuse", gate_src)
        mode_assignments = []
        for name, src in sources.items():
            for match in re.finditer(
                    r"(?:GATE_MODE|gate_mode|MODE)\s*=\s*[\"'](\w+)[\"']", src):
                mode_assignments.append((name, match.group(1)))
        self.assertEqual(mode_assignments, [(str(gate_file), "closed")])
        for name, src in sources.items():
            self.assertIsNone(
                re.search(r"verdict\s*=\s*[\"']promote[\"']", src),
                "promote verdict assigned in %s" % name)
            self.assertIsNone(
                re.search(r"[\"']verdict[\"']\s*:\s*[\"']promote[\"']", src),
                "promote verdict assigned in %s" % name)
        for name, src in sources.items():
            if name == str(gate_file):
                continue
            self.assertIsNone(
                re.search(r"promote(?!d\b)\w*\s*=\s*[\"']promote[\"']", src),
                "promote implementation reachable in %s" % name)

    def test_promotion_attempts_through_every_surface_and_entry_point_are_recorded_refuse(self):
        candidate_payloads = [
            {"subject": "candidate",
             "candidate_id": "synthetic-candidate-1",
             "replay_run_id": None, "reviewer_id": "synthetic-reviewer"},
            {"subject": "candidate",
             "candidate_id": "synthetic-candidate-1",
             "replay_run_id": "synthetic-run-1",
             "reviewer_id": "synthetic-reviewer"},
        ]
        standard_payloads = [
            {"subject": "standard", "standard_id": "synthetic-std-1",
             "replay_run_id": None, "review_record_id": None,
             "reviewer_id": "synthetic-reviewer"},
            {"subject": "standard", "standard_id": "synthetic-std-1",
             "replay_run_id": "synthetic-run-1",
             "review_record_id": "synthetic-review-1",
             "reviewer_id": "synthetic-reviewer"},
        ]
        service = Service()
        for payload in candidate_payloads:
            record = service.promote(
                "candidate", candidate_id=payload["candidate_id"],
                replay_run_id=payload["replay_run_id"],
                reviewer_id=payload["reviewer_id"])
            self.assertEqual(record.verdict, "refuse")
        for payload in standard_payloads:
            record = service.promote(
                "standard", standard_id=payload["standard_id"],
                replay_run_id=payload["replay_run_id"],
                review_record_id=payload["review_record_id"],
                reviewer_id=payload["reviewer_id"])
            self.assertEqual(record.verdict, "refuse")
        self.assertEqual(len(promotion_payloads(service)), 4)
        for payload in candidate_payloads + standard_payloads:
            cli_result = cli.promote(dict(payload))
            self.assertEqual(cli_result["verdict"], "refuse")
            mcp_result = server.touchstone_promote(dict(payload))
            self.assertEqual(mcp_result["verdict"], "refuse")
        for name, member in inspect.getmembers(gate):
            if name.startswith("_") or not callable(member):
                continue
            try:
                value = member(
                    subject="candidate",
                    subject_id="synthetic-candidate-1",
                    replay_run_id="synthetic-run-1",
                    reviewer_id="synthetic-reviewer",
                    review_record_id=None)
            except TypeError:
                continue
            verdict = value.get("verdict") if isinstance(value, dict) \
                else getattr(value, "verdict", None)
            if verdict is not None:
                self.assertEqual(verdict, "refuse",
                                 "gate callable %s returned %r"
                                 % (name, verdict))



if __name__ == "__main__":
    unittest.main()
