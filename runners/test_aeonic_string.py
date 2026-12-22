"""Snapshot and working artifact controls, independent positive oracle and negative harness tests."""

import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
from decimal import Decimal

import run_aeonic_string as lane
from string_vectors import compact

SPECS = Path(
    os.environ.get(
        "AEONIC_STRING_SPECS_ROOT",
        Path(__file__).resolve().parents[2] / "aeonite-specs",
    )
)
SPACE = "".join(
    chr(i)
    for i in [
        *range(9, 14),
        32,
        0x85,
        0xA0,
        0x1680,
        *range(0x2000, 0x200B),
        0x2028,
        0x2029,
        0x202F,
        0x205F,
        0x3000,
    ]
)


def index(x):
    number = x.get("number", x)
    if number["category"] == "exactNumber":
        return int(number["coefficient"]) * 10 ** int(number["exponent"])
    # These two compact fixtures are deliberately outside Decimal's exponent range.
    if number["value"].endswith("e99999999999999999999"):
        return -1000 if number["value"].startswith("-") else 1000
    v = Decimal(number["value"])
    assert v == int(v)
    return int(v)


def oracle(req):
    op = req["operation"]
    args = req["input"]["operands"]
    s = args[0]["value"]
    if op == "concat":
        return "".join(a["value"] for a in args)
    if op == "contains":
        return args[1]["value"] in s
    if op == "charAt":
        return s[index(args[1])]
    if op == "slice":
        return s[index(args[1]) : index(args[2]) if len(args) == 3 else None]
    if op == "length":
        return str(len(s))
    mode = req.get("policy", {}).get("mode", "both")
    return dict(start=s.lstrip, end=s.rstrip, both=s.strip)[mode](SPACE)


def reply(expected):
    ok = expected["outcome"] == "value"
    errors = (
        [] if ok else [dict(code=expected["reason"], phase=None, path=None, span=None)]
    )
    return dict(result=expected, ok=ok, warnings=[], errors=errors)


class Protocol(unittest.TestCase):
    def test_manifest_declares_protocol(self):
        manifest = json.loads((lane.ROOT / lane.MANIFEST).read_bytes())
        self.assertEqual(manifest["meta"]["sut_protocol"], "cts.protocol.v1")

    def test_closed_result_and_boolean_type(self):
        expected = dict(
            outcome="value",
            operation="contains",
            value=dict(category="boolean", value=True),
            work="1",
        )
        lane.verify(reply(expected), expected)
        for edit in [
            dict(work="0"),
            dict(value=dict(category="boolean", value=1)),
            dict(extra=True),
        ]:
            with self.assertRaises(ValueError):
                lane.verify(reply(dict(expected, **edit)), expected)

    def test_diagnostic_has_no_value(self):
        expected = dict(
            outcome="diagnostic", reason="invalid_index", stage="operand", work="0"
        )
        lane.verify(reply(expected), expected)
        for edit in [
            dict(result=dict(expected, value=None)),
            dict(warnings=["x"]),
            dict(errors=[]),
            dict(ok=0),
        ]:
            with self.assertRaises(ValueError):
                lane.verify(dict(reply(expected), **edit), expected)

    def test_response_numbers_stay_opaque_and_do_not_match_text(self):
        expected = dict(
            outcome="value",
            operation="length",
            value=dict(category="finiteNumber", value="1"),
            work="2",
        )
        for size in (4300, 4301):
            raw = compact(reply(expected))[:-1] + ',"extension":' + "1" * size + "}"
            lane.verify(lane.decode(raw, response=True), expected)
            for token in ("1", "1.0", "1e0"):
                bad = raw.replace('"value":"1"', '"value":' + token)
                with self.assertRaises(ValueError):
                    lane.verify(lane.decode(bad, response=True), expected)
        self.assertIs(type(lane.decode("1")), int)

    def test_no_duplicate_protocol_keys(self):
        with self.assertRaises(ValueError):
            lane.decode('{"result":{"work":"0","work":"1"}}')


@unittest.skipUnless(
    SPECS.is_dir(), "set AEONIC_STRING_SPECS_ROOT to the owning checkout"
)
class Artifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prepared = lane.prepare(lane.ROOT, SPECS, working=True)
        cls.rows = cls.prepared[0]

    def test_positive_oracle(self):
        for row in self.rows:
            e = row["expected"]
            if e["outcome"] != "value":
                continue
            with self.subTest(row=row["id"]):
                f = row["fixture"]
                req = f["request"] if "request" in f else json.loads(f["requestText"])
                self.assertEqual(oracle(req), e["value"]["value"])
                total = sum(
                    len(a["value"])
                    for a in req["input"]["operands"]
                    if a.get("category") == "string"
                )
                self.assertEqual(e["work"], str(total + 1))

    def test_no_execution_on_validation(self):
        report = lane.execute(SimpleNamespace(check_only=True), *self.prepared)
        self.assertEqual(report["executions"], 0)
        self.assertFalse(report["complete_passing_execution"])
        self.assertFalse(report["stable_conformance_claim"])

    def test_full_dispatch(self):
        calls = []

        def observe(env):
            row = self.rows[len(calls)]
            self.assertEqual(env["case_id"], row["id"])
            self.assertEqual(env["fixture"], row["fixture"])
            self.assertNotIn("expected", env)
            self.assertEqual(
                env["policy"]["resourceLimits"],
                dict(self.prepared[1], **row["policy"]["resourceLimits"]),
            )
            calls.append(row["id"])
            return compact(reply(row["expected"]))[:-1] + ',"extra":' + "1" * 4301 + "}"

        with patch.object(lane.Transport, "execute", side_effect=observe):
            report = lane.execute(SimpleNamespace(check_only=False), *self.prepared)
        self.assertFalse(report["frozen_artifact_execution"])
        self.assertEqual(report["executions"], len(self.rows))
        self.assertTrue(report["complete_passing_execution"])
        self.assertFalse(report["stable_conformance_claim"])

    def test_first_wrong_result_stops(self):
        with patch.object(lane.Transport, "execute", return_value="{}") as mock:
            with self.assertRaises(ValueError):
                lane.execute(
                    SimpleNamespace(check_only=False),
                    *self.prepared,
                )
            self.assertEqual(mock.call_count, 1)

    def test_mutations(self):
        for path in lane.corpus():
            with self.subTest(path=path), tempfile.TemporaryDirectory() as tmp:
                for f, data in lane.corpus().items():
                    p = Path(tmp) / f
                    p.parent.mkdir(exist_ok=True)
                    p.write_bytes(data if f != path else b"{}")
                with self.assertRaises(ValueError):
                    lane.prepare(Path(tmp), SPECS, working=True)

    def test_changed_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pin in lane.PINS.values():
                path = Path(tmp) / pin["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((SPECS / pin["path"]).read_bytes())
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                lane.prepare(lane.ROOT, Path(tmp), working=True)


@unittest.skipUnless(
    SPECS.is_dir(), "set AEONIC_STRING_SPECS_ROOT to the owning checkout"
)
class Snapshot(unittest.TestCase):
    def copy_snapshot(self, root):
        manifest = lane.ROOT / lane.FROZEN
        (root / lane.FROZEN).write_bytes(manifest.read_bytes())
        for suite in json.loads(manifest.read_bytes())["suites"]:
            path = root / suite["file"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((lane.ROOT / suite["file"]).read_bytes())

    def test_frozen_stands_alone_and_checks_all_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.copy_snapshot(root)
            with patch.object(lane, "corpus", side_effect=AssertionError):
                data = lane.prepare(root, SPECS)
            self.assertEqual(len(data[0]), 181)
            self.assertEqual(len(data[2]), 7)
            report = lane.execute(SimpleNamespace(check_only=True), *data)
            self.assertFalse(report["complete_passing_execution"])
            self.assertFalse(report["frozen_artifact_execution"])
            self.assertEqual(report["executions"], 0)
            for path in list(data[2]):
                if root not in path.parents:
                    continue
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "Content mismatch"):
                    lane.prepare(root, SPECS)
                path.write_bytes(original)

    def test_independent_owners(self):
        for working in (False, True):
            other = lane.prepare(lane.ROOT, SPECS, not working)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for pin in ("source", "schema", "defaults"):
                    item = other[3][pin]
                    path = root / item["path"]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes((SPECS / item["path"]).read_bytes())
                lane.prepare(lane.ROOT, root, not working)
                with self.assertRaises(FileNotFoundError):
                    lane.prepare(lane.ROOT, root, working)
                for pin in ("source", "schema", "defaults"):
                    path = root / other[3][pin]["path"]
                    original = path.read_bytes()
                    path.write_bytes(original + b" ")
                    with self.assertRaisesRegex(ValueError, "Content mismatch"):
                        lane.prepare(lane.ROOT, root, not working)
                    path.write_bytes(original)

    def test_complete_frozen_protocol_does_not_prove_implementation(self):
        data = lane.prepare(lane.ROOT, SPECS)
        answers = {row["id"]: compact(reply(row["expected"])) for row in data[0]}
        with patch.object(
            lane.Transport, "execute", side_effect=lambda e: answers[e["case_id"]]
        ) as calls:
            report = lane.execute(SimpleNamespace(check_only=False), *data)
        self.assertEqual(calls.call_count, 181)
        self.assertTrue(report["frozen_artifact_execution"])
        self.assertFalse(report["stable_conformance_claim"])
        self.assertEqual(report["manifest_sha256"], lane.FROZEN_SHA256)
        self.assertEqual(report["snapshot_id"], "aeonic-string-cts-v1-snapshot-0.1")
        self.assertEqual(report["executions"], 181)
        for row in data[0]:
            if row["expected"]["outcome"] == "diagnostic":
                bad = dict(row["expected"], work="777")
                answers[row["id"]] = compact(reply(bad))
                break
        with patch.object(
            lane.Transport, "execute", side_effect=lambda e: answers[e["case_id"]]
        ):
            with self.assertRaisesRegex(ValueError, "Operation result mismatch"):
                lane.execute(SimpleNamespace(check_only=False), *data)

    def test_changed_during_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.copy_snapshot(root)
            data = lane.prepare(root, SPECS)
            (root / lane.FROZEN).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Changed during execution"):
                lane.execute(SimpleNamespace(check_only=True), *data)


class Capture(unittest.TestCase):
    def test_historical_evidence_is_independent_of_future_next(self):
        evidence = lane.ROOT.parents[2] / "docs/conformance/string-snapshot-0.1"
        index = json.loads((evidence / "verification.json").read_bytes())
        targets = {
            "snapshot-0.1": lane.ROOT / lane.FROZEN,
            "next-0.2": lane.ROOT / "snapshots/0.1/mutable-manifest-at-capture.json",
        }
        self.assertEqual(
            set(index["reports"]),
            {
                f"{runtime}-{target}.json"
                for runtime in ("node20", "node24", "python39", "python314")
                for target in targets
            },
        )
        for file, expected in index["reports"].items():
            data = (evidence / file).read_bytes()
            self.assertEqual(lane.digest(data), expected)
            report = json.loads(data)
            target = file.split("-", 1)[1][:-5]
            manifest = targets[target].read_bytes()
            self.assertEqual(report["manifest_sha256"], lane.digest(manifest))
            self.assertEqual(report["target"], json.loads(manifest)["meta"]["target"])
            self.assertEqual(report["executions"], 181)
            self.assertTrue(report["complete_passing_execution"])
            self.assertIs(report["frozen_artifact_execution"], target == "snapshot-0.1")
            self.assertIs(report["stable_conformance_claim"], False)
        for path, sha in index["inputs_at_capture"].items():
            if path.startswith("cts/"):
                self.assertEqual(
                    lane.digest((lane.ROOT.parents[2] / path).read_bytes()), sha
                )
