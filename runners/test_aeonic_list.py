"""Mutable target controls and independent oracle for successful list operations."""

from decimal import Decimal
from pathlib import Path
import json, os, shutil, sys, tempfile, unittest
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr
import io

import run_aeonic_list as runner
import list_vectors as v


def oracle(request):
    op = request["operation"]
    first, *rest = request["input"]["operands"]
    x = first["elements"]

    def index(d):
        n = d.get("number", d)
        if "value" in n:
            return int(max(Decimal(-1000), min(Decimal(1000), Decimal(n["value"]))))
        return int(Decimal(n["coefficient"] + "E" + n["exponent"]))

    work = 1
    if op == "length":
        out = v.number(len(x))
    elif op == "at":
        out = x[index(rest[0])]
    else:
        if op == "concat":
            values = x + [item for arg in rest for item in arg["elements"]]
        elif op == "reverse":
            values = x[::-1]
        else:
            a, b = [
                max(-len(x), min(len(x), index(n))) if n else None
                for n in (rest + [None])[:2]
            ]
            values = x[a:b]
        out = v.seq(*values)
        work += len(values)

    def present(y):
        if isinstance(y, list):
            return any(map(present, y))
        if isinstance(y, dict):
            return y.get("category") == "reference" or any(map(present, y.values()))
        return False

    return v.ok(op, out, work, present(out))


def response(result):
    errors = (
        []
        if result["outcome"] == "value"
        else [dict(code=result["reason"], path=None, span=None, phase=None)]
    )
    return dict(ok=not errors, result=result, warnings=[], errors=errors)


class TestList(unittest.TestCase):
    def test_types_and_extensions(self):
        result = v.ok("length", v.number(0))
        runner.verify(dict(response(result), extension=1), result)
        self.assertFalse(runner.equal(False, 0))
        with self.assertRaises(ValueError):
            runner.decode('{"a":1,"a":2}')
        with self.assertRaises(ValueError):
            runner.verify(response(dict(result, extra=True)), result)

    def test_transport_depth(self):
        for depth in (1, 256, 1051, 1200):
            prefix = '{"trace":' + '[{"x":' * depth
            suffix = (
                "}]" * depth
                + ',"ok":true,"errors":[],"warnings":[],"result":'
                + json.dumps(v.ok("length", v.number(0)))
                + "}"
            )
            runner.verify(
                runner.decode(prefix + "0" + suffix, response=True),
                v.ok("length", v.number(0)),
            )
            for bad in (
                '{"k":1,"k":2}',
                "[1,]",
                '{"a":0,}',
                "[1 2]",
                "null null",
                "NaN",
                "123.",
            ):
                with self.assertRaises(ValueError):
                    runner.decode(prefix + bad + suffix, response=True)

    def test_examples(self):
        for make in v.SUITES:
            for row in make():
                if row["expected"]["outcome"] == "value":
                    fixture = row["fixture"]
                    req = fixture.get("request") or json.loads(fixture["requestText"])
                    self.assertTrue(
                        runner.equal(oracle(req), row["expected"]), row["id"]
                    )

    @unittest.skipUnless(
        os.getenv("AEONIC_LIST_SPECS_ROOT"),
        "set AEONIC_LIST_SPECS_ROOT for pinned artifact and CLI checks",
    )
    def test_cli(self):
        root = Path(os.environ["AEONIC_LIST_SPECS_ROOT"])
        prepared = runner.prepare(runner.ROOT, root)
        rows = {r["id"]: r["expected"] for r in prepared[0]}
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / "lane"
            shutil.copytree(runner.ROOT, clone)
            (clone / "suites/operations.json").write_text("{}")
            with self.assertRaises(ValueError):
                runner.prepare(clone, root)

        def simulate(envelope):
            key = envelope["case_id"]
            expected = (
                rows[key] if key in rows else oracle(envelope["fixture"]["request"])
            )
            reply = response(expected)
            if key == fail:
                if key == "bounds-0":
                    reply["errors"][0]["code"] = "wrong"
                elif key == "collision":
                    reply["result"] = dict(expected, work="0")
                elif key == "reference-attr":
                    reply["result"] = dict(
                        expected, metadata=dict(referencesPresent=False)
                    )
                else:
                    reply["result"] = dict(expected, value=v.seq())
            return json.dumps(reply)

        for fail in (
            None,
            "at",
            "reference-attr",
            "bounds-0",
            "collision",
            "law-twice",
            "law-full",
            "law-size",
            "law-first",
        ):
            with self.subTest(fail=fail), patch.object(
                runner.Transport, "execute", side_effect=simulate
            ), patch.object(
                sys, "argv", ["runner", "--specs-root", str(root), "--sut", "test"]
            ), patch.object(
                runner, "prepare", return_value=prepared
            ), redirect_stdout(
                io.StringIO()
            ) as out, redirect_stderr(
                io.StringIO()
            ) as err:
                self.assertEqual(runner.main(), int(bool(fail)), err.getvalue())
                if fail:
                    self.assertIn(fail, err.getvalue())
                    self.assertEqual(out.getvalue(), "")
                else:
                    report = json.loads(out.getvalue())
                    self.assertTrue(report["complete_passing_execution"])
                    self.assertEqual(report["law_assertions"], 4)
                    self.assertFalse(report["stable_conformance_claim"])
