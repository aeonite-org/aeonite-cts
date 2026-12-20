"""Reader gate inventory and negative controls for the experimental cutover."""

import copy
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from runners import aes_header_cutover_reader_gate as gate
from runners import run_aes_header_cutover as candidate


class HeaderCutoverReaderGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.suite, _ = candidate.load()

    def test_reader_gate_covers_only_read_operations_without_round_trip(self):
        ids = gate.reader_cases(self.suite)
        self.assertEqual(len(ids), 18)
        self.assertNotIn("overlap-legacy-mode", ids)
        self.assertEqual({case["operation"] for case in self.suite["tests"]
                          if case["id"] in ids}, gate.READ_OPERATIONS)

    def test_added_read_case_requires_review_of_gate_inventory(self):
        suite = copy.deepcopy(self.suite)
        added = copy.deepcopy(next(case for case in suite["tests"]
                                   if case["id"] == "missing-input-mapping"))
        added["id"] = "new-reader-case"
        suite["tests"].append(added)
        with self.assertRaisesRegex(ValueError, "does not cover"):
            gate.reader_cases(suite)

    def test_writer_expectation_cannot_enter_reader_gate(self):
        suite = copy.deepcopy(self.suite)
        selected = next(case for case in suite["tests"]
                        if case["id"] == "overlap-revised-literal-mode")
        selected["expected"]["canonical_round_trip"] = ["film_hex"]
        with self.assertRaisesRegex(ValueError, "requires encoding"):
            gate.reader_cases(suite)

    def test_unexpected_adapter_writer_operation_is_blocked_before_call(self):
        with self.assertRaisesRegex(ValueError, "writer operation"):
            gate.invoke_reader(candidate, ["never-run"], None, 5, candidate.Cancellation(),
                               {"fixture": {"operation": "encode-carrier"}})

    def test_saved_receipts_are_pinned_to_this_reader_gate(self):
        expected = gate.reader_cases(self.suite)
        root = Path(__file__).resolve().parents[1]
        runner_hash = gate.hash_file(Path(gate.__file__))
        for language in ("typescript", "rust"):
            with self.subTest(language=language):
                path = root / f"cts/aes/v1/results/header-cutover-0.1/reader-only/{language}.json"
                receipt = json.loads(path.read_text())
                result = receipt["result"]
                self.assertEqual(result["reader_runner_sha256"], runner_hash)
                self.assertEqual(result["manifest_sha256"], gate.MANIFEST_SHA256)
                self.assertEqual(result["suite_sha256"], gate.SUITE_SHA256)
                self.assertEqual(result["candidate_runner_sha256"], gate.CANDIDATE_RUNNER_SHA256)
                self.assertEqual(result["selected_cases"], len(expected))
                self.assertEqual([case["id"] for case in result["cases"]], list(expected))
                self.assertEqual({case["status"] for case in result["cases"]}, {"pass"})
                self.assertEqual(result["adapter_calls"], 24)
                self.assertFalse(result["stable_conformance_claim"])

    def test_incorrect_reader_outcome_is_rejected(self):
        def incorrect(_request):
            return {"ok": True, "errors": [], "warnings": [], "result": {}}
        run = candidate.Run(self.manifest, self.suite, incorrect)
        outcomes = run.execute(gate.reader_cases(self.suite))
        self.assertTrue(any(case["status"] == "mismatch" for case in outcomes))
        self.assertNotEqual({case["status"] for case in outcomes}, {"pass"})

    def test_self_consistent_changed_snapshot_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            suite_path = root / candidate.SUITE_FILE
            suite_path.parent.mkdir(parents=True)
            suite = copy.deepcopy(self.suite)
            changed = next(case for case in suite["tests"]
                           if case["id"] == "partial-body-complete-header")
            changed["expected"]["ok"] = False
            suite_path.write_text(json.dumps(suite))
            manifest = copy.deepcopy(self.manifest)
            manifest["suites"][0]["content_sha256"] = candidate.sha256(suite_path.read_bytes())
            manifest_path = root / candidate.MANIFEST.name
            manifest_path.write_text(json.dumps(manifest))
            with mock.patch.object(gate, "MANIFEST_PATH", manifest_path), redirect_stderr(io.StringIO()):
                self.assertEqual(gate.main(["--check"]), 2)

    def test_changed_runner_is_rejected_before_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runners = root / "runners"
            runners.mkdir()
            (runners / "__init__.py").write_text("")
            shutil.copy2(Path(gate.__file__), runners / "aes_header_cutover_reader_gate.py")
            altered = Path(candidate.__file__).read_text() + '\nprint("IMPORT_SIDE_EFFECT")\n'
            (runners / "run_aes_header_cutover.py").write_text(altered)
            manifest = root / "cts/aes/v1/aes-header-cutover-cts.v1.next.json"
            manifest.parent.mkdir(parents=True)
            shutil.copy2(gate.MANIFEST_PATH, manifest)
            suite = manifest.parent / "suites/header-projection-cutover.json"
            suite.parent.mkdir()
            shutil.copy2(gate.SUITE_PATH, suite)
            result = subprocess.run([sys.executable, "-m", "runners.aes_header_cutover_reader_gate",
                                     "--check"], cwd=root, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn("run_aes_header_cutover.py", result.stderr)
            self.assertNotIn("IMPORT_SIDE_EFFECT", result.stdout)

    def test_changed_manifest_is_hashed_without_read_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "changed.json"
            manifest.write_bytes(b"changed" * 20_000)
            with mock.patch.object(gate, "MANIFEST_PATH", manifest), mock.patch.object(
                    Path, "read_bytes", side_effect=AssertionError("whole-file read")):
                with self.assertRaisesRegex(ValueError, "changed.json"):
                    gate.pinned_inputs()


if __name__ == "__main__":
    unittest.main()
