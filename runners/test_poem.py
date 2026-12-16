import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import run_poem


class PoemCorpusTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.lane = Path(scratch.name) / "poem"
        shutil.copytree(run_poem.LANE, self.lane)
        self.assets = json.loads((self.lane / run_poem.MANIFEST).read_bytes())["assets"]

    def test_all_selected_assets_are_verified(self):
        assets = run_poem.verify_corpus(self.lane, self.assets)
        self.assertEqual(len(assets), 19)
        self.assertEqual(assets["vectors/websocket/handoff-full.txt"][-4:], b"full")
        self.assertTrue(assets["vectors/websocket/handoff-full-trailing-lf.txt"].endswith(b"\n"))

    def test_changed_fixture_with_same_length_fails(self):
        target = self.lane / "corpus/vectors/http/read-request.telex"
        data = target.read_bytes()
        target.write_bytes(data[:-1] + b"X")
        with self.assertRaisesRegex(ValueError, "read-request.telex: SHA-256 mismatch"):
            run_poem.verify_corpus(self.lane, self.assets)

    def test_overlong_fixture_fails_at_the_pinned_length(self):
        target = self.lane / "corpus/vectors/websocket/handoff-full.txt"
        with target.open("ab") as stream:
            stream.write(b"x" * 8192)
        with self.assertRaisesRegex(ValueError, "expected 57 bytes, received 58"):
            run_poem.verify_corpus(self.lane, self.assets)

    def test_path_validation_precedes_reads(self):
        self.assets[-1]["file"] = "vectors/http/../../LICENSE"
        with self.assertRaisesRegex(ValueError, "invalid or duplicate asset path"):
            run_poem.verify_corpus(self.lane, self.assets)

    def test_nested_manifest_pin_must_agree_with_asset(self):
        name = "vectors/websocket/manifest.json"
        target = self.lane / "corpus" / name
        manifest = json.loads(target.read_bytes())
        manifest["files"]["websocket/handoff-full.txt"]["sha256"] = "0" * 64
        changed = json.dumps(manifest).encode()
        target.write_bytes(changed)
        pin = next(asset for asset in self.assets if asset["file"] == name)
        pin.update(bytes=len(changed), content_sha256=hashlib.sha256(changed).hexdigest())
        with self.assertRaisesRegex(ValueError, "handoff-full.txt: conflicting fixture pin"):
            run_poem.verify_corpus(self.lane, self.assets)


class PoemSpecificationTests(unittest.TestCase):
    def test_check_reads_the_pinned_git_blob(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)

            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args])

            git("init", "-q")
            source = repo / run_poem.SPEC_SOURCE
            source.parent.mkdir(parents=True)
            data = b"pinned source\n"
            source.write_bytes(data)
            git("add", run_poem.SPEC_SOURCE)
            git("-c", "commit.gpgsign=false", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "pin specification")
            revision = git("rev-parse", "HEAD").decode("ascii").strip()
            source.write_bytes(b"changed working copy\n")

            pin = {"source": run_poem.SPEC_SOURCE, "bytes": len(data), "source_sha256": hashlib.sha256(data).hexdigest()}
            run_poem.verify_specification(repo, revision, pin)
            pin["source_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                run_poem.verify_specification(repo, revision, pin)
