"""Cross slice read bound tests, Step 14 rework addition under
finding C14-3, also the oversize and bound evidence REQ-BOUND-02
names.

Plan DESIGN-PLAN.md section 4 read bound: open, verification and
range reads work in a stream or in stated ranges; the index is
rebuilt on open by streaming the file once without holding every
entry in memory; no operation loads a whole long registry into
memory to answer a read, a verification, or an open.

The synthetic registry here stands at the run sanity size of
10,000 entries, written as one file in one pass by the test
fixture, which computes the chain with the product hash functions
and writes the canonical lines directly. The bound test then opens
that file, runs a full streaming verification, and reads a stated
range near the end, all under tracemalloc, and asserts two things
the whole file load form cannot satisfy: the peak memory of those
three operations stays under the stated bound below, and after
them the registry holds an index of 10,000 positions and no
materialized entry list. Against the readlines load form at the
Step 14 HEAD this test fails on both assertions: that form holds
every entry in a list for the life of the service and carries no
index. The list form itself is not forbidden: a caller that
collects list_entries chooses to materialize, and the last test
here pins that the collection still works whole.
"""
import pathlib
import tempfile
import tracemalloc
import unittest

from touchstone import canonical
from touchstone.registry import (
    GENESIS, Registry, entry_hash, payload_hash,
)
from touchstone.store import Store

ENTRY_COUNT = 10000
PEAK_BOUND_BYTES = 3500000


def write_synthetic_registry(path, count=ENTRY_COUNT):
    """Write a chain valid registry file of count entries in one
    pass: count minus one decision entries and a final census
    entry whose count and head name the decision prefix."""
    prev_hash = GENESIS
    lines = []
    for position in range(1, count):
        payload = {"record_id": "synthetic-rec-%d" % position,
                   "marker": "synthetic bound fixture"}
        phash = payload_hash("decision", payload)
        ehash = entry_hash(position, "decision", payload, phash,
                           prev_hash)
        lines.append(canonical.encode({
            "position": position, "kind": "decision",
            "payload": payload, "payload_hash": phash,
            "prev_hash": prev_hash, "entry_hash": ehash}))
        prev_hash = ehash
    census_payload = {"census_id": "census-%d" % count,
                      "entry_count": count - 1,
                      "head_hash": prev_hash, "position": count}
    phash = payload_hash("census", census_payload)
    ehash = entry_hash(count, "census", census_payload, phash,
                       prev_hash)
    lines.append(canonical.encode({
        "position": count, "kind": "census",
        "payload": census_payload, "payload_hash": phash,
        "prev_hash": prev_hash, "entry_hash": ehash}))
    pathlib.Path(path).write_bytes(b"\n".join(lines) + b"\n")


class TestReadBoundAtSanitySize(unittest.TestCase):
    def test_open_verify_and_range_read_stay_under_the_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "registry.txt"
            write_synthetic_registry(path)
            tracemalloc.start()
            try:
                registry = Registry(Store(str(path)))
                result = registry.verify_streaming(level="full")
                ranged = registry.entries_in_range(
                    ENTRY_COUNT - 10, ENTRY_COUNT)
                _current, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertEqual(result.outcome, "pass")
            self.assertEqual(result.verified_prefix_count,
                             ENTRY_COUNT)
            self.assertEqual(len(ranged), 11)
            self.assertEqual(ranged[0].position, ENTRY_COUNT - 10)
            self.assertEqual(ranged[-1].position, ENTRY_COUNT)
            self.assertEqual(registry.entry_count(), ENTRY_COUNT)
            self.assertIsNone(registry._entries_cache)
            self.assertLess(peak, PEAK_BOUND_BYTES)

    def test_range_verification_streams(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "registry.txt"
            write_synthetic_registry(path)
            registry = Registry(Store(str(path)))
            result = registry.verify_streaming(
                level="range", range_start=ENTRY_COUNT - 10,
                range_end=ENTRY_COUNT)
            self.assertEqual(result.outcome, "pass")
            self.assertIsNone(registry._entries_cache)

    def test_surface_report_over_stated_range_stays_under_bound(self):
        """Finding C14R-2: the surface report over a stated range
        streams only that range. On the same 10,000 entry registry
        the report at the final position over the stated range
        9990 to 10000 counts exactly the 10 decision entries in
        that range, all uncovered on this fixture, holds no
        materialized entry list afterwards, and stays under the
        same peak bound as the open, verify and range read test
        above. Against the whole registry load form of the report
        this fails on the peak and on the cache standing: that
        form peaked at 9,939,855 bytes on the contrarian probe
        and left the entries cache populated."""
        from touchstone.service import Service

        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "registry.txt"
            write_synthetic_registry(path)
            tracemalloc.start()
            try:
                service = Service(registry_path=str(path))
                report = service.report(
                    range_start=ENTRY_COUNT - 10,
                    range_end=ENTRY_COUNT, position=ENTRY_COUNT)
                _current, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertEqual(report.denominator, 10)
            self.assertEqual(report.covered_count, 0)
            self.assertEqual(report.uncovered_count, 10)
            self.assertEqual(
                report.uncovered_proposal_ids,
                ["synthetic-rec-%d" % position
                 for position in range(ENTRY_COUNT - 10, ENTRY_COUNT)])
            self.assertEqual(report.version_break_annotations, [])
            self.assertIsNone(service.registry._entries_cache)
            self.assertLess(peak, PEAK_BOUND_BYTES)

    def test_list_form_materializes_on_demand_for_its_caller(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "registry.txt"
            write_synthetic_registry(path)
            registry = Registry(Store(str(path)))
            entries = registry.entries
            self.assertEqual(len(entries), ENTRY_COUNT)
            self.assertEqual(entries[-1].position, ENTRY_COUNT)


if __name__ == "__main__":
    unittest.main()


class TestTornWriteReportFile(unittest.TestCase):
    """Finding C14-4: the torn write report stands in a file
    beside the registry file, written before any truncate, and
    read back from that file on later opens. The report file form:
    the registry file path with the suffix .torn-write-report.json
    appended, holding a JSON object with the position, the partial
    line bytes in base64 under partial_bytes_base64 with
    partial_bytes_encoding naming base64, and the fail
    verification reported for that position. Nothing in the load
    path deletes the report file; clearing it awaits a recorded
    act, and no silent clearing is built."""

    PARTIAL = b'{"position": 4, "kind": "decis'

    def test_report_file_lands_before_truncate_and_survives_opens(self):
        import base64
        import json
        import shutil

        from touchstone.service import Service
        from tests.support import synthetic_record_dict

        with tempfile.TemporaryDirectory() as directory:
            source = pathlib.Path(directory) / "registry.txt"
            service = Service(registry_path=str(source))
            for index in range(3):
                service.capture(synthetic_record_dict(
                    "synthetic-rec-%d" % (index + 1)))
            copy_path = pathlib.Path(directory) / "torn.txt"
            shutil.copyfile(source, copy_path)
            with open(copy_path, "ab") as handle:
                handle.write(self.PARTIAL)
            report_path = pathlib.Path(
                str(copy_path) + ".torn-write-report.json")
            reopened = Service(registry_path=str(copy_path))
            self.assertTrue(report_path.exists())
            stored = json.loads(report_path.read_text(
                encoding="utf-8"))
            self.assertEqual(stored["position"], 4)
            self.assertEqual(stored["partial_bytes_encoding"],
                             "base64")
            self.assertEqual(base64.b64decode(
                stored["partial_bytes_base64"]), self.PARTIAL)
            self.assertEqual(stored["verification_outcome"],
                             "fail")
            self.assertEqual(stored["first_failing_entry_id"],
                             "4")
            self.assertNotIn(self.PARTIAL,
                             copy_path.read_bytes())
            report = reopened.torn_write_report()
            self.assertEqual(report["position"], 4)
            self.assertEqual(report["partial_bytes"], self.PARTIAL)
            # A third open still returns the report, read back
            # from the file, and the file still stands.
            third = Service(registry_path=str(copy_path))
            again = third.torn_write_report()
            self.assertIsNotNone(again)
            self.assertEqual(again["position"], 4)
            self.assertEqual(again["partial_bytes"], self.PARTIAL)
            self.assertTrue(report_path.exists())


class TestReloadReadBackForm(unittest.TestCase):
    """Finding C14-15: one read back form for entry payloads. A
    capture entry, a disposition entry and promotion entries of
    both subjects are written to a file backed registry; the
    registry is reloaded; and each payload reads back in the same
    form and value as the in process read."""

    def test_payload_forms_survive_a_file_reload(self):
        from touchstone.service import Service
        from touchstone.shapes import (
            CandidatePromotionRecord, StandardPromotionRecord,
        )
        from tests.support import run_call, synthetic_record_dict

        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "registry.txt"
            service = Service(registry_path=str(path))
            service.capture(synthetic_record_dict(
                "synthetic-rec-1"))
            run_call(lambda: service.disposition(
                "synthetic-rec-1", kind="accept",
                operator_id="synthetic-operator",
                reason="synthetic reason"))
            service.promote(
                "candidate", candidate_id="synthetic-candidate-1",
                replay_run_id=None,
                reviewer_id="synthetic-reviewer")
            service.promote(
                "standard", standard_id="synthetic-std-1",
                replay_run_id=None, review_record_id=None,
                reviewer_id="synthetic-reviewer")
            before = {}
            for entry in service.list_entries():
                before.setdefault(entry.kind, []).append(
                    entry.payload)
            reloaded = Service(registry_path=str(path))
            after = {}
            for entry in reloaded.list_entries():
                after.setdefault(entry.kind, []).append(
                    entry.payload)
            self.assertEqual(sorted(after), sorted(before))
            # Capture and disposition payloads: plain dicts in
            # process and after reload, equal in value.
            self.assertIsInstance(before["decision"][0], dict)
            self.assertEqual(after["decision"], before["decision"])
            self.assertIsInstance(before["disposition"][0], dict)
            self.assertEqual(after["disposition"],
                             before["disposition"])
            # Promotion payloads: typed records in process, and
            # the same typed records, field for field, after a
            # reload.
            in_process = {type(p).__name__: p
                          for p in before["promotion"]}
            read_back = {type(p).__name__: p
                         for p in after["promotion"]}
            self.assertEqual(sorted(read_back),
                             ["CandidatePromotionRecord",
                              "StandardPromotionRecord"])
            self.assertEqual(sorted(read_back), sorted(in_process))
            for name, value in in_process.items():
                self.assertEqual(vars(read_back[name]), vars(value))
            self.assertIsInstance(
                read_back["CandidatePromotionRecord"],
                CandidatePromotionRecord)
            self.assertIsInstance(
                read_back["StandardPromotionRecord"],
                StandardPromotionRecord)
