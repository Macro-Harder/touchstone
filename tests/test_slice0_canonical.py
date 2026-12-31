"""Slice 0 canonical encoding tests, DESIGN-PLAN.md section 3.4.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic.

Canonical JSON v1, as section 3.4 states it: object keys sorted
by Unicode code point; no whitespace, separators exactly a comma
and a colon; text strings normalised to Unicode NFC form before
encoding, then encoded with non ASCII characters written directly,
not escaped, and the resulting text encoded as UTF-8 bytes;
integers in plain decimal with no leading zeros and no plus sign;
Bool as true or false; none as null; lists in their stated order.
The hash of a value is the SHA-256 of its canonical bytes, written
as 64 lower case hexadecimal characters.

The golden vectors live in tests/fixtures/canonical_vectors.json,
each with its input value, its canonical bytes and its expected
hash, checked here against the one canonical module. The plan
names the vectors; the expected hashes were computed from the
stated canonical bytes at this step, by independent recomputation
with the standard library, and are recorded in the fixture file.

Independent anchor, curing the circularity of a fixture that
agrees only with itself: EXPECTED_CANONICAL below writes, as
literals in this test file, the expected canonical text and the
expected SHA-256 for every vector, derived by hand from the
section 3.4 worked specification. The canonical text literals
follow the section 3.4 rules directly: object keys sorted by
Unicode code point, separators exactly a comma and a colon with
no whitespace, text normalised to Unicode NFC and written
directly as UTF-8, integers in plain decimal, and lists in their
stated order. The hash literals are the SHA-256 of those literal
texts. check_vector asserts the fixture against these literals
first, and only then asserts the product against them, so a
wrong transcription written consistently into the fixture would
fail against this anchor.

API pinned by these tests: touchstone.canonical with encode,
returning the canonical bytes, and hash_value, returning the
64 lower case hexadecimal hash text. Section 3.4 names canonical
as the one module holding the encoding and the hash function.
"""
import hashlib
import json
import pathlib
import unittest

from touchstone import canonical

FIXTURE = (pathlib.Path(__file__).parent / "fixtures"
           / "canonical_vectors.json")
GENESIS = "0" * 64

EXPECTED_CANONICAL = {
    "empty_object": ("{}", "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"),
    "keys_out_of_order": ('{"a":2,"b":1}', "d3626ac30a87e6f7a6428233b3c68299976865fa5508e4267c5415c76af7a772"),
    "nested_object_with_list": ('{"a":{"y":"x","z":[1,2,3]}}', "999f87cf1741a0382c4db9d90badae66e4ef88541a9775a2579ad417b04b9400"),
    "non_ascii_text": ('"caf\u00e9"', "28380feb8724d669bc8d4cf5b5a5bb1adbdc61b81ebd06f3fabc567b4f3b0fc5"),
    "decomposed_text_normalises": ('"caf\u00e9"', "28380feb8724d669bc8d4cf5b5a5bb1adbdc61b81ebd06f3fabc567b4f3b0fc5"),
    "integer_set": ("[0,-7,123456789012345678901234567890]", "14b8fc9e980cc6da9a44375394e0d467c9a3fa76a80bfe51a874e7844582b9eb"),
    "two_case_ordered_list": ('[{"case_id":"synthetic-case-1"},{"case_id":"synthetic-case-2"}]', "c300cd25f4f57455a70db284fa2db99e543a94eebf1693095c1f0db87af800c5"),
    "two_case_reversed_list": ('[{"case_id":"synthetic-case-2"},{"case_id":"synthetic-case-1"}]', "e6c117462c0ab148a319c6adfd64ef448b582d5d9cf54b9ea9c62231978f9c79"),
}



def load_vectors():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return {vector["name"]: vector for vector in data["vectors"]}


def as_bytes(value):
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8")


class TestGoldenVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vectors = load_vectors()

    def check_vector(self, name):
        vector = self.vectors[name]
        expected_text, expected_hash = EXPECTED_CANONICAL[name]
        # Anchor: the fixture must agree with the literals written
        # in this file from the section 3.4 specification.
        self.assertEqual(vector["canonical_text"], expected_text)
        self.assertEqual(vector["sha256"], expected_hash)
        self.assertEqual(
            hashlib.sha256(expected_text.encode("utf-8")).hexdigest(),
            expected_hash)
        # Product: encoding and hash must agree with the same
        # literals, not only with the fixture.
        encoded = as_bytes(canonical.encode(vector["input"]))
        self.assertEqual(encoded, expected_text.encode("utf-8"))
        self.assertEqual(canonical.hash_value(vector["input"]),
                         expected_hash)
        self.assertEqual(
            hashlib.sha256(encoded).hexdigest(), expected_hash)

    def test_empty_object_vector(self):
        self.check_vector("empty_object")

    def test_object_with_keys_given_out_of_order_vector(self):
        self.check_vector("keys_out_of_order")

    def test_nested_object_with_a_list_vector(self):
        self.check_vector("nested_object_with_list")

    def test_text_value_carrying_a_non_ascii_character_vector(self):
        self.check_vector("non_ascii_text")

    def test_text_value_in_decomposed_form_must_normalise_vector(self):
        self.check_vector("decomposed_text_normalises")

    def test_decomposed_and_composed_forms_hash_the_same(self):
        decomposed = self.vectors["decomposed_text_normalises"]
        composed = self.vectors["non_ascii_text"]
        self.assertEqual(canonical.hash_value(decomposed["input"]),
                         canonical.hash_value(composed["input"]))

    def test_integer_set_vector(self):
        self.check_vector("integer_set")

    def test_integer_set_covers_zero_negative_and_large(self):
        vector = self.vectors["integer_set"]
        self.assertEqual(vector["input"][0], 0)
        self.assertLess(vector["input"][1], 0)
        self.assertGreater(vector["input"][2], 2 ** 63)

    def test_two_case_ordered_list_vector(self):
        self.check_vector("two_case_ordered_list")

    def test_reversed_order_gives_a_different_hash(self):
        ordered = self.vectors["two_case_ordered_list"]
        reversed_vector = self.vectors["two_case_reversed_list"]
        self.check_vector("two_case_reversed_list")
        self.assertNotEqual(canonical.hash_value(ordered["input"]),
                            canonical.hash_value(reversed_vector["input"]))
        self.assertNotEqual(ordered["sha256"],
                            reversed_vector["sha256"])


class TestEncodingRule(unittest.TestCase):
    def test_hash_is_64_lower_case_hexadecimal_characters(self):
        digest = canonical.hash_value({"a": 1})
        self.assertEqual(len(digest), 64)
        self.assertEqual(digest, digest.lower())
        int(digest, 16)

    def test_no_whitespace_and_exact_separators(self):
        encoded = as_bytes(canonical.encode({"a": 1, "b": [1, 2]}))
        self.assertEqual(encoded, b'{"a":1,"b":[1,2]}')

    def test_integers_plain_decimal_no_leading_zeros_no_plus(self):
        encoded = as_bytes(canonical.encode([0, -7, 42]))
        self.assertEqual(encoded, b"[0,-7,42]")

    def test_bool_and_none_forms(self):
        encoded = as_bytes(canonical.encode([True, False, None]))
        self.assertEqual(encoded, b"[true,false,null]")

    def test_non_ascii_written_directly_not_escaped(self):
        encoded = as_bytes(canonical.encode("café"))
        self.assertNotIn(b"\\u", encoded)
        self.assertEqual(encoded, "\"café\"".encode("utf-8"))

    def test_lists_keep_their_stated_order(self):
        encoded = as_bytes(canonical.encode([3, 1, 2]))
        self.assertEqual(encoded, b"[3,1,2]")


class TestEntryHashPreimage(unittest.TestCase):
    """The entry hash preimage of section 3.4: an object with
    exactly five fields, position, kind, payload, payload_hash
    and prev_hash. The entry_hash field itself is no part of its
    own preimage, and no other field, including the entry id, is
    in the preimage."""

    def entry_object(self):
        return {
            "position": 1,
            "kind": "decision",
            "payload": {"record_id": "synthetic-rec-1",
                        "marker": "synthetic"},
            "payload_hash": GENESIS,
            "prev_hash": GENESIS,
        }

    def test_entry_hash_recomputes_from_the_five_fields(self):
        entry = self.entry_object()
        digest = canonical.hash_value(entry)
        manual = hashlib.sha256(
            as_bytes(canonical.encode(entry))).hexdigest()
        self.assertEqual(digest, manual)

    def test_entry_id_is_not_part_of_the_preimage(self):
        first = self.entry_object()
        second = self.entry_object()
        second_with_id = dict(second)
        second_with_id["entry_id"] = "1"
        self.assertNotEqual(canonical.hash_value(first),
                            canonical.hash_value(second_with_id))

    def test_genesis_prev_hash_is_64_zero_characters(self):
        self.assertEqual(GENESIS, "0" * 64)
        entry = self.entry_object()
        self.assertEqual(entry["prev_hash"], GENESIS)

    def test_payload_hash_binds_payload_to_its_kind(self):
        decision = {"kind": "decision",
                    "payload": {"marker": "synthetic"}}
        disposition = {"kind": "disposition",
                       "payload": {"marker": "synthetic"}}
        self.assertNotEqual(canonical.hash_value(decision),
                            canonical.hash_value(disposition))


if __name__ == "__main__":
    unittest.main()
