#!/usr/bin/env python3
"""Check the successor Host against the real log gate without starting a child."""

import ast
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from production_runner import Refusal, SerialExecutor


BUNDLE = Path(__file__).with_name("small_axial_engineering_context_marker_fix")
MANIFEST = json.loads((BUNDLE / "SOURCE_ONLY_PATCH.json").read_text())
HOST = BUNDLE / MANIFEST["host"]


def route_stage_call():
    """Extract just the Host's real route call; do not import or run main()."""
    calls = [node for node in ast.walk(ast.parse(HOST.read_text()))
             if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "stage"
             and node.args and isinstance(node.args[0], ast.Constant)
             and node.args[0].value == "make_route_contract"]
    if len(calls) != 1:
        raise AssertionError("exactly one actual make_route_contract call required")
    return compile(ast.Expression(calls[0]), str(HOST), "eval")


class SmallAxialEngineeringMarker(unittest.TestCase):
    def run_route(self, output, child_error=None):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            executor = SerialExecutor.__new__(SerialExecutor)
            executor.work, executor.stages_path = root, root / "stages.json"
            executor.deadline, executor.records = time.monotonic() + 30, []
            executor.resources = Mock()
            executor.resources.check.return_value = {}

            def fake_process(command, directory, stdin, stream, limit):
                self.assertEqual(command, ["inert-route-tool", "global_rcon.xsm"])
                stream.write(output.encode())
                if child_error is not None:
                    raise Refusal(child_error)

            executor._process = fake_process

            def stage(label, command, marker):
                return executor.execute(root, label, command, 10, marker=marker)

            error = None
            with patch("production_runner.subprocess.Popen",
                       side_effect=AssertionError("no child process is allowed")):
                try:
                    eval(route_stage_call(), {
                        "__builtins__": {}, "stage": stage,
                        "toolpins": {"make_route_contract": {"path": "inert-route-tool"}},
                        "args": ["global_rcon.xsm"],
                    })
                except Refusal as failure:
                    error = str(failure)
            saved = json.loads(executor.stages_path.read_text())["stages"]
            self.assertEqual(len(saved), 1)
            return saved[0], error

    def test_exact_success_line_with_filename_passes(self):
        # The native producer writes the filename on the same line as SEALED.
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                record, error = self.run_route(
                    "ROUTE CONTRACT SEALED: global_rcon.xsm" + newline
                    + "  CASE-NAME    PIN-ABA     " + newline)
                self.assertEqual(record["status"], "PASS")
                self.assertIsNone(error)

    def test_missing_wrong_or_nonexact_success_line_is_rejected(self):
        for output in ("", "ROUTE CONTRACT SEALED:\n",
                       "ROUTE CONTRACT SEALED: other_rcon.xsm\n",
                       "ROUTE CONTRACT SEALED: global_rcon.xsm.backup\n",
                       "ERROR: ROUTE CONTRACT SEALED: global_rcon.xsm\n",
                       "ROUTE CONTRACT SEALED: global_rcon.xsm ERROR\n",
                       " ROUTE CONTRACT SEALED: global_rcon.xsm\n",
                       "ROUTE CONTRACT SEALED: global_rcon.xsm \n",
                       "ROUTE CONTRACT FAILED: global_rcon.xsm\n"):
            with self.subTest(output=output):
                record, error = self.run_route(output)
                self.assertEqual(record["status"], "FAILED")
                self.assertEqual(error,
                                 "host marker missing: ROUTE CONTRACT SEALED: global_rcon.xsm")

    def test_child_failure_cannot_be_overridden_by_a_success_line(self):
        record, error = self.run_route("ROUTE CONTRACT SEALED: global_rcon.xsm\n",
                                       child_error="child exited with status 1")
        self.assertEqual(record["status"], "FAILED")
        self.assertEqual(error, "child exited with status 1")

    def test_only_host_marker_changed_and_history_is_not_promoted(self):
        self.assertEqual(MANIFEST["status"], "SOURCE_ONLY_NOT_BOUND_FOR_EXECUTION")
        self.assertFalse(MANIFEST["execution_started"])
        self.assertFalse(MANIFEST["plan_or_pass_receipts_copied"])
        self.assertFalse(MANIFEST["solver_math_or_exact_line_matcher_changed"])
        self.assertEqual(len(MANIFEST["files"]), 5)
        for entry in MANIFEST["files"]:
            current = (BUNDLE / entry["name"]).read_bytes()
            self.assertEqual(len(current), entry["successor_size_bytes"])
            self.assertEqual(hashlib.sha256(current).hexdigest(), entry["successor_sha256"])
            if entry["name"] == MANIFEST["host"]:
                old, new = (MANIFEST["change"][key].encode() for key in ("old_call", "new_call"))
                self.assertEqual(current.count(new), 1)
                self.assertNotIn(old, current)
                historical = current.replace(new, old, 1)
            else:
                historical = current
            self.assertEqual(len(historical), entry["historical_size_bytes"])
            self.assertEqual(hashlib.sha256(historical).hexdigest(), entry["historical_sha256"])
            ast.parse(current, filename=entry["name"])
        self.assertEqual({path.name for path in BUNDLE.iterdir()},
                         {entry["name"] for entry in MANIFEST["files"]}
                         | {"SOURCE_ONLY_PATCH.json"})


if __name__ == "__main__":
    unittest.main()
