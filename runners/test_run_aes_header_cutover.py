"""Exercise candidate dispatch and regression controls with test-only adapters."""

import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import run_aes_header_cutover as cts


def envelope(result, ok=True, code="TEST_REJECTION"):
    errors = [] if ok else [{"code": code, "path": None, "span": None, "phase": None}]
    return {"ok": ok, "errors": errors, "warnings": [], "result": result}


class CandidateDispatch(unittest.TestCase):
    def setUp(self):
        self.manifest, self.suite, _ = cts.load()
        self.cases = {case["id"]: case for case in self.suite["tests"]}
        self.requests = []
        self.mutation = None
        self.runner = cts.Run(self.manifest, self.suite, self.observe)

    def observe(self, request):
        self.requests.append(request)
        case = self.cases[request["case_id"]]
        fixture = request["fixture"]
        operation, expected = fixture["operation"], case["expected"]

        # These canned replies exercise harness assertions only.
        if case["operation"] == "project-source":
            label = "legacy" if fixture["mapping_revision"] == self.runner.revision("legacy") else "revised"
            projection = expected[label]
            if operation == "project-source":
                if projection.get("ok") is False:
                    response = envelope({"stage": projection["stage"]}, False,
                                        projection["diagnostic_code"])
                else:
                    response = envelope({"native_addresses": expected["native_addresses"],
                                         "records": projection["records"]})
            elif operation == "encode-carrier":
                response = envelope({"wire": projection[fixture["carrier"]]})
            else:
                response = envelope({"stream": {
                    "profile": case["input"]["profile"], "projection": case["input"]["projection"],
                    "profile_explicit": True, "projection_explicit": True, "records": projection["records"],
                }})
        elif operation == "encode-carrier":
            response = envelope({"wire": self.suite["assets"]["mode-overlap"][fixture["carrier"]]})
        else:
            result = {key: value for key, value in expected.items()
                      if key not in {"ok", "diagnostic_code", "stream_asset", "canonical_round_trip"}}
            if "stream_asset" in expected:
                result["stream"] = self.suite["assets"][expected["stream_asset"]]["stream"]
            if fixture.get("carrier") in expected.get("canonical_round_trip", []):
                result["stream"] = self.suite["assets"][case["input"]["asset"]]["stream"]
            response = envelope(result, expected["ok"], expected.get("diagnostic_code", "TEST_REJECTION"))

        # For the adversarial tests, copies keep the pinned fixture input immutable.
        if self.mutation is not None:
            response = json.loads(json.dumps(response))
            self.mutation(request, response)
        return response

    def test_full_dispatch_uses_observed_bytes_and_external_pins(self):
        outcomes = self.runner.execute(None)
        self.assertEqual(len(outcomes), 37)
        self.assertEqual({row["status"] for row in outcomes}, {"pass"})
        self.assertEqual(len(self.requests), 139)
        self.assertEqual(len([r for r in self.requests if r["fixture"]["operation"] == "decode-carrier"]), 42)
        duplicate_requests = [r["fixture"] for r in self.requests
                              if r["case_id"] == "named-header-duplicate-decoded-member"]
        self.assertEqual(len(duplicate_requests), 2)
        self.assertTrue(all(request["operation"] == "project-source"
                            for request in duplicate_requests))
        self.assertTrue(all(set(request) == {"lane", "case_id", "fixture", "policy"} for request in self.requests))
        self.assertTrue(all("expected" not in request["fixture"] for request in self.requests))
        overlap = self.suite["assets"]["mode-overlap"]
        for label, expected_pin in (
            ("missing-input-mapping", None), ("unknown-input-mapping", "f" * 40),
            ("legacy-input-revised-route-overlap", self.runner.revision("legacy")),
        ):
            requests = [r["fixture"] for r in self.requests if r["case_id"] == label]
            self.assertEqual(len(requests), 2)
            for request in requests:
                carrier = request["carrier"]
                self.assertEqual(request["wire"], overlap[carrier])
                self.assertEqual(request["input_mapping_revision"], expected_pin)
                self.assertEqual(request["route_mapping_revision"], self.runner.revision("revised"))
                self.assertNotIn("stream", request)
        no_projection = next(r["fixture"] for r in self.requests
                             if r["case_id"] == "header-without-document-projection")
        self.assertIsNone(no_projection["projection"])

    def test_decoders_receive_actual_carrier_output_and_compare_full_streams(self):
        def wrong_plane(request, response):
            fixture = request["fixture"]
            if fixture["operation"] == "decode-carrier" and fixture["carrier"] == "film_hex":
                row = response["result"]["stream"]["records"][0]
                row["path"] = row.pop("header")

        self.mutation = wrong_plane
        results = self.runner.execute(["equivalent-header-spellings"])
        self.assertEqual([result["status"] for result in results], ["mismatch", "mismatch", "blocked"])
        for call in [r for r in self.requests if r["fixture"]["operation"] == "decode-carrier"]:
            payload = call["fixture"]
            self.assertNotIn("stream", payload)
            self.assertIn("wire", payload)

    def test_admission_reprojection_and_staging_fail_on_wrong_observations(self):
        controls = [
            ("legacy-input-revised-route-overlap", "diagnostic code", "code", "AES_INVALID_HEADER_PATH"),
            ("overlap-legacy-mode", "stream", "stream", {}),
            ("reproject-tagged-nodes-forward", "records", "records", []),
            ("tagged-node-on-matching-layout", "stream", "stream", {}),
            ("cross-cutover-integrity-needs-revision-binding", "stage", "stage", "aes"),
            ("late-header-discards-staged-output", "released_bytes", "released_bytes", False),
        ]
        for case_id, detail, field, bad in controls:
            with self.subTest(case=case_id):
                def modify(request, response):
                    if field == "stream" and "stream" not in response["result"]:
                        return
                    target = response["errors"][0] if field == "code" else response["result"]
                    target[field] = bad

                self.mutation = modify
                (result,) = self.runner.execute([case_id])
                self.assertEqual(result["status"], "mismatch")
                self.assertIn(detail, result["detail"])

    def test_frozen_round_trip_uses_returned_stream_and_requires_exact_bytes(self):
        def change_wire(request, response):
            if request["fixture"]["operation"] == "encode-carrier":
                response["result"]["wire"] += "00"

        self.mutation = change_wire
        (result,) = self.runner.execute(["overlap-legacy-mode"])
        self.assertEqual(result["status"], "mismatch")
        self.assertIn("frozen canonical round trip", result["detail"])
        encode = self.requests[-1]["fixture"]
        self.assertEqual(encode["stream"], self.suite["assets"]["mode-overlap"]["stream"])
        self.assertFalse(encode["stream"]["profile_explicit"])

    def test_modified_fixture_digest_and_empty_decode_list_fail_check(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = base / "manifest.json"
            suite = base / cts.SUITE_FILE
            suite.parent.mkdir()
            suite.write_text("{}", encoding="utf-8")
            manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
            with patch.object(cts, "MANIFEST", manifest_path):
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    cts.load()
                self.suite["tests"][0]["input"]["decode_carriers"] = []
                suite_bytes = json.dumps(self.suite).encode("utf-8")
                suite.write_bytes(suite_bytes)
                self.manifest["suites"][0]["content_sha256"] = cts.sha256(suite_bytes)
                manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "both source carriers"):
                    cts.load()


    def test_rehashed_vacuous_case_selectors_fail_closed(self):
        controls = [
            ("quoted-body-key", "input", "mappings", [], "source mappings"),
            ("quoted-body-key", "expected", "legacy", [], "both source carriers"),
            ("equivalent-header-spellings", "expected", "equal", [], "both carriers"),
            ("overlap-legacy-mode", "expected", "canonical_round_trip", ["typo"], "frozen canonical"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = base / "manifest.json"
            suite_path = base / cts.SUITE_FILE
            suite_path.parent.mkdir()
            with patch.object(cts, "MANIFEST", manifest_path):
                for case_id, plane, key, value, detail in controls:
                    with self.subTest(case=case_id):
                        case = self.cases[case_id]
                        original = case[plane][key]
                        case[plane][key] = value
                        raw = json.dumps(self.suite).encode("utf-8")
                        suite_path.write_bytes(raw)
                        self.manifest["suites"][0]["content_sha256"] = cts.sha256(raw)
                        manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, detail):
                            cts.load()
                        case[plane][key] = original

    def test_malformed_optional_diagnostic_message_is_protocol_error(self):
        def add_bad_message(request, response):
            response["errors"][0]["message"] = {"unexpected": "object"}

        self.mutation = add_bad_message
        (result,) = self.runner.execute(["legacy-rejects-revised-bare-address"])
        self.assertEqual(result["status"], "adapter-error")
        self.assertIn("invalid adapter rejection diagnostic", result["detail"])


@unittest.skipUnless(os.name == "posix", "adapter transport requires POSIX")
class AdapterProcess(unittest.TestCase):
    def cli(self, source, timeout=2):
        cmd = shlex.join([sys.executable, "-c", source])
        return subprocess.run(
            [sys.executable, str(Path(cts.__file__)), "--sut", cmd, "--timeout", str(timeout),
             "--case", "partial-body-complete-header"], capture_output=True, text=True, timeout=8,
        )

    def test_subprocess_receives_eof_and_reports_subset_pass(self):
        source = (
            "import json, sys\n"
            "data = json.load(sys.stdin)\n"
            "assert data['fixture']['profile'] == 'aes.partial.v1'\n"
            "assert data['case_id'] == 'partial-body-complete-header'\n"
            "print(json.dumps({'ok':True,'errors':[],'warnings':[],'result':{}}))\n"
        )
        child = self.cli(source)
        self.assertEqual(child.returncode, 0, child.stderr)
        result = json.loads(child.stdout)
        self.assertEqual(result["status"], "subset-passed")
        self.assertFalse(result["stable_conformance_claim"])
        self.assertEqual(result["adapter_calls"], 1)

    def test_exit_deadline_omits_adapter_arguments_from_report(self):
        adapter = "import os, time; os.close(1); time.sleep(5)"
        cmd = shlex.join([sys.executable, "-c", adapter, "--token=synthetic-test-argument"])
        child = subprocess.run(
            [sys.executable, str(Path(cts.__file__)), "--sut", cmd, "--timeout", "0.5",
             "--case", "partial-body-complete-header"],
            capture_output=True, text=True, timeout=8,
        )
        self.assertEqual(child.returncode, 2, child.stderr)
        self.assertNotIn("synthetic-test-argument", child.stdout)
        self.assertEqual(json.loads(child.stdout)["cases"][0]["detail"],
                         "adapter did not exit before deadline")

    def test_sigterm_stops_the_active_adapter(self):
        with tempfile.TemporaryDirectory() as directory:
            ready = Path(directory) / "ready"
            leaked = Path(directory) / "leaked"
            adapter = (
                "from pathlib import Path; import sys,time; "
                "Path(sys.argv[1]).touch(); time.sleep(1.2); Path(sys.argv[2]).touch()"
            )
            command = shlex.join([sys.executable, "-c", adapter, str(ready), str(leaked)])
            with subprocess.Popen(
                [sys.executable, str(Path(cts.__file__)), "--sut", command,
                 "--case", "partial-body-complete-header"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ) as runner:
                deadline = time.monotonic() + 2
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                runner.send_signal(signal.SIGTERM)
                _, stderr = runner.communicate(timeout=4)
                self.assertTrue(ready.exists(), "adapter did not start")
                self.assertEqual(runner.returncode, 143, stderr)
                self.assertIn("run cancelled", stderr)
            time.sleep(1.3)
            self.assertFalse(leaked.exists(), "adapter continued after cancellation")

    def test_unrepresentable_timeout_is_a_harness_error(self):
        child = self.cli("print('never used')", timeout="1e100")
        self.assertEqual(child.returncode, 2)
        self.assertIn("at most 300 seconds", child.stderr)
        self.assertNotIn("Traceback", child.stderr)

    def test_bad_output_and_timeout_are_adapter_errors(self):
        for source, detail in [
            ("print('x' * 1000000)", "byte limit"),
            ("import sys; sys.exit(1)", "exited nonzero"),
            ("print('{\"ok\":true,\"ok\":false}')", "duplicate JSON key"),
            ("print('{}\\n{}')", "Extra data"),
            ("import time; time.sleep(5)", "deadline"),
        ]:
            with self.subTest(source=source):
                child = self.cli(source, timeout=0.5)
                self.assertEqual(child.returncode, 2, child.stderr)
                result = json.loads(child.stdout)
                self.assertEqual(result["status"], "adapter-error")
                self.assertIn(detail, result["cases"][0]["detail"])
