# Touchstone

A candidate is a changed agent, prompt, or procedure, named
with its version, put forward for replay scoring and possible
promotion. An eval means one test case with an expected
outcome, run against a candidate, with the result recorded. A
substrate is the underlying layer other work sits on and draws
from, and Touchstone is the layer that holds the decision
standards and the eval cases that AgenC work is checked
against. A domain is a named area of operational decisions
under one named curator.

Touchstone is a decision standards and eval substrate: it
holds operational decisions in a registry, keeps the facts,
the standards claimed, and the inference of each decision as
three separate parts, turns operator dispositions into draft
eval cases, scores candidates by replay against frozen eval
sets, checks new proposals for conformance against promoted
standards, and reports how much production judgment remains
uncovered, with the denominator stated on the face of the
report.

Two limits stand at v1 opening. Freeze is unavailable in a
domain with no named curator, and at v1 opening every domain
is in that state. A promotion attempt is recorded with
verdict refuse while the gate pass conditions stand carried,
and a refusal is a record, not a failure of the candidate or
the draft.

## Install

Prerequisites, each checked before install begins: a Python 3
interpreter on the path; a writable location for the venv the
install creates; a writable registry location named by the
Touchstone home setting, the TOUCHSTONE_HOME environment
variable; and, for the MCP registration only, the AgenC
install the server is registered with.

Install steps, in order, from a clean clone, runnable exactly
as written. Failure at any step stops the install at that
step.

1. Clone the shipped tree into a fresh directory and move
   into it:

       git clone <shipped tree location> touchstone
       cd touchstone

2. Create a venv inside that directory with the Python 3
   interpreter:

       python3 -m venv .venv

3. Install the package into the venv from the local tree,
   with no network access. Touchstone uses the Python standard
   library only:

       .venv/bin/python -m pip install --no-index .

4. Run the installed command line interface help command and
   record its output:

       .venv/bin/touchstone --help

5. Create an empty registry at the location the Touchstone
   home setting names, by the installed library registry
   creation call:

       export TOUCHSTONE_HOME="$PWD/touchstone-home"
       mkdir -p "$TOUCHSTONE_HOME"
       .venv/bin/python -c "from touchstone.service import Service; Service(registry_path='$TOUCHSTONE_HOME/registry.txt')"

6. Run the verification command against that registry and
   record the graded result. At this point it grades
   unverified at full level, until the first export records a
   census:

       .venv/bin/python -c "from touchstone.service import Service; print(Service(registry_path='$TOUCHSTONE_HOME/registry.txt').verify(level='full'))"

7. Write the MCP wrapper at the local bin path, present and
   executable, pointing at the venv interpreter and the
   installed server module, and set the Touchstone home
   setting for the registered server:

       printf '%s\n' '#!/bin/sh' 'export TOUCHSTONE_HOME="'"$TOUCHSTONE_HOME"'"' 'exec "'"$PWD"'/.venv/bin/python" -m touchstone.server' > "$HOME/.local/bin/touchstone-mcp"
       chmod +x "$HOME/.local/bin/touchstone-mcp"

8. Run the full test suite in the fresh clone and record its
   result:

       python3 -m unittest discover -s tests

Removal: delete the venv, the wrapper, and, only where the
operator of the install directs it, the registry directory.
The shipped tree clone is removed separately and its removal
does not touch any registry. Installing again over an
existing copy is not done: remove the existing copy first, or
install into a fresh directory beside it.

## Use

Touchstone has three surfaces over one shared service layer:
the library, the command line interface, and the AgenC MCP
server. Each surface names its operations with the same
verbs, and no surface adds behaviour of its own.

The library is the touchstone package. One call per operation
on touchstone.service.Service, named by the operation verb:
capture, disposition, supersede, freeze, replay, engine,
conformance, promote, verify, census, export, report, retire.
A refusal is a returned value of the one operation error type,
carrying a code, a message, the field named where the refusal
names one, and the registry position where the operation has
one; no operation raises an exception across the service
layer boundary as its refusal form.

The command line interface is one command, touchstone, with
one subcommand per operation, the operation name in lower
case: capture, disposition, supersede, freeze, replay,
engine, conformance, promote, verify, census, export, report,
retire. Each subcommand takes its payload as a JSON document
from a named file or from standard input and writes the
result as JSON:

    touchstone --help
    touchstone capture payload.json
    touchstone verify payload.json

Run touchstone with a subcommand and --help for the help text
of one operation.

The AgenC MCP server is the module touchstone.server, run as
a process speaking MCP over standard input and standard
output, with one tool per operation, named touchstone_
followed by the same verb: touchstone_capture,
touchstone_disposition, touchstone_supersede,
touchstone_freeze, touchstone_replay, touchstone_engine,
touchstone_conformance, touchstone_promote,
touchstone_verify, touchstone_census, touchstone_export,
touchstone_report, touchstone_retire. Each tool takes the
same payload form as the command line subcommand of its name
and returns the same result form.

## The first walk

The ordered first walk at v1 opening, over synthetic records
marked synthetic, is: capture a record; disposition that
record, which makes its draft case; run conformance on a
record; verify the registry; export a bundle; and read the
decision surface report. Three steps a fuller walk would
reach are conditional, named here as conditional and not
presented as available at v1 opening: freeze, whose opening
state is unavailable in every domain for want of a named
curator; replay on a real frozen set, which waits on the same
standing as freeze; and promotion, whose opening outcome is a
recorded refuse while the gate pass conditions stand carried.

A disposition is one of four: accept, which takes the
proposal as it stands; edit, which takes it with a corrected
decision text; merge, which combines it with other records
into one surviving record, with its text; and reject, which
turns it down. Each disposition makes a draft case from its
record, except that a record merged from another produces no
case of its own. A case is in draft state until a freeze
names it as a member of a set.

A replay run reports its results case by case and in summary
counts of matches, mismatches and errors, with the
denominator shown as cases scored out of cases in the set.
Baseline comparison is produced only between runs on the
identical set hash.

The decision surface report states its covered count, its
uncovered count, and its denominator on its face, with the
list of uncovered proposals and the version break annotations
for its range.

A verification result names the level checked, what passed at
that level, and the first failing entry where one fails. The
registry is append only and hash chained: the chain gives
tamper evidence only, and does not prove the records true,
unbiased, or complete.

## Export format

Exports are TEF-1 bundles: a manifest line, one entry line
per exported entry in registry order, and a trailer line, in
the canonical encoding the format description shipped in the
library states (touchstone.export.format_description). A
reader with a bundle and that description can verify every
hash in the bundle without the live registry, and a bundle
that fails verification is refused as a whole, never treated
as a partial export.

## Licence

Apache License, Version 2.0. See the LICENSE file. Copyright
2026 J.P. Picard aka Macro-Harder.
