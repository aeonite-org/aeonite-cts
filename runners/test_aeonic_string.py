"""Working artifact controls, independent positive oracle and negative harness tests."""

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

    def test_no_duplicate_protocol_keys(self):
        with self.assertRaises(ValueError):
            lane.decode('{"result":{"work":"0","work":"1"}}')


@unittest.skipUnless(
    SPECS.is_dir(), "set AEONIC_STRING_SPECS_ROOT to the owning checkout"
)
class Artifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.defaults, cls.files = lane.prepare(lane.ROOT, SPECS)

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
        report = lane.execute(
            SimpleNamespace(check_only=True), self.rows, self.defaults, self.files
        )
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
                dict(self.defaults, **row["policy"]["resourceLimits"]),
            )
            calls.append(row["id"])
            return compact(reply(row["expected"]))

        with patch.object(lane.Transport, "execute", side_effect=observe):
            report = lane.execute(
                SimpleNamespace(check_only=False), self.rows, self.defaults, self.files
            )
        self.assertEqual(report["executions"], len(self.rows))
        self.assertTrue(report["complete_passing_execution"])
        self.assertFalse(report["stable_conformance_claim"])

    def test_first_wrong_result_stops(self):
        with patch.object(lane.Transport, "execute", return_value="{}") as mock:
            with self.assertRaises(ValueError):
                lane.execute(
                    SimpleNamespace(check_only=False),
                    self.rows,
                    self.defaults,
                    self.files,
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
                    lane.prepare(Path(tmp), SPECS)

    def test_changed_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pin in lane.PINS.values():
                path = Path(tmp) / pin["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((SPECS / pin["path"]).read_bytes())
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                lane.prepare(lane.ROOT, Path(tmp))
