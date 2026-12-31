"""Section 3 shapes and the one operation error type, section 3.6.

Construction checks raise OperationError. No assert is used for
runtime validation anywhere in this module.
"""
ENTRY_KINDS = ("decision", "disposition", "supersession", "promotion",
               "retirement", "census", "freeze", "review", "system_notice")
DISPOSITION_KINDS = ("accept", "edit", "merge", "reject")
FACT_VALUE_TAGS = ("Text", "Int", "Bool", "TextList")
COMPARISONS = ("eq", "ne", "lt", "le", "gt", "ge", "in_list",
               "text_contains")
OPERATION_ERROR_CODES = ("validation", "boundary", "state", "parse",
                         "storage", "unknown_version")


class OperationError(Exception):
    """The single error type every service operation returns."""

    def __init__(self, code, message, field=None, position=None):
        if code not in OPERATION_ERROR_CODES:
            raise ValueError("operation error code outside closed set: %r"
                             % (code,))
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field
        self.position = position

    def __str__(self):
        return self.message


def _fail(message, field=None):
    raise OperationError(code="validation", message=message, field=field)


def _reject_extra(extra, shape):
    if extra:
        name = sorted(extra)[0]
        _fail("%s carries no field %s" % (shape, name), field=name)


def _check_text_rule(kind, resulting_text, shape):
    if kind in ("edit", "merge"):
        if resulting_text is None:
            _fail("%s of kind %s requires resulting text"
                  % (shape, kind), field="resulting_text")
    elif resulting_text is not None:
        _fail("%s of kind %s carries no resulting text"
              % (shape, kind), field="resulting_text")


class FactValue:
    def __init__(self, tag, value):
        if tag not in FACT_VALUE_TAGS:
            _fail("fact value tag outside closed set", field="tag")
        if tag == "Text" and not isinstance(value, str):
            _fail("Text fact value requires text", field="value")
        if tag == "Int" and (isinstance(value, bool)
                             or not isinstance(value, int)):
            _fail("Int fact value requires an integer", field="value")
        if tag == "Bool" and not isinstance(value, bool):
            _fail("Bool fact value requires a boolean", field="value")
        if tag == "TextList":
            if not isinstance(value, (list, tuple)):
                _fail("TextList fact value requires a list", field="value")
            for item in value:
                if not isinstance(item, str):
                    _fail("TextList elements are text", field="value")
            value = list(value)
        self.tag = tag
        self.value = value

    def __eq__(self, other):
        if not isinstance(other, FactValue):
            return NotImplemented
        return self.tag == other.tag and self.value == other.value

    def __hash__(self):
        return hash((self.tag, str(self.value)))

    def __repr__(self):
        return "FactValue(tag=%r, value=%r)" % (self.tag, self.value)


class FactEntry:
    def __init__(self, name, value, **extra):
        _reject_extra(extra, "FactEntry")
        if not isinstance(name, str) or not name:
            _fail("fact entry requires a name", field="name")
        if not isinstance(value, FactValue):
            _fail("fact entry requires a FactValue", field="value")
        self.name = name
        self.value = value

    def __repr__(self):
        return "FactEntry(%r, %r)" % (self.name, self.value)


class StandardCondition:
    def __init__(self, field_name, comparison, value, **extra):
        _reject_extra(extra, "StandardCondition")
        if comparison not in COMPARISONS:
            _fail("comparison outside closed set", field="comparison")
        if not isinstance(value, FactValue):
            _fail("condition requires a FactValue", field="value")
        self.field_name = field_name
        self.comparison = comparison
        self.value = value


class DecisionRecord:
    def __init__(self, record_id, proposer_id, facts, standards,
                 proposed_text, proposed_reason, proposed_kind,
                 supersedes_id, position, domain_name, **extra):
        _reject_extra(extra, "DecisionRecord")
        if proposed_kind not in DISPOSITION_KINDS:
            _fail("proposed kind outside closed set",
                  field="proposed_kind")
        self.record_id = record_id
        self.proposer_id = proposer_id
        self.facts = list(facts)
        self.standards = [tuple(pair) for pair in standards]
        self.proposed_text = proposed_text
        self.proposed_reason = proposed_reason
        self.proposed_kind = proposed_kind
        self.supersedes_id = supersedes_id
        self.position = position
        self.domain_name = domain_name


class DispositionRecord:
    def __init__(self, disposition_id, decision_record_id, kind,
                 operator_id, reason, refused_outcome, resulting_text,
                 merged_from_record_ids, merge_role, position, **extra):
        _reject_extra(extra, "DispositionRecord")
        if kind not in DISPOSITION_KINDS:
            _fail("disposition kind outside closed set", field="kind")
        if refused_outcome is not None and refused_outcome not in DISPOSITION_KINDS:
            _fail("refused outcome outside closed set",
                  field="refused_outcome")
        if refused_outcome is None:
            _check_text_rule(kind, resulting_text, "DispositionRecord")
        if merge_role is not None:
            if kind != "merge":
                _fail("merge role only where kind is merge",
                      field="merge_role")
            if merge_role not in ("surviving", "merged_from"):
                _fail("merge role outside closed set", field="merge_role")
        if kind != "merge" and merged_from_record_ids is not None:
            _fail("merged from ids only where kind is merge",
                  field="merged_from_record_ids")
        self.disposition_id = disposition_id
        self.decision_record_id = decision_record_id
        self.kind = kind
        self.operator_id = operator_id
        self.reason = reason
        self.refused_outcome = refused_outcome
        self.resulting_text = resulting_text
        self.merged_from_record_ids = (list(merged_from_record_ids)
                                       if merged_from_record_ids is not None
                                       else None)
        self.merge_role = merge_role
        self.position = position


class RegistryEntry:
    def __init__(self, entry_id, kind, payload, payload_hash, prev_hash,
                 position, entry_hash=None, **extra):
        _reject_extra(extra, "RegistryEntry")
        if kind not in ENTRY_KINDS:
            _fail("entry kind outside closed set", field="kind")
        self.entry_id = entry_id
        self.kind = kind
        self.payload = payload
        self.payload_hash = payload_hash
        self.prev_hash = prev_hash
        self.position = position
        self.entry_hash = entry_hash


class EvalCase:
    def __init__(self, case_id, source_record_id, expected_kind,
                 expected_resulting_text, expected_merged_from_ids,
                 expected_surviving_record_id, set_id, state,
                 domain_name, **extra):
        _reject_extra(extra, "EvalCase")
        if state not in ("draft", "frozen", "retired"):
            _fail("case state outside closed set", field="state")
        if expected_kind not in DISPOSITION_KINDS:
            _fail("expected kind outside closed set",
                  field="expected_kind")
        if expected_kind not in ("edit", "merge") and expected_resulting_text is not None:
            _fail("expected resulting text only for edit or merge",
                  field="expected_resulting_text")
        self.case_id = case_id
        self.source_record_id = source_record_id
        self.expected_kind = expected_kind
        self.expected_resulting_text = expected_resulting_text
        self.expected_merged_from_ids = (list(expected_merged_from_ids)
                                         if expected_merged_from_ids is not None else None)
        self.expected_surviving_record_id = expected_surviving_record_id
        self.set_id = set_id
        self.state = state
        self.domain_name = domain_name


class EvalSet:
    def __init__(self, set_id, content_hash, case_ids, freeze_record_id,
                 state, **extra):
        _reject_extra(extra, "EvalSet")
        if state not in ("frozen", "retired"):
            _fail("set state outside closed set", field="state")
        self.set_id = set_id
        self.content_hash = content_hash
        self.case_ids = list(case_ids)
        self.freeze_record_id = freeze_record_id
        self.state = state


class CandidateRef:
    def __init__(self, candidate_id, version, locator, **extra):
        _reject_extra(extra, "CandidateRef")
        self.candidate_id = candidate_id
        self.version = version
        self.locator = locator


class CandidateOutput:
    def __init__(self, kind, resulting_text, merged_from_record_ids,
                 surviving_record_id, **extra):
        _reject_extra(extra, "CandidateOutput")
        if kind not in DISPOSITION_KINDS:
            _fail("candidate kind outside closed set", field="kind")
        _check_text_rule(kind, resulting_text, "CandidateOutput")
        if kind == "merge":
            if merged_from_record_ids is None or surviving_record_id is None:
                _fail("merge output requires merge party fields",
                      field="merged_from_record_ids")
        elif merged_from_record_ids is not None or surviving_record_id is not None:
            _fail("merge party fields only for merge", field="surviving_record_id")
        self.kind = kind
        self.resulting_text = resulting_text
        self.merged_from_record_ids = (list(merged_from_record_ids)
                                       if merged_from_record_ids is not None else None)
        self.surviving_record_id = surviving_record_id


class RawCandidateReturn:
    def __init__(self, value, **extra):
        _reject_extra(extra, "RawCandidateReturn")
        self.value = value


class ReplayRun:
    def __init__(self, run_id, candidate, set_id, set_hash, results,
                 timeout_per_case, **extra):
        _reject_extra(extra, "ReplayRun")
        self.run_id = run_id
        self.candidate = candidate
        self.set_id = set_id
        self.set_hash = set_hash
        self.results = list(results)
        self.timeout_per_case = timeout_per_case


class Standard:
    def __init__(self, standard_id, version, conditions, outcome, status,
                 source_case_ids, **extra):
        _reject_extra(extra, "Standard")
        if not conditions:
            _fail("a standard with an empty condition list is invalid",
                  field="conditions")
        if status not in ("draft", "promoted", "retired"):
            _fail("standard status outside closed set", field="status")
        if outcome not in DISPOSITION_KINDS:
            _fail("standard outcome outside closed set", field="outcome")
        self.standard_id = standard_id
        self.version = version
        self.conditions = list(conditions)
        self.outcome = outcome
        self.status = status
        self.source_case_ids = list(source_case_ids)


class SetProvenanceRecord:
    def __init__(self, provenance_id, set_id, source_start, source_end,
                 disposition_mix, case_count_per_kind, **extra):
        _reject_extra(extra, "SetProvenanceRecord")
        self.provenance_id = provenance_id
        self.set_id = set_id
        self.source_start = source_start
        self.source_end = source_end
        self.disposition_mix = dict(disposition_mix)
        self.case_count_per_kind = dict(case_count_per_kind)


class CandidatePromotionRecord:
    def __init__(self, promotion_id, subject_id, replay_run_id,
                 reviewer_id, verdict, reason, **extra):
        _reject_extra(extra, "CandidatePromotionRecord")
        if verdict not in ("promote", "refuse"):
            _fail("verdict outside closed set", field="verdict")
        self.promotion_id = promotion_id
        self.subject_id = subject_id
        self.replay_run_id = replay_run_id
        self.reviewer_id = reviewer_id
        self.verdict = verdict
        self.reason = reason


class StandardPromotionRecord:
    def __init__(self, promotion_id, subject_id, replay_run_id,
                 reviewer_id, verdict, reason, gated_review_record_id,
                 **extra):
        _reject_extra(extra, "StandardPromotionRecord")
        if verdict not in ("promote", "refuse"):
            _fail("verdict outside closed set", field="verdict")
        self.promotion_id = promotion_id
        self.subject_id = subject_id
        self.replay_run_id = replay_run_id
        self.reviewer_id = reviewer_id
        self.verdict = verdict
        self.reason = reason
        self.gated_review_record_id = gated_review_record_id


class SupersessionRecord:
    def __init__(self, target_entry_id, target_record_id, corrected_record,
                 **extra):
        _reject_extra(extra, "SupersessionRecord")
        self.target_entry_id = target_entry_id
        self.target_record_id = target_record_id
        self.corrected_record = corrected_record


class RetirementRecord:
    def __init__(self, target_kind, target_id, **extra):
        _reject_extra(extra, "RetirementRecord")
        if target_kind not in ("standard", "set"):
            _fail("retirement target kind outside closed set",
                  field="target_kind")
        self.target_kind = target_kind
        self.target_id = target_id


class CensusRecord:
    def __init__(self, census_id, entry_count, head_hash, position, **extra):
        _reject_extra(extra, "CensusRecord")
        self.census_id = census_id
        self.entry_count = entry_count
        self.head_hash = head_hash
        self.position = position


class FreezeRecord:
    def __init__(self, freeze_record_id, domain_name, curator_name,
                 case_ids, set_id, set_content_hash, position, **extra):
        _reject_extra(extra, "FreezeRecord")
        self.freeze_record_id = freeze_record_id
        self.domain_name = domain_name
        self.curator_name = curator_name
        self.case_ids = list(case_ids)
        self.set_id = set_id
        self.set_content_hash = set_content_hash
        self.position = position


class GatedReviewRecord:
    def __init__(self, review_record_id, draft_standard_id, replay_run_id,
                 reviewer_id, evidence_summary, position, **extra):
        _reject_extra(extra, "GatedReviewRecord")
        self.review_record_id = review_record_id
        self.draft_standard_id = draft_standard_id
        self.replay_run_id = replay_run_id
        self.reviewer_id = reviewer_id
        self.evidence_summary = evidence_summary
        self.position = position


class SystemNoticeRecord:
    def __init__(self, notice_id, fault_description, position,
                 affected_start, affected_end, **extra):
        _reject_extra(extra, "SystemNoticeRecord")
        self.notice_id = notice_id
        self.fault_description = fault_description
        self.position = position
        self.affected_start = affected_start
        self.affected_end = affected_end


class VerificationResult:
    def __init__(self, result_id, level, range_start, range_end, outcome,
                 first_failing_entry_id, census_id,
                 verified_prefix_count=None, **extra):
        _reject_extra(extra, "VerificationResult")
        if level not in ("entry", "range", "full"):
            _fail("verification level outside closed set", field="level")
        if outcome not in ("pass", "fail", "unverified"):
            _fail("verification outcome outside closed set", field="outcome")
        self.result_id = result_id
        self.level = level
        self.range_start = range_start
        self.range_end = range_end
        self.outcome = outcome
        self.first_failing_entry_id = first_failing_entry_id
        self.census_id = census_id
        self.verified_prefix_count = verified_prefix_count


class ConformanceResult:
    def __init__(self, result_id, record_id, verdict, supporting_case_ids,
                 standards_empty, position, **extra):
        _reject_extra(extra, "ConformanceResult")
        if verdict not in ("agree", "conflict", "novel"):
            _fail("conformance verdict outside closed set", field="verdict")
        self.result_id = result_id
        self.record_id = record_id
        self.verdict = verdict
        self.supporting_case_ids = list(supporting_case_ids)
        self.standards_empty = standards_empty
        self.position = position


class SurfaceReport:
    def __init__(self, report_id, position, range_start, range_end,
                 covered_count, uncovered_count, denominator,
                 uncovered_proposal_ids, version_break_annotations,
                 **extra):
        _reject_extra(extra, "SurfaceReport")
        self.report_id = report_id
        self.position = position
        self.range_start = range_start
        self.range_end = range_end
        self.covered_count = covered_count
        self.uncovered_count = uncovered_count
        self.denominator = denominator
        self.uncovered_proposal_ids = list(uncovered_proposal_ids)
        self.version_break_annotations = list(version_break_annotations)


class ExportBundle:
    def __init__(self, bundle_id, range_start, range_end, entry_count,
                 head_hash, format_version, manifest_hash, bundle_hash,
                 text=None, **extra):
        _reject_extra(extra, "ExportBundle")
        self.bundle_id = bundle_id
        self.range_start = range_start
        self.range_end = range_end
        self.entry_count = entry_count
        self.head_hash = head_hash
        self.format_version = format_version
        self.manifest_hash = manifest_hash
        self.bundle_hash = bundle_hash
        self.text = text
