"""Runner boundary, plan sections 3.2 and 4, Slice 7.

The runner is the candidate boundary: the candidate sits on one
side, the registry and the set on the other. This module holds no
registry reference and no registry write path, and a candidate
failure is contained per case at this boundary and returned as a
per case error outcome, never raised as an operation failure.

A candidate is a callable taking one case value and returning one
raw candidate return. A CandidateRef is resolved only inside this
boundary, from its locator in module path, colon, function name
form. Each case is run under the per case timeout bound the
caller states; a case that reaches the bound is cut off at this
boundary and graded error with the timeout as its reason.
Execution form in v1: the callable runs on a worker thread that
this boundary starts for that case alone and does not reuse, so
no result, and no exception, crosses from one case into the next.
"""
import importlib
from concurrent import futures


def resolve_locator(locator):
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


def run_case(candidate, case, timeout_per_case):
    """Run one case at this boundary.

    Returns (raw_return, error_reason). On a candidate failure or
    a timeout, raw_return is None and error_reason states the
    failure. On a return, error_reason is None and raw_return is
    the value exactly as the candidate returned it, including a
    returned None, which the scoring layer grades as no output.
    """
    executor = futures.ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(candidate, case)
        try:
            raw = future.result(timeout=timeout_per_case)
        except futures.TimeoutError:
            return (None, "timeout")
        except Exception as exc:
            return (None, "candidate raised: %s" % (exc,))
        return (raw, None)
    finally:
        executor.shutdown(wait=False)
