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
            # Exercise every comparison, and one process per capability and outcome.
            sample = {}
            for req, exp in self.data.values():
                self.assertIsNone(compare(req, exp, reply(req, exp)))
                sample.setdefault((req["capability"], exp["ok"]), (req, exp))
            table = {req["case_id"]: [req, reply(req, exp)] for req, exp in sample.values()}
            Path(tmp, "replay.json").write_text(json.dumps(table))
            for req, exp in sample.values():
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
            self.assertEqual(data == b"", req["case_id"] in {
                "hp-canonical-empty", "hp-canonical-empty-records", "hp-canonical-empty-host",
                "hp-canonical-empty-layout", "hp-canonical-empty-comments"})
            if not data and req["fixture"] in ({"source": ""}, {"events": []}):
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
            if req["operation"] in ("validate-aes", "validate-partial"):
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
            for extra in (ROOT / suite.parent).glob("core-header-prose-*.json"):
                shutil.copy(extra, root / suite.parent)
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


class Matrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = {req["case_id"]: (req, exp) for req, exp in cases()}

    def result(self, name):
        _, expected = self.table["hp-" + name]
        self.assertTrue(expected["ok"], name)
        return expected["result"]

    def output(self, name):
        return bytes.fromhex(self.result("canonical-" + name)["canonical_hex"]).decode()

    def test_reviewed_prose_vectors(self):
        fixtures = decode((ROOT / "scripts/header_prose/fixtures.json").read_bytes())
        self.assertEqual(len(fixtures), 30)
        for code in range(32):
            original = f"A{chr(code)}B\nC"
            fixtures.append(dict(id=f"c0-{code:02x}", input=original,
                                 expected="A\nB\nC" if code == 13 else original))
        for vector in fixtures:
            key = "seed-" + vector["id"]
            with self.subTest(key=key):
                text, value = vector["input"], vector["expected"]
                row = dict(kind="ProseLiteral", path="$.p", value=value)
                binding, = self.result("core-" + key)["bindings"]
                self.assertEqual({k: v for k, v in binding.items() if not k.endswith("_span")}, row)
                for suffix in ("document", "body", "reparse", "convert", "construct", "idempotent", "fixed"):
                    self.assertEqual(self.result("aes-" + key + "-" + suffix)["events"], [row])
                self.assertEqual(self.table["hp-aes-" + key + "-construct"][0]["fixture"], dict(text=text))
                self.assertEqual(self.table["hp-aes-" + key + "-idempotent"][0]["fixture"], dict(text=value))
                self.assertEqual(self.table["hp-aes-" + key + "-convert"][0]["fixture"],
                                 dict(events=[dict(path="$.p", kind="StringLiteral", value=text)]))
                self.assertEqual(self.output(key), self.output(key + "-records"))
                for suffix, reparse in (("", "-reparse"), ("-inline", "-inline-reparse")):
                    source = self.output(key + suffix)
                    self.assertEqual(source, self.output(key + suffix + "-replay"))
                    for name in ("canonical-" + key + suffix + "-replay", "aes-" + key + reparse):
                        self.assertEqual(self.table["hp-" + name][0]["fixture"], dict(source=source))
                self.assertEqual(self.result("aes-" + key + "-inline-reparse")["events"][-1],
                                 dict(row, path="$.x.@.p"))
                if text != value:
                    for lane in ("aes", "canonical"):
                        req, exp = self.table[f"hp-{lane}-{key}-invalid"]
                        self.assertEqual(req["fixture"]["events"], [dict(row, value=text)])
                        self.assertFalse(exp["ok"])
                        self.assertIsNone(exp["result"])

    def test_joint_document(self):
        expected = self.result("aes-document")["events"]
        self.assertEqual(self.output("joint"), self.output("reconstruct"))
        for name in ("physical", "typed", "untyped"):
            key = "joint-" + name
            rows = self.result("aes-" + key + "-document")["events"]
            self.assertEqual(self.result("aes-" + key + "-body")["events"], rows[2:])
            self.assertEqual(self.result("annotations-" + key)["annotations"], [])
            native = self.result("core-" + key)["bindings"]
            portable = []
            for binding in native:
                item = {k: v for k, v in binding.items() if not k.endswith("_span")}
                if item["path"].startswith('$.<"aeon">.'):
                    item["header"] = item.pop("path").replace('$.<"aeon">', "$", 1)
                portable.append(item)
            self.assertEqual(portable, rows)
            if name == "untyped":
                self.assertEqual(rows, [dict(header="$.profile", kind="StringLiteral", value="core"), *expected[1:]])
                self.assertEqual(self.output(key), self.output("joint").replace("profile:string", "profile"))
                self.assertEqual(self.output(key), self.output(key + "-records"))
            else:
                self.assertEqual(rows, expected)
                self.assertEqual(self.output(key), self.output("joint"))

    def test_reserved_base64_and_opaque_encoding(self):
        import base64
        key = "legacy-baseline-009-encoding-literals-preserve-base64url-padding"
        for case in (key, "replay-" + key):
            source = self.table["hp-canonical-" + case][0]["fixture"]["source"]
            encoded = source.split("payload:base64 = &")[1].rstrip("\n")
            self.assertEqual(base64.urlsafe_b64encode(base64.urlsafe_b64decode(encoded)).decode(), encoded)
            self.assertEqual(encoded, "abc-_w==")
            self.assertTrue(self.output(case).endswith("payload:base64 = &" + encoded + "\n"))
        req, exp = self.table["hp-canonical-invalid-base64"]
        self.assertTrue(req["fixture"]["source"].endswith("payload:base64 = &abc-_=="))
        self.assertEqual(exp["errors"][0]["code"], "DATATYPE_LITERAL_MISMATCH")
        self.assertIsNone(exp["result"])
        self.assertEqual(self.output("opaque-encoding"), "payload:encoding = &abc-_==\n")

    def test_declared_prose(self):
        for suffix, value in [("compact", "text"), ("multiline", "first\nsecond")]:
            key = "declared-prose-" + suffix
            core = self.result("core-" + key)
            self.assertEqual((core["effective_mode"], core["claim"]), ("strict", "verified"))
            expected = dict(kind="ProseLiteral", datatype="prose", generics=[], clarifiers=[], value=value)
            rows = self.result("aes-" + key + "-document")["events"]
            self.assertEqual(rows[1:], [dict(expected, header="$.summary"), dict(expected, path="$.v")])
            self.assertEqual(self.result("aes-" + key + "-body")["events"], rows[2:])
            for profile in ("complete", "partial"):
                self.assertEqual(self.result("aes-" + key + "-" + profile)["events"], rows)
            for item, path in zip(core["bindings"][1:], ('$.<"aeon">.summary', '$.v'), strict=True):
                self.assertEqual({k: v for k, v in item.items() if not k.endswith("_span")},
                                 dict(expected, path=path))
            self.assertEqual(self.table["hp-canonical-" + key + "-records"][0]["fixture"]["events"], rows)
            self.assertEqual(self.output(key).count(":prose = "), 2)
            self.assertEqual(self.output(key), self.output(key + "-records"))
            self.assertEqual(self.output(key), self.output(key + "-replay"))

    def test_historical_successors(self):
        migration = decode((ROOT / "docs/protocol/v2/successors.json").read_bytes())
        for lane, count in {"core": 725, "annotations": 16, "aes": 104, "canonical": 225}.items():
            base = ROOT / "cts" / lane / "v1"
            stem = "annotation-stream" if lane == "annotations" else lane
            manifest = decode((base / f"{stem}-cts.v1.next.json").read_bytes())
            selected = {}
            for ref in manifest["suites"]:
                suite = decode((base / ref["file"]).read_bytes()) if "file" in ref else ref
                selected.update({t["id"]: t for t in suite["tests"] if t["id"] not in ref.get("exclude_tests", [])})
            self.assertEqual(len(selected), count)
            self.assertEqual(selected.keys(), migration[lane].keys())
            for name, (action, *ids) in migration[lane].items():
                self.assertEqual(action, ("keep", "replace", "split")[min(2, len(ids))])
                for target in ids:
                    self.assertEqual(self.table[target][0]["lane"], lane)
                if lane != "canonical":
                    continue
                self.assertEqual(ids[0], "hp-canonical-legacy-" + name.removeprefix("canonical-"))
                req, exp = self.table[ids[0]]
                if not selected[name]["expected"]["ok"]:
                    self.assertFalse(exp["ok"], name)
                if exp["ok"]:
                    source = bytes.fromhex(exp["result"]["canonical_hex"]).decode()
                    self.assertFalse(source.startswith("aeon:header"), name)
                    replay, replay_exp = self.table[ids[-1]]
                    self.assertEqual(replay["fixture"], dict(req["fixture"], source=source))
                    self.assertEqual(replay_exp, exp)

    def test_no_top_level_diagnostic_for_frames_or_decoded_text(self):
        for name in ("core-reset", "aes-seed-single-construct"):
            req, _ = self.table["hp-" + name]
            for location in ([0, 1], None):
                diagnostic = dict(stage="input", code="INVALID_UTF8", path=None, span=location)
                invalid = dict(ok=False, errors=[diagnostic], warnings=[], result=None)
                with self.subTest(case=name, span=location), self.assertRaisesRegex(
                        ValueError, "requires a successful expectation"):
                    check_expected(req["operation"], req["fixture"], invalid)

    def test_reject_corrupt_matrix(self):
        for name, change in [
            ("core-reset", lambda r: r["frames"].pop()),
            ("core-reset", lambda r: r["frames"][1].update(effective_mode="strict")),
            ("core-spans-expanded", lambda r: r.update(wrapper_span=[0, 1])),
            ("aes-node-prefix-document", lambda r: r["events"][0].update(tag="extra")),
            ("aes-node-metadata-document", lambda r: r["events"].pop(0)),
            ("aes-seed-cr-convert", lambda r: r["events"][0].update(kind="StringLiteral")),
            ("aes-seed-cr-construct", lambda r: r["events"][0].update(value=" X")),
            ("aes-mixed-partial", lambda r: r["events"][-1].update(value="new")),
        ]:
            req, exp = deepcopy(self.table["hp-" + name])
            change(exp["result"])
            with self.subTest(case=name), self.assertRaises(ValueError):
                check_expected(req["operation"], req["fixture"], exp)
