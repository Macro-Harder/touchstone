"""Canonical JSON v1 encoding and SHA-256 hashing, plan section 3.4.

One home for the encoding rule: object keys sorted by Unicode code
point, no whitespace, separators comma and colon, text normalised
to Unicode NFC and written directly as UTF-8, integers in plain
decimal, Bool as true or false, none as null, lists in stated order.
"""
import hashlib
import json
import unicodedata


def _normalise(value):
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if value is None:
        return None
    if isinstance(value, dict):
        return {unicodedata.normalize("NFC", str(key)): _normalise(item)
                for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalise(item) for item in value]
    raise TypeError("value is not canonical encodable: %r" % (value,))


def encode(value):
    """Return the canonical bytes for a plain value."""
    normalised = _normalise(value)
    text = json.dumps(normalised, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))
    return text.encode("utf-8")


def hash_value(value):
    """Return the SHA-256 of the canonical bytes, 64 lower hex."""
    return hashlib.sha256(encode(value)).hexdigest()
