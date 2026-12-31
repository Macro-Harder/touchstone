"""Registry module: append, hash chain, census, verification.

Plan section 4 read bound, as built in the Step 14 rework: a file
backed registry is opened by streaming the store one entry line at
a time. The open rebuilds an index of positions and entry hashes
only; it does not hold every entry in memory. Verification of the
chain is that streaming pass, holding only the running hash and
the first failing position, and the verify read in the service
layer reads the index outcome of that pass. A range read streams
the file and holds only the entries in the stated range. The
list form, Registry.entries and Service.list_entries, materializes
the entries on demand for a caller that chooses to collect them;
that collection is the caller act, not the load path.

Boundary stated for the in memory form: a registry with no file
has no file to stream, so its entries are held as the service
working set in a plain list. The bound above governs the file
backed form, the only form a long registry can stand in.
"""
import base64
import json
import os
from typing import Any, Iterator

from touchstone import canonical
from touchstone.shapes import (
    CandidatePromotionRecord, ExportBundle, OperationError,
    RegistryEntry, StandardPromotionRecord, VerificationResult,
)

GENESIS = "0" * 64
CENSUS_INDEX_NAME = ".touchstone-census-index.json"
TORN_REPORT_SUFFIX = ".torn-write-report.json"


def _payload_plain(payload: Any) -> Any:
    """The stored plain dict form of an entry payload."""
    if isinstance(payload, CandidatePromotionRecord):
        return {
            "subject": "candidate",
            "promotion_id": payload.promotion_id,
            "subject_id": payload.subject_id,
            "replay_run_id": payload.replay_run_id,
            "reviewer_id": payload.reviewer_id,
            "verdict": payload.verdict,
            "reason": payload.reason,
        }
    if isinstance(payload, StandardPromotionRecord):
        return {
            "subject": "standard",
            "promotion_id": payload.promotion_id,
            "subject_id": payload.subject_id,
            "replay_run_id": payload.replay_run_id,
            "reviewer_id": payload.reviewer_id,
            "verdict": payload.verdict,
            "reason": payload.reason,
            "gated_review_record_id": payload.gated_review_record_id,
        }
    return payload


def _readback_payload(kind: Any, payload: Any) -> Any:
    """The one read back form of an entry payload, Step 14 rework
    C14-15. Every kind except promotion stores and reads back a
    plain dict in process and after a reload alike, so its stored
    form already is the read back form. A promotion entry stands
    in process with a typed record payload (the promote act sets
    the appended entry payload to the CandidatePromotionRecord or
    StandardPromotionRecord it returns), so the reload read back
    reconstructs that typed value from the stored plain dict,
    keyed by the stored subject field. A stored promotion form
    that does not carry the fields its record needs is returned
    in its stored dict form and stands recorded in the Builder 1
    rework paper as the limb that cannot be reconstructed."""
    if kind != "promotion" or not isinstance(payload, dict):
        return payload
    subject = payload.get("subject")
    try:
        if subject == "candidate":
            return CandidatePromotionRecord(
                promotion_id=payload["promotion_id"],
                subject_id=payload["subject_id"],
                replay_run_id=payload["replay_run_id"],
                reviewer_id=payload["reviewer_id"],
                verdict=payload["verdict"],
                reason=payload["reason"])
        if subject == "standard":
            return StandardPromotionRecord(
                promotion_id=payload["promotion_id"],
                subject_id=payload["subject_id"],
                replay_run_id=payload["replay_run_id"],
                reviewer_id=payload["reviewer_id"],
                verdict=payload["verdict"],
                reason=payload["reason"],
                gated_review_record_id=payload[
                    "gated_review_record_id"])
    except (KeyError, OperationError):
        return payload
    return payload


def payload_hash(kind: Any, payload: Any) -> Any:
    return canonical.hash_value(
        {"kind": kind, "payload": _payload_plain(payload)})


def entry_hash(position: Any, kind: Any, payload: Any, phash: Any, prev_hash: Any) -> Any:
    return canonical.hash_value({
        "position": position, "kind": kind,
        "payload": _payload_plain(payload),
        "payload_hash": phash, "prev_hash": prev_hash})


def entry_object(entry: Any) -> Any:
    return {"position": entry.position, "kind": entry.kind,
            "payload": _payload_plain(entry.payload),
            "payload_hash": entry.payload_hash,
            "prev_hash": entry.prev_hash, "entry_hash": entry.entry_hash}


class Registry:
    def __init__(self, store: Any) -> None:
        self.store = store
        self._entries_mem: Any = [] if store.path is None else None
        self._entries_cache: Any = None
        self._index: Any = []
        self._latest_census_entry: Any = None
        self.first_failing_entry_id: Any = None
        self.first_failing_position: Any = None
        self.torn: Any = None
        self._torn_pending: bool = False
        self._load()
        if self.torn is None:
            # A report file left beside the registry by an earlier
            # repair is read back, never deleted by the load path.
            # Clearing it awaits a recorded act; no silent clearing
            # is built.
            self.torn = self._read_torn_report_file()

    @property
    def entries(self) -> Any:
        """The materialized entry list, built on demand for a
        caller that collects it. In the in memory form this is the
        working set list itself. In the file backed form the first
        access streams the file and caches the collected list for
        that caller; the open, verify and range paths never touch
        this property."""
        if self._entries_mem is not None:
            return self._entries_mem
        if self._entries_cache is None:
            self._entries_cache = list(self.iter_entries())
        return self._entries_cache

    @entries.setter
    def entries(self, value: Any) -> None:
        if self._entries_mem is not None:
            self._entries_mem = value
        else:
            self._entries_cache = value

    def entry_count(self) -> int:
        return len(self._index)

    def head_hash_at(self, count: Any) -> Any:
        if count < 1:
            return GENESIS
        return self._index[count - 1][1]

    def _census_index_path(self) -> Any:
        if self.store.path is None:
            return None
        return os.path.join(os.path.dirname(os.path.abspath(self.store.path)),
                            CENSUS_INDEX_NAME)

    def read_census_index(self) -> Any:
        path = self._census_index_path()
        if path is None or not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (ValueError, OSError):
            return None

    def write_census_index(self, census_payload: Any, position: Any) -> None:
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

    def _load(self) -> None:
        """Stream the store once, rebuilding the index of
        positions and entry hashes, validating the chain as the
        lines pass with only the running hash held. A one line
        lookahead is held so the final line is known to be final
        when the torn write rule is applied to it."""
        if self.store.path is None or not os.path.exists(self.store.path):
            return
        prev_hash = GENESIS
        expected = 1
        complete_bytes = 0
        torn_raw = None
        stream = iter(self.store.stream_lines())
        current = next(stream, None)
        while current is not None:
            following = next(stream, None)
            is_last = following is None
            line, parsed, raw_len = current
            current = following
            if line == b"":
                complete_bytes += raw_len
                continue
            if not isinstance(parsed, dict) or "entry_hash" not in parsed:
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
            self._index.append((entry.position, entry.entry_hash))
            if entry.kind == "census":
                self._latest_census_entry = entry
            prev_hash = entry.entry_hash
            expected = entry.position + 1
            complete_bytes += raw_len
        if torn_raw is not None:
            position = len(self._index) + 1
            # Plan section 4 torn write rule, Step 14 rework
            # C14-4: the report file lands beside the registry
            # BEFORE any truncate, carrying the partial line bytes
            # exactly as they stand in base64, the position the
            # partial line would have taken, and the fail
            # verification reported for that position. The
            # truncate runs only after that write lands.
            self._write_torn_report_file(position, torn_raw)
            self.torn = {"position": position, "partial_bytes": torn_raw}
            self._torn_pending = True
            self.store.truncate_to(complete_bytes)

    def torn_report_path(self) -> Any:
        """The torn write report file path: beside the registry
        file, named as the registry file name with the suffix
        .torn-write-report.json appended."""
        if self.store.path is None:
            return None
        return os.path.abspath(self.store.path) + TORN_REPORT_SUFFIX

    def _write_torn_report_file(self, position: Any, torn_raw: Any) -> None:
        path = self.torn_report_path()
        if path is None:
            return
        data = {
            "position": position,
            "partial_bytes_encoding": "base64",
            "partial_bytes_base64": base64.b64encode(
                torn_raw).decode("ascii"),
            "verification_outcome": "fail",
            "first_failing_entry_id": str(position),
            "first_failing_position": position,
        }
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
                handle.flush()
                os.fsync(handle.fileno())
        except OSError as exc:
            raise OperationError(
                code="storage",
                message="torn write report write failed: %s" % exc)

    def _read_torn_report_file(self) -> Any:
        """The torn write report as the service reads it, read
        back from the report file, or None where no report file
        stands. The load path never deletes this file."""
        path = self.torn_report_path()
        if path is None or not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            partial = base64.b64decode(
                data["partial_bytes_base64"].encode("ascii"))
        except (ValueError, OSError, KeyError) as exc:
            raise OperationError(
                code="storage",
                message="torn write report read failed: %s" % exc)
        return {"position": data["position"],
                "partial_bytes": partial}

    def read_torn_report_file(self) -> Any:
        """The full torn write report file contents as stored, or
        None where no report file stands."""
        path = self.torn_report_path()
        if path is None or not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (ValueError, OSError):
            return None

    def _mark_fail(self, position: Any) -> None:
        if self.first_failing_entry_id is None:
            self.first_failing_entry_id = str(position)
            self.first_failing_position = position

    def _entry_valid(self, entry: Any, prev_hash: Any) -> bool:
        if entry.prev_hash != prev_hash:
            return False
        if entry.payload_hash != payload_hash(entry.kind, entry.payload):
            return False
        return bool(entry.entry_hash == entry_hash(
            entry.position, entry.kind, entry.payload,
            entry.payload_hash, entry.prev_hash))

    def iter_entries(self) -> Iterator[Any]:
        """Yield the verified prefix entries one at a time. The
        file backed form streams the store and holds one entry at
        a time; the in memory form yields its working set."""
        if self._entries_mem is not None:
            yield from list(self._entries_mem)
            return
        if self._entries_cache is not None:
            yield from list(self._entries_cache)
            return
        prev_hash = GENESIS
        for line, parsed, _raw_len in self.store.stream_lines():
            if line == b"":
                continue
            if not isinstance(parsed, dict) or "entry_hash" not in parsed:
                break
            entry = RegistryEntry(
                entry_id=str(parsed["position"]), kind=parsed["kind"],
                payload=parsed["payload"],
                payload_hash=parsed["payload_hash"],
                prev_hash=parsed["prev_hash"],
                position=parsed["position"],
                entry_hash=parsed["entry_hash"])
            if not self._entry_valid(entry, prev_hash):
                break
            prev_hash = entry.entry_hash
            yield RegistryEntry(
                entry_id=entry.entry_id, kind=entry.kind,
                payload=_readback_payload(entry.kind, entry.payload),
                payload_hash=entry.payload_hash,
                prev_hash=entry.prev_hash, position=entry.position,
                entry_hash=entry.entry_hash)

    def iter_range(self, start: Any, end: Any) -> Iterator[Any]:
        """Yield only the entries whose position stands in the
        stated range, streaming; nothing outside the range is
        held."""
        for entry in self.iter_entries():
            if entry.position > end:
                break
            if start <= entry.position <= end:
                yield entry

    def entries_in_range(self, start: Any, end: Any) -> Any:
        """The stated range as a collected list. Only the range
        is held by this read."""
        return list(self.iter_range(start, end))

    def verify_streaming(self, level: Any = "full", range_start: Any = None,
                         range_end: Any = None) -> Any:
        """A streaming verification pass over the store: the chain
        is rechecked line by line holding only the running hash,
        the entry count, the first failing position and the latest
        census entry seen. The outcome form matches the service
        verify read for the levels this pass states."""
        if level not in ("entry", "range", "full"):
            return OperationError(
                code="validation",
                message="verification level outside closed set",
                field="level")
        if self._torn_pending:
            total = len(self._index)
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="fail",
                first_failing_entry_id=str(total + 1), census_id=None,
                verified_prefix_count=total)
        # The one streaming pass that decides the outcome.
        prev_hash = GENESIS
        count = 0
        first_fail = None
        census_entry = None
        source = self._entries_mem if self._entries_mem is not None else None
        if source is not None:
            parsed_rows = [entry_object(entry) for entry in list(source)]
            iterator = iter([(None, row, 0) for row in parsed_rows])
        else:
            iterator = iter(self.store.stream_lines())
        for _line, parsed, _raw_len in iterator:
            if parsed is None:
                if first_fail is None:
                    first_fail = count + 1
                break
            if not isinstance(parsed, dict) or "entry_hash" not in parsed:
                if first_fail is None:
                    first_fail = count + 1
                break
            entry = RegistryEntry(
                entry_id=str(parsed["position"]), kind=parsed["kind"],
                payload=parsed["payload"],
                payload_hash=parsed["payload_hash"],
                prev_hash=parsed["prev_hash"],
                position=parsed["position"],
                entry_hash=parsed["entry_hash"])
            if not self._entry_valid(entry, prev_hash):
                first_fail = entry.position
                break
            prev_hash = entry.entry_hash
            count += 1
            if entry.kind == "census":
                census_entry = entry
        if first_fail is not None:
            if level == "range" and not (
                    range_start is not None and range_end is not None
                    and range_start <= first_fail <= range_end):
                return VerificationResult(
                    result_id=None, level=level,
                    range_start=range_start, range_end=range_end,
                    outcome="pass", first_failing_entry_id=None,
                    census_id=None, verified_prefix_count=count)
            if level == "entry" and first_fail != 1:
                return VerificationResult(
                    result_id=None, level=level,
                    range_start=range_start, range_end=range_end,
                    outcome="pass", first_failing_entry_id=None,
                    census_id=None,
                    verified_prefix_count=1 if count >= 1 else 0)
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="fail",
                first_failing_entry_id=str(first_fail),
                census_id=None, verified_prefix_count=first_fail - 1)
        if level == "entry":
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="pass",
                first_failing_entry_id=None, census_id=None,
                verified_prefix_count=1 if count >= 1 else 0)
        if level == "range":
            if range_start is None or range_end is None \
                    or range_start < 1 or range_end > count \
                    or range_end < range_start:
                return OperationError(
                    code="validation", message="range outside registry",
                    field="range_start")
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="pass",
                first_failing_entry_id=None, census_id=None,
                verified_prefix_count=count)
        census = census_entry
        census_id = None
        census_count = None
        census_head = None
        if census is not None:
            census_id = census.payload["census_id"]
            census_count = census.payload["entry_count"]
            census_head = census.payload["head_hash"]
        else:
            index_data = self.read_census_index()
            if index_data is not None:
                census_id = index_data["census_id"]
                census_count = index_data["entry_count"]
                census_head = index_data["head_hash"]
        if census_id is None:
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="unverified",
                first_failing_entry_id=None, census_id=None,
                verified_prefix_count=count)
        actual_head = GENESIS if census_count == 0 else \
            self.head_hash_at(census_count)
        outcome = "pass" if actual_head == census_head else "fail"
        return VerificationResult(
            result_id=None, level=level, range_start=range_start,
            range_end=range_end, outcome=outcome,
            first_failing_entry_id=None, census_id=census_id,
            verified_prefix_count=count)

    def head_hash(self) -> Any:
        if not self._index:
            return GENESIS
        return self._index[-1][1]

    def next_position(self) -> Any:
        if self.first_failing_entry_id is not None:
            return None
        return len(self._index) + 1

    def append(self, kind: Any, payload: Any) -> Any:
        position = self.next_position()
        if position is None:
            raise OperationError(
                code="storage",
                message="registry chain is failed; no append accepted")
        prev = self.head_hash()
        phash = payload_hash(kind, payload)
        ehash = entry_hash(position, kind, payload, phash, prev)
        entry = RegistryEntry(entry_id=str(position), kind=kind,
                              payload=payload, payload_hash=phash,
                              prev_hash=prev, position=position,
                              entry_hash=ehash)
        self.store.append(entry_object(entry))
        self._index.append((position, ehash))
        if self._entries_mem is not None:
            self._entries_mem.append(entry)
        elif self._entries_cache is not None:
            self._entries_cache.append(entry)
        self._torn_pending = False
        if kind == "census":
            self._latest_census_entry = entry
            self.write_census_index(payload, position)
        return entry

    def latest_census(self) -> Any:
        if self._latest_census_entry is not None:
            return self._latest_census_entry
        if self._entries_mem is not None:
            for entry in reversed(self._entries_mem):
                if entry.kind == "census":
                    return entry
        index = self.read_census_index()
        if index is not None:
            return index
        return None

    def check_range(self, start: Any, end: Any) -> Any:
        for entry in self.iter_range(start, end):
            prev = GENESIS if entry.position == 1 else \
                self.head_hash_at(entry.position - 1)
            if not self._entry_valid(entry, prev):
                return entry
        if self.first_failing_position is not None and \
                start <= self.first_failing_position <= end:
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


def parse_bundle_text(text: Any) -> Any:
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


def verify_bundle_text(text: Any) -> Any:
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
