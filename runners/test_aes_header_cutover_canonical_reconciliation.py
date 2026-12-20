"""Guard the post-merge replay record against the unchanged 0.1 candidate."""

import hashlib
import json
from pathlib import Path
import unittest

from runners import aes_header_cutover_reader_gate as reader_gate

ROOT = Path(__file__).resolve().parents[1]
AES = ROOT / "cts/aes/v1"
RESULTS = AES / "results/header-cutover-0.1"
CANONICAL_SOURCES = {
    "sources/aes/v1/aes-events-v1.aeon": "823eb14b2d25fc538e4c9cb04dda4bf236a95d9471c49388f63e3182f7d7876a",
    "sources/aes/v1/telex-aes-v1.aeon": "331c4d8cc688cdf8bf37b23dfc2df9b31fddb12efe7c8f98f9705a186f6547c7",
    "sources/aes/v1/film-aes-v1.aeon": "e4d807319c8d444812cb9bcc12f4026f26048e21b9becd8ada8a05a64f0838fb",
    "sources/aes/v1/aes-compatibility-v1.aeon": "7171ccb9641f5743cce51d588a08ed19a56e2897371baaead0a30df18079abe7",
    "sources/aes/v1/aes-integrity-v1.aeon": "979061c1882a754d5adb4f4b324b485258fa38483790fd106b11bbb5858c632d",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CanonicalReconciliation(unittest.TestCase):
    def test_replay_retains_candidate_identity_and_observations(self):
        record = read(RESULTS / "canonical-reconciliation.json")
        manifest_path = AES / "aes-header-cutover-cts.v1.next.json"
        manifest = read(manifest_path)
        suite_path = AES / manifest["suites"][0]["file"]
        suite = read(suite_path)
        candidate = record["candidate"]
        self.assertEqual(record["kind"], "experimental-aes-header-canonical-spec-reconciliation")
        self.assertFalse(record["stable_conformance_claim"])
        self.assertEqual(record["canonical_specs"]["merge_revision"],
                         "08397dcbd5a77ab3357906befac4757b9c07496e")
        self.assertEqual(record["canonical_specs"]["tree"],
                         "7f4dce2f36cd3f9831565841fd588e3fd6d51df9")
        self.assertEqual(record["canonical_specs"]["sources_sha256"], CANONICAL_SOURCES)
        self.assertEqual(record["implementation"]["revision"],
                         "6428420318f518089fa976aa47f3b3439d6137c1")
        self.assertEqual(record["implementation"]["tree"],
                         "254feb8db029326507b7557e7f8d3a7103eaf73c")
        self.assertEqual(record["implementation"]["rust_aes_provider_revision"],
                         "33c176eaaf63de7293760e0c41f1dd0daa81a349")
        self.assertEqual(candidate["execution_revision"],
                         "68554ccef8d33727c1305887e493522e88917d62")
        self.assertEqual(candidate["historical_proposal_revision"],
                         manifest["meta"]["specification_revision"])
        self.assertEqual(candidate["snapshot_id"], manifest["meta"]["snapshot_id"])
        self.assertEqual(candidate["suite_cases"], len(suite["tests"]))
        self.assertEqual(candidate["manifest_sha256"], digest(manifest_path))
        self.assertEqual(candidate["suite_sha256"], digest(suite_path))
        self.assertEqual(candidate["runner_sha256"],
                         digest(ROOT / "runners/run_aes_header_cutover.py"))
        self.assertEqual(candidate["reader_gate_sha256"], digest(Path(reader_gate.__file__)))
        self.assertEqual(candidate["default_selection"], "exclude")
        self.assertEqual(set(record["runs"]), {"typescript", "rust"})
        for language, item in record["runs"].items():
            archived_full = read(RESULTS / f"{language}.json")
            archived_reader = read(RESULTS / "reader-only" / f"{language}.json")
            self.assertEqual(record["implementation"]["revision"], archived_full["aeon_revision"])
            self.assertEqual(record["implementation"]["tree"], archived_full["aeon_tree"])
            self.assertEqual(item["adapter_source"], archived_full["adapter_source_path"])
            self.assertEqual(item["adapter_source_sha256"], archived_full["adapter_source_sha256"])
            self.assertEqual(item["build_command"], archived_full["build_command"])
            self.assertEqual(set(item["runs"]), {"full", "reader"})
            for scope, archived, count, calls, ids in (
                ("full", archived_full, 37, 139,
                 [case["id"] for case in suite["tests"]]),
                ("reader", archived_reader, 18, 24,
                 list(reader_gate.READER_CASE_IDS)),
            ):
                with self.subTest(language=language, scope=scope):
                    run = item["runs"][scope]
                    result = run["result"]
                    self.assertEqual(run["exit_code"], 0)
                    self.assertEqual(run["command"], archived["runner_command"])
                    self.assertEqual(result, archived["result"])
                    self.assertEqual(result["manifest_sha256"], candidate["manifest_sha256"])
                    self.assertEqual(result["suite_sha256"], candidate["suite_sha256"])
                    self.assertEqual(result["specification_revision"],
                                     candidate["historical_proposal_revision"])
                    self.assertFalse(result["stable_conformance_claim"])
                    self.assertEqual(len(result["cases"]), count)
                    self.assertEqual(result["adapter_calls"], calls)
                    self.assertEqual([case["id"] for case in result["cases"]], ids)
                    self.assertEqual({case["status"] for case in result["cases"]}, {"pass"})


if __name__ == "__main__":
    unittest.main()
