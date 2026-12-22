import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run_poem


class PoemCorpusTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.lane = Path(scratch.name) / "poem"
        shutil.copytree(run_poem.LANE, self.lane)
        manifest, self.corpus = run_poem.load_snapshot(self.lane, run_poem.SNAPSHOT)
        self.assets = manifest["assets"]

    def test_all_selected_assets_are_verified(self):
        assets = run_poem.verify_corpus(self.corpus, self.assets)
        self.assertEqual(len(assets), 19)
        self.assertEqual(assets["vectors/websocket/handoff-full.txt"][-4:], b"full")
        self.assertTrue(assets["vectors/websocket/handoff-full-trailing-lf.txt"].endswith(b"\n"))

    def test_changed_fixture_with_same_length_fails(self):
        target = self.corpus / "vectors/http/read-request.telex"
        data = target.read_bytes()
        target.write_bytes(data[:-1] + b"X")
        with self.assertRaisesRegex(ValueError, "read-request.telex: SHA-256 mismatch"):
            run_poem.verify_corpus(self.corpus, self.assets)

    def test_overlong_fixture_fails_at_the_pinned_length(self):
        target = self.corpus / "vectors/websocket/handoff-full.txt"
        with target.open("ab") as stream:
            stream.write(b"x" * 8192)
        with self.assertRaisesRegex(ValueError, "expected 57 bytes, received 58"):
            run_poem.verify_corpus(self.corpus, self.assets)

    def test_path_validation_precedes_reads(self):
        self.assets[-1]["file"] = "vectors/http/../../LICENSE"
        with self.assertRaisesRegex(ValueError, "invalid or duplicate asset path"):
            run_poem.verify_corpus(self.corpus, self.assets)

    def test_nested_manifest_pin_must_agree_with_asset(self):
        name = "vectors/websocket/manifest.json"
        target = self.corpus / name
        manifest = json.loads(target.read_bytes())
        manifest["files"]["websocket/handoff-full.txt"]["sha256"] = "0" * 64
        changed = json.dumps(manifest).encode()
        target.write_bytes(changed)
        pin = next(asset for asset in self.assets if asset["file"] == name)
        pin.update(bytes=len(changed), content_sha256=hashlib.sha256(changed).hexdigest())
        with self.assertRaisesRegex(ValueError, "handoff-full.txt: conflicting fixture pin"):
            run_poem.verify_corpus(self.corpus, self.assets)

    def test_stable_manifest_rejects_changed_bytes(self):
        path = self.lane / run_poem.MANIFEST
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "stable POEM manifest SHA-256 mismatch"):
            run_poem.load_snapshot(self.lane, run_poem.SNAPSHOT)

    def test_next_manifest_cannot_claim_stable_snapshot(self):
        path = self.lane / run_poem.NEXT_MANIFEST
        path.write_bytes((self.lane / run_poem.MANIFEST).read_bytes())
        with self.assertRaisesRegex(ValueError, "unexpected POEM snapshot ID"):
            run_poem.load_snapshot(self.lane, run_poem.NEXT_SNAPSHOT)

    def test_header_mapping_is_bound_to_the_selected_snapshot(self):
        stable = run_poem.verify_corpus(self.corpus, self.assets)
        manifest, corpus = run_poem.load_snapshot(self.lane, run_poem.NEXT_SNAPSHOT)
        current = run_poem.verify_corpus(corpus, manifest["assets"])
        for name, data in stable.items():
            if name.endswith((".telex", ".bin")):
                with self.subTest(name=name):
                    expected = data.replace(b'header=$.["aeon:poem"]', b"header=$.poem")
                    self.assertEqual(current[name], expected)

    def test_stable_corpus_is_independent_of_next(self):
        _, next_corpus = run_poem.load_snapshot(self.lane, run_poem.NEXT_SNAPSHOT)
        self.assertEqual(next_corpus, self.lane / "corpus")
        (next_corpus / "vectors/http/read-request.telex").unlink()
        (self.lane / run_poem.NEXT_MANIFEST).unlink()
        manifest, corpus = run_poem.load_snapshot(self.lane, run_poem.SNAPSHOT)
        self.assertEqual(len(run_poem.verify_corpus(corpus, manifest["assets"])), 19)


class PoemGitInputsTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Path(scratch.name).resolve()
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args])

    def commit(self, path, data):
        source = self.repo / path
        source.parent.mkdir(parents=True)
        source.write_bytes(data)
        self.git("add", path)
        self.git("-c", "commit.gpgsign=false", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "pin source")
        return self.git("rev-parse", "HEAD").decode("ascii").strip()

    def test_check_reads_the_pinned_git_blob(self):
        data = b"pinned source\n"
        revision = self.commit(run_poem.SPEC_SOURCE, data)
        (self.repo / run_poem.SPEC_SOURCE).write_bytes(b"changed working copy\n")
        pin = {"source": run_poem.SPEC_SOURCE, "bytes": len(data), "source_sha256": hashlib.sha256(data).hexdigest()}
        run_poem.verify_specification(self.repo, revision, pin)
        pin["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            run_poem.verify_specification(self.repo, revision, pin)

    def test_reference_staging_ignores_local_archive_attributes(self):
        path = run_poem.REFERENCE_RUNNER
        data = b"#!/bin/sh\nexit 0\n"
        revision = self.commit(path, data)
        self.git("config", "core.autocrlf", "true")
        (self.repo / ".git/info/attributes").write_text(f"{path} export-ignore\n", encoding="utf-8")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory).resolve()
            run_poem.stage_reference(self.repo, revision, target)
            self.assertEqual((target / path).read_bytes(), data)

    def test_reference_replay_accepts_the_pinned_public_copy(self):
        revision = self.commit(run_poem.REFERENCE_RUNNER, b"public source\n")
        tree = self.git("rev-parse", "HEAD^{tree}").decode("ascii").strip()
        with patch.multiple(run_poem, PUBLIC_REFERENCE=revision, PUBLIC_REFERENCE_TREE=tree):
            self.assertEqual(run_poem.reference_replay_revision(self.repo, run_poem.SNAPSHOT_REFERENCE), revision)

    def test_reference_replay_rejects_a_different_public_tree(self):
        revision = self.commit(run_poem.REFERENCE_RUNNER, b"different source\n")
        with patch.object(run_poem, "PUBLIC_REFERENCE", revision):
            with self.assertRaisesRegex(ValueError, "reference tree differs"):
                run_poem.reference_replay_revision(self.repo, run_poem.SNAPSHOT_REFERENCE)

    def test_reference_replay_keeps_the_snapshot_pin_when_public_copy_is_missing(self):
        self.assertEqual(
            run_poem.reference_replay_revision(self.repo, run_poem.SNAPSHOT_REFERENCE),
            run_poem.SNAPSHOT_REFERENCE,
        )


class PoemReplayTotalsTests(unittest.TestCase):
    def node_results(self, totals):
        return [
            f"# {field} {value}"
            for count in totals
            for field, value in (("tests", count), ("pass", count), ("fail", 0),
                                 ("cancelled", 0), ("skipped", 0), ("todo", 0))
        ]

    def rust_results(self):
        return [
            f"test result: ok. {count} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s"
            for count in (4, 2, 14, 9, 13, 0)
        ]

    def test_complete_reference_execution(self):
        run_poem.verify_reference_totals(self.node_results((120, 72)) + self.rust_results())

    def test_reject_successful_node_file_wrappers(self):
        with self.assertRaisesRegex(ValueError, "incomplete Node reference results"):
            run_poem.verify_reference_totals(self.node_results((6, 4)) + self.rust_results())

    def test_reject_missing_native_rust_results(self):
        with self.assertRaisesRegex(ValueError, "incomplete Rust reference results"):
            run_poem.verify_reference_totals(self.node_results((120, 72)) + self.rust_results()[1:])
