"""Conformance harness controls. No implementation is qualified by these tests."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from header_prose import (OPERATIONS, ROOT, check_expected, check_input, decode,
                          fixed_prose, load_target, verify_sources)
from run_header_prose import compare, invoke, request


def cases():
    for lane in OPERATIONS:
        meta, tests = load_target(lane)
        for test in tests:
            yield request(meta, test), test["expected"]


def reply(req, expected):
    return {**{k: req[k] for k in ("protocol", "case_id", "capability")}, **deepcopy(expected)}


class Comparisons(unittest.TestCase):
    def setUp(self):
        self.data = {req["case_id"]: (req, exp) for req, exp in cases()}

    def altered(self, name, change, location):
        req, expected = self.data["hp-" + name]
        response = reply(req, expected)
        change(response)
        reason = compare(req, expected, response)
        self.assertIsNotNone(reason)
        self.assertIn(location, reason)

    def test_exact_octets(self):
        exact = b"n = ^1\n"
        self.assertEqual(bytes.fromhex(self.data["hp-canonical-spacing"][1]["result"]["canonical_hex"]), exact)
        for bad in (exact[:-1], b"n = ^1\r\n", exact + b"\n", b"n = ^1 \n",
                    b"\xef\xbb\xbf" + exact, b"n=^1\n"):
            with self.subTest(bad=bad):
                self.altered("canonical-spacing", lambda r: r["result"].update(canonical_hex=bad.hex()),
                             "result.canonical_hex")
        self.altered("canonical-empty", lambda r: r["result"].update(canonical_hex="0a"), "canonical_hex")
        self.altered("canonical-empty", lambda r: r["result"].clear(), "missing")
        self.altered("canonical-claim", lambda r: r.update(result={"canonical_hex": ""}), "result")
        self.altered("canonical-claim", lambda r: r.update(canonical_hex="3a"), "unexpected")
        self.altered("canonical-claim", lambda r: r["errors"][0].update(stage="presence"), "stage")

    def test_plane_kind_order_descriptor_and_text(self):
        def corrupt(change, location):
            self.altered("aes-document", lambda r: change(r["result"]["events"]), location)
        corrupt(lambda e: e.pop(0), "expected 3 items")
        corrupt(lambda e: e[1].update(path=e[1].pop("header")), "header")
        corrupt(lambda e: e.reverse(), "events[0]")
        corrupt(lambda e: e[0].pop("generics"), "generics")
        corrupt(lambda e: e[1].update(datatype="prose", generics=[], clarifiers=[]), "datatype")
        corrupt(lambda e: e[1].update(kind="StringLiteral"), "kind")
        corrupt(lambda e: e[1].update(value="First\nSecond"), "value")
        corrupt(lambda e: e[2].update(path="$.N"), "path")
        self.altered("aes-body", lambda r: r["result"].update(header_present=False), "unexpected")

    def test_inspection(self):
        for case, field, wrong in [
            ("failed-claim", "claim", "verified"), ("failed-claim", "declared_mode", None),
            ("failed-claim", "effective_mode", "strict"), ("initial", "header_present", 1),
            ("chunks", "format_id", "aeon"), ("unsupported", "version_support", "supported"),
            ("invalid-byte", "version_support", "absent"), ("declared", "mode_source", "external"),
        ]:
            with self.subTest(field=field):
                self.altered("core-" + case, lambda r: r["result"].update({field: wrong}), field)
        self.altered("core-chunks", lambda r: r["result"]["bindings"][0]["literal_span"].pop(), "literal_span")
        self.altered("core-invalid-byte", lambda r: r["errors"][0].update(span=[0, 2]), "span")
        self.altered("annotations-wrapper", lambda r: r["result"]["annotations"][0]["target"].update(
            path='$.<"aeon">.summary'), "target.path")

    def test_missing_or_unsupported_is_never_a_pass(self):
        req, expected = self.data["hp-canonical-empty"]
        for key in ("ok", "result", "case_id", "capability", "protocol", "warnings", "errors"):
            response = reply(req, expected)
            del response[key]
            with self.assertRaises(ValueError):
                compare(req, expected, response)
        with self.assertRaises(ValueError):
            compare(req, expected, dict(reply(req, expected), capability="unsupported"))

    def test_json_transport(self):
        for bad in (b'{"ok":true,"ok":false}', b'{}{}', b'"\\ud800"', b'NaN', b'1.0', b'\xff'):
            with self.assertRaises(ValueError):
                decode(bad)

    def test_stdio_mock(self):
        # An independent subprocess checks the wire request, then replays a
        # separately supplied answer. No expected fields go into the request.
        program = """
import json,sys,os
req=json.load(sys.stdin)
assert 'expected' not in req and 'result' not in req
with open('replay.json',encoding='utf8') as f: expected,response=json.load(f)[req['case_id']]
assert expected==req and os.environ['HP_TEST']=='yes'
print(json.dumps(response))
"""
        with tempfile.TemporaryDirectory() as tmp:
            table = {k: [req, reply(req, exp)] for k, (req, exp) in self.data.items()}
            Path(tmp, "replay.json").write_text(json.dumps(table))
            for req, exp in self.data.values():
                actual = invoke(req, [sys.executable, "-c", program], tmp, dict(HP_TEST="yes"))
                self.assertIsNone(compare(req, exp, actual))
            for script in ("raise SystemExit(1)", "print('noise')", "pass"):
                with self.assertRaises(ValueError):
                    invoke(req, [sys.executable, "-c", script], tmp, None)

    @unittest.skipUnless(os.name == "posix", "requires a private process group")
    def test_timeout_stops_wrapper_and_worker(self):
        worker = """
from pathlib import Path
import time
Path("started").touch()
time.sleep(1.5)
Path("late").touch()
"""
        wrapper = "import subprocess,sys; subprocess.run([sys.executable, '-c', sys.argv[1]])"
        with tempfile.TemporaryDirectory() as tmp:
            command = [sys.executable, "-c", wrapper, worker]
            with patch("run_header_prose.TIMEOUT_SECONDS", 1):
                with self.assertRaises(subprocess.TimeoutExpired):
                    invoke({}, command, tmp, None)
            self.assertTrue(Path(tmp, "started").exists())
            time.sleep(1)
            self.assertFalse(Path(tmp, "late").exists())


class Artifacts(unittest.TestCase):
    def test_host_offsets_and_input_diagnostics(self):
        all_cases = {req["case_id"]: (req, exp) for req, exp in cases()}
        for char in ("é", "😀"):
            source = ':n = "' + char + '"'
            raw = source.encode("utf-16-le")
            units = [int.from_bytes(raw[i:i+2], "little") for i in range(0, len(raw), 2)]
            fixture = {"utf16_units": units.copy()}
            check_input("inspect", fixture)
            _, expected = deepcopy(all_cases["hp-core-initial"])
            row = expected["result"]["bindings"][0]
            end = len(source.encode())
            row.update(kind="StringLiteral", value=char, binding_span=[0, end], literal_span=[5, end])
            check_expected("inspect", fixture, expected)
            self.assertEqual(fixture["utf16_units"], units)
            row.update(binding_span=[0, 7], literal_span=[5, 7])
            with self.assertRaisesRegex(ValueError, "split scalar"):
                check_expected("inspect", fixture, expected)
        for unit in (0xd800, 0xdfff):
            fixture = {"utf16_units": [65, unit]}
            _, expected = deepcopy(all_cases["hp-core-host-surrogate"])
            expected["errors"][0]["span"] = [1, 2]
            check_expected("inspect", fixture, expected)
            for change in (dict(stage="syntax"), dict(code="INVALID_UTF8"), dict(span=[0, 1])):
                bad = deepcopy(expected)
                bad["errors"][0].update(change)
                with self.assertRaises(ValueError):
                    check_expected("inspect", fixture, bad)

    def test_canonical_framing(self):
        for req, exp in cases():
            if req["lane"] != "canonical" or not exp["ok"]:
                continue
            data = bytes.fromhex(exp["result"]["canonical_hex"])
            self.assertEqual(data == b"", req["case_id"] == "hp-canonical-empty")
            if not data:
                with self.assertRaisesRegex(ValueError, "zero bytes"):
                    check_expected(req["operation"], req["fixture"], dict(exp, result={"canonical_hex": "780a"}))
            for bad in (b"\n", b" \n", b"\nX\n", b"X\n\n", b"X\r\n", b"\xef\xbb\xbfX\n"):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    check_expected(req["operation"], req["fixture"], dict(exp, result={"canonical_hex": bad.hex()}))


    def test_inputs(self):
        for bad in ({}, {"source": "", "bytes_hex": ""}, {"source": "", "chunk_ends": [1]},
                    {"bytes_hex": "0"}, {"bytes_hex": "ff ff"}, {"bytes_hex": "GG"},
                    {"utf16_units": [65536]}, {"utf16_units": [False]}, {"source": None}):
            with self.assertRaises(ValueError):
                check_input("inspect", bad)
        for ends in ([], [True], [0], [3], [2, 1], [1, 1], [1.5]):
            with self.assertRaises(ValueError):
                check_input("inspect", dict(bytes_hex="e282ac", chunk_ends=ends))
        check_input("inspect", dict(bytes_hex="ff"))
        check_input("inspect", dict(bytes_hex="e282ac", chunk_ends=[1, 2]))
        check_input("inspect", dict(utf16_units=[0xd800]))

    def test_prose_fixed_points(self):
        for value in ("", "A", " a\n\tb", "A  \n\n  B", "\u00a0"):
            self.assertTrue(fixed_prose(value))
        for value in (" ", "  a", " a\n  b", "A\n", "\nA", "A\n \nB", "A\rB"):
            self.assertFalse(fixed_prose(value))

    def test_established_prose_controls(self):
        for req, exp in cases():
            if req["operation"] == "validate-aes":
                invalid = any(row["kind"] == "ProseLiteral" and not fixed_prose(row["value"])
                              for row in req["fixture"]["events"])
                self.assertEqual(invalid, any(d["code"] == "AES_INVALID_VALUE" for d in exp["errors"]))

    def test_invalid_oracles(self):
        by_id = {req["case_id"]: (req, exp) for req, exp in cases()}
        for case, change in [
            ("aes-document", lambda r: r["events"][1].update(value="  A")),
            ("aes-document", lambda r: r["events"][0].pop("clarifiers")),
            ("aes-document", lambda r: r["events"][1].update(path="$.x")),
            ("aes-document", lambda r: r["events"].reverse()),
            ("aes-body", lambda r: r["events"][0].update(header=r["events"][0].pop("path"))),
            ("core-native", lambda r: r["bindings"][0].update(path='$.<"aeon">.')),
            ("core-native", lambda r: r.pop("version_support")),
            ("core-native", lambda r: r.update(header_present=False)),
            ("core-chunks", lambda r: r["bindings"][0].update(literal_span=[46, 55])),
            ("canonical-spacing", lambda r: r.update(canonical_hex="310d0a")),
            ("canonical-empty", lambda r: r.clear()),
        ]:
            req, exp = deepcopy(by_id["hp-" + case])
            change(exp["result"])
            with self.subTest(case=case), self.assertRaises(ValueError):
                check_expected(req["operation"], req["fixture"], exp)

    def test_manifest_and_suite_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = Path("cts/core/v1")
            suite = base / "suites/core-header-prose.json"
            manifest = base / "core-header-prose-cts.v1.next.json"
            (root / suite.parent).mkdir(parents=True)
            for field, bad in (("specification_revision", "0" * 40), ("test_count", 10),
                               ("sut_protocol", "cts.protocol.v1"), ("snapshot_id", "other"),
                               ("exclude_tests", ["hp-core-native"]), ("content_sha256", "0" * 64),
                               ("duplicate", None), ("empty", None)):
                m = decode((ROOT / manifest).read_bytes())
                ref = m["suites"][0]
                shutil.copy(ROOT / suite, root / suite)
                if bad is None:
                    data = decode((root / suite).read_bytes())
                    if field == "duplicate":
                        data["tests"][1]["id"] = data["tests"][0]["id"]
                    else:
                        data["tests"].clear()
                    (root / suite).write_text(json.dumps(data))
                    ref["content_sha256"] = hashlib.sha256((root / suite).read_bytes()).hexdigest()
                else:
                    (ref if field in ref else m["meta"])[field] = bad
                (root / manifest).write_text(json.dumps(m))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    load_target("core", root)
            lock = Path("docs/protocol/v2/spec-sources.json")
            (root / lock.parent).mkdir(parents=True)
            (root / lock).write_bytes((ROOT / lock).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "lock digest"):
                verify_sources(root, None)
