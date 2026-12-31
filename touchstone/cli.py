"""Command line interface, plan section 4 Slice 9 and section 9.

One command, touchstone, with one subcommand per operation, the
operation name in lower case words separated by a hyphen:
capture, disposition, supersede, freeze, replay, engine,
conformance, promote, verify, census, export, report, retire.
Each function here is a thin caller of the service layer: it
takes the operation payload as a JSON value dict, calls the one
service operation of its name, and returns the result as a JSON
value dict, adding no behaviour of its own. The service this
surface calls is the module service below. The service is
constructed over a registry path where one is named, by the
--registry option of the touchstone command or by the
TOUCHSTONE_HOME setting the README names, so a workflow
carried across command line invocations persists against the
same registry file; where no path is named, one in memory
registry is held by this surface for the life of the process.
"""
import json
import os
import sys
from typing import Any

from touchstone.shapes import OperationError
from touchstone.service import (
    Service,
    candidate_ref_value,
    case_value,
    plain_form,
    record_value,
    set_value,
    standard_value,
)

MAX_INPUT_BYTES = 1000000


def _refusal(code: Any, message: Any, field: Any = None,
             position: Any = None) -> Any:
    """The section 3.6 refusal value for a fault this surface
    detects itself, in the returned OperationError form: the
    code, the message, the field where the refusal names one,
    and the position where the operation has one."""
    return {"error": {"code": code, "message": message,
                      "field": field, "position": position}}


def _payload_fault(payload: Any, required: Any = ()) -> Any:
    """The refusal value for a payload form fault, or None
    where the payload is a JSON object carrying every field
    named in required. A payload that is not a JSON object
    does not parse into the payload form the operations take;
    a payload missing a required field is refused with code
    validation naming that field, in the form the section 7
    unstated argument refusals take."""
    if not isinstance(payload, dict):
        return _refusal("parse",
                        "payload is not a JSON object",
                        field="payload")
    for name in required:
        if name not in payload:
            return _refusal("validation",
                            "missing field %s" % name,
                            field=name)
    return None


def _builder_fault(exc: Any, field: Any) -> Any:
    """The refusal value for a payload value builder fault.
    A raised OperationError stands in its own returned form;
    a missing key names that key as the field; any other form
    fault names the payload field whose value does not build
    into the form the operation requires."""
    if isinstance(exc, OperationError):
        return _refusal(exc.code, exc.message, exc.field,
                        exc.position)
    if isinstance(exc, KeyError) and exc.args:
        name = str(exc.args[0])
        return _refusal("validation",
                        "missing field %s" % name, field=name)
    return _refusal("validation",
                    "payload field %s is not in the form the "
                    "operation requires" % field, field=field)


def _parse_payload(raw: Any, source: Any) -> Any:
    """Parse one payload document read from source, the word
    stdin or file. Returns the payload dict and None, or None
    and the section 3.6 refusal value for a document that does
    not parse as JSON or does not parse into a JSON object."""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return None, _refusal(
            "parse", "payload does not parse as JSON",
            field=source)
    if not isinstance(value, dict):
        return None, _refusal(
            "parse", "payload is not a JSON object",
            field=source)
    return value, None

DEFINITIONS = (
    "A candidate is a changed agent, prompt, or procedure, "
    "named with its version, put forward for replay scoring "
    "and possible promotion. An eval means one test case with "
    "an expected outcome, run against a candidate, with the "
    "result recorded. A substrate is the underlying layer "
    "other work sits on and draws from, and Touchstone is the "
    "layer that holds the decision standards and the eval "
    "cases that AgenC work is checked against. A domain is a "
    "named area of operational decisions under one named "
    "curator."
)

LIMITS = (
    "Freeze is unavailable in a domain with no named curator, "
    "and at v1 opening every domain is in that state. A "
    "promotion attempt is recorded with verdict refuse while "
    "the gate pass conditions stand carried."
)

OPERATIONS = (
    "capture", "disposition", "supersede", "freeze", "replay",
    "engine", "conformance", "promote", "verify", "census",
    "export", "report", "retire",
)

def _registry_path_from_home():
    """The registry file path the TOUCHSTONE_HOME setting
    names, or None where the setting is not present. The
    setting names the Touchstone home directory, and the
    registry file stands inside it under the name the README
    install steps use."""
    home = os.environ.get("TOUCHSTONE_HOME")
    if not home:
        return None
    return os.path.join(home, "registry.txt")


def _make_service(registry_path=None):
    """Construct the module service over a registry path. With
    no path named, the TOUCHSTONE_HOME setting path is used
    where the setting is present, and an in memory service
    stands where neither is present."""
    if registry_path is None:
        registry_path = _registry_path_from_home()
    return Service(registry_path=registry_path)


_service = _make_service()


def configure_service(registry_path=None):
    """Rebind the module service over a registry path, in the
    form the touchstone command uses when a registry option is
    named. Returns the new module service."""
    global _service
    _service = _make_service(registry_path)
    return _service


def capture(payload):
    fault = _payload_fault(payload, ("record",))
    if fault is not None:
        return fault
    return plain_form(_service.capture(payload["record"]))


def disposition(payload):
    fault = _payload_fault(payload, ("record_id",))
    if fault is not None:
        return fault
    kwargs = {}
    for name in ("resulting_text", "merged_from_ids",
                 "merged_from_record_ids"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    return plain_form(_service.disposition(
        payload["record_id"], kind=payload.get("kind"),
        operator_id=payload.get("operator_id"),
        reason=payload.get("reason"), **kwargs))


def supersede(payload):
    fault = _payload_fault(payload, ("record_id", "record"))
    if fault is not None:
        return fault
    return plain_form(_service.supersede(
        payload["record_id"], payload["record"]))


def freeze(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    return plain_form(_service.freeze(
        domain_name=payload.get("domain_name"),
        curator_name=payload.get("curator_name"),
        case_ids=payload.get("case_ids"),
        domain_record=payload.get("domain_record")))


def replay(payload):
    fault = _payload_fault(payload, ("candidate", "set", "cases"))
    if fault is not None:
        return fault
    try:
        candidate = candidate_ref_value(payload["candidate"])
    except (OperationError, KeyError, TypeError,
            AttributeError) as exc:
        return _builder_fault(exc, "candidate")
    try:
        frozen_set = set_value(payload["set"])
    except (OperationError, KeyError, TypeError,
            AttributeError) as exc:
        return _builder_fault(exc, "set")
    try:
        cases = [case_value(item) for item in payload["cases"]]
    except (OperationError, KeyError, TypeError,
            AttributeError) as exc:
        return _builder_fault(exc, "cases")
    return plain_form(_service.replay(candidate, frozen_set, cases))


def engine(payload):
    fault = _payload_fault(payload, ("record",))
    if fault is not None:
        return fault
    try:
        record = record_value(payload["record"])
    except (OperationError, KeyError, TypeError,
            AttributeError) as exc:
        return _builder_fault(exc, "record")
    try:
        standards = [standard_value(item)
                     for item in payload.get("standards") or []]
    except (OperationError, KeyError, TypeError,
            AttributeError) as exc:
        return _builder_fault(exc, "standards")
    return plain_form(_service.engine(record, standards))


def conformance(payload):
    """Conformance, a thin caller of the pinned service form.

    This surface enrols no standard and captures no record as a
    side effect. The record id is taken from the payload record
    where the payload carries one, and the position is the
    payload position where one is stated, otherwise the standing
    position of this surface service, its last entry position,
    or 0 where its registry stands empty. A payload naming a
    record that does not stand captured on this service returns
    the section 7 unknown record refusal from the service, in
    the same returned OperationError form the library surface
    returns.
    """
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    if "record_id" not in payload and "record" not in payload:
        return _refusal("validation", "missing field record_id",
                        field="record_id")
    if "record_id" in payload:
        record_id = payload["record_id"]
    else:
        record = payload["record"]
        if not isinstance(record, dict):
            return _refusal(
                "parse",
                "payload field record is not a JSON object",
                field="record")
        if "record_id" not in record:
            return _refusal("validation",
                            "missing field record_id",
                            field="record_id")
        record_id = record["record_id"]
    try:
        standards = [standard_value(item)
                     for item in payload.get("standards") or []]
    except (OperationError, KeyError, TypeError,
            AttributeError) as exc:
        return _builder_fault(exc, "standards")
    position = payload.get("position")
    if position is None:
        entries = _service.list_entries()
        position = entries[-1].position if entries else 0
    return plain_form(_service.conformance(
        record_id, standards, position))


def promote(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    return plain_form(_service.promote(
        payload.get("subject"),
        candidate_id=payload.get("candidate_id"),
        standard_id=payload.get("standard_id"),
        replay_run_id=payload.get("replay_run_id"),
        review_record_id=payload.get("review_record_id"),
        reviewer_id=payload.get("reviewer_id")))


def verify(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    kwargs = {}
    for name in ("range_start", "range_end"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    return plain_form(_service.verify(
        level=payload.get("level", "full"), **kwargs))


def census(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    return plain_form(_service.census())


def export(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    kwargs = {}
    for name in ("range_start", "range_end"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    return plain_form(_service.export(**kwargs))


def report(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    if payload.get("standards"):
        try:
            standards = [standard_value(item)
                         for item in payload["standards"]]
        except (OperationError, KeyError, TypeError,
                AttributeError) as exc:
            return _builder_fault(exc, "standards")
        return plain_form(_service.report(standards=standards))
    return plain_form(_service.report())


def retire(payload):
    fault = _payload_fault(payload)
    if fault is not None:
        return fault
    kwargs = {}
    for name in ("target_id", "standard_id", "set_id",
                 "curator_name", "domain_record"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    if payload.get("set_value") is not None:
        try:
            kwargs["set_value"] = set_value(payload["set_value"])
        except (OperationError, KeyError, TypeError,
                AttributeError) as exc:
            return _builder_fault(exc, "set_value")
    return plain_form(_service.retire(
        target_kind=payload.get("target_kind"), **kwargs))


_OPERATION_HELP = {
    "capture": "capture: read one record input, a JSON document "
               "in the shared record input form, from a named "
               "file or from standard input, and append it to "
               "the registry. A claimed standard id or version "
               "that does not resolve is refused, with the id "
               "named in the error text.",
    "disposition": "disposition: record one of the four "
                   "dispositions for a captured record. Accept "
                   "takes the proposal as it stands; edit takes "
                   "it with a corrected decision text; merge "
                   "combines it with other records into one "
                   "surviving record, with its text; reject "
                   "turns it down. Each disposition makes a "
                   "draft case from its record, and what happens "
                   "next for each one is that the case waits in "
                   "draft state for a freeze. A second "
                   "disposition on one record is refused and "
                   "the refusal is recorded.",
    "supersede": "supersede: correct a captured record by "
                 "supersession. The original entry is unchanged "
                 "and the corrected record governs later reads.",
    "freeze": "freeze: freeze draft cases as one set, as a "
              "member of a set only, by a curator freeze "
              "action. A case is in draft state from its "
              "disposition until a freeze names it. Freeze is "
              "unavailable in a domain with no named curator, "
              "and at v1 opening every domain is in that state, "
              "so a freeze attempt names that limit and creates "
              "nothing.",
    "replay": "replay: run a candidate over a frozen set and "
              "report the run case by case, with summary counts "
              "of matches, mismatches and errors and the "
              "denominator shown as cases scored out of cases "
              "in the set.",
    "engine": "engine: run the standards engine over one "
              "record against the promoted standards given, "
              "returning the outcome of each standard whose "
              "conditions all hold.",
    "conformance": "conformance: check one captured record "
                   "against the promoted standards at a stated "
                   "registry position and record the verdict, "
                   "one of agree, conflict or novel. The check "
                   "records a verdict only and blocks nothing.",
    "promote": "promote: record one promotion attempt, for a "
               "candidate or for a draft standard, at the "
               "promotion gate. The gate outcome in v1 is that "
               "every attempt is recorded with verdict refuse "
               "while the gate pass conditions stand carried, "
               "and a refusal is a record, not a failure of the "
               "candidate or the draft.",
    "verify": "verify: verify the registry at a named level, "
              "entry, range or full, and report the graded "
              "result, naming the level checked, what passed "
              "at that level, and the first failing entry "
              "where one fails, so a reader can tell what was "
              "checked and what was not from the result alone.",
    "census": "census: read back the latest census of the "
              "registry, the entry count and head recorded "
              "before the census entry itself.",
    "export": "export: write a TEF-1 bundle for a stated "
              "registry range and record a census at the "
              "export. A reader with the bundle can verify "
              "every hash without the live registry.",
    "report": "report: read the decision surface report, "
              "stating its covered count, its uncovered count "
              "and its denominator on its face, with the list "
              "of uncovered proposals and the version break "
              "annotations for its range.",
    "retire": "retire: retire a standard or a set. A retired "
              "standard takes no part in conformance. A set "
              "retirement is a curator act, unavailable in a "
              "domain with no named curator, and a retired set "
              "keeps its contents, its hash and its case "
              "membership unchanged.",
}


def help_text(subcommand=None):
    """The help text of the whole command, or of one
    subcommand where one is named. This is the artefact a user
    reads for the command line surfaces at plan section 9."""
    head = DEFINITIONS + "\n\n" + LIMITS + "\n\n"
    if subcommand is None:
        lines = ["Usage: touchstone [--registry <registry file>] <operation> [payload]",
                 "",
                 "One subcommand per operation:"]
        for name in OPERATIONS:
            lines.append("  %s - %s"
                         % (name, _OPERATION_HELP[name]))
        return head + "\n".join(lines) + "\n"
    if subcommand in _OPERATION_HELP:
        return head + _OPERATION_HELP[subcommand] + "\n"
    return head + "No operation of that name. " \
        "Run touchstone with no subcommand for the list.\n"


def prompt_texts():
    """The prompt texts of the command line surface, as a
    mapping of prompt name to text."""
    return {
        "definitions": DEFINITIONS,
        "limits": LIMITS,
        "capture": "Record input: enter the record as a JSON "
                   "document in the shared record input form.",
        "disposition": "Disposition: name one of accept, edit, "
                       "merge or reject, with the resulting "
                       "decision text where the kind is edit or "
                       "merge.",
        "freeze": "Freeze: name the domain, the curator name "
                  "presented, and the draft case ids to freeze "
                  "as one set.",
        "replay": "Replay: name the candidate reference, the "
                  "set and its cases.",
        "promote": "Promotion: name the subject, its replay run "
                   "and the reviewer presented id.",
    }


def error_texts():
    """The error texts of the command line surface, as a
    mapping of error name to text."""
    return {
        "definitions": DEFINITIONS,
        "freeze": "Freeze is unavailable in a domain with no "
                  "named curator: the attempt creates no "
                  "freeze record, no set and no case state "
                  "change.",
        "capture": "Capture refused: a claimed standard id or "
                   "version does not resolve, or a facts entry "
                   "is unlabelled, or the record does not parse; "
                   "the error names the field and no entry is "
                   "appended.",
        "disposition": "Disposition refused: a second "
                       "disposition on one record is refused "
                       "and the refusal is recorded.",
        "promote": "Promotion recorded: the attempt is recorded "
                   "with verdict refuse while the gate pass "
                   "conditions stand carried.",
        "general": "A refusal is returned in the one operation "
                   "error form: a code, a message, the field "
                   "named where the refusal names one, and the "
                   "registry position where the operation has "
                   "one.",
    }


_DISPATCH = {
    "capture": capture,
    "disposition": disposition,
    "supersede": supersede,
    "freeze": freeze,
    "replay": replay,
    "engine": engine,
    "conformance": conformance,
    "promote": promote,
    "verify": verify,
    "census": census,
    "export": export,
    "report": report,
    "retire": retire,
}


def main(argv=None):
    """The touchstone command: one subcommand per operation,
    taking its payload as a JSON document from a named file or
    from standard input, and writing the result as JSON."""
    args = list(sys.argv[1:] if argv is None else argv)
    registry_path = None
    cleaned = []
    index = 0
    while index < len(args):
        item = args[index]
        if item == "--registry" and index + 1 < len(args):
            registry_path = args[index + 1]
            index += 2
        elif item.startswith("--registry="):
            registry_path = item.partition("=")[2]
            index += 1
        else:
            cleaned.append(item)
            index += 1
    args = cleaned
    home_path = _registry_path_from_home()
    if registry_path is not None:
        configure_service(registry_path)
    elif home_path is not None:
        configure_service()
    if not args or args[0] in ("--help", "-h", "help"):
        sys.stdout.write(help_text())
        return 0
    name = args[0]
    if name not in _DISPATCH:
        sys.stdout.write(help_text())
        return 2
    rest = args[1:]
    if rest and rest[0] in ("--help", "-h"):
        sys.stdout.write(help_text(name))
        return 0
    if rest:
        try:
            with open(rest[0], "rb") as handle:
                raw_bytes = handle.read(MAX_INPUT_BYTES + 1)
        except OSError as exc:
            sys.stdout.write(json.dumps(_refusal(
                "storage",
                "payload file cannot be read: %s" % exc,
                field="file"), indent=2, sort_keys=True) + "\n")
            return 0
        if len(raw_bytes) > MAX_INPUT_BYTES:
            sys.stdout.write(json.dumps(_refusal(
                "boundary",
                "file input exceeds the stated bound of "
                "%d bytes" % MAX_INPUT_BYTES,
                field="file"), indent=2, sort_keys=True) + "\n")
            return 0
        try:
            raw = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            sys.stdout.write(json.dumps(_refusal(
                "parse",
                "payload file does not decode as UTF-8",
                field="file"), indent=2, sort_keys=True) + "\n")
            return 0
        payload, fault = _parse_payload(raw, "file")
        if fault is not None:
            sys.stdout.write(json.dumps(
                fault, indent=2, sort_keys=True) + "\n")
            return 0
    elif sys.stdin.isatty():
        payload = {}
    else:
        try:
            raw = sys.stdin.read(MAX_INPUT_BYTES + 1)
        except UnicodeDecodeError:
            sys.stdout.write(json.dumps(_refusal(
                "parse",
                "standard input does not decode as UTF-8",
                field="stdin"), indent=2, sort_keys=True) + "\n")
            return 0
        if len(raw.encode("utf-8")) > MAX_INPUT_BYTES:
            problem = OperationError(
                code="boundary",
                message="standard input exceeds the stated "
                        "bound of %d bytes" % MAX_INPUT_BYTES,
                field="stdin")
            sys.stdout.write(json.dumps(
                plain_form(problem), indent=2,
                sort_keys=True) + "\n")
            return 0
        if raw.strip():
            payload, fault = _parse_payload(raw, "stdin")
            if fault is not None:
                sys.stdout.write(json.dumps(
                    fault, indent=2, sort_keys=True) + "\n")
                return 0
        else:
            payload = {}
    effective_path = registry_path
    if effective_path is None:
        effective_path = home_path
    if effective_path is not None:
        parent = os.path.dirname(os.path.abspath(effective_path))
        if not os.path.isdir(parent):
            sys.stdout.write(json.dumps(_refusal(
                "storage",
                "registry directory does not exist for "
                "registry path %s" % effective_path,
                field="registry"), indent=2,
                sort_keys=True) + "\n")
            return 0
    try:
        result = _DISPATCH[name](payload)
    except OperationError as err:
        result = _refusal(err.code, err.message, err.field,
                          err.position)
    except KeyError as exc:
        result = _builder_fault(exc, name)
    except (TypeError, AttributeError) as exc:
        result = _refusal(
            "validation",
            "payload is not in the form the operation "
            "requires: %s" % exc)
    sys.stdout.write(json.dumps(result, indent=2,
                                sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
