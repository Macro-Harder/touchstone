"""Service layer: the dispatch home and the only entry point the
interfaces call, plan section 4. Surface operations are the single
verbs of plan line 187: capture, disposition, supersede, freeze,
replay, engine, conformance, promote, verify, census, export,
report, retire. Internal calls (list_entries, get_entry,
read_record, get_disposition, list_cases, create_draft_standard,
record_system_notice, torn_write_report, conformance_result) are
not surface operations and no interface exposes them.

Refusals are returned OperationError values, never raised across
this boundary, per section 3.6.

Definitions, stated here at first use on this surface. A
candidate is a changed agent, prompt, or procedure, named with
its version, put forward for replay scoring and possible
promotion. An eval means one test case with an expected
outcome, run against a candidate, with the result recorded. A
substrate is the underlying layer other work sits on and draws
from, and Touchstone is the layer that holds the decision
standards and the eval cases that AgenC work is checked
against. A domain is a named area of operational decisions
under one named curator.

Two v1 opening limits stand on this surface. Freeze is
unavailable in a domain with no named curator, and at v1
opening every domain is in that state. A promotion attempt
through the gate is recorded with verdict refuse while the
gate pass conditions stand carried.
"""
import copy
import unicodedata

from touchstone import canonical
from touchstone.registry import GENESIS, Registry, entry_object
from touchstone.shapes import (
    CensusRecord, ConformanceResult, DecisionRecord, EvalCase,
    ExportBundle, FactEntry, FactValue, OperationError, Standard,
    StandardCondition, SurfaceReport, VerificationResult,
)
from touchstone.store import Store
from touchstone import capture as capture_module
from touchstone import conformance as conformance_module
from touchstone import disposition as disposition_module
from touchstone import engine as engine_module
from touchstone import report as report_module
from touchstone.engine import (
    ConditionResult, EngineResult, evaluate_condition,
)
from touchstone.report import VersionBreakAnnotation

RECORD_FIELDS = {"record_id", "proposer_id", "facts", "standards",
                 "proposed_text", "proposed_reason", "proposed_kind",
                 "supersedes_id", "domain_name"}
KINDS = ("accept", "edit", "merge", "reject")


def _nfc(value):
    return unicodedata.normalize("NFC", value) if isinstance(value, str) else value


def _fact_plain(fact):
    if isinstance(fact, FactEntry):
        return {"name": fact.name,
                "value": {"tag": fact.value.tag, "value": copy.deepcopy(fact.value.value)}}
    return copy.deepcopy(fact)


def record_plain(record):
    """Plain dict form of a record input, dict or DecisionRecord."""
    if isinstance(record, DecisionRecord):
        return {"record_id": record.record_id,
                "proposer_id": record.proposer_id,
                "facts": [_fact_plain(fact) for fact in record.facts],
                "standards": [[sid, ver] for sid, ver in record.standards],
                "proposed_text": record.proposed_text,
                "proposed_reason": record.proposed_reason,
                "proposed_kind": record.proposed_kind,
                "supersedes_id": record.supersedes_id,
                "domain_name": record.domain_name}
    if isinstance(record, dict):
        plain = copy.deepcopy(record)
        if isinstance(plain.get("standards"), list):
            plain["standards"] = [list(pair) if isinstance(pair, (list, tuple)) else pair
                                  for pair in plain["standards"]]
        return plain
    return None


def _fact_value(value_dict):
    if not isinstance(value_dict, dict) or "tag" not in value_dict or "value" not in value_dict:
        return None
    try:
        return FactValue(tag=value_dict["tag"], value=value_dict["value"])
    except OperationError:
        return None




class Service:
    def __init__(self, registry_path=None):
        self.store = Store(registry_path)
        self.registry = Registry(self.store)
        self.standards = {}
        self.cases = []
        self.results = {}
        self._result_counter = 0
        self._merged_into = {}
        self._rebuild_indexes()

    def _rebuild_indexes(self):
        for entry in self.registry.iter_entries():
            if entry.kind == "disposition" and isinstance(entry.payload, dict):
                payload = entry.payload
                if payload.get("refused_outcome") is None and payload.get("kind") in KINDS:
                    case = self._case_from_disposition(payload)
                    if case is not None and payload.get("merge_role") != "merged_from":
                        if all(existing.case_id != case.case_id for existing in self.cases):
                            self.cases.append(case)
            if entry.kind == "disposition" and isinstance(entry.payload, dict):
                payload = entry.payload
                if payload.get("kind") == "merge" and payload.get("merge_role") == "surviving":
                    for merged_id in payload.get("merged_from_record_ids") or []:
                        self._merged_into[merged_id] = payload.get("decision_record_id")

    def _case_from_disposition(self, payload):
        record = self._record_plain_by_id(payload.get("decision_record_id"),
                                          upto=payload.get("position"))
        if record is None:
            return None
        kind = payload.get("kind")
        return EvalCase(
            case_id="case-%s" % payload.get("position"),
            source_record_id=payload.get("decision_record_id"),
            expected_kind=kind,
            expected_resulting_text=payload.get("resulting_text"),
            expected_merged_from_ids=(payload.get("merged_from_record_ids")
                                      if kind == "merge" else None),
            expected_surviving_record_id=(payload.get("decision_record_id")
                                          if kind == "merge" else None),
            set_id=None, state="draft",
            domain_name=record.get("domain_name"))

    # ---- internal reads ----
    def list_entries(self):
        # Materializes on demand for its caller, per the plan
        # section 4 read bound: the caller chooses to collect.
        return list(self.registry.iter_entries())

    def get_entry(self, position):
        for entry in self.registry.iter_entries():
            if entry.position == int(position):
                return entry
        return OperationError(code="validation",
                              message="no entry at position %s" % position,
                              field="position", position=None)

    def torn_write_report(self):
        report = self.registry.torn
        self.registry._torn_pending = False
        if report is None:
            return None
        return {"position": report["position"],
                "partial_bytes": report["partial_bytes"]}

    def list_cases(self, record_id=None):
        if record_id is None:
            return list(self.cases)
        return [case for case in self.cases
                if case.source_record_id == record_id]

    def _decision_entries(self):
        return [entry for entry in self.registry.iter_entries()
                if entry.kind == "decision"]

    def _record_plain_by_id(self, record_id, upto=None):
        current = None
        target_entry_id = None
        for entry in self.registry.iter_entries():
            if upto is not None and entry.position > upto:
                break
            if entry.kind == "decision" and isinstance(entry.payload, dict):
                if _nfc(entry.payload.get("record_id")) == _nfc(record_id):
                    current = entry.payload
                    target_entry_id = str(entry.position)
            if entry.kind == "supersession" and isinstance(entry.payload, dict):
                if _nfc(entry.payload.get("target_record_id")) == _nfc(record_id):
                    current = entry.payload.get("corrected_record")
        return current

    def _has_supersession(self, record_id):
        for entry in self.registry.iter_entries():
            if entry.kind == "supersession" and isinstance(entry.payload, dict):
                if _nfc(entry.payload.get("target_record_id")) == _nfc(record_id):
                    return True
        return False

    def read_record(self, record_id):
        plain = self._record_plain_by_id(record_id)
        if plain is None:
            return OperationError(code="validation",
                                  message="unknown record %s" % record_id,
                                  field="record_id")
        return {"record_id": plain.get("record_id"),
                "proposer_id": plain.get("proposer_id"),
                "facts": copy.deepcopy(plain.get("facts")),
                "standards": [list(pair) for pair in plain.get("standards") or []],
                "inference": {"proposed_text": plain.get("proposed_text"),
                              "proposed_reason": plain.get("proposed_reason"),
                              "proposed_kind": plain.get("proposed_kind")},
                "supersedes_id": plain.get("supersedes_id"),
                "domain_name": plain.get("domain_name"),
                "standards_empty": not plain.get("standards")}

    def get_disposition(self, record_id):
        for entry in self.registry.iter_entries():
            if entry.kind != "disposition" or not isinstance(entry.payload, dict):
                continue
            payload = entry.payload
            if payload.get("refused_outcome") is not None:
                continue
            if _nfc(payload.get("decision_record_id")) == _nfc(record_id):
                from touchstone.shapes import DispositionRecord
                return DispositionRecord(
                    disposition_id=payload.get("disposition_id"),
                    decision_record_id=payload.get("decision_record_id"),
                    kind=payload.get("kind"),
                    operator_id=payload.get("operator_id"),
                    reason=payload.get("reason"),
                    refused_outcome=None,
                    resulting_text=payload.get("resulting_text"),
                    merged_from_record_ids=payload.get("merged_from_record_ids"),
                    merge_role=payload.get("merge_role"),
                    position=payload.get("position"))
        return None

    # ---- standards held by the service (manual act, section 2.6) ----
    def create_draft_standard(self, standard):
        if isinstance(standard, dict):
            conditions = [StandardCondition(field_name=item["field_name"],
                                            comparison=item["comparison"],
                                            value=_fact_value(item["value"]))
                          for item in standard["conditions"]]
            standard = Standard(standard_id=standard["standard_id"],
                                version=standard["version"],
                                conditions=conditions,
                                outcome=standard["outcome"],
                                status="draft",
                                source_case_ids=standard["source_case_ids"])
        standard.status = "draft"
        for case_id in standard.source_case_ids or []:
            if any(_nfc(case.case_id) == _nfc(case_id)
                   for case in self.cases):
                continue
            if self._record_plain_by_id(case_id) is not None:
                continue
            return OperationError(
                code="validation",
                message="source case id %s names no case or record "
                        "the service holds" % case_id,
                field="source_case_ids")
        self.standards[(_nfc(standard.standard_id), standard.version)] = standard
        return standard

    # ---- capture, Slice 2 ----
    def capture(self, record):
        return capture_module.capture(self, record)

    # ---- disposition, Slice 2 ----
    def disposition(self, record_id, kind=None, operator_id=None,
                    reason=None, resulting_text=None, merged_from_ids=None,
                    merged_from_record_ids=None, **extra):
        return disposition_module.disposition(self, record_id, kind, operator_id, reason, resulting_text, merged_from_ids, merged_from_record_ids, **extra)

    def _append_disposition(self, record_id, kind, operator_id, reason,
                            refused_outcome, resulting_text,
                            merged_from_ids, merge_role):
        return disposition_module._append_disposition(self, record_id, kind, operator_id, reason, refused_outcome, resulting_text, merged_from_ids, merge_role)

    def _append_refusal(self, record_id, refused_kind, operator_id, reason,
                        resulting_text, merged_from_ids, merge_role):
        return disposition_module._append_refusal(self, record_id, refused_kind, operator_id, reason, resulting_text, merged_from_ids, merge_role)

    # ---- supersession, Slice 2 ----
    def supersede(self, target, corrected=None, **extra):
        if corrected is None and isinstance(target, dict):
            corrected = target
            target = corrected.get("record_id")
        plain_target = None
        target_entry = None
        if isinstance(target, str) and target.isdigit():
            entry = self.get_entry(int(target))
            if isinstance(entry, OperationError):
                return entry
            if entry.kind != "decision":
                return OperationError(code="validation",
                                      message="supersession target is not a decision entry",
                                      field="target_entry")
            target_entry = entry
            plain_target = entry.payload.get("record_id")
        else:
            plain_target = target
            for entry in self._decision_entries():
                if _nfc(entry.payload.get("record_id")) == _nfc(target):
                    target_entry = entry
                    break
            if target_entry is None:
                return OperationError(code="validation",
                                      message="unknown supersession target %s" % target,
                                      field="target_entry")
        corrected_plain = record_plain(corrected)
        if corrected_plain is None:
            return OperationError(code="parse",
                                  message="corrected record does not parse",
                                  field="corrected_record")
        payload = {"target_entry_id": str(target_entry.position),
                   "target_record_id": plain_target,
                   "corrected_record": corrected_plain}
        try:
            return self.registry.append("supersession", payload)
        except OperationError as err:
            return err

    supersession = supersede

    # ---- system notice, Slice 1 ----
    def record_system_notice(self, notice):
        if not isinstance(notice, dict) or not notice.get("notice_id") or not notice.get("fault_description"):
            return OperationError(code="parse",
                                  message="system notice report does not parse",
                                  field="notice_id" if not (isinstance(notice, dict) and notice.get("notice_id")) else "fault_description")
        position = self.registry.next_position()
        payload = {"notice_id": notice["notice_id"],
                   "fault_description": notice["fault_description"],
                   "position": position,
                   "affected_start": notice.get("affected_start"),
                   "affected_end": notice.get("affected_end")}
        try:
            return self.registry.append("system_notice", payload)
        except OperationError as err:
            return err

    # ---- verification, Slice 1 ----
    def verify(self, level="full", range_start=None, range_end=None, **extra):
        if level not in ("entry", "range", "full"):
            return OperationError(code="validation",
                                  message="verification level outside closed set",
                                  field="level")
        # Verification read, Step 14 rework C14-3: the chain was
        # verified by the streaming pass on open; this read works
        # over the index outcome of that pass (count, first
        # failing position, head hashes), not over a held list.
        total = self.registry.entry_count()
        if self.registry._torn_pending:
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="fail",
                first_failing_entry_id=str(total + 1), census_id=None,
                verified_prefix_count=total)
        if self.registry.first_failing_entry_id is not None:
            failing = self.registry.first_failing_position
            if level == "entry" and failing != 1:
                return VerificationResult(
                    result_id=None, level=level, range_start=range_start,
                    range_end=range_end, outcome="pass",
                    first_failing_entry_id=None, census_id=None,
                    verified_prefix_count=1 if total >= 1 else 0)
            if level == "range" and not (range_start is not None and range_end is not None and range_start <= failing <= range_end):
                return VerificationResult(
                    result_id=None, level=level, range_start=range_start,
                    range_end=range_end, outcome="pass",
                    first_failing_entry_id=None, census_id=None,
                    verified_prefix_count=total)
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="fail",
                first_failing_entry_id=self.registry.first_failing_entry_id,
                census_id=self._census_id_for_result(),
                verified_prefix_count=failing - 1)
        if level == "entry":
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="pass",
                first_failing_entry_id=None, census_id=None,
                verified_prefix_count=1 if total >= 1 else 0)
        if level == "range":
            if range_start is None or range_end is None or range_start < 1 or range_end > total or range_end < range_start:
                return OperationError(code="validation",
                                      message="range outside registry",
                                      field="range_start")
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="pass",
                first_failing_entry_id=None, census_id=None,
                verified_prefix_count=total)
        census = self.registry.latest_census()
        if census is None:
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="unverified",
                first_failing_entry_id=None, census_id=None,
                verified_prefix_count=total)
        if isinstance(census, dict):
            census_id = census["census_id"]
            count = census["entry_count"]
            head = census["head_hash"]
            census_position = census["position"]
        else:
            census_id = census.payload["census_id"]
            count = census.payload["entry_count"]
            head = census.payload["head_hash"]
            census_position = census.position
        if total < census_position or count > total:
            return VerificationResult(
                result_id=None, level=level, range_start=range_start,
                range_end=range_end, outcome="fail",
                first_failing_entry_id=None, census_id=census_id,
                verified_prefix_count=total)
        if count == 0:
            actual_head = GENESIS
        else:
            if count > total:
                return VerificationResult(
                    result_id=None, level=level, range_start=range_start,
                    range_end=range_end, outcome="fail",
                    first_failing_entry_id=None, census_id=census_id,
                    verified_prefix_count=total)
            actual_head = self.registry.head_hash_at(count)
        outcome = "pass" if actual_head == head else "fail"
        return VerificationResult(
            result_id=None, level=level, range_start=range_start,
            range_end=range_end, outcome=outcome,
            first_failing_entry_id=None, census_id=census_id,
            verified_prefix_count=total)

    def _census_id_for_result(self):
        census = self.registry.latest_census()
        if census is None:
            return None
        if isinstance(census, dict):
            return census["census_id"]
        return census.payload["census_id"]

    def census(self):
        census = self.registry.latest_census()
        if census is None:
            return None
        if isinstance(census, dict):
            return CensusRecord(census_id=census["census_id"],
                                entry_count=census["entry_count"],
                                head_hash=census["head_hash"],
                                position=census["position"])
        return CensusRecord(census_id=census.payload["census_id"],
                            entry_count=census.payload["entry_count"],
                            head_hash=census.payload["head_hash"],
                            position=census.position)

    # ---- minimal export with census, Slice 1 (TEF-1, section 2.3) ----
    def export(self, range_start=None, range_end=None, **extra):
        if range_end is None:
            return OperationError(code="validation",
                                  message="export range end is not stated",
                                  field="range_end")
        # Range read, Step 14 rework C14-3: only the stated range
        # is streamed and held; the counts and heads come from the
        # registry index built on open.
        total = self.registry.entry_count()
        if not total and range_start is None and range_end == 0:
            start, end = 1, 0
            selected = []
        else:
            start = 1 if range_start is None else range_start
            end = range_end
            if start < 1 or end < start - 1 or end > total:
                return OperationError(code="validation",
                                      message="export range outside registry",
                                      field="range_start")
            selected = self.registry.entries_in_range(start, end)
        head = selected[-1].entry_hash if selected else (
            self.registry.head_hash_at(start - 1) if start >= 2 and total >= start - 1 else GENESIS)
        bundle_hash = canonical.hash_value([entry.entry_hash for entry in selected])
        census_position = total + 1
        bundle_id = "bundle-%s" % census_position
        census_payload = {"census_id": "census-%s" % census_position,
                          "entry_count": total,
                          "head_hash": self.registry.head_hash() if total else GENESIS,
                          "position": census_position}
        # One export behaviour in both storage modes, Step 14R
        # disposition D-R4 (finding C14-5): a census is recorded at
        # the export, in the section 7 order, for in memory and
        # file backed services alike. The bundle above is computed
        # from the registry as it stood before this census append,
        # so the census entry is never inside its own bundle.
        try:
            self.registry.append("census", census_payload)
        except OperationError as err:
            return err
        manifest = {"bundle_id": bundle_id, "format_version": "TEF-1",
                    "range_start": start, "range_end": end,
                    "entry_count": len(selected), "head_hash": head,
                    "bundle_hash": bundle_hash}
        manifest_hash = canonical.hash_value(manifest)
        full_manifest = dict(manifest)
        full_manifest["manifest_hash"] = manifest_hash
        lines = [canonical.encode(full_manifest).decode("utf-8")]
        for entry in selected:
            lines.append(canonical.encode(entry_object(entry)).decode("utf-8"))
        lines.append(canonical.encode({"end": len(selected)}).decode("utf-8"))
        text = "\n".join(lines) + "\n"
        return ExportBundle(bundle_id=bundle_id, range_start=start,
                            range_end=end, entry_count=len(selected),
                            head_hash=head, format_version="TEF-1",
                            manifest_hash=manifest_hash,
                            bundle_hash=bundle_hash, text=text)

    # ---- standards engine and conformance, Slice 3 ----
    def engine(self, record, standards, **extra):
        """Standards engine, plan sections 2.6, 3.2 and 7.

        Pinned call form, records/STEP-13-call-form-pin.md:
        service.engine(record, standards), both positional, the
        first a DecisionRecord value, the second a list of Standard
        values, no position argument. Returns one EngineResult per
        Standard supplied, in the order supplied, each carrying
        standard, held, outcome and condition_results; each
        condition result carries held and reason, reason None when
        the condition held, otherwise missing_field, type_mismatch,
        or None for a plain value mismatch. The engine is a pure
        function of the record and the standards given.
        """
        return engine_module.engine(self, record, standards, **extra)

    def conformance(self, record_id, standards, position, **extra):
        """Conformance, plan sections 2.6 and 7.

        Pinned call form: service.conformance(record_id, standards,
        position), all positional. Only promoted Standards take
        part; a draft or retired Standard takes no part. Verdict:
        novel when no promoted Standard holds or the record
        standards layer is empty (standards_empty marking carried);
        conflict when a holding outcome differs from the proposed
        kind or two holding outcomes differ; agree otherwise.
        Supporting case ids are the source case ids of the holding
        Standards, in the order supplied, duplicates removed. The
        result is recorded and read back by conformance_result.
        """
        return conformance_module.conformance(self, record_id, standards, position, **extra)

    def _decision_record_value(self, plain, position):
        return conformance_module.decision_record_value(self, plain, position)

    def conformance_result(self, result_id):
        return conformance_module.conformance_result(self, result_id)

    # ---- freeze, Slice 6 (component: freeze); retirement ----
    # ---- stands above in the Slice 3 and Slice 6 form ----
    def freeze(self, domain_name=None, curator_name=None,
               case_ids=None, domain_record=None, **extra):
        """Freeze a set of draft cases as one eval set.

        Freeze is unavailable in a domain with no named curator,
        and at v1 opening every domain is in that state: the
        attempt returns OperationError code state and creates no
        freeze record, no set, and no case state change. The
        positive path waits on R-4, NOT DECIDED under N-016.
        """
        if extra:
            name = sorted(extra)[0]
            return OperationError(code="validation",
                                  message="unknown field %s" % name,
                                  field=name)
        from touchstone import freeze as freeze_module
        return freeze_module.freeze(
            self, domain_name=domain_name, curator_name=curator_name,
            case_ids=case_ids, domain_record=domain_record)

    def read_set_provenance(self, set_id):
        """Read back the provenance record of a set by its set
        id, from the recorded results home."""
        from touchstone import freeze as freeze_module
        return freeze_module.read_set_provenance(self, set_id)

    # ---- replay, Slice 7 (components: replay, runner) ----
    def replay(self, candidate, eval_set, cases,
               timeout_per_case=30):
        """Run a candidate over an eval set and record the run.

        A candidate failure on a case is a per case result of
        error, never an operation failure. A set that stands
        retired is refused with OperationError code state, and a
        candidate that does not resolve inside the runner
        boundary is refused with OperationError code validation,
        with no run recorded in either case.
        """
        from touchstone import replay as replay_module
        from touchstone import runner as runner_module
        from touchstone.shapes import CandidateRef
        if eval_set is None:
            return OperationError(code="validation",
                                  message="no eval set named",
                                  field="eval_set")
        if getattr(eval_set, "state", None) == "retired":
            return OperationError(
                code="state",
                message="a retired set is refused for replay",
                field="eval_set")
        if isinstance(candidate, CandidateRef):
            if runner_module.resolve_locator(candidate.locator) is None:
                return OperationError(
                    code="validation",
                    message="candidate does not resolve inside "
                            "the runner boundary",
                    field="candidate")
        elif not callable(candidate):
            return OperationError(
                code="validation",
                message="candidate is not a callable or a "
                        "candidate reference",
                field="candidate")
        case_list = list(cases)
        case_inputs = {}
        for case in case_list:
            record = self._record_plain_by_id(
                getattr(case, "source_record_id", None))
            if record is None:
                case_inputs[case.case_id] = {
                    "facts": [], "standards": []}
            else:
                case_inputs[case.case_id] = {
                    "facts": record.get("facts") or [],
                    "standards": record.get("standards") or []}
        run = replay_module.run_replay(
            candidate, eval_set, case_list,
            timeout_per_case=timeout_per_case,
            run_case=runner_module.run_case,
            resolve_locator=runner_module.resolve_locator,
            case_inputs=case_inputs)
        self.results[run.run_id] = run
        return run

    # ---- promotion gate, Slice 8 (component: gate) ----
    def promote(self, subject, candidate_id=None, standard_id=None,
                replay_run_id=None, review_record_id=None,
                reviewer_id=None, **extra):
        """Record one promotion attempt under the closed gate.

        Every attempt, of either record kind, with or without
        evidence, is recorded with verdict refuse and the reason
        that the pass conditions are not decided, and no subject
        state changes. Any promote verdict waits on the pass
        conditions at S6-C12, NOT DECIDED under N-016.
        """
        from touchstone import gate as gate_module
        from touchstone.shapes import (
            CandidatePromotionRecord,
            StandardPromotionRecord,
        )
        if subject not in ("candidate", "standard"):
            return OperationError(
                code="validation",
                message="promotion subject outside the closed set",
                field="subject")
        subject_id = candidate_id if subject == "candidate" \
            else standard_id
        verdict = gate_module.verdict_for_attempt(
            subject=subject, subject_id=subject_id,
            replay_run_id=replay_run_id, reviewer_id=reviewer_id,
            review_record_id=review_record_id)
        position = self.registry.next_position()
        if position is None:
            return OperationError(
                code="storage",
                message="registry chain is failed; no append "
                        "accepted")
        promotion_id = "promo-%s" % position
        if subject == "candidate":
            record = CandidatePromotionRecord(
                promotion_id=promotion_id, subject_id=subject_id,
                replay_run_id=replay_run_id,
                reviewer_id=reviewer_id,
                verdict=verdict["verdict"],
                reason=verdict["reason"])
            payload = {
                "subject": "candidate",
                "promotion_id": promotion_id,
                "subject_id": subject_id,
                "replay_run_id": replay_run_id,
                "reviewer_id": reviewer_id,
                "verdict": verdict["verdict"],
                "reason": verdict["reason"],
            }
        else:
            record = StandardPromotionRecord(
                promotion_id=promotion_id, subject_id=subject_id,
                replay_run_id=replay_run_id,
                reviewer_id=reviewer_id,
                verdict=verdict["verdict"],
                reason=verdict["reason"],
                gated_review_record_id=review_record_id)
            payload = {
                "subject": "standard",
                "promotion_id": promotion_id,
                "subject_id": subject_id,
                "replay_run_id": replay_run_id,
                "reviewer_id": reviewer_id,
                "verdict": verdict["verdict"],
                "reason": verdict["reason"],
                "gated_review_record_id": review_record_id,
            }
        try:
            entry = self.registry.append("promotion", payload)
        except OperationError as err:
            return err
        entry.payload = record
        return record

    # ---- retirement, Slice 3 for Standards, set form per Slice 6 ----
    def retire(self, target_kind=None, target_id=None, **extra):
        """Retirement, plan sections 3.5 and 7.

        A Standard retirement is recorded through the service layer
        by the operator side, with no curator precondition: a
        retirement entry is appended and the Standard takes no part
        in conformance afterwards. Retiring an unknown or already
        retired target returns OperationError code state. A set
        retirement is a curator act: with no named curator on the
        record (no domain_record supplied) it is unavailable in the
        same form as freeze, code state, no entry appended; with a
        domain record, the presented curator name must equal the
        named curator name on that record.
        """
        if target_kind == "standard":
            standard_id = target_id or extra.get("standard_id")
            found = []
            for key, standard in self.standards.items():
                if _nfc(standard.standard_id) == _nfc(standard_id):
                    found.append(standard)
            if not found:
                return OperationError(code="state",
                                      message="unknown standard %s" % standard_id,
                                      field="target_id")
            if all(standard.status == "retired" for standard in found):
                return OperationError(code="state",
                                      message="standard %s is already retired" % standard_id,
                                      field="target_id")
            payload = {"target_kind": "standard", "target_id": standard_id}
            try:
                entry = self.registry.append("retirement", payload)
            except OperationError as err:
                return err
            for standard in found:
                standard.status = "retired"
            return entry
        if target_kind == "set":
            domain_record = extra.get("domain_record")
            if domain_record is None:
                return OperationError(code="state",
                                      message="set retirement is unavailable with no named curator on the record",
                                      field="curator_name")
            if isinstance(domain_record, dict):
                named = domain_record.get("named_curator_name")
            else:
                named = getattr(domain_record, "named_curator_name", None)
            if named is None or _nfc(extra.get("curator_name")) != _nfc(named):
                return OperationError(code="state",
                                      message="presented curator name does not equal the named curator on the record",
                                      field="curator_name")
            set_value = extra.get("set_value")
            set_id = target_id or extra.get("set_id") or (
                getattr(set_value, "set_id", None) if set_value is not None else None)
            if set_value is None:
                sets = getattr(self, "sets", {})
                set_value = sets.get(set_id) if isinstance(sets, dict) else None
            if set_value is None:
                return OperationError(code="state",
                                      message="unknown set %s" % set_id,
                                      field="target_id")
            if getattr(set_value, "state", None) == "retired":
                return OperationError(code="state",
                                      message="set %s is already retired" % set_id,
                                      field="target_id")
            payload = {"target_kind": "set", "target_id": set_id}
            try:
                self.registry.append("retirement", payload)
            except OperationError as err:
                return err
            set_value.state = "retired"
            return set_value
        return OperationError(code="validation",
                              message="retirement target kind outside closed set",
                              field="target_kind")

    # ---- surface report, Slice 5 ----
    def report(self, range_start=None, range_end=None, position=None,
               standards=None, **extra):
        """Surface report, plan sections 2.1 and 7, decision D8-1.

        The denominator for a stated registry order range is the
        count of distinct DecisionRecords captured in that range.
        A counted record is covered when it has a DispositionRecord
        at the report position, or when a promoted Standard supplied
        by the fixture route applies to it (the engine holds for a
        Standard the record claims) and its standards layer is not
        empty. A record with an empty standards layer and no
        DispositionRecord is uncovered. Uncovered ids are listed in
        registry order. Version break annotations name the event
        kind and the registry position at which it took effect
        inside the stated range.
        """
        return report_module.report(self, range_start, range_end, position, standards, **extra)

    def _has_disposition_at(self, record_id, position):
        return report_module.has_disposition_at(self, record_id, position)

    def _promoted_applies(self, plain, standards, position):
        return report_module.promoted_applies(self, plain, standards, position)








# ---- surface conversion helpers, Slice 9 ----
# The command line interface and the MCP server take the shared
# record input form as JSON value dicts and return results as
# JSON value dicts. These helpers convert between that form and
# the service layer values. They hold no behaviour of their own:
# every operation result they render was produced by the service
# layer above.

def plain_form(value):
    """Render a service layer result value as a JSON value: a
    dict stays a dict, a list or tuple becomes a list, an
    OperationError becomes its full section 3.6 form of code,
    message, field and position, and any other shape value
    becomes a dict of its fields."""
    if isinstance(value, OperationError):
        return {"error": {"code": value.code,
                          "message": value.message,
                          "field": value.field,
                          "position": value.position}}
    if isinstance(value, dict):
        return {key: plain_form(item)
                for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [plain_form(item) for item in value]
    if hasattr(value, "__dict__"):
        return {key: plain_form(item)
                for key, item in sorted(vars(value).items())}
    return value


def fact_value_from_dict(data):
    return FactValue(tag=data["tag"], value=data["value"])


def standard_value(data):
    """Build a Standard value from its JSON dict form."""
    if isinstance(data, Standard):
        return data
    return Standard(
        standard_id=data["standard_id"], version=data["version"],
        conditions=[StandardCondition(
            field_name=item["field_name"],
            comparison=item["comparison"],
            value=fact_value_from_dict(item["value"]))
            for item in data["conditions"]],
        outcome=data["outcome"], status=data["status"],
        source_case_ids=list(data["source_case_ids"]))


def record_value(data):
    """Build a DecisionRecord value from its JSON dict form."""
    if isinstance(data, DecisionRecord):
        return data
    return DecisionRecord(
        record_id=data["record_id"], proposer_id=data["proposer_id"],
        facts=[FactEntry(item["name"],
                         fact_value_from_dict(item["value"]))
               for item in data["facts"]],
        standards=[tuple(pair) for pair in data["standards"]],
        proposed_text=data["proposed_text"],
        proposed_reason=data["proposed_reason"],
        proposed_kind=data["proposed_kind"],
        supersedes_id=data["supersedes_id"],
        position=data.get("position", 1),
        domain_name=data["domain_name"])


def case_value(data):
    """Build an EvalCase value from its JSON dict form."""
    if isinstance(data, EvalCase):
        return data
    return EvalCase(
        case_id=data["case_id"],
        source_record_id=data["source_record_id"],
        expected_kind=data["expected_kind"],
        expected_resulting_text=data["expected_resulting_text"],
        expected_merged_from_ids=data["expected_merged_from_ids"],
        expected_surviving_record_id=
        data["expected_surviving_record_id"],
        set_id=data["set_id"], state=data["state"],
        domain_name=data["domain_name"])


def set_value(data):
    """Build an EvalSet value from its JSON dict form."""
    from touchstone.shapes import EvalSet
    if isinstance(data, EvalSet):
        return data
    return EvalSet(
        set_id=data["set_id"], content_hash=data["content_hash"],
        case_ids=list(data["case_ids"]),
        freeze_record_id=data["freeze_record_id"],
        state=data["state"])


def candidate_ref_value(data):
    """Build a CandidateRef value from its JSON dict form."""
    from touchstone.shapes import CandidateRef
    if isinstance(data, CandidateRef):
        return data
    return CandidateRef(
        candidate_id=data["candidate_id"], version=data["version"],
        locator=data["locator"])
