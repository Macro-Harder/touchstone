"""Registry module: append, hash chain, census, verification.

Entries are held as plain dicts in the canonical entry object form
(position, kind, payload, payload_hash, prev_hash, entry_hash).
Verification and range reads stream the store; the in memory entry
list holds only the verified prefix after a chain failure.
"""
import json
import os

from touchstone import canonical
from touchstone.shapes import (
    ExportBundle, OperationError, RegistryEntry, VerificationResult,
)

GENESIS = "0" * 64
CENSUS_INDEX_NAME = ".touchstone-census-index.json"


def payload_hash(kind, payload):
    return canonical.hash_value({"kind": kind, "payload": payload})


def entry_hash(position, kind, payload, phash, prev_hash):
    return canonical.hash_value({
        "position": position, "kind": kind, "payload": payload,
        "payload_hash": phash, "prev_hash": prev_hash})


def entry_object(entry):
    return {"position": entry.position, "kind": entry.kind,
            "payload": entry.payload, "payload_hash": entry.payload_hash,
            "prev_hash": entry.prev_hash, "entry_hash": entry.entry_hash}


class Registry:
    def __init__(self, store):
        self.store = store
        self.entries = []
        self.first_failing_entry_id = None
        self.first_failing_position = None
        self.torn = None
        self._torn_pending = False
        self._load()

    def _census_index_path(self):
        if self.store.path is None:
            return None
        return os.path.join(os.path.dirname(os.path.abspath(self.store.path)),
                            CENSUS_INDEX_NAME)

    def read_census_index(self):
        path = self._census_index_path()
        if path is None or not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (ValueError, OSError):
            return None

    def write_census_index(self, census_payload, position):
        path = self._census_index_path()
        if path is None:
            return
        data = {"census_id": census_payload["census_id"],
                "entry_count": census_payload["entry_count"],
                "head_hash": census_payload["head_hash"],
                "position": position}
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
        except OSError as exc:
            raise OperationError(code="storage",
                                 message="census index write failed: %s" % exc)

    def _load(self):
        prev_hash = GENESIS
        expected = 1
        complete_bytes = 0
        torn_raw = None
        if self.store.path is not None and os.path.exists(self.store.path):
            with open(self.store.path, "rb") as handle:
                raws = handle.readlines()
        else:
            raws = []
        for index, raw in enumerate(raws):
            line = raw.rstrip(b"\n")
            if line == b"":
                complete_bytes += len(raw)
                continue
            is_last = index == len(raws) - 1
            try:
                parsed = json.loads(line.decode("utf-8"))
                if not isinstance(parsed, dict) or "entry_hash" not in parsed:
                    raise ValueError("entry line shape")
            except (ValueError, UnicodeDecodeError):
                if is_last:
                    torn_raw = line
                    break
                self._mark_fail(expected)
                break
            entry = RegistryEntry(
                entry_id=str(parsed["position"]), kind=parsed["kind"],
                payload=parsed["payload"],
                payload_hash=parsed["payload_hash"],
                prev_hash=parsed["prev_hash"],
                position=parsed["position"],
                entry_hash=parsed["entry_hash"])
            if not self._entry_valid(entry, prev_hash):
                self._mark_fail(entry.position)
                break
            self.entries.append(entry)
            prev_hash = entry.entry_hash
            expected = entry.position + 1
            complete_bytes += len(raw)
        if torn_raw is not None:
            position = len(self.entries) + 1
            self.torn = {"position": position, "partial_bytes": torn_raw}
            self._torn_pending = True
            self.store.truncate_to(complete_bytes)

    def _mark_fail(self, position):
        if self.first_failing_entry_id is None:
            self.first_failing_entry_id = str(position)
            self.first_failing_position = position

    def _entry_valid(self, entry, prev_hash):
        if entry.prev_hash != prev_hash:
            return False
        if entry.payload_hash != payload_hash(entry.kind, entry.payload):
            return False
        return entry.entry_hash == entry_hash(
            entry.position, entry.kind, entry.payload,
            entry.payload_hash, entry.prev_hash)

    def head_hash(self):
        if not self.entries:
            return GENESIS
        return self.entries[-1].entry_hash

    def next_position(self):
        if self.first_failing_entry_id is not None:
            return None
        return len(self.entries) + 1

    def append(self, kind, payload):
        position = self.next_position()
        if position is None:
            raise OperationError(code="storage",
                                 message="registry chain is failed; no append accepted")
        prev = self.head_hash()
        phash = payload_hash(kind, payload)
        ehash = entry_hash(position, kind, payload, phash, prev)
        entry = RegistryEntry(entry_id=str(position), kind=kind,
                              payload=payload, payload_hash=phash,
                              prev_hash=prev, position=position,
                              entry_hash=ehash)
        self.store.append(entry_object(entry))
        self.entries.append(entry)
        self._torn_pending = False
        if kind == "census":
            self.write_census_index(payload, position)
        return entry

    def latest_census(self):
        for entry in reversed(self.entries):
            if entry.kind == "census":
                return entry
        index = self.read_census_index()
        if index is not None:
            return index
        return None

    def check_range(self, start, end):
        for entry in self.entries:
            if start <= entry.position <= end:
                prev = GENESIS if entry.position == 1 else self.entries[entry.position - 2].entry_hash
                if not self._entry_valid(entry, prev):
                    return entry
        if self.first_failing_position is not None and start <= self.first_failing_position <= end:
            return self.first_failing_position
        return None


# ---- TEF-1 bundle verification, plan section 2.3 ----
# This is the one bundle verification logic, held in the registry
# module per the plan section 4 module map, so the export reader
# verify path (touchstone.export.verify_bundle) and the registry
# verify path are the same logic. It works from the format
# description alone, with no live registry: manifest field set and
# format version, manifest_hash over the seven other manifest
# fields, entry lines with exactly the six entry fields, each
# entry payload_hash and entry_hash recomputed, the prev_hash
# chain linked inside the bundle, bundle_hash over the ordered
# entry_hash list, head_hash, range against the entry positions,
# and the trailer end value against the manifest entry_count. A
# bundle that fails any check is invalid whole; no partial bundle.

BUNDLE_MANIFEST_FIELDS = {"bundle_id", "format_version", "range_start",
                          "range_end", "entry_count", "head_hash",
                          "bundle_hash", "manifest_hash"}
BUNDLE_ENTRY_FIELDS = {"position", "kind", "payload", "payload_hash",
                       "prev_hash", "entry_hash"}


def parse_bundle_text(text):
    """Return an ExportBundle for a valid TEF-1 bundle text, or a
    returned OperationError for an invalid bundle, never a partial
    bundle."""
    if not isinstance(text, str):
        return OperationError(code="parse", message="bundle text required",
                              field="text")
    lines = text.splitlines()
    if len(lines) < 2:
        return OperationError(code="parse", message="bundle too short",
                              field="text")
    try:
        manifest = json.loads(lines[0])
        trailer = json.loads(lines[-1])
        entries = [json.loads(line) for line in lines[1:-1]]
    except ValueError as exc:
        return OperationError(code="parse",
                              message="bundle line does not parse: %s" % exc,
                              field="text")
    if not isinstance(manifest, dict) or set(manifest) != BUNDLE_MANIFEST_FIELDS:
        return OperationError(code="validation",
                              message="manifest field set is not TEF-1",
                              field="manifest")
    if manifest["format_version"] != "TEF-1":
        return OperationError(code="unknown_version",
                              message="unknown format version",
                              field="format_version")
    preimage = {key: manifest[key] for key in BUNDLE_MANIFEST_FIELDS
                if key != "manifest_hash"}
    if canonical.hash_value(preimage) != manifest["manifest_hash"]:
        return OperationError(code="validation",
                              message="manifest hash does not recompute",
                              field="manifest_hash")
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != BUNDLE_ENTRY_FIELDS:
            return OperationError(code="validation",
                                  message="entry field set is not TEF-1",
                                  field="entry")
    if manifest["entry_count"] != len(entries):
        return OperationError(code="validation",
                              message="entry count does not match manifest",
                              field="entry_count")
    for index, entry in enumerate(entries):
        if entry["payload_hash"] != payload_hash(entry["kind"], entry["payload"]):
            return OperationError(code="validation",
                                  message="entry payload hash does not recompute",
                                  field="payload_hash")
        if entry["entry_hash"] != entry_hash(
                entry["position"], entry["kind"], entry["payload"],
                entry["payload_hash"], entry["prev_hash"]):
            return OperationError(code="validation",
                                  message="entry hash does not recompute",
                                  field="entry_hash")
        if index and entry["prev_hash"] != entries[index - 1]["entry_hash"]:
            return OperationError(code="validation",
                                  message="entry prev hash does not link to the previous entry",
                                  field="prev_hash")
        if index and entry["position"] != entries[0]["position"] + index:
            return OperationError(code="validation",
                                  message="entry positions are not consecutive in registry order",
                                  field="position")
    hashes = [entry["entry_hash"] for entry in entries]
    if canonical.hash_value(hashes) != manifest["bundle_hash"]:
        return OperationError(code="validation",
                              message="bundle hash does not recompute",
                              field="bundle_hash")
    if entries and manifest["head_hash"] != entries[-1]["entry_hash"]:
        return OperationError(code="validation",
                              message="head hash does not match last entry",
                              field="head_hash")
    if entries and (manifest["range_start"] != entries[0]["position"]
                    or manifest["range_end"] != entries[-1]["position"]):
        return OperationError(code="validation",
                              message="manifest range does not match the entry positions",
                              field="range_start")
    if not isinstance(trailer, dict) or set(trailer) != {"end"}:
        return OperationError(code="validation",
                              message="trailer is not the end object",
                              field="trailer")
    if trailer["end"] != manifest["entry_count"]:
        return OperationError(code="validation",
                              message="trailer end differs from manifest entry count",
                              field="trailer")
    return ExportBundle(
        bundle_id=manifest["bundle_id"], range_start=manifest["range_start"],
        range_end=manifest["range_end"], entry_count=manifest["entry_count"],
        head_hash=manifest["head_hash"], format_version="TEF-1",
        manifest_hash=manifest["manifest_hash"],
        bundle_hash=manifest["bundle_hash"], text=text)


def verify_bundle_text(text):
    """VerificationResult for a bundle text, from the TEF-1
    description alone: outcome pass for a valid bundle, fail for an
    invalid bundle, whole in both cases."""
    result = parse_bundle_text(text)
    if isinstance(result, OperationError):
        return VerificationResult(
            result_id=None, level="full", range_start=None, range_end=None,
            outcome="fail", first_failing_entry_id=None, census_id=None,
            verified_prefix_count=0)
    return VerificationResult(
        result_id=None, level="full", range_start=result.range_start,
        range_end=result.range_end, outcome="pass",
        first_failing_entry_id=None, census_id=None,
        verified_prefix_count=result.entry_count)
