"""Protect the canonical target selection and its distinct source pins."""

import json
from pathlib import Path
import tempfile
import unittest

import run_aes_header_cutover_canonical as canonical


class CanonicalTarget(unittest.TestCase):
    def test_loads_merged_contract_and_original_suite(self):
        manifest, suite, _ = canonical.load(
            canonical.CANONICAL_MANIFEST, canonical.CANONICAL_TARGET)
        receipt = json.loads((canonical.ROOT /
            "cts/aes/v1/results/header-cutover-0.1/canonical-reconciliation.json").read_text())
        self.assertEqual(manifest["meta"]["specification_revision"], canonical.CANONICAL_REVISION)
        self.assertEqual(manifest["canonical_contracts"]["sources_sha256"],
                         receipt["canonical_specs"]["sources_sha256"])
        self.assertEqual(len(suite["tests"]), 37)
        self.assertEqual(manifest["header_mappings"]["revised"]["status"], "canonical")

    def test_rejects_proposal_pin_as_canonical(self):
        manifest = json.loads(canonical.CANONICAL_MANIFEST.read_text())
        manifest["header_mappings"]["revised"]["specification_revision"] = (
            "197989f5f30a7181dd57f794f4ffdb96ea02a127")
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", dir=canonical.CANONICAL_MANIFEST.parent) as stream:
            json.dump(manifest, stream)
            stream.flush()
            with self.assertRaisesRegex(ValueError, "canonical source pins"):
                canonical.load(Path(stream.name), canonical.CANONICAL_TARGET)

    def test_rejects_changed_source_digest(self):
        manifest = json.loads(canonical.CANONICAL_MANIFEST.read_text())
        manifest["canonical_contracts"]["sources_sha256"]["sources/aes/v1/telex-aes-v1.aeon"] = "0" * 64
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", dir=canonical.CANONICAL_MANIFEST.parent) as stream:
            json.dump(manifest, stream)
            stream.flush()
            with self.assertRaisesRegex(ValueError, "canonical source pins"):
                canonical.load(Path(stream.name), canonical.CANONICAL_TARGET)


if __name__ == "__main__":
    unittest.main()
