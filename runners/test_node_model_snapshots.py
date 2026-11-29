from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


CTS = Path(__file__).resolve().parents[1] / "cts"
SPEC_ID = "aeon-node-model-specs-v1-snapshot-0.1"
SPEC_REVISION = "908e6ba96f67abd44110168f31ea3ae2a4100da3"
TARGETS = (
    ("core", "core-node-model-revision", 12),
    ("aes", "aes-node-model-revision", 6),
    ("canonical", "canonical-node-model-revision", 3),
    ("sansa", "sansa-node-model-revision", 5),
    ("aes", "aes-events-tagged-node-carrier", 9),
    ("telex", "telex-tagged-node-carrier", 3),
    ("film", "film-tagged-node-carrier", 11),
)


class TaggedNodeSnapshotsTest(unittest.TestCase):
    def test_frozen_selection_and_specification_pin(self) -> None:
        for area, stem, expected_count in TARGETS:
            with self.subTest(target=stem):
                version_root = CTS / area / "v1"
                path = version_root / f"{stem}-cts.v1.snapshot-0.2.json"
                manifest = json.loads(path.read_bytes())
                meta = manifest["meta"]
                self.assertEqual(meta["snapshot_id"], f"{stem}-cts-v1-snapshot-0.2")
                self.assertEqual(meta["spec_snapshot_id"], SPEC_ID)
                self.assertEqual(meta["specification_revision"], SPEC_REVISION)
                self.assertEqual(meta["status"], "experimental")
                self.assertEqual(meta["conformance"]["experimental_default"], "exclude")
                self.assertEqual(meta["expected_test_count"], expected_count)
                selected = []
                for suite_ref in manifest["suites"]:
                    suite_path = (version_root / suite_ref["file"]).resolve()
                    self.assertEqual(suite_path.parent, version_root.resolve() / "snapshots/0.2")
                    payload = suite_path.read_bytes()
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), suite_ref["content_sha256"])
                    suite = json.loads(payload)
                    self.assertEqual(suite["id"], suite_ref["id"])
                    excluded = set(suite_ref.get("exclude_tests", []))
                    selected.extend(case["id"] for case in suite["tests"] if case["id"] not in excluded)
                self.assertEqual(len(selected), expected_count)
                self.assertEqual(len(set(selected)), expected_count)
