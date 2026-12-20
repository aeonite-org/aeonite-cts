"""Reader gate inventory and negative controls for the experimental cutover."""

import copy
import json
from pathlib import Path
import unittest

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
            gate.invoke_reader(["never-run"], None, 5, candidate.Cancellation(),
                               {"fixture": {"operation": "encode-carrier"}})

    def test_saved_receipts_are_pinned_to_this_reader_gate(self):
        expected = gate.reader_cases(self.suite)
        root = Path(__file__).resolve().parents[1]
        runner_hash = candidate.sha256(Path(gate.__file__).read_bytes())
        for language in ("typescript", "rust"):
            with self.subTest(language=language):
                path = root / f"cts/aes/v1/results/header-cutover-0.1/reader-only/{language}.json"
                receipt = json.loads(path.read_text())
                result = receipt["result"]
                self.assertEqual(result["reader_runner_sha256"], runner_hash)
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


if __name__ == "__main__":
    unittest.main()
