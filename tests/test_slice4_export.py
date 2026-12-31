"""Slice 4 export tests, mapping AC-08 and AC-13.

Synthetic fixtures only. Every fixture in this file is synthetic, names
no domain and no curator, and is marked synthetic.

TEF-1 is defined at DESIGN-PLAN.md section 2.3, as cured at Step 12
under C12-3 at plan line 62: a reader must check the trailer end value
against the manifest entry_count, and a bundle whose trailer end value
differs from its manifest entry_count is invalid whole, with no
partial bundle on that ground. The manifest_hash binds the manifest
fields bundle_id, format_version, range_start, range_end,
entry_count, head_hash and bundle_hash, with manifest_hash itself
excluded from its own preimage.

API pinned by these tests, under the surface naming at plan
line 187 in section 4:
  touchstone.service.Service: capture(record) and
    export(range_start, range_end), the service layer operation
    named export. It returns an ExportBundle carrying the fields
    bundle_id, range_start, range_end, entry_count, head_hash,
    format_version, manifest_hash and bundle_hash, in the naming
    the Slice 0 shape tests pin for that shape, and the field
    text, the bundle text itself. The text field name is the name
    this file pins, recorded in the Step 13 fix paper for this
    seat, because the plan at section 2.3 states that a bundle is
    a text file and fixes no field name for its text.
  touchstone.export: read_bundle(text), the product own reader
    for a bundle, returning an ExportBundle for a valid bundle
    and a returned OperationError value for an invalid bundle,
    never a partial bundle; and verify_bundle(text), verification
    from the TEF-1 description alone, taking bundle text only and
    no registry, returning a VerificationResult whose outcome
    field is pass or fail, in the naming the Slice 0 shape tests
    pin for that shape. These two reader call names are the names
    this file pins, recorded in the Step 13 fix paper for this
    seat, and as disposed in records/STEP-13-call-form-pin.md
    under F-AT02-R2-2: both are module reader calls on the
    export module, neither is a call on a Service instance,
    neither is one of the thirteen service layer operations at
    plan line 187, and neither is added to that list, because
    the plan requires a product own reader and a verification
    from the description alone and fixes no call name for
    either.
  Registry comparison values are read through list_entries on
  the service, in the form the Slice 1 tests pin, with the entry
  fields position and entry_hash read directly by those names.
A refusal is a returned OperationError shaped value, per plan
section 3.6, and no test in this file accepts a raised exception
as a refusal form.
"""
import unittest

from touchstone.service import Service
from touchstone.shapes import OperationError
from touchstone import export as export_module

SYNTHETIC = "synthetic"


def synthetic_record(record_id):
    return {
        "record_id": record_id,
        "proposer_id": "synthetic-proposer",
        "facts": [{"name": "label", "value": {"tag": "Text", "value": "synthetic"}}],
        "standards": [],
        "proposed_text": "synthetic proposed text",
        "proposed_reason": "synthetic reason",
        "proposed_kind": "accept",
        "supersedes_id": None,
        "domain_name": SYNTHETIC,
    }


def make_service(count=3):
    service = Service()
    for index in range(count):
        result = service.capture(synthetic_record("synthetic-rec-%d" % (index + 1)))
        if isinstance(result, OperationError):
            raise AssertionError("capture was refused for record %d: %r"
                                 % (index + 1, result))
    return service


class TestFullExport(unittest.TestCase):
    def test_export_full_registry_reread_count_and_head_hash_match(self):
        service = make_service(3)
        before = service.list_entries()
        bundle = service.export(range_start=1, range_end=3)
        reread = export_module.read_bundle(bundle.text)
        self.assertNotIsInstance(reread, OperationError)
        self.assertEqual(reread.entry_count, bundle.entry_count)
        self.assertEqual(reread.head_hash, bundle.head_hash)
        self.assertEqual(bundle.entry_count, len(before))
        self.assertEqual(bundle.head_hash, before[-1].entry_hash)

    def test_full_export_format_version_is_tef_1(self):
        bundle = make_service(1).export(range_start=1, range_end=1)
        self.assertEqual(bundle.format_version, "TEF-1")


class TestRangeExport(unittest.TestCase):
    def test_bundle_for_stated_range_states_range_count_and_head(self):
        service = make_service(4)
        bundle = service.export(range_start=2, range_end=3)
        self.assertEqual(bundle.range_start, 2)
        self.assertEqual(bundle.range_end, 3)
        self.assertEqual(bundle.entry_count, 2)
        entries = service.list_entries()
        range_entries = [entry for entry in entries
                         if 2 <= entry.position <= 3]
        self.assertEqual(bundle.entry_count, len(range_entries))
        self.assertEqual(bundle.head_hash, range_entries[-1].entry_hash)


class TestVerificationFromDescriptionAlone(unittest.TestCase):
    def test_good_bundle_verifies_without_live_registry(self):
        bundle = make_service(3).export(range_start=1, range_end=3)
        result = export_module.verify_bundle(bundle.text)
        self.assertEqual(result.outcome, "pass")

    def test_truncated_bundle_fails_whole(self):
        bundle = make_service(3).export(range_start=1, range_end=3)
        lines = bundle.text.splitlines()
        truncated = "\n".join(lines[:-1]) + "\n"
        result = export_module.verify_bundle(truncated)
        self.assertEqual(result.outcome, "fail")

    def test_bundle_with_unknown_field_fails_whole(self):
        bundle = make_service(2).export(range_start=1, range_end=2)
        lines = bundle.text.splitlines()
        tampered = lines[0].replace('"bundle_id"', '"unknown_field":"x","bundle_id"', 1)
        self.assertNotEqual(tampered, lines[0])
        result = export_module.verify_bundle("\n".join([tampered] + lines[1:]) + "\n")
        self.assertEqual(result.outcome, "fail")

    def test_bundle_with_unknown_format_version_fails_whole(self):
        bundle = make_service(2).export(range_start=1, range_end=2)
        text = bundle.text.replace('"TEF-1"', '"TEF-UNKNOWN"', 1)
        self.assertNotEqual(text, bundle.text)
        result = export_module.verify_bundle(text)
        self.assertEqual(result.outcome, "fail")


class TestManifestTamper(unittest.TestCase):
    def test_manifest_entry_count_altered_bundle_hash_left_standing_fails_whole(self):
        bundle = make_service(3).export(range_start=1, range_end=3)
        text = bundle.text
        count = bundle.entry_count
        tampered = text.replace('"entry_count":%d' % count, '"entry_count":%d' % (count + 1), 1)
        self.assertNotEqual(tampered, text)
        result = export_module.verify_bundle(tampered)
        self.assertEqual(result.outcome, "fail")


class TestTrailerEndValue(unittest.TestCase):
    def test_trailer_end_value_differing_from_manifest_entry_count_is_invalid_whole(self):
        bundle = make_service(3).export(range_start=1, range_end=3)
        lines = bundle.text.splitlines()
        count = bundle.entry_count
        trailer = lines[-1]
        self.assertIn('"end":%d' % count, trailer.replace(" ", ""))
        bad_trailer = trailer.replace(str(count), str(count + 5), 1)
        tampered = "\n".join(lines[:-1] + [bad_trailer]) + "\n"
        result = export_module.verify_bundle(tampered)
        self.assertEqual(result.outcome, "fail")

    def test_no_partial_bundle_is_returned_on_trailer_mismatch(self):
        bundle = make_service(3).export(range_start=1, range_end=3)
        lines = bundle.text.splitlines()
        count = bundle.entry_count
        bad_trailer = lines[-1].replace(str(count), str(count + 5), 1)
        tampered = "\n".join(lines[:-1] + [bad_trailer]) + "\n"
        result = export_module.read_bundle(tampered)
        self.assertIsInstance(result, OperationError)


if __name__ == "__main__":
    unittest.main()
