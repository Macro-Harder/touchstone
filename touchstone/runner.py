"""Runner boundary, plan sections 3.2 and 4, Slice 7.

The runner is the candidate boundary: the candidate sits on one
side, the registry and the set on the other. This module holds no
registry reference and no registry write path, and a candidate
failure is contained per case at this boundary and returned as a
per case error outcome, never raised as an operation failure.

A candidate is resolved only inside this boundary, from its
locator in module path, colon, function name form. The mechanism
is the plan section 3.2 form. Each case runs in a fresh
subprocess spawned for that case alone. The subprocess working
directory is an empty temporary directory created for that case
and removed with its contents when the case ends, so a
candidate write made relative to its working directory lands in
that directory and survives into no later case. The subprocess
receives an environment cleared by this runner: no variable is
inherited from the runner host, and the only variable present
is the module search path this runner itself sets for that
case, which carries code locations only and no registry, store,
host, or credential data. The subprocess runs in its own
process group, and at the per case timeout bound the runner
ends the whole group, so a timed out candidate stops executing
instead of continuing beside the registry.

The value the candidate receives is the case input value the
service layer built for the case, in the plan line 131 form:
the facts layer and the standards layer of the source record,
as recorded, and nothing else. The inference layer is withheld
and the EvalCase expected outcome snapshot is never handed to
the candidate. Where this boundary is handed a record value
directly it takes the same two layers from it; where it is
handed an EvalCase value directly it passes only the case id
and the source record id, and no expected outcome field.
"""
import importlib
import json
from typing import Any, Optional, Tuple
import os
import signal
import subprocess
import sys
import tempfile


def resolve_locator(locator: Any) -> Any:
    """Resolve a CandidateRef locator to a callable, or None."""
    if not isinstance(locator, str) or ":" not in locator:
        return None
    module_name, _, function_name = locator.partition(":")
    if not module_name or not function_name:
        return None
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        return None
    candidate = getattr(module, function_name, None)
    if not callable(candidate):
        return None
    return candidate


def _locator_for(candidate: Any) -> Optional[str]:
    """The locator naming a candidate callable, or None where
    the callable carries no module level name a subprocess can
    resolve."""
    locator = getattr(candidate, "locator", None)
    if isinstance(locator, str):
        return locator
    if isinstance(candidate, str):
        return candidate
    module_name = getattr(candidate, "__module__", None)
    qualname = getattr(candidate, "__qualname__", None)
    if module_name and qualname and "." not in qualname \
            and "<" not in qualname:
        return "%s:%s" % (module_name, qualname)
    return None


def _plain_fact(fact: Any) -> Any:
    if isinstance(fact, dict):
        return fact
    value = getattr(fact, "value", None)
    return {"name": getattr(fact, "name", None),
            "value": {"tag": getattr(value, "tag", None),
                      "value": getattr(value, "value", None)}}


def _case_input_value(case: Any) -> Any:
    """The value a candidate may receive for one case, in the
    plan line 131 form described in the module docstring."""
    if isinstance(case, dict):
        if "facts" in case or "standards" in case:
            return {"facts": case.get("facts") or [],
                    "standards": [list(pair) if isinstance(
                        pair, (list, tuple)) else pair
                        for pair in case.get("standards") or []]}
        return case
    facts = getattr(case, "facts", None)
    standards = getattr(case, "standards", None)
    if facts is not None or standards is not None:
        return {"facts": [_plain_fact(fact) for fact in facts or []],
                "standards": [list(pair) if isinstance(
                    pair, (list, tuple)) else pair
                    for pair in standards or []]}
    if hasattr(case, "expected_kind"):
        return {"case_id": getattr(case, "case_id", None),
                "source_record_id": getattr(
                    case, "source_record_id", None)}
    return case


def _raw_to_json(raw: Any) -> Any:
    """The JSON form of one raw candidate return. A value of the
    CandidateOutput form becomes a dict of its fields; a dict
    passes as it stands; any other JSON value passes as it
    stands; a value JSON cannot carry becomes a marked dict the
    scoring layer grades as not convertible."""
    if raw is None or isinstance(raw, (dict, list, str, int,
                                       float, bool)):
        return raw
    fields = getattr(raw, "__dict__", None)
    if isinstance(fields, dict) and "kind" in fields:
        return dict(fields)
    try:
        json.dumps(raw)
    except (TypeError, ValueError):
        return {"unserializable_return": repr(raw)}
    return raw


def _subprocess_main() -> int:
    """The subprocess entry point, run as python -m
    touchstone.runner. It reads one case payload as JSON from
    standard input, resolves the candidate from its locator
    inside this process, calls it with the case input value,
    and writes the raw return as JSON to standard output. A
    candidate that raises leaves this process with a nonzero
    exit and the exception text on standard error, which the
    runner reads as the candidate failure reason."""
    payload = json.loads(sys.stdin.read())
    candidate = resolve_locator(payload["locator"])
    if candidate is None:
        sys.stderr.write(
            "candidate does not resolve inside the runner "
            "boundary\n")
        return 3
    raw = candidate(payload["case_input"])
    sys.stdout.write(json.dumps(
        {"raw": _raw_to_json(raw)}))
    return 0


def run_case(candidate: Any, case: Any, timeout_per_case: Any) -> Tuple[Any, Optional[str]]:
    """Run one case at this boundary.

    Returns (raw_return, error_reason). On a candidate failure
    or a timeout, raw_return is None and error_reason states
    the failure. On a return, error_reason is None and
    raw_return is the value exactly as the candidate returned
    it, in its JSON carried form, including a returned None,
    which the scoring layer grades as no output.
    """
    locator = _locator_for(candidate)
    if locator is None or resolve_locator(locator) is None:
        return (None, "candidate does not resolve inside the "
                      "runner boundary")
    payload = {"locator": locator,
               "case_input": _case_input_value(case)}
    search_path = os.pathsep.join(
        os.path.abspath(entry) if entry else os.getcwd()
        for entry in sys.path)
    env = {"PYTHONPATH": search_path}
    with tempfile.TemporaryDirectory(
            prefix="touchstone-case-") as case_dir:
        proc = subprocess.Popen(
            [sys.executable, "-m", "touchstone.runner"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, cwd=case_dir, env=env,
            start_new_session=True, text=True)
        try:
            out, err = proc.communicate(
                json.dumps(payload), timeout=timeout_per_case)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            proc.wait()
            return (None, "timeout")
    if proc.returncode != 0:
        lines = [line for line in err.splitlines() if line.strip()]
        reason = lines[-1] if lines else "candidate failed"
        return (None, "candidate raised: %s" % (reason,))
    try:
        data = json.loads(out)
    except ValueError:
        return (None, "candidate produced no readable output")
    return (data.get("raw"), None)


if __name__ == "__main__":
    sys.exit(_subprocess_main())
