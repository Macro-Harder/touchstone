"""Slice 9 surface parity tests, mapping AC-07.

Synthetic fixtures only. Every fixture in this file is synthetic,
names no domain and no curator, and is marked synthetic. Promoted
Standard values are fixture values built inside the test, in
promoted status, synthetic and marked synthetic, supplied directly
as inputs. No fixture value is promoted by an act and no fixture
standing is presented as a promotion decision.

Fixture provenance, named: every fixture value in this file is a
synthetic literal written in this file, or a shape value built from
those literals by the helpers below, in this file.

Parity form pinned here, from DESIGN-PLAN.md section 5, Slice 9:
one test runs each decided operation through all three surfaces on
the same inputs and compares the full result values, not only the
conformance outcome, so a surface that grows behaviour of its own
fails the test. The three surfaces call the shared service layer
and add no behaviour of their own. The sequence in this file runs
all 13 operations named at plan line 187: capture, disposition,
supersede, freeze, replay, engine, conformance, promote, verify,
census, export, report and retire, with promote run for both of its
subjects.

In this same passage: what kind of thing AgenC is stands
NOT DECIDED under N-016 at S6-C10; this test tests the shared
service layer outcome and decides no AgenC boundary.

Surface names pinned here, from DESIGN-PLAN.md line 187, which
fixes the surface names as decided plan law. Each surface is called
by its plan facing name, not by a test only dispatch helper:
  library: touchstone.service.Service, one call per operation named
    by the single operation verb in snake case: capture,
    disposition, supersede, freeze, replay, engine, conformance,
    promote, verify, census, export, report, retire
  command line interface: the touchstone command with one
    subcommand per operation, the same single verbs hyphenated;
    the Python surface of that command in touchstone.cli exposes
    one function per subcommand under the subcommand name: cli.capture,
    cli.disposition, cli.supersede, cli.freeze, cli.replay,
    cli.engine, cli.conformance, cli.promote, cli.verify,
    cli.census, cli.export, cli.report, cli.retire, each taking the
    operation payload as a JSON value dict and returning the result
    as a JSON value dict
  MCP server: touchstone.server, one tool per operation named
    touchstone_ plus the same verb: server.touchstone_capture,
    server.touchstone_disposition, server.touchstone_supersede,
    server.touchstone_freeze, server.touchstone_replay,
    server.touchstone_engine, server.touchstone_conformance,
    server.touchstone_promote, server.touchstone_verify,
    server.touchstone_census, server.touchstone_export,
    server.touchstone_report, server.touchstone_retire, each taking
    the same payload dict and returning the same JSON dict form
A refusal on any surface is the returned OperationError form of
section 3.6, compared in full: code, message, field and position.
No helper in this file converts a raised exception into a result;
a surface that raises where another returns fails the test.
Record and Standard payloads use the shared record input dict form:
a record dict carries record_id, proposer_id, facts as name and
tagged value pairs, standards as id and version pairs,
proposed_text, proposed_reason, proposed_kind, supersedes_id and
domain_name.
"""
import unittest

from touchstone.service import Service
from touchstone import cli, server
from touchstone.shapes import (
    CandidateOutput,
    DecisionRecord,
    EvalCase,
    EvalSet,
    FactEntry,
    FactValue,
    Standard,
    StandardCondition,
)

SYNTHETIC = "synthetic"

RECORD = {
    "record_id": "synthetic-rec-1",
    "proposer_id": "synthetic-proposer",
    "facts": [{"name": "score", "value": {"tag": "Int", "value": 7}}],
    "standards": [("synthetic-std-1", 1)],
    "proposed_text": "synthetic proposed text",
    "proposed_reason": "synthetic reason",
    "proposed_kind": "accept",
    "supersedes_id": None,
    "domain_name": SYNTHETIC,
}

RECORD_2 = dict(RECORD, record_id="synthetic-rec-2")

SEED_RECORD = dict(RECORD, record_id="synthetic-rec-0", standards=[])
CORRECTED_2 = dict(RECORD_2, proposed_text="synthetic corrected text")

PROMOTED_STANDARD = {
    "standard_id": "synthetic-std-1",
    "version": 1,
    "conditions": [{"field_name": "score", "comparison": "ge",
                    "value": {"tag": "Int", "value": 5}}],
    "outcome": "accept",
    "status": "promoted",
    "source_case_ids": ["synthetic-rec-0"],
}

SET_DICT = {
    "set_id": "synthetic-set-1",
    "content_hash": "a" * 64,
    "case_ids": ["synthetic-case-1", "synthetic-case-2"],
    "freeze_record_id": "synthetic-freeze-1",
    "state": "frozen",
}

CASE_DICTS = [
    {"case_id": "synthetic-case-1", "source_record_id": "synthetic-rec-1",
     "expected_kind": "accept", "expected_resulting_text": None,
     "expected_merged_from_ids": None,
     "expected_surviving_record_id": None, "set_id": "synthetic-set-1",
     "state": "frozen", "domain_name": SYNTHETIC},
    {"case_id": "synthetic-case-2", "source_record_id": "synthetic-rec-2",
     "expected_kind": "accept", "expected_resulting_text": None,
     "expected_merged_from_ids": None,
     "expected_surviving_record_id": None, "set_id": "synthetic-set-1",
     "state": "frozen", "domain_name": SYNTHETIC},
]

CANDIDATE_REF = {
    "candidate_id": "synthetic-candidate-1",
    "version": "1",
    "locator": __name__ + ":accept_candidate",
}


def accept_candidate(case):
    """Synthetic candidate for the replay parity step, resolved by
    the runner through the CandidateRef locator in module path,
    colon, function name form. It accepts every case."""
    return CandidateOutput(
        kind="accept", resulting_text=None,
        merged_from_record_ids=None, surviving_record_id=None)


def make_cases():
    return [EvalCase(
        case_id=row["case_id"], source_record_id=row["source_record_id"],
        expected_kind=row["expected_kind"],
        expected_resulting_text=row["expected_resulting_text"],
        expected_merged_from_ids=row["expected_merged_from_ids"],
        expected_surviving_record_id=row["expected_surviving_record_id"],
        set_id=row["set_id"], state=row["state"],
        domain_name=row["domain_name"]) for row in CASE_DICTS]


def make_set():
    return EvalSet(
        set_id=SET_DICT["set_id"], content_hash=SET_DICT["content_hash"],
        case_ids=list(SET_DICT["case_ids"]),
        freeze_record_id=SET_DICT["freeze_record_id"],
        state=SET_DICT["state"])


def make_promoted_standard():
    """The promoted Standard value corresponding to
    PROMOTED_STANDARD, built as a touchstone.shapes.Standard
    value from that dict."""
    return Standard(
        standard_id=PROMOTED_STANDARD["standard_id"],
        version=PROMOTED_STANDARD["version"],
        conditions=[StandardCondition(
            field_name=row["field_name"],
            comparison=row["comparison"],
            value=FactValue(tag=row["value"]["tag"],
                            value=row["value"]["value"]))
            for row in PROMOTED_STANDARD["conditions"]],
        outcome=PROMOTED_STANDARD["outcome"],
        status=PROMOTED_STANDARD["status"],
        source_case_ids=list(PROMOTED_STANDARD["source_case_ids"]))


def make_record_value():
    """The DecisionRecord value corresponding to RECORD, built
    as a touchstone.shapes.DecisionRecord value from that dict."""
    return DecisionRecord(
        record_id=RECORD["record_id"],
        proposer_id=RECORD["proposer_id"],
        facts=[FactEntry(row["name"], FactValue(
            tag=row["value"]["tag"], value=row["value"]["value"]))
            for row in RECORD["facts"]],
        standards=list(RECORD["standards"]),
        proposed_text=RECORD["proposed_text"],
        proposed_reason=RECORD["proposed_reason"],
        proposed_kind=RECORD["proposed_kind"],
        supersedes_id=RECORD["supersedes_id"],
        position=1,
        domain_name=RECORD["domain_name"])


def setup_surface_library(service):
    """The D-R1 setup act on the library surface, in the same
    form as on the other two surfaces: capture a seed record
    claiming no standards, then enrol the fixture standard on
    the service through create_draft_standard naming that seed
    as its source, the C14-13 fixture form."""
    service.capture(dict(SEED_RECORD))
    service.create_draft_standard(make_promoted_standard())


def setup_surface_cli():
    """The D-R1 setup act on the CLI surface, in the same form:
    the seed is captured through the CLI capture operation and
    the fixture standard is enrolled on the CLI module service
    through create_draft_standard naming the seed as its
    source."""
    cli.capture({"record": SEED_RECORD})
    cli._service.create_draft_standard(make_promoted_standard())


def setup_surface_mcp():
    """The D-R1 setup act on the MCP surface, in the same form:
    the seed is captured through the MCP capture operation and
    the fixture standard is enrolled on the server module
    service through create_draft_standard naming the seed as
    its source."""
    server.touchstone_capture({"record": SEED_RECORD})
    server._service.create_draft_standard(make_promoted_standard())


def normalize(value):
    """Reduce a library result value to the JSON dict form the CLI
    and the MCP server return, so full values compare across
    surfaces. An OperationError reduces to its full section 3.6
    form: code, message, field and position, never to its code
    alone."""
    if isinstance(value, dict):
        return {key: normalize(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [normalize(item) for item in value]
    if type(value).__name__ == "OperationError":
        return {"error": {"code": value.code, "message": value.message,
                          "field": value.field,
                          "position": value.position}}
    if hasattr(value, "__dict__"):
        return {key: normalize(item)
                for key, item in sorted(vars(value).items())}
    return value


def library_sequence():
    service = Service()
    setup_surface_library(service)
    out = []
    out.append(normalize(service.capture(dict(RECORD))))
    out.append(normalize(service.capture(dict(RECORD_2))))
    out.append(normalize(service.disposition(
        "synthetic-rec-1", kind="accept",
        operator_id="synthetic-operator", reason="synthetic")))
    out.append(normalize(service.supersede(
        "synthetic-rec-2", dict(CORRECTED_2))))
    standards_list = [make_promoted_standard()]
    position = service.list_entries()[-1].position
    out.append(normalize(service.conformance(
        "synthetic-rec-1", standards_list, position)))
    out.append(normalize(service.engine(
        make_record_value(), standards_list)))
    out.append(normalize(service.report()))
    out.append(normalize(service.verify(level="full")))
    out.append(normalize(service.census()))
    out.append(normalize(service.export()))
    out.append(normalize(service.freeze(
        domain_name=SYNTHETIC, curator_name="synthetic-curator-a",
        case_ids=["synthetic-case-1"])))
    out.append(normalize(service.replay(
        accept_candidate, make_set(), make_cases())))
    out.append(normalize(service.promote(
        "candidate", candidate_id="synthetic-candidate-1",
        replay_run_id=None, reviewer_id="synthetic-reviewer")))
    out.append(normalize(service.promote(
        "standard", standard_id="synthetic-std-1", replay_run_id=None,
        review_record_id=None, reviewer_id="synthetic-reviewer")))
    out.append(normalize(service.retire(
        target_kind="set", set_id="synthetic-set-1",
        curator_name="synthetic-curator-a")))
    return out


def cli_sequence():
    cli._service = Service()
    setup_surface_cli()
    out = []
    out.append(normalize(cli.capture({"record": RECORD})))
    out.append(normalize(cli.capture({"record": RECORD_2})))
    out.append(normalize(cli.disposition(
        {"record_id": "synthetic-rec-1", "kind": "accept",
         "operator_id": "synthetic-operator", "reason": "synthetic"})))
    out.append(normalize(cli.supersede(
        {"record_id": "synthetic-rec-2", "record": CORRECTED_2})))
    out.append(normalize(cli.conformance(
        {"record": RECORD, "standards": [PROMOTED_STANDARD]})))
    out.append(normalize(cli.engine(
        {"record": RECORD, "standards": [PROMOTED_STANDARD]})))
    out.append(normalize(cli.report({})))
    out.append(normalize(cli.verify({"level": "full"})))
    out.append(normalize(cli.census({})))
    out.append(normalize(cli.export({})))
    out.append(normalize(cli.freeze(
        {"domain_name": SYNTHETIC, "curator_name": "synthetic-curator-a",
         "case_ids": ["synthetic-case-1"]})))
    out.append(normalize(cli.replay(
        {"candidate": CANDIDATE_REF, "set": SET_DICT,
         "cases": CASE_DICTS})))
    out.append(normalize(cli.promote(
        {"subject": "candidate", "candidate_id": "synthetic-candidate-1",
         "replay_run_id": None, "reviewer_id": "synthetic-reviewer"})))
    out.append(normalize(cli.promote(
        {"subject": "standard", "standard_id": "synthetic-std-1",
         "replay_run_id": None, "review_record_id": None,
         "reviewer_id": "synthetic-reviewer"})))
    out.append(normalize(cli.retire(
        {"target_kind": "set", "set_id": "synthetic-set-1",
         "curator_name": "synthetic-curator-a"})))
    return out


def mcp_sequence():
    server._service = Service()
    setup_surface_mcp()
    out = []
    out.append(normalize(server.touchstone_capture({"record": RECORD})))
    out.append(normalize(server.touchstone_capture({"record": RECORD_2})))
    out.append(normalize(server.touchstone_disposition(
        {"record_id": "synthetic-rec-1", "kind": "accept",
         "operator_id": "synthetic-operator", "reason": "synthetic"})))
    out.append(normalize(server.touchstone_supersede(
        {"record_id": "synthetic-rec-2", "record": CORRECTED_2})))
    out.append(normalize(server.touchstone_conformance(
        {"record": RECORD, "standards": [PROMOTED_STANDARD]})))
    out.append(normalize(server.touchstone_engine(
        {"record": RECORD, "standards": [PROMOTED_STANDARD]})))
    out.append(normalize(server.touchstone_report({})))
    out.append(normalize(server.touchstone_verify({"level": "full"})))
    out.append(normalize(server.touchstone_census({})))
    out.append(normalize(server.touchstone_export({})))
    out.append(normalize(server.touchstone_freeze(
        {"domain_name": SYNTHETIC, "curator_name": "synthetic-curator-a",
         "case_ids": ["synthetic-case-1"]})))
    out.append(normalize(server.touchstone_replay(
        {"candidate": CANDIDATE_REF, "set": SET_DICT,
         "cases": CASE_DICTS})))
    out.append(normalize(server.touchstone_promote(
        {"subject": "candidate", "candidate_id": "synthetic-candidate-1",
         "replay_run_id": None, "reviewer_id": "synthetic-reviewer"})))
    out.append(normalize(server.touchstone_promote(
        {"subject": "standard", "standard_id": "synthetic-std-1",
         "replay_run_id": None, "review_record_id": None,
         "reviewer_id": "synthetic-reviewer"})))
    out.append(normalize(server.touchstone_retire(
        {"target_kind": "set", "set_id": "synthetic-set-1",
         "curator_name": "synthetic-curator-a"})))
    return out


OPERATION_NAMES = [
    "capture", "capture", "disposition", "supersede", "conformance",
    "engine", "report", "verify", "census", "export", "freeze",
    "replay", "promote", "promote", "retire",
]


class TestConformanceParityAC07(unittest.TestCase):
    def test_same_decision_record_same_conformance_outcome_on_all_surfaces(self):
        service = Service()
        setup_surface_library(service)
        service.capture(dict(RECORD))
        cli._service = Service()
        setup_surface_cli()
        cli.capture({"record": RECORD})
        server._service = Service()
        setup_surface_mcp()
        server.touchstone_capture({"record": RECORD})
        standards_list = [make_promoted_standard()]
        position = service.list_entries()[-1].position
        library_result = service.conformance(
            "synthetic-rec-1", standards_list, position)
        cli_result = cli.conformance(
            {"record": RECORD, "standards": [PROMOTED_STANDARD]})
        mcp_result = server.touchstone_conformance(
            {"record": RECORD, "standards": [PROMOTED_STANDARD]})
        self.assertEqual(normalize(library_result), normalize(cli_result))
        self.assertEqual(normalize(library_result), normalize(mcp_result))
        self.assertEqual(normalize(library_result)["verdict"], "agree")


class TestFullResultParity(unittest.TestCase):
    def test_each_decided_operation_same_full_result_on_all_surfaces(self):
        library = library_sequence()
        cli_out = cli_sequence()
        mcp_out = mcp_sequence()
        self.assertEqual(library, cli_out)
        self.assertEqual(library, mcp_out)

    def test_surfaces_add_no_behaviour_of_their_own(self):
        library = library_sequence()
        for surface_out in (cli_sequence(), mcp_sequence()):
            self.assertEqual(len(surface_out), len(library))
            for verb, lib_value, surface_value in zip(
                    OPERATION_NAMES, library, surface_out):
                self.assertEqual(lib_value, surface_value,
                                 "surface diverges on %s" % verb)


if __name__ == "__main__":
    unittest.main()
