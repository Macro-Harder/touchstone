"""CLI input fault form, Step 14 rework cure of C14R-1,
C14R-5 and I14R-1.

The command line surface returns every input fault in the
section 3.6 OperationError form, as a returned JSON value with
exit 0 and no traceback: a payload that does not parse as
JSON, a payload that is not a JSON object, a payload missing
a field the operation requires, a payload past the stated
input bound on either input form, and a registry path whose
parent directory does not exist on either registry path form.
These tests run the command itself in a subprocess, in the
form a user meets it.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(args, data=None, env_extra=None):
    env = dict(os.environ)
    env.pop("TOUCHSTONE_HOME", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "touchstone.cli"] + args,
        input=data, capture_output=True, text=True,
        cwd=ROOT, env=env, timeout=60, check=False)


class TestCliInputFaultForm(unittest.TestCase):

    def check_refusal(self, proc, code, field):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("Traceback", proc.stdout)
        result = json.loads(proc.stdout)
        self.assertEqual(result["error"]["code"], code)
        self.assertEqual(result["error"]["field"], field)

    def test_invalid_json_on_stdin_is_a_parse_refusal(self):
        proc = run_cli(["capture"], data="not json at all")
        self.check_refusal(proc, "parse", "stdin")

    def test_non_object_payload_is_a_parse_refusal(self):
        proc = run_cli(["verify"], data="[1, 2]")
        self.check_refusal(proc, "parse", "stdin")

    def test_empty_payload_to_capture_names_the_record_field(self):
        proc = run_cli(["capture"], data="{}")
        self.check_refusal(proc, "validation", "record")

    def test_missing_record_id_names_the_record_id_field(self):
        proc = run_cli(["disposition"], data="{}")
        self.check_refusal(proc, "validation", "record_id")

    def test_nested_missing_field_names_that_field(self):
        proc = run_cli(
            ["engine"],
            data=json.dumps({"record": {"record_id": "rec-1"}}))
        self.check_refusal(proc, "validation", "proposer_id")

    def test_oversize_file_payload_is_a_boundary_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "payload.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(" " * 1000001)
            proc = run_cli(["verify", path])
        self.check_refusal(proc, "boundary", "file")

    def test_invalid_json_in_file_is_a_parse_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "payload.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("not json at all")
            proc = run_cli(["capture", path])
        self.check_refusal(proc, "parse", "file")

    def test_registry_in_missing_directory_is_a_storage_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "no-dir", "reg.txt")
            proc = run_cli(
                ["--registry", path, "capture"], data="{}")
        self.check_refusal(proc, "storage", "registry")

    def test_home_in_missing_directory_is_a_storage_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "no-home")
            proc = run_cli(
                ["capture"], data="{}",
                env_extra={"TOUCHSTONE_HOME": home})
        self.check_refusal(proc, "storage", "registry")


if __name__ == "__main__":
    unittest.main()
