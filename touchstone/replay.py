"""Replay and scoring, plan sections 2.4 and 7, Slice 7.

Scoring is the deterministic rule of decision D8-4, applied in
order, the first failing step fixing the result: step 1, a
candidate that raises, reaches the timeout bound, or produces no
output scores error; step 2, a raw return not convertible into
the CandidateOutput form scores error and is never scored as a
mismatch; step 3, a kind differing from the expected kind scores
mismatch; step 4, for edit and merge, a resulting text differing
from the expected text scores mismatch, by exact equality of the
canonical encoding with Unicode NFC normalisation the only
normalisation applied; step 5, for merge, merged from ids
compared as a set, or the surviving record id, differing scores
mismatch; step 6, otherwise the result is match. Summary counts
state matches, mismatches and errors as three separate counts,
with the denominator stated as cases scored out of cases in the
set, and an error is never counted as a match. Baseline
comparison is produced only between runs on the identical set
hash. The positive path, a replay run over a real frozen set,
waits on R-4, the seed domain and its named curator, NOT DECIDED
under N-016; the runs scored here are over set values supplied
directly as inputs.
"""
import unicodedata
from concurrent import futures
from typing import Any, Callable, Optional, Tuple

from touchstone import canonical
from touchstone.shapes import CandidateOutput, CandidateRef, ReplayRun

KINDS = ("accept", "edit", "merge", "reject")
DEFAULT_TIMEOUT_PER_CASE = 30


class CaseResult:
    """One per case result row of a ReplayRun."""

    def __init__(self, case_id, result, reason=None):
        self.case_id = case_id
        self.result = result
        self.reason = reason


class BaselineComparison:
    """A baseline comparison between two runs, valid only where
    both runs name the identical set hash."""

    def __init__(self, valid, set_hash):
        self.valid = valid
        self.set_hash = set_hash


def _convert(raw):
    """Convert a raw candidate return to the CandidateOutput
    form, or return None where it is not convertible, per step 2
    of the scoring rule. Conversion here is scoring work, not
    shape construction, and a return against the form is graded
    error by the caller, never refused at construction."""
    if isinstance(raw, CandidateOutput):
        return (raw.kind, raw.resulting_text,
                raw.merged_from_record_ids, raw.surviving_record_id)
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")
    text = raw.get("resulting_text")
    merged = raw.get("merged_from_record_ids")
    surviving = raw.get("surviving_record_id")
    if kind not in KINDS:
        return None
    if kind in ("edit", "merge"):
        if not isinstance(text, str):
            return None
    elif text is not None:
        return None
    if kind == "merge":
        if not isinstance(merged, (list, tuple)) or surviving is None:
            return None
        merged = list(merged)
    elif merged is not None or surviving is not None:
        return None
    return (kind, text, merged, surviving)


def _text_equal(left, right):
    if left is None or right is None:
        return left is right
    return unicodedata.normalize("NFC", left) == \
        unicodedata.normalize("NFC", right)


def score_case(case, raw_return):
    """Score one raw candidate return against one case, under
    steps 2 to 6 of the rule at section 2.4. Step 1 outcomes
    (raise, timeout, no output) reach this function as a raw
    return of None for no output, or are graded by run_replay
    from the runner boundary result for a raise or a timeout."""
    if raw_return is None:
        return CaseResult(case.case_id, "error", "no output")
    converted = _convert(raw_return)
    if converted is None:
        return CaseResult(case.case_id, "error",
                          "raw return is not convertible to the "
                          "candidate output form")
    kind, text, merged, surviving = converted
    if kind != case.expected_kind:
        return CaseResult(case.case_id, "mismatch")
    if kind in ("edit", "merge"):
        if not _text_equal(text, case.expected_resulting_text):
            return CaseResult(case.case_id, "mismatch")
    if kind == "merge":
        expected_merged = case.expected_merged_from_ids or []
        if set(merged or []) != set(expected_merged):
            return CaseResult(case.case_id, "mismatch")
        if surviving != case.expected_surviving_record_id:
            return CaseResult(case.case_id, "mismatch")
    return CaseResult(case.case_id, "match")


def candidate_label(candidate):
    """The recorded name of a candidate on a run: its locator
    for a CandidateRef, or the module and function name of a
    callable, in the same locator form."""
    if isinstance(candidate, CandidateRef):
        return candidate.locator
    module = getattr(candidate, "__module__", None)
    name = getattr(candidate, "__name__", None)
    if module and name:
        return "%s:%s" % (module, name)
    return str(candidate)


def _local_run_case(candidate: Callable[[Any], Any], case: Any,
                    timeout_per_case: float) -> Tuple[Any, Optional[str]]:
    """Fallback case runner for direct module calls.

    The service dispatch home injects the runner boundary
    run_case (Service.replay binds touchstone.runner.run_case);
    this local form stands only for calls made directly on this
    module, and it carries the same contract: (raw, None) on a
    return, (None, reason) on a raise or a timeout.
    """
    executor = futures.ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(candidate, case)
        try:
            raw = future.result(timeout=timeout_per_case)
        except futures.TimeoutError:
            return (None, "timeout")
        except Exception as exc:  # noqa: BLE001, mirrors runner.run_case, build-03 seam
            return (None, "candidate raised: %s" % (exc,))
        return (raw, None)
    finally:
        executor.shutdown(wait=False)


def run_replay(candidate, eval_set, cases,
               timeout_per_case=DEFAULT_TIMEOUT_PER_CASE,
               run_case=None, resolve_locator=None,
               case_inputs=None):
    """Run one candidate over one set value and record the run.

    The candidate is resolved and run only through the runner
    boundary, which holds no registry write path, and a candidate
    failure is contained per case at that boundary as a per case
    result of error, never as an operation failure of the run.
    The runner boundary callables reach this module only as the
    run_case and resolve_locator arguments, bound by the service
    layer dispatch home (Service.replay); this module holds no
    runner import of its own. Where the service layer supplies
    case_inputs, a mapping of case id to the case input value it
    built for that case in the plan line 131 form (the facts
    layer and the standards layer of the source record, with
    the inference layer withheld), the runner boundary receives
    that built value for the case instead of the EvalCase, so
    the candidate never receives the EvalCase expected outcome
    snapshot. Direct calls supply no case_inputs and the runner
    callable receives the case value as it stands.
    """
    label = candidate_label(candidate)
    if run_case is None:
        run_case = _local_run_case
    if isinstance(candidate, CandidateRef):
        resolved = (resolve_locator(candidate.locator)
                    if resolve_locator is not None else None)
    elif callable(candidate):
        resolved = candidate
    else:
        resolved = None
    rows = []
    for case in cases:
        if resolved is None:
            rows.append(CaseResult(
                case.case_id, "error",
                "candidate does not resolve inside the runner "
                "boundary"))
            continue
        case_value = case
        if case_inputs is not None:
            case_value = case_inputs.get(case.case_id, case)
        raw, error_reason = run_case(
            resolved, case_value, timeout_per_case)
        if error_reason is not None:
            rows.append(CaseResult(case.case_id, "error",
                                   error_reason))
            continue
        rows.append(score_case(case, raw))
    run_id = "run-%s" % canonical.hash_value(
        [eval_set.content_hash, label,
         [case.case_id for case in cases]])[:16]
    run = ReplayRun(
        run_id=run_id, candidate=label, set_id=eval_set.set_id,
        set_hash=eval_set.content_hash, results=rows,
        timeout_per_case=timeout_per_case)
    run.match_count = sum(1 for row in rows if row.result == "match")
    run.mismatch_count = sum(
        1 for row in rows if row.result == "mismatch")
    run.error_count = sum(1 for row in rows if row.result == "error")
    run.cases_scored = len(rows)
    run.cases_in_set = len(cases)
    return run


def compare_baselines(run_a, run_b):
    """A baseline comparison between two runs, produced only
    where both runs name the identical set hash; where the
    hashes differ the comparison is marked invalid."""
    if run_a.set_hash == run_b.set_hash:
        return BaselineComparison(True, run_a.set_hash)
    return BaselineComparison(False, None)
