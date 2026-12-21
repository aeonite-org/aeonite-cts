"""Negative controls for mutable elapsed coverage. Response doubles are protocol tests only."""

import argparse
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import run_aeonic_temporal_wtc_elapsed as run

SPECS = os.getenv("AEONIC_ELAPSED_SPECS_ROOT")


def response(program):
    result = [copy.deepcopy(x["expected"]) for x in program["steps"]]
    errors = []
    for item in result:
        if item.get("configured") is False:
            code = "host_configuration_error"
        elif item.get("result", {}).get("outcome") == "diagnostic":
            code = item["result"]["reason"]
        else:
            continue
        errors.append(dict(code=code, path=None, span=None, phase=None))
    return dict(ok=not errors, result=result, errors=errors, warnings=[])


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.programs = {p["id"]: p for cases in run.v.suites().values() for p in cases}

    def test_complete_matrix(self):
        for name, program in self.programs.items():
            with self.subTest(name=name):
                run.verify(response(program), program)
                wrong = response(program)
                wrong["result"][-1]["extra"] = False
                with self.assertRaises(ValueError):
                    run.verify(wrong, program)
                sent = run.envelope(program, {})
                self.assertNotIn("expected", json.dumps(sent))

    def test_projection_and_work(self):
        p = self.programs["timeline-insert"]
        for k in ["mapping", "authority", "verification", "providerCallbacks", "verifierCallbacks"]:
            wrong = response(p)
            wrong["result"][0]["result"]["work"][k] = "99"
            with self.assertRaises(ValueError):
                run.verify(wrong, p)
        for key, bad in [
            ("leap", "ordinary"),
            ("fraction", "01"),
            ("zone", "Test/East"),
            ("offsetSeconds", "1"),
        ]:
            wrong = response(p)
            wrong["result"][0]["result"]["value"]["current"][key] = bad
            with self.assertRaises(ValueError):
                run.verify(wrong, p)

    def test_chain_and_type(self):
        p = self.programs["chains-leap-native"]
        wrong = response(p)
        wrong["result"].pop()
        with self.assertRaises(ValueError):
            run.verify(wrong, p)
        wrong = response(p)
        wrong["result"][0]["handle"] = 1
        with self.assertRaises(ValueError):
            run.verify(wrong, p)

    def test_diagnostics(self):
        p = self.programs["limits-zero-exponent-too-large"]
        for key, bad in [("ok", True), ("warnings", [{}]), ("errors", [])]:
            wrong = response(p)
            wrong[key] = bad
            with self.assertRaises(ValueError):
                run.verify(wrong, p)
        wrong = response(p)
        wrong["result"][0]["result"]["value"] = None
        with self.assertRaises(ValueError):
            run.verify(wrong, p)

    def test_mutable_integrity(self):
        for path, content in run.corpus().items():
            self.assertEqual(content, (run.ROOT / path).read_bytes())

    def test_rollback_and_unselected_capacity(self):
        negative = self.programs["timeline-negative-transition"]["steps"][0]
        record = negative["expected"]["result"]["value"]
        self.assertEqual(record["assessment"]["zoneMapping"]["cardinality"], "many")
        self.assertEqual(record["resolution"]["disambiguation"], "earlier")
        self.assertEqual(negative["expected"]["result"]["work"]["mapping"], "4")
        self.assertEqual(
            self.programs["timeline-rollback-preserved"]["steps"][0]["expected"]["result"]["reason"],
            "unresolved_instant",
        )
        fixture = self.programs["resolution-overlap-unselected-capacity"]["steps"][0]["fixture"]
        from datetime import datetime

        local = datetime.fromisoformat(fixture["request"]["input"]["source"]["text"].split("&")[0])
        elapsed = int((local - datetime(1972, 1, 2)).total_seconds())
        widths = [len(str(run.v.M2 + elapsed - off).rstrip("0")) for off in (3600, 0)]
        self.assertLessEqual(widths[0], fixture["limits"]["coefficientDigits"])
        self.assertGreater(widths[1], fixture["limits"]["coefficientDigits"])

    def test_leap_midnights(self):
        from datetime import date

        days = (date(1972, 1, 1) - date(1970, 1, 1)).days
        self.assertEqual(
            [run.v.M1, run.v.M2, run.v.M3, run.v.M4],
            [(days + i) * 86400 + n for i, n in enumerate([10, 11, 10, 10])],
        )


@unittest.skipUnless(SPECS, "set AEONIC_ELAPSED_SPECS_ROOT for pinned checks")
class Pinned(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(specs_root=Path(SPECS), check=False)

    def test_check_only(self):
        self.args.check = True
        report = run.run(self.args, lambda _: self.fail("unexpected callback"))
        self.assertFalse(report["complete_passing_execution"])
        self.assertFalse(report["protocol_execution"])

    def test_missing_suite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, data in run.corpus().items():
                (root / path).parent.mkdir(exist_ok=True)
                (root / path).write_bytes(data)
            path = root / run.MANIFEST
            manifest = json.loads(path.read_bytes())
            manifest["suites"].pop()
            path.write_bytes(run.render(manifest))
            with self.assertRaises(ValueError):
                run.validate(self.args.specs_root, root)

    def test_no_stable_claim(self):
        programs, _ = run.validate(self.args.specs_root)
        doubles = {p["id"]: json.dumps(response(p)) for p in programs}
        report = run.run(self.args, lambda env: doubles[env["case_id"]])
        self.assertTrue(report["complete_passing_execution"])
        self.assertFalse(report["stable_conformance_claim"])
        self.assertFalse(report["semantic_execution"])
        self.assertFalse(report["provider_execution_verified"])
        doubles[programs[0]["id"]] = '{"result":[],"result":[]}'
        report = run.run(self.args, lambda env: doubles[env["case_id"]])
        self.assertEqual(len(report["failures"]), 1)
        self.assertFalse(report["complete_passing_execution"])

    def test_launch_failure(self):
        def missing(env):
            raise FileNotFoundError()

        report = run.run(self.args, missing)
        self.assertFalse(report["protocol_execution"])
        self.assertFalse(report["complete_passing_execution"])
        self.assertEqual(report["executions"], 0)
