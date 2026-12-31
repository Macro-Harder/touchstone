"""Slice 1 registry tests, mapping AC-03.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic.

AC-03, from DESIGN-PLAN.md section 5, Slice 1: append entries and
verify at each level, naming the level checked; a census records
the count and head before itself; full verification compares
against the latest census; the erasure walkthrough is the first
registry test; a chain failure stops at and names the first
failing entry and the readable part is the verified prefix only;
the system notice test follows the System notice contract at
section 7; and the torn write rule of section 4 governs the store.

API pinned by these tests, through the service layer as the only
entry point (section 4 module map):
  touchstone.service.Service, constructed with no argument for an
    in memory registry or with registry_path for a file backed
    registry, with the plan surface operations capture, verify
    and export, named by the single operation verbs at
    DESIGN-PLAN.md line 187, and the internal service layer
    calls list_entries, get_entry and record_system_notice,
    which are not surface operations and which no interface
    exposes.
  verify(level, range_start, range_end) returns a
    VerificationResult carrying level, outcome, the range checked,
    first_failing_entry_id where the outcome is fail, census_id
    where the level is full, and verified_prefix_count, the count
    of entries before the first failing entry.
  touchstone.shapes.OperationError is the one error type.
A census is recorded at export in v1, per section 3.2: at v1
opening export is the only census source, because freeze is
unavailable in every domain.
"""
import pathlib
import shutil
import tempfile
import unittest

from touchstone.service import Service
from touchstone.shapes import OperationError
from tests.support import (
    SYNTHETIC,
    entries_of_kind,
    entry_kind,
    entry_payload,
    error_code,
    field,
    run_call,
    synthetic_record_dict,
)

GENESIS = "0" * 64


def make_file_service(directory, count=3):
    path = pathlib.Path(directory) / "registry.txt"
    service = Service(registry_path=str(path))
    for index in range(count):
        service.capture(
            synthetic_record_dict("synthetic-rec-%d" % (index + 1)))
    return service, path


def copy_registry(path, directory, name):
    target = pathlib.Path(directory) / name
    shutil.copyfile(path, target)
    return target


class TestAppendAndVerifyLevels(unittest.TestCase):
    def test_append_entries_and_verify_at_entry_level(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        service.capture(synthetic_record_dict("synthetic-rec-2"))
        entries = service.list_entries()
        self.assertEqual([entry_kind(e) for e in entries],
                         ["decision", "decision"])
        result = service.verify(level="entry")
        self.assertEqual(field(result, "level"), "entry")
        self.assertEqual(field(result, "outcome"), "pass")

    def test_append_entries_and_verify_at_range_level(self):
        service = Service()
        for index in range(3):
            service.capture(
                synthetic_record_dict("synthetic-rec-%d" % (index + 1)))
        result = service.verify(level="range", range_start=1,
                                range_end=2)
        self.assertEqual(field(result, "level"), "range")
        self.assertEqual(field(result, "outcome"), "pass")
        self.assertEqual(field(result, "range_start"), 1)
        self.assertEqual(field(result, "range_end"), 2)

    def test_append_entries_and_verify_at_full_level(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        result = service.verify(level="full")
        self.assertEqual(field(result, "level"), "full")

    def test_entry_ids_agree_with_order_positions(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        service.capture(synthetic_record_dict("synthetic-rec-2"))
        entries = service.list_entries()
        for entry in entries:
            self.assertEqual(str(field(entry, "position")),
                             str(field(entry, "entry_id")))

    def test_chain_links_each_entry_to_the_previous(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        service.capture(synthetic_record_dict("synthetic-rec-2"))
        entries = service.list_entries()
        self.assertEqual(field(entries[0], "prev_hash"), GENESIS)
        self.assertEqual(field(entries[1], "prev_hash"),
                         field(entries[0], "entry_hash"))


class TestCensusRule(unittest.TestCase):
    def test_census_records_count_and_head_before_itself(self):
        with tempfile.TemporaryDirectory() as directory:
            service, _path = make_file_service(directory, count=3)
            before = service.list_entries()
            service.export(range_start=1, range_end=3)
            entries = service.list_entries()
            censuses = entries_of_kind(service, "census")
            self.assertEqual(len(censuses), 1)
            payload = entry_payload(censuses[0])
            self.assertEqual(field(payload, "entry_count"), len(before))
            self.assertEqual(field(payload, "head_hash"),
                             field(before[-1], "entry_hash"))
            self.assertEqual(field(censuses[0], "position"),
                             len(before) + 1)

    def test_full_verification_compares_against_latest_census(self):
        with tempfile.TemporaryDirectory() as directory:
            service, _path = make_file_service(directory, count=2)
            service.export(range_start=1, range_end=2)
            census_id = field(
                entry_payload(entries_of_kind(service, "census")[0]),
                "census_id")
            result = service.verify(level="full")
            self.assertEqual(field(result, "outcome"), "pass")
            self.assertEqual(field(result, "census_id"), census_id)

    def test_registry_with_no_census_grades_unverified(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        result = service.verify(level="full")
        self.assertEqual(field(result, "outcome"), "unverified")
        self.assertNotEqual(field(result, "outcome"), "pass")


class TestErasureWalkthrough(unittest.TestCase):
    """The first registry test, from landed proposal I04-1: a
    registry copy erased in whole and in part never grades as a
    fresh valid registry."""

    def test_erase_copy_in_whole_grades_fail_against_its_census(self):
        with tempfile.TemporaryDirectory() as directory:
            service, path = make_file_service(directory, count=3)
            service.export(range_start=1, range_end=3)
            census_id = field(
                entry_payload(entries_of_kind(service, "census")[0]),
                "census_id")
            erased = copy_registry(path, directory, "erased-whole.txt")
            erased.write_bytes(b"")
            reopened = Service(registry_path=str(erased))
            result = reopened.verify(level="full")
            self.assertEqual(field(result, "outcome"), "fail")
            self.assertEqual(field(result, "census_id"), census_id)

    def test_erase_copy_in_part_grades_fail_against_its_census(self):
        with tempfile.TemporaryDirectory() as directory:
            service, path = make_file_service(directory, count=3)
            service.export(range_start=1, range_end=3)
            census_id = field(
                entry_payload(entries_of_kind(service, "census")[0]),
                "census_id")
            lines = path.read_bytes().splitlines(keepends=True)
            partial = copy_registry(path, directory, "erased-part.txt")
            partial.write_bytes(b"".join(lines[:2]))
            reopened = Service(registry_path=str(partial))
            result = reopened.verify(level="full")
            self.assertEqual(field(result, "outcome"), "fail")
            self.assertEqual(field(result, "census_id"), census_id)

    def test_erased_copy_never_grades_as_a_fresh_valid_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            service, path = make_file_service(directory, count=2)
            service.export(range_start=1, range_end=2)
            erased = copy_registry(path, directory, "erased.txt")
            erased.write_bytes(b"")
            reopened = Service(registry_path=str(erased))
            result = reopened.verify(level="full")
            self.assertNotEqual(field(result, "outcome"), "pass")
            self.assertNotEqual(field(result, "outcome"), "unverified")


class TestChainFailure(unittest.TestCase):
    def test_corrupt_entry_stops_verification_at_first_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            service, path = make_file_service(directory, count=3)
            entries = service.list_entries()
            target = entries[1]
            lines = path.read_text(encoding="utf-8").splitlines()
            corrupted = lines[1].replace("synthetic-rec-2",
                                         "synthetic-rec-x")
            self.assertNotEqual(corrupted, lines[1])
            lines[1] = corrupted
            copy_path = copy_registry(path, directory, "corrupt.txt")
            copy_path.write_text("\n".join(lines) + "\n",
                                 encoding="utf-8")
            reopened = Service(registry_path=str(copy_path))
            result = reopened.verify(level="full")
            self.assertEqual(field(result, "outcome"), "fail")
            self.assertEqual(field(result, "first_failing_entry_id"),
                             field(target, "entry_id"))

    def test_readable_part_is_the_verified_prefix_only(self):
        with tempfile.TemporaryDirectory() as directory:
            service, path = make_file_service(directory, count=3)
            lines = path.read_text(encoding="utf-8").splitlines()
            lines[1] = lines[1].replace("synthetic-rec-2",
                                        "synthetic-rec-x")
            copy_path = copy_registry(path, directory, "corrupt2.txt")
            copy_path.write_text("\n".join(lines) + "\n",
                                 encoding="utf-8")
            reopened = Service(registry_path=str(copy_path))
            result = reopened.verify(level="full")
            self.assertEqual(field(result, "verified_prefix_count"), 1)
            readable = reopened.list_entries()
            self.assertEqual(len(readable), 1)
            self.assertEqual(field(readable[0], "position"), 1)


class TestSystemNotice(unittest.TestCase):
    """The System notice contract at section 7: the capture
    component itself reports a fault it detects in its own
    operation, through an internal service layer call that is not
    a surface operation and that no interface exposes. The test
    drives that internal call, record_system_notice, in the form
    the mapping states."""

    NOTICE = {
        "notice_id": "synthetic-notice-1",
        "fault_description": "synthetic fault in capture operation",
        "affected_start": None,
        "affected_end": None,
    }

    def test_notice_entry_appended_at_next_position_and_reads_back(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        before = len(service.list_entries())
        value = run_call(
            lambda: service.record_system_notice(dict(self.NOTICE)))
        self.assertNotEqual(error_code(value), "parse")
        entries = service.list_entries()
        self.assertEqual(len(entries), before + 1)
        notice_entry = entries[-1]
        self.assertEqual(entry_kind(notice_entry), "system_notice")
        self.assertEqual(field(notice_entry, "position"), before + 1)
        payload = entry_payload(notice_entry)
        self.assertEqual(field(payload, "notice_id"),
                         "synthetic-notice-1")
        self.assertEqual(field(payload, "fault_description"),
                         "synthetic fault in capture operation")
        read_back = service.get_entry(before + 1)
        self.assertEqual(entry_kind(read_back), "system_notice")

    def test_notice_records_no_decision_or_disposition(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        run_call(lambda: service.record_system_notice(dict(self.NOTICE)))
        kinds = [entry_kind(e) for e in service.list_entries()]
        self.assertEqual(kinds, ["decision", "system_notice"])

    def test_report_that_does_not_parse_appends_no_entry(self):
        service = Service()
        service.capture(synthetic_record_dict("synthetic-rec-1"))
        before = len(service.list_entries())
        value = run_call(
            lambda: service.record_system_notice(
                {"notice_id": "synthetic-notice-2"}))
        self.assertIsInstance(value, OperationError)
        self.assertEqual(error_code(value), "parse")
        self.assertEqual(len(service.list_entries()), before)


class TestTornWriteRule(unittest.TestCase):
    """The torn write rule of section 4: a final partial line that
    does not parse is a failed append; the chain head is the last
    complete entry; verification reports a fail at that position,
    never silently dropped. On the next open the registry module
    performs the repair: the partial line bytes are copied exactly
    as they stand into a torn write report held beside the
    registry file, naming the position the partial line would
    have taken, and the file is truncated to the end of the last
    complete entry. No append is accepted while a partial line
    stands unrepaired."""

    PARTIAL = b'{"position": 4, "kind": "decis'

    def torn_copy(self, directory):
        service, path = make_file_service(directory, count=3)
        copy_path = copy_registry(path, directory, "torn.txt")
        with open(copy_path, "ab") as handle:
            handle.write(self.PARTIAL)
        return copy_path

    def test_partial_final_line_reports_fail_at_that_position(self):
        with tempfile.TemporaryDirectory() as directory:
            copy_path = self.torn_copy(directory)
            reopened = Service(registry_path=str(copy_path))
            result = reopened.verify(level="full")
            self.assertEqual(field(result, "outcome"), "fail")
            self.assertEqual(field(result, "first_failing_entry_id"),
                             "4")

    def test_chain_head_is_the_last_complete_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            copy_path = self.torn_copy(directory)
            reopened = Service(registry_path=str(copy_path))
            entries = reopened.list_entries()
            self.assertEqual(len(entries), 3)
            self.assertEqual(field(entries[-1], "position"), 3)

    def test_repair_on_next_open_reports_and_truncates(self):
        with tempfile.TemporaryDirectory() as directory:
            copy_path = self.torn_copy(directory)
            reopened = Service(registry_path=str(copy_path))
            report = reopened.torn_write_report()
            self.assertIsNotNone(report)
            self.assertEqual(field(report, "position"), 4)
            partial = field(report, "partial_bytes")
            if isinstance(partial, str):
                partial = partial.encode("utf-8")
            self.assertEqual(partial, self.PARTIAL)
            self.assertNotIn(self.PARTIAL, copy_path.read_bytes())
            result = reopened.verify(level="full")
            self.assertNotEqual(field(result, "first_failing_entry_id"),
                                "4")

    def test_appends_resume_from_repaired_head(self):
        with tempfile.TemporaryDirectory() as directory:
            copy_path = self.torn_copy(directory)
            reopened = Service(registry_path=str(copy_path))
            reopened.capture(
                synthetic_record_dict("synthetic-rec-4"))
            entries = reopened.list_entries()
            self.assertEqual(field(entries[-1], "position"), 4)
            result = reopened.verify(level="entry")
            self.assertEqual(field(result, "outcome"), "pass")


if __name__ == "__main__":
    unittest.main()
