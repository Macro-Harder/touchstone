"""Cross slice tests for AC-14: a trace test on the mapping itself.

The record under test is tests/mapping.py, a data module compiled
last among the Step 13 test files. It lists every acceptance
criterion AC-01 to AC-15, the decided brief line each traces to
in DESIGN-BRIEF.md sections 2.1 or 2.2, and the test names that
pin each checkable part, with conditional parts named as
conditional. The carried items at DESIGN-PLAN.md section 2.7 are
named there as not drafted as criteria, in the brief own list at
AC-14.

Standing of these tests, stated in the separated form: these are
bookkeeping checks over the suite own trace record. They import
no product code, and their passing or failing says nothing about
product behaviour; the suite standing on behaviour is the product
import standing of the slice files, recorded separately in the
step record. A green trace test is not evidence that any mapped
behaviour holds, and this file claims none.

Coverage form implemented here, in substance rather than in name
strings alone:
  - for each acceptance criterion part the mapping names in its
    parts record, the named test exists as a callable test method
    in the file the mapping names for it, and the method body
    carries at least one assertion that is not a constant true
    assertion and is not an empty body, in its own body or in a
    helper defined in the same file that it calls by name, checked
    on the parsed syntax tree of that file;
  - in the reverse direction, for each file group the mapping
    names for a criterion or a group of criteria, every test
    method in those files is claimed by the mapping for that
    criterion or group, so a test the mapping drops, and a mapped
    part dropped with its test, fail this test;
  - no criterion carries an awaiting field: a part with no test
    stands as a named gap in the parts record, not as an awaiting
    note.
Limit of this form, recorded: a syntax tree check proves that an
assertion stands in the named method; it does not prove the
assertion reaches the whole behaviour the mapping sentence names.
That semantic reach is audit work over the slice files, and this
test does not claim it.
"""
import ast
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_mapping():
    spec = importlib.util.spec_from_file_location(
        "touchstone_test_mapping", HERE / "mapping.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def file_test_methods(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    methods = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) \
                        and item.name.startswith("test_"):
                    methods[item.name] = item
    return methods


def file_functions(path):
    """Every function defined in a file, test methods, other class
    methods and module level functions, by name."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    functions = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            functions[node.name] = node
    return functions


def suite_methods():
    methods = {}
    for path in sorted(HERE.glob("test_*.py")):
        for name, node in file_test_methods(path).items():
            methods.setdefault(name, (path.name, node))
    return methods


def method_asserts(node, functions=None, depth=0, seen=None):
    """True where the method body carries at least one assertion
    that is not a constant true assertion, in its own body or in
    the body of a helper defined in the same file that it calls
    by name, followed to a depth of two calls."""
    if functions and depth < 2:
        seen = seen or set()
        for item in ast.walk(node):
            if isinstance(item, ast.Call) \
                    and isinstance(item.func, ast.Attribute) \
                    and item.func.attr in functions \
                    and item.func.attr not in seen:
                helper = functions[item.func.attr]
                if method_asserts(helper, functions, depth + 1,
                                  seen | {item.func.attr}):
                    return True
    for item in ast.walk(node):
        if isinstance(item, ast.Raise) and item.exc is not None:
            exc = item.exc.func if isinstance(item.exc, ast.Call) \
                else item.exc
            if isinstance(exc, ast.Name) and exc.id == "AssertionError":
                return True
        if isinstance(item, ast.Call) \
                and isinstance(item.func, ast.Attribute) \
                and item.func.attr in ("fail", "skipTest"):
            return True
        if isinstance(item, ast.Assert):
            if isinstance(item.test, ast.Constant) and item.test.value:
                continue
            return True
        if isinstance(item, ast.Call) \
                and isinstance(item.func, ast.Attribute) \
                and item.func.attr.startswith("assert"):
            if item.func.attr == "assertTrue" and item.args \
                    and isinstance(item.args[0], ast.Constant) \
                    and item.args[0].value:
                continue
            return True
    return False


class TestMappingTraceAC14(unittest.TestCase):
    def test_every_criterion_ac01_to_ac15_is_traced(self):
        mapping = load_mapping()
        expected = {"AC-%02d" % number for number in range(1, 16)}
        self.assertEqual(set(mapping.CRITERIA), expected)
        for criterion, entry in mapping.CRITERIA.items():
            if criterion == "AC-14":
                self.assertTrue(entry["note"])
                continue
            self.assertTrue(entry["brief_lines"],
                            "%s traces to no brief line" % criterion)
            self.assertIn(entry["brief_section"], ("2.1", "2.2"),
                          "%s traced outside brief 2.1 and 2.2"
                          % criterion)
            for line in entry["brief_lines"]:
                self.assertTrue(line.startswith("S6-"),
                                "%s line %r is not a decided brief line"
                                % (criterion, line))

    def test_no_criterion_carries_an_awaiting_field(self):
        mapping = load_mapping()
        for criterion, entry in mapping.CRITERIA.items():
            self.assertEqual(
                entry["awaiting"], "",
                "%s carries a stale awaiting field: %r"
                % (criterion, entry["awaiting"]))

    def test_every_named_test_exists_in_its_named_file_and_asserts(self):
        mapping = load_mapping()
        for criterion, entry in mapping.CRITERIA.items():
            self.assertTrue(entry["tests"],
                            "%s names no test" % criterion)
            for test_name in entry["tests"]:
                self.assertIn(
                    test_name, entry["test_files"],
                    "%s names %s with no file in the mapping"
                    % (criterion, test_name))
                path = HERE / entry["test_files"][test_name]
                self.assertTrue(path.is_file(),
                                "named file %s does not stand" % path.name)
                methods = file_test_methods(path)
                self.assertIn(
                    test_name, methods,
                    "%s names %s, which is not a test method in %s"
                    % (criterion, test_name, path.name))
                self.assertTrue(
                    method_asserts(methods[test_name],
                                   file_functions(path)),
                    "%s names %s in %s, whose body carries no "
                    "non trivial assertion"
                    % (criterion, test_name, path.name))

    def test_every_mapped_part_names_asserting_tests(self):
        mapping = load_mapping()
        for criterion, entry in mapping.CRITERIA.items():
            self.assertTrue(entry["parts"],
                            "%s names no part" % criterion)
            for part, test_names in entry["parts"].items():
                self.assertTrue(
                    test_names,
                    "%s part %s names no test" % (criterion, part))
                for test_name in test_names:
                    self.assertIn(
                        test_name, entry["tests"],
                        "%s part %s names %s, which the criterion "
                        "test list does not carry"
                        % (criterion, part, test_name))

    def test_every_suite_test_in_a_mapped_file_group_is_claimed(self):
        mapping = load_mapping()
        for group in mapping.FILE_GROUPS:
            claimed = set()
            for criterion in group["criteria"]:
                claimed.update(mapping.CRITERIA[criterion]["tests"])
            for file_name in group["files"]:
                for test_name in file_test_methods(HERE / file_name):
                    self.assertIn(
                        test_name, claimed,
                        "test %s in %s is claimed by no criterion "
                        "in %r" % (test_name, file_name,
                                   group["criteria"]))

    def test_conditional_parts_are_named_with_their_standing(self):
        mapping = load_mapping()
        for criterion, entry in mapping.CRITERIA.items():
            for part, standing in entry["conditional"].items():
                self.assertIn("NOT DECIDED under N-016", standing,
                              "%s part %s standing is not named"
                              % (criterion, part))
        for criterion in ("AC-02", "AC-04", "AC-06"):
            self.assertTrue(
                mapping.CRITERIA[criterion]["conditional"],
                "%s conditional part is not named" % criterion)

    def test_carried_items_are_named_as_not_drafted_as_criteria(self):
        mapping = load_mapping()
        joined = "\n".join(mapping.NOT_DRAFTED_AS_CRITERIA)
        for marker in ("S6-C01", "S6-C10", "S6-C11", "R-1", "R-5",
                       "R-6", "NOT DECIDED under N-016"):
            self.assertIn(marker, joined)
        self.assertIn(
            "the signed-anchor rule itself stands NOT DECIDED "
            "under N-016", joined)

    def test_ac15_step_13_claim_is_in_part_only(self):
        mapping = load_mapping()
        entry = mapping.CRITERIA["AC-15"]
        self.assertIn("in part only", entry["step_13_claim"])
        self.assertIn("Step 16", entry["later_steps"])

    def test_ac12_standing_is_carried_with_no_product_test(self):
        mapping = load_mapping()
        entry = mapping.CRITERIA["AC-12"]
        self.assertIn("untestable in v1", entry["note"])
        self.assertIn("unproven", entry["note"])
        for test_name in entry["tests"]:
            self.assertNotIn("boundaries_4_to_7", test_name)
            self.assertNotIn("identity_reported", test_name)


if __name__ == "__main__":
    unittest.main()
