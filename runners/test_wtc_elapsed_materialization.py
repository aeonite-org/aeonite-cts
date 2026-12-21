"""Protocol controls, never evidence of a provider implementation."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest

import run_aeonic_temporal_wtc_elapsed_materialization as runner
import wtc_elapsed_protocol as protocol
from test_wtc_elapsed import response

SPECS = os.environ.get("AEONIC_MATERIALIZATION_SPECS_ROOT")
programs = {p["id"]: p for group in runner.v.cases().values() for p in group}


class Controls(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(len(programs), sum(map(len, runner.v.cases().values())))
        for name, p in programs.items():
            with self.subTest(name=name):
                protocol.verify(response(p), p)
                sent = protocol.envelope(p, {}, {}, runner.v.LANE)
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
        for path, data in runner.corpus().items():
            self.assertEqual((runner.ROOT / path).read_bytes(), data, path)


@unittest.skipUnless(SPECS, "set AEONIC_MATERIALIZATION_SPECS_ROOT to validate pins")
class Artifact(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(specs_root=Path(SPECS), integration=False, check=False)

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
            for name, data in runner.corpus().items():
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
