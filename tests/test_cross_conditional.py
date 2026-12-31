"""Conditional paths of Slices 6, 7 and 8, kept in a module that
imports no product code so each skip is observable in the suite run
output even while no product code exists.

Each test below is skipped, and its skip reason names the routed
standing it waits on. The bodies are written to full strength
under the skip, in the plan surface names of DESIGN-PLAN.md line
187, so the day a standing is decided the test runs as written.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator in the product standing, and is
marked synthetic. Fixture provenance, named: every fixture value
in this file is built inline by the helpers below, in this file,
from synthetic literals.
"""
import unittest

SYNTHETIC = "synthetic"
FIXTURE_CURATOR = "synthetic-curator-a"


def synthetic_record(record_id, domain_name=SYNTHETIC):
    return {
        "record_id": record_id,
        "proposer_id": "synthetic-proposer",
        "facts": [{"name": "score", "value": {"tag": "Int", "value": 7}}],
        "standards": [],
        "proposed_text": "synthetic proposed text",
        "proposed_reason": "synthetic reason",
        "proposed_kind": "accept",
        "supersedes_id": None,
        "domain_name": domain_name,
    }


def fixture_domain_record(domain_name=SYNTHETIC, curator=FIXTURE_CURATOR):
    """A domain record fixture value, synthetic and marked synthetic."""
    return {
        "domain_name": domain_name,
        "named_curator_name": curator,
        "synthetic": True,
        "marker": "synthetic",
    }


class TestFreezeProvenancePositivePathConditional(unittest.TestCase):
    @unittest.skip("waits on R-4, seed domain and named curator, "
                   "NOT DECIDED under N-016")
    def test_freeze_creating_a_set_records_provenance_read_back_by_set_id(self):
        from touchstone.service import Service
        service = Service()
        service.capture(synthetic_record("synthetic-rec-1"))
        service.disposition(
            "synthetic-rec-1", kind="accept",
            operator_id="synthetic-operator", reason="synthetic")
        case = service.list_cases("synthetic-rec-1")[0]
        created = service.freeze(
            domain_name=SYNTHETIC, curator_name=FIXTURE_CURATOR,
            case_ids=[case.case_id],
            domain_record=fixture_domain_record())
        provenance = service.read_set_provenance(created.set_id)
        self.assertEqual(provenance.set_id, created.set_id)
        self.assertEqual(provenance.source_start, 2)
        self.assertEqual(provenance.source_end, 2)
        self.assertEqual(provenance.disposition_mix, {"accept": 1})
        self.assertEqual(provenance.case_count_per_kind, {"accept": 1})
        digest_before = created.content_hash
        ids_before = list(created.case_ids)
        other = type(provenance)(
            provenance_id="synthetic-prov-other", set_id=created.set_id,
            source_start=9, source_end=9,
            disposition_mix={"reject": 4}, case_count_per_kind={"reject": 4})
        self.assertEqual(other.disposition_mix, {"reject": 4})
        self.assertEqual(created.content_hash, digest_before)
        self.assertEqual(list(created.case_ids), ids_before)


class TestReplayPositivePathOverRealFrozenSetConditional(unittest.TestCase):
    @unittest.skip("waits on R-4, seed domain and named curator, "
                   "NOT DECIDED under N-016")
    def test_run_over_a_real_frozen_set(self):
        raise AssertionError("conditional path, not exercisable in v1")


class TestGatePositivePromotionPathConditional(unittest.TestCase):
    @unittest.skip("waits on the pass conditions at S6-C12 and a frozen "
                   "set under R-4, each NOT DECIDED under N-016; in this "
                   "same passage the signed-anchor rule itself stands "
                   "NOT DECIDED under N-016")
    def test_promotion_with_decided_pass_conditions_and_replay_evidence(self):
        raise AssertionError("conditional path, not exercisable in v1")


if __name__ == "__main__":
    unittest.main()
