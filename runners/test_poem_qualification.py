import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import poem_qualification as gate
import run_poem
from poem_adapter import Invocation, run_cases


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.plan = gate.load_plan(run_poem.LANE)

    def passing_profile(self, profile, assets, invocation):
        return [{"caseId": case_id, "status": "pass"} for case_id in self.plan["profiles"][profile]]

    def qualification(self, scope, runner=None):
        with patch.object(gate, "run_public_profile", side_effect=runner or self.passing_profile) as run:
            result = gate.run_qualification(self.plan, scope, {}, None)
        self.assertEqual([call.args[0] for call in run.call_args_list], self.plan["scopes"][scope])
        return result

    def test_full_requires_every_profile_and_case(self):
        result = self.qualification("full")
        self.assertEqual(result["status"], "qualification-passed")
        self.assertTrue(result["acceptanceQualification"])
        self.assertEqual(result["summary"], {"required": 59, "passed": 59, "failed": 0, "notRun": 0, "skipped": 0})
        self.assertEqual(len({case["caseId"] for case in result["cases"]}), 59)
        self.assertTrue(all(case["required"] for case in result["cases"]))

    def test_http_only_skips_exactly_the_websocket_cases(self):
        result = self.qualification("http-only")
        self.assertEqual(result["status"], "qualification-passed")
        self.assertFalse(result["acceptanceQualification"])
        self.assertEqual(result["summary"], {"required": 35, "passed": 35, "failed": 0, "notRun": 0, "skipped": 24})
        for row in result["cases"]:
            websocket = row["coverage"].startswith("websocket-")
            self.assertEqual(websocket, row["status"] == "skipped")
            if websocket:
                self.assertFalse(row["required"])
                self.assertEqual(row["reason"], "outside-scope")

    def test_case_failure_fails_each_scope_that_requires_it(self):
        for scope in ("full", "http-only"):
            for status in ("mismatch", "adapter-error"):
                with self.subTest(scope=scope, status=status):
                    def fault(profile, assets, invocation):
                        rows = self.passing_profile(profile, assets, invocation)
                        if profile == "http-staged-v1":
                            rows[0] = {**rows[0], "status": status, "detail": "seeded failure"}
                        return rows

                    result = self.qualification(scope, fault)
                    self.assertEqual(result["status"], "qualification-failed")
                    self.assertFalse(result["acceptanceQualification"])
                    self.assertEqual(result["summary"]["failed"], 1)
                    self.assertIn("seeded failure", [row.get("detail") for row in result["cases"]])

    def test_required_profiles_cannot_report_partial_or_unexpected_results(self):
        for fault in ("empty", "missing", "duplicate", "extra", "skipped", "wrong-profile-case"):
            with self.subTest(fault=fault):
                def alter(profile, assets, invocation):
                    rows = self.passing_profile(profile, assets, invocation)
                    if profile != "websocket-session-v1":
                        return rows
                    if fault == "empty":
                        return []
                    if fault == "missing":
                        return rows[1:]
                    if fault == "duplicate":
                        return [rows[1], *rows[1:]]
                    if fault == "extra":
                        return [*rows, {"caseId": "websocket/session-unknown", "status": "pass"}]
                    if fault == "skipped":
                        return [{**rows[0], "status": "skipped"}, *rows[1:]]
                    return [{"caseId": "websocket/staged-reconnect", "status": "pass"}, *rows[1:]]

                result = self.qualification("full", alter)
                self.assertEqual(result["status"], "qualification-failed")
                self.assertFalse(result["acceptanceQualification"])
                self.assertEqual(result["summary"]["required"], 59)
                self.assertEqual(result["summary"]["skipped"], 0)
                self.assertEqual(len(result["cases"]), 59)
                self.assertTrue(result["profileErrors"])
                if fault == "extra":
                    self.assertEqual(result["summary"]["passed"], 59)
                else:
                    self.assertGreater(result["summary"]["notRun"], 0)

    def test_missing_websocket_dependency_blocks_full_scope(self):
        def missing(profile, assets, invocation):
            if profile.startswith("websocket-"):
                raise gate.MissingWebSocketDependency("missing dependency")
            return self.passing_profile(profile, assets, invocation)

        result = self.qualification("full", missing)
        self.assertEqual(result["status"], "qualification-failed")
        self.assertFalse(result["acceptanceQualification"])
        self.assertEqual(result["summary"], {"required": 59, "passed": 35, "failed": 0, "notRun": 24, "skipped": 0})
        self.assertEqual(len(result["profileErrors"]), 3)

    def test_gate_plan_rejects_edits_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            lane = Path(directory)
            plan = lane / gate.PLAN
            plan.parent.mkdir()
            plan.write_bytes((run_poem.LANE / gate.PLAN).read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "qualification plan SHA-256 mismatch"):
                gate.load_plan(lane)

    def test_public_cli_exit_and_receipt(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                def public_profile(profile, assets, invocation):
                    rows = self.passing_profile(profile, assets, invocation)
                    if fail and profile == "websocket-session-v1":
                        return rows[1:]
                    return rows

                stdout = io.StringIO()
                options = [
                    "run_poem.py", "--specs-root", "unused", "--sut", "adapter --token private-value",
                    "--qualify", "full", "--implementation-revision", "a" * 40, "--adapter-revision", "b" * 64,
                ]
                with patch.object(sys, "argv", options), patch.object(run_poem, "verify_specification"), \
                        patch.object(gate, "run_public_profile", side_effect=public_profile), redirect_stdout(stdout):
                    self.assertEqual(run_poem.main(), 1 if fail else 0)
                result = json.loads(stdout.getvalue())
                self.assertEqual(result["snapshotId"], run_poem.SNAPSHOT)
                self.assertEqual(result["snapshotManifestSha256"], run_poem.MANIFEST_SHA256)
                self.assertEqual(result["qualificationPlanSha256"], gate.PLAN_SHA256)
                self.assertRegex(result["runnerSourcesSha256"], r"^[0-9a-f]{64}$")
                self.assertEqual(result["implementationRevision"], "a" * 40)
                self.assertEqual(result["adapterRevision"], "b" * 64)
                self.assertEqual(result["acceptanceQualification"], not fail)
                self.assertNotIn("private-value", stdout.getvalue())

    def test_cli_rejects_transport_overrides_next_and_missing_revisions(self):
        command = ["run_poem.py", "--specs-root", "unused", "--sut", "adapter", "--qualify", "full"]
        revisions = ["--implementation-revision", "a" * 40, "--adapter-revision", "b" * 64]
        for options, message in (
            (command, "requires --implementation-revision"),
            (command + revisions[:-1] + ["main"], "requires --adapter-revision"),
            (command + revisions + ["--transport", "http"], "selects its own transports"),
            (command + revisions + ["--snapshot", run_poem.NEXT_SNAPSHOT], f"--sut requires {run_poem.SNAPSHOT}"),
            (command + revisions + ["--session"], "not allowed with argument"),
        ):
            with self.subTest(options=options), patch.object(sys, "argv", options):
                stderr = io.StringIO()
                with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                    run_poem.main()
                self.assertEqual(raised.exception.code, 2)
                self.assertIn(message, stderr.getvalue())

    def test_case_deadline_does_not_emit_adapter_arguments_in_diagnostics(self):
        invocation = Invocation(
            [sys.executable, "-c", "import os,time; os.close(1); time.sleep(5)", "private-value"],
            None, os.environ.copy(), 0.3,
        )
        rows = run_cases(invocation, [("test-deadline", lambda adapter: adapter.finish(), ())])
        self.assertEqual(rows[0]["status"], "adapter-error")
        self.assertIn("deadline", rows[0]["detail"])
        self.assertNotIn("private-value", rows[0]["detail"])

    def test_launch_diagnostics_do_not_expose_private_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "private-value")
            for command, cwd in (([missing], None), ([sys.executable], missing)):
                with self.subTest(command=command, cwd=cwd):
                    invocation = Invocation(command, cwd, os.environ.copy(), 1)
                    rows = run_cases(invocation, [("test-launch", lambda adapter: adapter.finish(), ())])
                    self.assertEqual(rows[0]["status"], "adapter-error")
                    self.assertIn("could not start adapter", rows[0]["detail"])
                    self.assertNotIn("private-value", rows[0]["detail"])
