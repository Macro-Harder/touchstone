"""Slice 6 freeze and set retirement tests, mapping the AC-02 refusal
half and AC-12 in part.

Synthetic fixtures only. Every fixture in this file is synthetic, names
no domain and no curator in the product standing, and is marked
synthetic. The domain record carrying a named curator name, used in the
mismatched name tests, is a fixture value built inside the test,
synthetic and marked synthetic, supplied directly as an input, and the
presented name in each attempt differs from the fixture name the record
carries. No fixture value is a named curator on the record in the
product standing and no fixture standing is presented as a curator
decision. This route rests on no routed answer: R-4, the seed domain
and the named curator, stands NOT DECIDED under N-016.

Fixture provenance, named: every fixture value in this file is built
inline by the helpers below, in this file, from synthetic literals;
the one hash value is computed with the Python standard library
hashlib over the stated synthetic bytes in the helper that states it.

API pinned by these tests, in the plan surface names of
DESIGN-PLAN.md line 187 and the contracts at sections 3.5, 3.6 and 7:
  touchstone.service.Service, the library surface, with the operation
    calls capture, disposition, freeze and retire, each named by the
    single operation verb; list_entries, list_cases and
    read_set_provenance are recorded result and registry read
    accessors, not operation surfaces
  touchstone.shapes: EvalCase, EvalSet, OperationError,
    SetProvenanceRecord
freeze(domain_name, curator_name, case_ids, domain_record=None)
returns the created EvalSet on success. retire follows the same form
and returns the retired EvalSet. A refusal is a returned
OperationError value carrying code, message, field and position, per
section 3.6: no operation raises an exception across the service
layer boundary as its refusal form, so these tests call the operation
directly and a raised refusal fails the test. The freeze and set
retirement refusals in this file carry code state, the single refusal
form section 3.6 and the Freeze and Retirement contracts name.
"""
import hashlib
import unittest

from touchstone.service import Service
from touchstone.shapes import EvalCase, EvalSet, OperationError

SYNTHETIC = "synthetic"
FIXTURE_CURATOR = "synthetic-curator-a"
OTHER_CURATOR = "synthetic-curator-b"


def field(value, name):
    """Read the one named field from a dict or an object value.

    Each call site names exactly one field, the name the plan fixes
    for that shape; no alternative name is accepted.
    """
    if isinstance(value, dict):
        return value[name]
    return getattr(value, name)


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


def assert_state_error(case, fn):
    """Pin the single refusal form of section 3.6: a returned
    OperationError value with code state. A raised refusal fails."""
    value = fn()
    case.assertIsInstance(value, OperationError)
    case.assertEqual(value.code, "state")
    return value


def entry_kinds(service):
    return [entry.kind for entry in service.list_entries()]


def draft_case(service, record_id, domain_name=SYNTHETIC):
    service.capture(synthetic_record(record_id, domain_name))
    service.disposition(
        record_id, kind="accept", operator_id="synthetic-operator",
        reason="synthetic")
    cases = service.list_cases(record_id)
    assert len(cases) == 1
    return cases[0]


def synthetic_set(set_id="synthetic-set-1", case_ids=("synthetic-case-1",)):
    digest = hashlib.sha256(b"synthetic set content").hexdigest()
    return EvalSet(
        set_id=set_id,
        content_hash=digest,
        case_ids=list(case_ids),
        freeze_record_id="synthetic-freeze-1",
        state="frozen",
    )


def synthetic_case(case_id="synthetic-case-1", set_id="synthetic-set-1"):
    return EvalCase(
        case_id=case_id,
        source_record_id="synthetic-rec-1",
        expected_kind="accept",
        expected_resulting_text=None,
        expected_merged_from_ids=None,
        expected_surviving_record_id=None,
        set_id=set_id,
        state="frozen",
        domain_name=SYNTHETIC,
    )


class TestFreezeUnavailableWithNoNamedCurator(unittest.TestCase):
    def test_freeze_in_domain_with_no_named_curator_is_unavailable(self):
        service = Service()
        case = draft_case(service, "synthetic-rec-1")
        before = entry_kinds(service)
        assert_state_error(self, lambda: service.freeze(
            domain_name=SYNTHETIC, curator_name=FIXTURE_CURATOR,
            case_ids=[case.case_id]))
        self.assertNotIn("freeze", entry_kinds(service))
        self.assertEqual(entry_kinds(service), before)

    def test_set_retirement_in_domain_with_no_named_curator_is_unavailable(self):
        service = Service()
        before = entry_kinds(service)
        assert_state_error(self, lambda: service.retire(
            target_kind="set", set_id="synthetic-set-1",
            curator_name=FIXTURE_CURATOR))
        self.assertNotIn("retirement", entry_kinds(service))
        self.assertEqual(entry_kinds(service), before)


class TestMismatchedCuratorNameRefusals(unittest.TestCase):
    def test_freeze_with_mismatched_presented_curator_name_is_refused(self):
        service = Service()
        case = draft_case(service, "synthetic-rec-1")
        assert_state_error(self, lambda: service.freeze(
            domain_name=SYNTHETIC, curator_name=OTHER_CURATOR,
            case_ids=[case.case_id],
            domain_record=fixture_domain_record()))
        self.assertNotIn("freeze", entry_kinds(service))
        cases = service.list_cases("synthetic-rec-1")
        self.assertEqual(cases[0].state, "draft")

    def test_set_retirement_with_mismatched_presented_curator_name_is_refused(self):
        service = Service()
        aset = synthetic_set()
        assert_state_error(self, lambda: service.retire(
            target_kind="set", set_value=aset, curator_name=OTHER_CURATOR,
            domain_record=fixture_domain_record()))
        self.assertNotIn("retirement", entry_kinds(service))
        self.assertEqual(aset.state, "frozen")


class TestFreezeCaseFromAnotherDomainRefusedWhole(unittest.TestCase):
    def test_freeze_including_case_recorded_under_another_domain_is_refused(self):
        service = Service()
        case = draft_case(service, "synthetic-rec-1", domain_name="synthetic-other")
        before = entry_kinds(service)
        assert_state_error(self, lambda: service.freeze(
            domain_name=SYNTHETIC, curator_name=FIXTURE_CURATOR,
            case_ids=[case.case_id],
            domain_record=fixture_domain_record()))
        self.assertNotIn("freeze", entry_kinds(service))
        self.assertEqual(entry_kinds(service), before)
        cases = service.list_cases("synthetic-rec-1")
        self.assertEqual(cases[0].state, "draft")
        self.assertIsNone(cases[0].set_id)


class TestSyntheticSetRetirement(unittest.TestCase):
    def test_synthetic_set_retires_without_changing_contents_or_hash(self):
        service = Service()
        aset = synthetic_set()
        case = synthetic_case()
        digest_before = aset.content_hash
        ids_before = list(aset.case_ids)
        retired = service.retire(
            target_kind="set", set_value=aset, curator_name=FIXTURE_CURATOR,
            domain_record=fixture_domain_record(), cases=[case])
        self.assertEqual(retired.state, "retired")
        self.assertEqual(retired.content_hash, digest_before)
        self.assertEqual(list(retired.case_ids), ids_before)
        self.assertEqual(case.state, "frozen")
        self.assertEqual(case.set_id, "synthetic-set-1")



if __name__ == "__main__":
    unittest.main()
