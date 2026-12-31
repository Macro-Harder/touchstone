"""TEF-1 bundle reader and verifier, plan section 2.3.

The reader calls in this module are module reader calls on
touchstone.export, as disposed in records/STEP-13-call-form-pin.md
section 4 under F-AT02-R2-2: read_bundle(text) and
verify_bundle(text), each one positional argument, the bundle text,
and no registry argument. The verification logic itself is the one
logic in the registry module (touchstone.registry.parse_bundle_text
and touchstone.registry.verify_bundle_text), per the plan section 4
module map, so the export reader verify path and the registry
verify path are the same logic.
"""
from touchstone.registry import parse_bundle_text, verify_bundle_text


def read_bundle(text):
    """The product own reader for a bundle: an ExportBundle for a
    valid bundle, a returned OperationError for an invalid bundle,
    never a partial bundle."""
    return parse_bundle_text(text)


def verify_bundle(text):
    """Verification from the TEF-1 description alone, taking bundle
    text only and no registry: a VerificationResult whose outcome
    is pass or fail, whole in both cases."""
    return verify_bundle_text(text)


def format_description():
    """The shipped TEF-1 format description, plan sections 2.3
    and 9. This is the artefact a user reads for the export
    bundle surface: what a reader with a bundle can verify
    without the live registry.

    A candidate is a changed agent, prompt, or procedure, named
    with its version, put forward for replay scoring and
    possible promotion. An eval means one test case with an
    expected outcome, run against a candidate, with the result
    recorded. A substrate is the underlying layer other work
    sits on and draws from, and Touchstone is the layer that
    holds the decision standards and the eval cases that AgenC
    work is checked against. A domain is a named area of
    operational decisions under one named curator.

    A bundle is a text file, encoded UTF-8, with line endings a
    single line feed character. Line 1 is the manifest line:
    the canonical encoding of a manifest object with fields
    bundle_id, format_version with the exact value TEF-1,
    range_start, range_end, entry_count, head_hash, bundle_hash
    and manifest_hash, where manifest_hash is the SHA-256 of
    the canonical encoding of an object carrying exactly the
    seven other manifest fields, itself excluded from its own
    preimage. Each following line is one exported entry, in
    registry order, as the canonical encoding of an entry
    object with fields position, kind, payload, payload_hash,
    prev_hash and entry_hash. The bundle_hash is the SHA-256 of
    the canonical encoding of the ordered list of entry_hash
    values in the bundle. The head_hash is the entry_hash of
    the last entry in the exported range. The last line is a
    trailer line, the canonical encoding of an object with the
    single field end carrying the entry_count, and a bundle
    whose trailer end value differs from its manifest
    entry_count is invalid whole. A reader with this
    description and a bundle can recompute every hash without
    the live registry: the manifest hash, each payload hash,
    each entry hash from its five preimage fields, the bundle
    hash and the head hash, and can refuse the bundle whole on
    any mismatch, on an unknown field, or on an unknown format
    version. There is no partial bundle.
    """
    return (
        "TEF-1, the Touchstone Export Format version 1. "
        "A candidate is a changed agent, prompt, or procedure, "
        "named with its version, put forward for replay scoring "
        "and possible promotion. An eval means one test case "
        "with an expected outcome, run against a candidate, "
        "with the result recorded. A substrate is the underlying "
        "layer other work sits on and draws from, and Touchstone "
        "is the layer that holds the decision standards and the "
        "eval cases that AgenC work is checked against. A "
        "domain is a named area of operational decisions under "
        "one named curator. A bundle is a text file, encoded "
        "UTF-8, line endings a single line feed character. "
        "Line 1 is the manifest line: the canonical encoding of "
        "a manifest object with fields bundle_id, format_version "
        "with the exact value TEF-1, range_start, range_end, "
        "entry_count, head_hash, bundle_hash and manifest_hash, "
        "where manifest_hash is the SHA-256 of the canonical "
        "encoding of an object carrying exactly the seven other "
        "manifest fields, itself excluded from its own "
        "preimage. Each following line is one exported entry, "
        "in registry order, as the canonical encoding of an "
        "entry object with fields position, kind, payload, "
        "payload_hash, prev_hash and entry_hash. The "
        "bundle_hash is the SHA-256 of the canonical encoding "
        "of the ordered list of entry_hash values in the "
        "bundle. The head_hash is the entry_hash of the last "
        "entry in the exported range. The last line is a "
        "trailer line, the canonical encoding of an object with "
        "the single field end carrying the entry_count, and a "
        "bundle whose trailer end value differs from its "
        "manifest entry_count is invalid whole. A reader with "
        "this description and a bundle can recompute every hash "
        "without the live registry, and refuses the bundle "
        "whole on any mismatch, on an unknown field, or on an "
        "unknown format version. There is no partial bundle."
    )
