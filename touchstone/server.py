"""AgenC MCP server, plan section 4 Slice 9 and section 9.

One tool per operation, named touchstone_ followed by the
operation verb in snake case: touchstone_capture,
touchstone_disposition, touchstone_supersede, touchstone_freeze,
touchstone_replay, touchstone_engine, touchstone_conformance,
touchstone_promote, touchstone_verify, touchstone_census,
touchstone_export, touchstone_report, touchstone_retire. Each
tool is a thin caller of the service layer: it takes the
operation payload as a JSON value dict, calls the one service
operation of its name, and returns the result as a JSON value
dict, adding no behaviour of its own. This server is designed
against the service layer contract only; what kind of thing
AgenC is stands NOT DECIDED under N-016 at S6-C10, and this
surface decides no AgenC boundary. The service this surface
calls is the module service below, one registry held by this
surface for the life of the server process.
"""
import json
import sys

from touchstone.cli import DEFINITIONS, LIMITS
from touchstone.service import (
    Service,
    candidate_ref_value,
    case_value,
    plain_form,
    record_value,
    set_value,
    standard_value,
)
from touchstone.shapes import OperationError

_service = Service()


def _ensure_record(record, standards):
    """Present a payload record to the module service registry,
    in the same form the command line surface states: where the
    record is not in this surface registry, first record the
    draft standards the payload carries, then capture it."""
    existing = _service.read_record(record["record_id"])
    if not isinstance(existing, OperationError):
        return None
    for item in standards or []:
        try:
            _service.create_draft_standard(standard_value(item))
        except OperationError:
            continue
    captured = _service.capture(record)
    if isinstance(captured, OperationError):
        return captured
    return None


def touchstone_capture(payload):
    return plain_form(_service.capture(payload["record"]))


def touchstone_disposition(payload):
    kwargs = {}
    for name in ("resulting_text", "merged_from_ids",
                 "merged_from_record_ids"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    return plain_form(_service.disposition(
        payload["record_id"], kind=payload.get("kind"),
        operator_id=payload.get("operator_id"),
        reason=payload.get("reason"), **kwargs))


def touchstone_supersede(payload):
    return plain_form(_service.supersede(
        payload["record_id"], payload["record"]))


def touchstone_freeze(payload):
    return plain_form(_service.freeze(
        domain_name=payload.get("domain_name"),
        curator_name=payload.get("curator_name"),
        case_ids=payload.get("case_ids"),
        domain_record=payload.get("domain_record")))


def touchstone_replay(payload):
    return plain_form(_service.replay(
        candidate_ref_value(payload["candidate"]),
        set_value(payload["set"]),
        [case_value(item) for item in payload["cases"]]))


def touchstone_engine(payload):
    return plain_form(_service.engine(
        record_value(payload["record"]),
        [standard_value(item)
         for item in payload.get("standards") or []]))


def touchstone_conformance(payload):
    standards = payload.get("standards") or []
    if "record" in payload:
        problem = _ensure_record(payload["record"], standards)
        if problem is not None:
            return plain_form(problem)
        record_id = payload["record"]["record_id"]
    else:
        record_id = payload["record_id"]
    entries = _service.list_entries()
    position = payload.get("position")
    if position is None:
        position = entries[-1].position if entries else 0
    return plain_form(_service.conformance(
        record_id,
        [standard_value(item) for item in standards],
        position))


def touchstone_promote(payload):
    return plain_form(_service.promote(
        payload.get("subject"),
        candidate_id=payload.get("candidate_id"),
        standard_id=payload.get("standard_id"),
        replay_run_id=payload.get("replay_run_id"),
        review_record_id=payload.get("review_record_id"),
        reviewer_id=payload.get("reviewer_id")))


def touchstone_verify(payload):
    kwargs = {}
    for name in ("range_start", "range_end"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    return plain_form(_service.verify(
        level=payload.get("level", "full"), **kwargs))


def touchstone_census(payload):
    return plain_form(_service.census())


def touchstone_export(payload):
    kwargs = {}
    for name in ("range_start", "range_end"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    return plain_form(_service.export(**kwargs))


def touchstone_report(payload):
    if payload.get("standards"):
        return plain_form(_service.report(standards=[
            standard_value(item) for item in payload["standards"]]))
    return plain_form(_service.report())


def touchstone_retire(payload):
    kwargs = {}
    for name in ("target_id", "standard_id", "set_id",
                 "curator_name", "domain_record"):
        if payload.get(name) is not None:
            kwargs[name] = payload[name]
    if payload.get("set_value") is not None:
        kwargs["set_value"] = set_value(payload["set_value"])
    return plain_form(_service.retire(
        target_kind=payload.get("target_kind"), **kwargs))


TOOLS = {
    "touchstone_capture": touchstone_capture,
    "touchstone_disposition": touchstone_disposition,
    "touchstone_supersede": touchstone_supersede,
    "touchstone_freeze": touchstone_freeze,
    "touchstone_replay": touchstone_replay,
    "touchstone_engine": touchstone_engine,
    "touchstone_conformance": touchstone_conformance,
    "touchstone_promote": touchstone_promote,
    "touchstone_verify": touchstone_verify,
    "touchstone_census": touchstone_census,
    "touchstone_export": touchstone_export,
    "touchstone_report": touchstone_report,
    "touchstone_retire": touchstone_retire,
}

_TOOL_TEXT = {
    "touchstone_capture": "Capture one record input, a JSON "
                          "document in the shared record input "
                          "form, into the registry.",
    "touchstone_disposition": "Record one disposition, one of "
                              "accept, edit, merge or reject, "
                              "for a captured record; each "
                              "disposition makes a draft case "
                              "from its record.",
    "touchstone_supersede": "Correct a captured record by "
                            "supersession; the original entry "
                            "is unchanged.",
    "touchstone_freeze": "Freeze draft cases as one set, by a "
                         "curator freeze action. Freeze is "
                         "unavailable in a domain with no "
                         "named curator.",
    "touchstone_replay": "Run a candidate over a frozen set and "
                         "report the run case by case, with "
                         "summary counts and the denominator "
                         "shown.",
    "touchstone_engine": "Run the standards engine over one "
                         "record against the promoted standards "
                         "given.",
    "touchstone_conformance": "Check one captured record "
                              "against the promoted standards "
                              "at a stated registry position "
                              "and record the verdict, one of "
                              "agree, conflict or novel.",
    "touchstone_promote": "Record one promotion attempt at the "
                          "promotion gate; every attempt is "
                          "recorded with verdict refuse while "
                          "the gate pass conditions stand "
                          "carried.",
    "touchstone_verify": "Verify the registry at a named level "
                         "and report the graded result, naming "
                         "the level checked and the first "
                         "failing entry where one fails.",
    "touchstone_census": "Read back the latest census of the "
                         "registry.",
    "touchstone_export": "Write a TEF-1 bundle for a stated "
                         "registry range and record a census "
                         "at the export.",
    "touchstone_report": "Read the decision surface report, "
                         "with its covered count, uncovered "
                         "count, denominator and uncovered "
                         "proposal list.",
    "touchstone_retire": "Retire a standard or a set; a retired "
                         "set keeps its contents, its hash and "
                         "its case membership unchanged.",
}


def tool_descriptions():
    """The tool descriptions of this server, as a mapping of
    tool name to description text. This is the artefact a user
    reads for this surface at plan section 9. The first tool
    description carries the definitions at first use on this
    surface, and the limits sentence stands beside them: """
    descriptions = {}
    for name, text in _TOOL_TEXT.items():
        descriptions[name] = text
    descriptions["touchstone_capture"] = (
        DEFINITIONS + " " + LIMITS + " "
        + _TOOL_TEXT["touchstone_capture"])
    return descriptions


def _handle(message):
    method = message.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "touchstone",
                               "version": "1"}}
    if method == "tools/list":
        return {"tools": [
            {"name": name, "description": text,
             "inputSchema": {"type": "object"}}
            for name, text in tool_descriptions().items()]}
    if method == "tools/call":
        params = message.get("params") or {}
        tool = TOOLS.get(params.get("name"))
        if tool is None:
            return {"content": [{"type": "text", "text":
                                 "unknown tool"}], "isError": True}
        result = tool(params.get("arguments") or {})
        return {"content": [{"type": "text",
                             "text": json.dumps(result,
                                                sort_keys=True)}]}
    return None


def main():
    """Serve MCP requests as JSON-RPC messages, one per line,
    over standard input and standard output."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if "id" not in message:
            continue
        result = _handle(message)
        if result is None:
            response = {"jsonrpc": "2.0", "id": message["id"],
                        "error": {"code": -32601,
                                  "message": "method not found"}}
        else:
            response = {"jsonrpc": "2.0", "id": message["id"],
                        "result": result}
        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
