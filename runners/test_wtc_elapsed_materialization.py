"""Protocol controls, never evidence of a provider implementation."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest

import run_aeonic_temporal_wtc_elapsed_materialization as runner
import wtc_elapsed_protocol as protocol
from wtc_elapsed_materialization_next import v, corpus
from test_wtc_elapsed import response

SPECS = os.environ.get("AEONIC_MATERIALIZATION_SPECS_ROOT")
programs = {p["id"]: p for group in v.cases().values() for p in group}


class Controls(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(len(programs), sum(map(len, v.cases().values())))
        for name, p in programs.items():
            with self.subTest(name=name):
                protocol.verify(response(p), p)
                sent = protocol.envelope(p, {}, {}, v.LANE)
                self.assertNotIn('"expected"', json.dumps(sent))
                for index, item in enumerate(sent["fixture"]["steps"]):
                    if "fromStep" in item:
                        inputs = item["request"]["input"]
                        self.assertIsNone(inputs["instant" if "instant" in inputs else "source"])
                    for field in ["handle", "result"]:
                        wrong = response(p)
                        del wrong["result"][index][field]
                        with self.assertRaises(ValueError):
                            protocol.verify(wrong, p)

    def test_mutations(self):
        p = programs["integration-leap"]
        for path, value in [
            (("result", 1, "result", "value", "literal", "text"), "1972-01-02T00:00:00Z&Etc/UTC"),
            (("result", 1, "result", "work", "authority"), "1"),
            (("result", 1, "result", "value", "instant", "history"), "approximation-declared"),
            (("result", 1, "handle"), 1),
            (("result", 2, "result", "work", "verification"), "1"),
            (("ok",), False),
            (("warnings",), ["extra"]),
        ]:
            obj = target = response(p)
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.assertRaises(ValueError):
                protocol.verify(obj, p)
        for key in ("errors", "ok"):
            p = programs["trust-throw"]
            obj = response(p)
            obj[key] = [] if key == "errors" else True
            with self.assertRaises(ValueError):
                protocol.verify(obj, p)

    def test_directory_matches(self):
        for path, data in corpus().items():
            self.assertEqual((runner.LANE_ROOT / path).read_bytes(), data, path)


@unittest.skipUnless(SPECS, "set AEONIC_MATERIALIZATION_SPECS_ROOT to validate pins")
class Artifact(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(specs_root=Path(SPECS), integration=False, check=False, next=True)

    def test_separate_modes(self):
        def double(envelope):
            self.assertEqual("mapping" in envelope["policy"], self.args.integration)
            return json.dumps(response(programs[envelope["case_id"]]))

        for integration in [False, True]:
            self.args.integration = integration
            report = runner.run(self.args, double)
            self.assertTrue(report["complete_passing_execution"])
            self.assertFalse(report["stable_conformance_claim"])
            self.assertFalse(report["semantic_execution"])
            expected = [p for key, p in programs.items() if key.startswith("integration-") == integration]
            self.assertEqual(report["completed"], len(expected))
            self.assertEqual(report["observations"], sum(len(p["steps"]) for p in expected))
        self.args.check = True
        report = runner.run(self.args, lambda _: self.fail("artifact check launched adapter"))
        self.assertFalse(report["complete_passing_execution"])
        self.assertEqual(report["attempts"], 0)

    def test_fail_closed(self):
        self.args.integration = True

        def missing(_):
            raise FileNotFoundError

        for execute in [missing, lambda _: "{}", lambda _: '{"ok":true,"ok":true}', lambda _: "[]"]:
            r = runner.run(self.args, execute)
            self.assertEqual(r["status"], "failed")
            self.assertFalse(r["complete_passing_execution"])
            self.assertEqual(r["protocol_execution"], execute is not missing)

    def test_missing_and_changed_suites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in corpus().items():
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                (root / name).write_bytes(data)
            path = root / "suites/integration.json"

            def tamper(envelope):
                path.write_text("{}")
                return json.dumps(response(programs[envelope["case_id"]]))

            self.args.integration = True
            with self.assertRaises(ValueError):
                runner.run(self.args, tamper, root)
            self.args.integration = False
            with self.assertRaises(ValueError):
                runner.run(self.args, lambda _: self.fail("bad input"), root)
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                runner.run(self.args, lambda _: self.fail("missing input"), root)

    def test_frozen_protocol_and_integration(self):
        self.args.next = False
        for integration, counts in [(False, (121, 127)), (True, (2, 6))]:
            self.args.integration = integration
            frozen, _, _, meta, _, _, digest = runner.prepare(runner.LANE_ROOT, self.args.specs_root, integration)
            by_id = {p["id"]: p for p in frozen}
            self.assertEqual(digest, runner.FROZEN_SHA256)
            self.assertEqual(meta["target"], runner.LANE + "-v1-snapshot-0.1")

            def replay(envelope):
                self.assertEqual("mapping" in envelope["policy"], integration)
                self.assertNotIn('"expected"', json.dumps(envelope))
                return json.dumps(response(by_id[envelope["case_id"]]))

            report = runner.run(self.args, replay)
            self.assertEqual((report["completed"], report["observations"]), counts)
            self.assertTrue(report["frozen_artifact_execution"])
            for flag in ("provider_execution_verified", "semantic_execution", "stable_conformance_claim"):
                self.assertFalse(report[flag])

        def wrong(envelope):
            obj = json.loads(replay(envelope))
            obj["result"][1]["result"]["value"]["literal"]["text"] = "wrong"
            return json.dumps(obj)

        self.assertFalse(runner.run(self.args, wrong)["frozen_artifact_execution"])
        self.args.check = True
        self.assertFalse(runner.run(self.args)["frozen_artifact_execution"])

    def test_frozen_isolation_and_tamper(self):
        import shutil
        from unittest.mock import patch

        self.args.next = False
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = runner.LANE_ROOT
            shutil.copy(source / runner.FROZEN, root)
            shutil.copytree(source / "snapshots", root / "snapshots")
            # No working manifests or suites, and the mutable generator is unavailable.
            with patch.dict("sys.modules", {"wtc_elapsed_materialization_next": None}):
                runner.prepare(root, self.args.specs_root, False)
            for rel in (runner.FROZEN, "snapshots/0.1/controls.json", "snapshots/0.1/suites/integration.json"):
                path = root / rel
                data = path.read_bytes()
                path.write_bytes(data + b" ")
                with self.assertRaises(ValueError):
                    runner.run(self.args, lambda _: self.fail("launched"), root)
                path.write_bytes(data)

            def tamper(_):
                (root / runner.FROZEN).write_bytes(b"{}")
                return "{}"

            self.args.integration = True
            with self.assertRaises(ValueError):
                runner.run(self.args, tamper, root)

    def test_checker_sources_pinned_before_execution(self):
        import shutil
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "runners").mkdir()
            meta = json.loads((runner.LANE_ROOT / runner.FROZEN).read_bytes())["meta"]
            for path in meta["checker_sha256"]:
                shutil.copy(runner.ROOT / path, root / path)
            with patch.object(runner, "ROOT", root):
                for path in meta["checker_sha256"]:
                    target = root / path
                    data = target.read_bytes()
                    target.write_bytes(b"raise AssertionError('executed')")
                    with self.assertRaises(ValueError):
                        runner.prepare(runner.LANE_ROOT, self.args.specs_root, False)
                    target.write_bytes(data)


class Capture(unittest.TestCase):
    def test_historical_reports_and_manifests(self):
        folder = runner.ROOT / "docs/conformance/wtc-elapsed-materialization-snapshot-0.1"
        index = json.loads((folder / "verification.json").read_bytes())
        archive = runner.LANE_ROOT / "snapshots/0.1"
        pins = index["inputs_at_capture"]

        def captured(path):
            return json.loads(runner.checked(path, pins[str(path.relative_to(runner.ROOT))]))

        frozen = runner.LANE_ROOT / runner.FROZEN
        working = archive / "mutable-manifest-at-capture.json"
        original = captured(archive / "mutable-manifest-before-freeze.json")
        self.assertEqual(original["suites"], captured(working)["suites"])
        for item in original["suites"]:
            runner.checked(archive / item["file"], item["content_sha256"])
        expected = set()
        for target, manifest in [("snapshot-0.1", frozen), ("next-0.2", working)]:
            meta = captured(manifest)["meta"]
            for provider in ("javascript", "python39", "python314"):
                for surface, count, observations in [("standalone", 121, 127), ("integration", 2, 6)]:
                    name = f"{provider}-{target}-{surface}.json"
                    expected.add(name)
                    report = json.loads(runner.checked(folder / name, index["reports"][name]))
                    self.assertEqual(report["surface"], surface)
                    self.assertEqual(report["manifest_sha256"], runner.sha256(manifest.read_bytes()).hexdigest())
                    for key in ("snapshot_id", "target", "specification_revision"):
                        self.assertEqual(report[key], meta[key])
                    self.assertEqual(report["specification_revision"], index["specification_revision"])
                    for key in ("programs", "attempts", "executions", "completed"):
                        self.assertEqual(report[key], count)
                    self.assertEqual(report["observations"], observations)
                    self.assertEqual(report["status"], "passed")
                    self.assertEqual(report["failures"], [])
                    self.assertTrue(report["complete_passing_execution"])
                    self.assertTrue(report["protocol_execution"])
                    self.assertEqual(report["frozen_artifact_execution"], manifest == frozen)
                    for key in ("provider_execution_verified", "semantic_execution", "stable_conformance_claim"):
                        self.assertFalse(report[key])
        self.assertEqual(expected, set(index["reports"]))
