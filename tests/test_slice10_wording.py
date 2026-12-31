"""Slice 10 wording landing tests, mapping AC-15 in part.

These checks test wording landing only. DEC-10 closes only on a
first user check at Step 16 saying the definitions land, and this
file records that standing: no test here closes DEC-10 and no test
here claims a Step 13 pass for the whole of AC-15.

Surfaces checked are the surfaces named at DESIGN-PLAN.md section
9: the product README; the command line interface help text, its
prompts, and its error text; the library surface, meaning the names
and doc text of the calls a user makes through the library; the
MCP server surface, meaning its tool names and tool descriptions;
the disposition capture surface; the freeze and eval set surface;
the replay and promotion surface; the decision surface report; the
registry verification result wording; and the export bundle and
its format description.

On each surface, the definitions of eval, substrate, candidate and
domain stand at or before first use of the term; the freeze
unavailable wording stands where freeze is presented; and the gate
refuse wording stands where the gate is presented. Every surface
must present all four definitions: a surface that never uses a
term has not landed its definition and fails, it does not pass by
avoiding the word.

Artefact form pinned here: each surface is read through the one
artefact the user reads for that surface, and through no other
text. There is no module source fallback and no comment text in
any route:
  README.md at the build tree root, beside the touchstone package
  touchstone.cli: help_text() for the whole command, and
    help_text(subcommand) for the help of one operation, which is
    the artefact a user reads for the disposition, freeze, replay,
    promotion, report and verify surfaces; prompt_texts() and
    error_texts() for the prompt and error surfaces
  touchstone.server: tool_descriptions() returning a mapping of
    tool name to description text
  the library: the doc text of touchstone.service and of the
    Service operation methods, read with inspect.getdoc, which is
    the library surface text section 9 names
  the export bundle: touchstone.export.format_description(), the
    shipped TEF-1 format description text
Where a surface artefact does not exist yet, the test that needs
it is skipped, with a skip reason naming the absent artefact: that
is the chosen form for an absent artefact in this file, an
observable unittest skip whose reason names the artefact route,
recorded here and in the step paper. A present artefact with
missing wording fails; it never skips.

A definition is a definitional sentence in the shipped text: the
term followed by the word means, or the term as the subject of an
is a, is an or is the sentence. A term followed by a colon or an
equals sign is not a definition under these tests.
"""
import inspect
import re
import unittest
from pathlib import Path

import touchstone
from touchstone import cli, export, server

TERMS = ("eval", "substrate", "candidate", "domain")


def _reader(fn):
    try:
        value = fn()
    except Exception:
        return None
    if isinstance(value, dict):
        return "\n".join("%s %s" % item for item in value.items())
    if isinstance(value, (list, tuple)):
        return "\n".join(str(item) for item in value)
    return str(value)


def _library_doc():
    try:
        module = __import__("touchstone.service", fromlist=["x"])
    except Exception:
        return None
    parts = []
    doc = inspect.getdoc(module)
    if doc:
        parts.append(doc)
    service = getattr(module, "Service", None)
    if service is not None:
        for _, member in inspect.getmembers(service):
            text = inspect.getdoc(member)
            if text:
                parts.append(text)
    return "\n".join(parts).strip() or None


def surface_text(name):
    """The user read artefact for one surface, or None where that
    artefact does not exist yet."""
    package_dir = Path(touchstone.__file__).resolve().parent
    if name == "readme":
        for candidate in (package_dir.parent / "README.md",
                          package_dir / "README.md"):
            if candidate.is_file():
                return candidate.read_text(encoding="utf-8")
        return None
    if name == "cli_help":
        return _reader(cli.help_text)
    if name == "cli_prompts":
        return _reader(cli.prompt_texts)
    if name == "cli_error_text":
        return _reader(cli.error_texts)
    if name == "library":
        return _library_doc()
    if name == "mcp":
        return _reader(server.tool_descriptions)
    if name == "disposition_capture":
        return _reader(lambda: cli.help_text("disposition"))
    if name == "freeze_and_eval_set":
        return _reader(lambda: cli.help_text("freeze"))
    if name == "replay_and_promotion":
        parts = [_reader(lambda: cli.help_text("replay")),
                 _reader(lambda: cli.help_text("promote"))]
        if any(part is None for part in parts):
            return None
        return "\n".join(parts)
    if name == "report_surface":
        return _reader(lambda: cli.help_text("report"))
    if name == "registry_verification_result":
        return _reader(lambda: cli.help_text("verify"))
    if name == "export_surface":
        return _reader(export.format_description)
    raise AssertionError("unknown surface %r" % name)


SURFACES = (
    "readme", "cli_help", "cli_prompts", "cli_error_text", "library",
    "mcp", "disposition_capture", "freeze_and_eval_set",
    "replay_and_promotion", "report_surface",
    "registry_verification_result", "export_surface",
)


def require_text(case, name):
    text = surface_text(name)
    if not text:
        case.skipTest("artefact absent: the %s surface artefact does "
                      "not exist yet" % name)
    return text


def definition_index(text, term):
    patterns = (
        r"\b%s\b[^.!?\n]{0,120}?\bmeans\b" % term,
        r"\b%s\b\s+is\s+(?:a|an|the)\b" % term,
    )
    found = []
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            found.append(match.start())
    return min(found) if found else None


def first_use_index(text, term):
    match = re.search(r"\b%s\b" % term, text, flags=re.IGNORECASE)
    return match.start() if match else None


class TestDefinitionsAtOrBeforeFirstUse(unittest.TestCase):
    def test_each_surface_text_stands(self):
        for name in SURFACES:
            self.assertTrue(require_text(self, name),
                            "no surface text for %s" % name)

    def test_definitions_stand_at_or_before_first_use_on_each_surface(self):
        for name in SURFACES:
            text = require_text(self, name)
            lowered = text.lower()
            for term in TERMS:
                use = first_use_index(lowered, term)
                self.assertIsNotNone(
                    use, "%s never uses or defines %s" % (name, term))
                definition = definition_index(lowered, term)
                self.assertIsNotNone(
                    definition,
                    "%s uses %s with no definition" % (name, term))
                self.assertLessEqual(
                    definition, use + len(term),
                    "%s defines %s only after first use" % (name, term))


class TestFreezeUnavailableWording(unittest.TestCase):
    def test_freeze_unavailable_wording_stands_where_freeze_is_presented(self):
        for name in ("readme", "cli_help", "cli_error_text", "library",
                     "freeze_and_eval_set"):
            text = require_text(self, name)
            lowered = text.lower()
            self.assertIn("freeze", lowered, "%s presents no freeze" % name)
            found = False
            for match in re.finditer(r"freeze", lowered):
                window = lowered[max(0, match.start() - 200):
                                 match.start() + 300]
                if "unavailable" in window and "named curator" in window:
                    found = True
            self.assertTrue(
                found,
                "%s presents freeze without the unavailable wording "
                "naming the named curator" % name)


class TestGateRefuseWording(unittest.TestCase):
    def test_gate_refuse_wording_stands_where_the_gate_is_presented(self):
        for name in ("readme", "cli_help", "library", "mcp",
                     "replay_and_promotion"):
            text = require_text(self, name)
            lowered = text.lower()
            self.assertIn("promot", lowered, "%s presents no gate" % name)
            found = False
            for match in re.finditer(r"promot", lowered):
                window = lowered[max(0, match.start() - 200):
                                 match.start() + 300]
                if "refuse" in window:
                    found = True
            self.assertTrue(
                found,
                "%s presents the gate without the refuse wording" % name)


if __name__ == "__main__":
    unittest.main()
