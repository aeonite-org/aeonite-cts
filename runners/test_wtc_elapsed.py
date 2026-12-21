"""Negative controls for mutable elapsed coverage. Response doubles are protocol tests only."""

import argparse
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import run_aeonic_temporal_wtc_elapsed as run
import wtc_elapsed_protocol as protocol
from wtc_elapsed_next import corpus, MANIFEST, v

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
        cls.programs = {p["id"]: p for cases in v.suites().values() for p in cases}

    def test_complete_matrix(self):
        for name, program in self.programs.items():
            with self.subTest(name=name):
                protocol.verify(response(program), program)
                wrong = response(program)
                wrong["result"][-1]["extra"] = False
                with self.assertRaises(ValueError):
                    protocol.verify(wrong, program)
                sent = protocol.envelope(program, {}, {}, v.LANE)
                self.assertNotIn("expected", json.dumps(sent))

    def test_projection_and_work(self):
        p = self.programs["timeline-insert"]
        for k in ["mapping", "authority", "verification", "providerCallbacks", "verifierCallbacks"]:
            wrong = response(p)
            wrong["result"][0]["result"]["work"][k] = "99"
            with self.assertRaises(ValueError):
                protocol.verify(wrong, p)
        for key, bad in [
            ("leap", "ordinary"),
            ("fraction", "01"),
            ("zone", "Test/East"),
            ("offsetSeconds", "1"),
        ]:
            wrong = response(p)
            wrong["result"][0]["result"]["value"]["current"][key] = bad
            with self.assertRaises(ValueError):
                protocol.verify(wrong, p)

    def test_chain_and_type(self):
        p = self.programs["chains-leap-native"]
        wrong = response(p)
        wrong["result"].pop()
        with self.assertRaises(ValueError):
            protocol.verify(wrong, p)
        wrong = response(p)
        wrong["result"][0]["handle"] = 1
        with self.assertRaises(ValueError):
            protocol.verify(wrong, p)

    def test_diagnostics(self):
        p = self.programs["limits-zero-exponent-too-large"]
        for key, bad in [("ok", True), ("warnings", [{}]), ("errors", [])]:
            wrong = response(p)
            wrong[key] = bad
            with self.assertRaises(ValueError):
                protocol.verify(wrong, p)
        wrong = response(p)
        wrong["result"][0]["result"]["value"] = None
        with self.assertRaises(ValueError):
            protocol.verify(wrong, p)

    def test_mutable_integrity(self):
        for path, content in corpus().items():
            self.assertEqual(content, (run.LANE_ROOT / path).read_bytes())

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
        widths = [len(str(v.M2 + elapsed - off).rstrip("0")) for off in (3600, 0)]
        self.assertLessEqual(widths[0], fixture["limits"]["coefficientDigits"])
        self.assertGreater(widths[1], fixture["limits"]["coefficientDigits"])

    def test_leap_midnights(self):
        from datetime import date

        days = (date(1972, 1, 1) - date(1970, 1, 1)).days
        self.assertEqual(
            [v.M1, v.M2, v.M3, v.M4],
            [(days + i) * 86400 + n for i, n in enumerate([10, 11, 10, 10])],
        )


@unittest.skipUnless(SPECS, "set AEONIC_ELAPSED_SPECS_ROOT for pinned checks")
class Pinned(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(specs_root=Path(SPECS), check=False, next=True)

    def test_check_only(self):
        self.args.check = True
        report = run.run(self.args, lambda _: self.fail("unexpected callback"))
        self.assertFalse(report["complete_passing_execution"])
        self.assertFalse(report["protocol_execution"])

    def test_missing_suite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, data in corpus().items():
                (root / path).parent.mkdir(exist_ok=True)
                (root / path).write_bytes(data)
            path = root / MANIFEST
            manifest = json.loads(path.read_bytes())
            manifest["suites"].pop()
            path.write_bytes(json.dumps(manifest).encode())
            with self.assertRaises(ValueError):
                run.prepare(root, self.args.specs_root, working=True)

    def test_no_stable_claim(self):
        programs = run.prepare(run.LANE_ROOT, self.args.specs_root, working=True)[2]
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

    def test_frozen_protocol_is_not_provider_evidence(self):
        self.args.next = False
        engine, meta, programs, defaults, controls, _, digest = run.prepare(run.LANE_ROOT, self.args.specs_root)
        self.assertEqual(len(programs), 177)
        self.assertEqual(sum(len(p['steps']) for p in programs), 183)
        doubles = {}
        for program in programs:
            request = engine.envelope(program, defaults, controls, meta['lane'])
            self.assertNotIn("expected", json.dumps(request))
            doubles[program["id"]] = json.dumps(response(program))
        report = run.run(self.args, lambda env: doubles[env["case_id"]])
        self.assertEqual(report["manifest_sha256"], digest)
        self.assertTrue(report["frozen_artifact_execution"])
        for field in ("provider_execution_verified", "semantic_execution", "stable_conformance_claim"):
            self.assertFalse(report[field])
        bad = response(programs[0])
        bad["result"][0]["unexpected"] = True
        doubles[programs[0]["id"]] = json.dumps(bad)
        report = run.run(self.args, lambda env: doubles[env["case_id"]])
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["frozen_artifact_execution"])
        self.assertEqual(len(report["failures"]), 1)

    def test_frozen_inputs_are_independent_and_checked(self):
        import shutil
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = json.loads((run.LANE_ROOT / run.FROZEN).read_bytes())
            paths = [run.FROZEN, manifest["meta"]["controls"]["path"]]
            paths.extend(item["file"] for item in manifest["suites"])
            for name in paths:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(run.LANE_ROOT / name, root / name)
            # No working fixtures. Reject helper edits independently of import caches.
            with patch.object(v, "suites", side_effect=AssertionError), patch.object(run, "ROOT", root):
                for name in manifest["meta"]["checker_sha256"]:
                    (root / name).parent.mkdir(exist_ok=True)
                    shutil.copyfile(run.LANE_ROOT.parents[2] / name, root / name)
                run.prepare(root, self.args.specs_root)
                for name in paths + list(manifest["meta"]["checker_sha256"]):
                    raw = (root / name).read_bytes()
                    (root / name).write_bytes(raw + b" ")
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Changed elapsed"):
                        run.prepare(root, self.args.specs_root)
                    (root / name).write_bytes(raw)
                self.args.next = False
                self.args.check = True
                with patch.object(run, "LANE_ROOT", root):
                    report = run.run(self.args)
                    self.assertFalse(report["protocol_execution"])
                    self.assertFalse(report["frozen_artifact_execution"])

    def test_post_execution_recheck(self):
        from unittest.mock import patch
        self.args.next = False
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "probe"
            file.write_bytes(b"original")
            prepared = run.prepare(run.LANE_ROOT, self.args.specs_root)
            prepared[-2][file] = run.sha256(file.read_bytes()).hexdigest()
            answers = {p['id']: json.dumps(response(p)) for p in prepared[2]}

            def changed(env):
                if env['case_id'] == prepared[2][-1]['id']:
                    file.write_bytes(b"changed")
                return answers[env['case_id']]

            with patch.object(run, "prepare", return_value=prepared), self.assertRaisesRegex(ValueError, "Changed elapsed"):
                run.run(self.args, changed)


class Capture(unittest.TestCase):
    def test_historical_inputs_and_reports(self):
        folder = run.ROOT / 'docs/conformance/wtc-elapsed-snapshot-0.1'
        index = json.loads((folder / 'verification.json').read_bytes())
        expected = {f'{p}-{t}.json' for p in ('javascript', 'python39', 'python314')
                    for t in ('snapshot-0.1', 'next-0.2')}
        self.assertEqual(set(index['reports']), expected)
        archive = run.LANE_ROOT / 'snapshots/0.1'
        manifests = {}
        for label, path in [('snapshot-0.1', run.LANE_ROOT / run.FROZEN),
                            ('next-0.2', archive / 'mutable-manifest-at-capture.json'),
                            ('before', archive / 'mutable-manifest-before-freeze.json')]:
            digest = index['inputs_at_capture'][str(path.relative_to(run.ROOT))]
            manifests[label] = json.loads(run.checked(path, digest))
        baseline = manifests['before']['suites']
        self.assertEqual(baseline, manifests['next-0.2']['suites'])
        self.assertEqual([dict(s, file='snapshots/0.1/' + s['file']) for s in baseline],
                         manifests['snapshot-0.1']['suites'])
        for name, digest in index['reports'].items():
            frozen = 'snapshot' in name
            meta = manifests['snapshot-0.1' if frozen else 'next-0.2']['meta']
            report = json.loads(run.checked(folder / name, digest))
            selected = run.LANE_ROOT / run.FROZEN if frozen else archive / 'mutable-manifest-at-capture.json'
            self.assertEqual(report['manifest_sha256'], run.sha256(selected.read_bytes()).hexdigest())
            self.assertEqual(report['target'], meta['target'])
            self.assertEqual(report['specification_revision'], index['specification_revision'])
            self.assertEqual(report['snapshot_id'], meta['snapshot_id'])
            self.assertEqual(report['frozen_artifact_execution'], frozen)
            self.assertTrue(report['complete_passing_execution'])
            self.assertEqual((report['completed'], report['observations']), (177, 183))
            self.assertFalse(report['stable_conformance_claim'])
