"""Regression controls for C3. These tests do not qualify an adapter."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest

from downstream import BASE, LANES, check, load_target, request
from header_prose import ROOT, fixed_prose
from run_header_prose import compare, invoke


class Downstream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.targets = [load_target(lane) for lane in LANES]
        cls.cases = {t["id"][3:]: t for _, tests in cls.targets for t in tests}

    def result(self, name):
        return self.cases[name]["expected"]["result"]

    def test_closed_inventory_and_strict_responses(self):
        check()
        self.assertEqual(len(self.cases), 748)
        self.assertEqual(len(self.targets), 19)
        for meta, tests in self.targets:
            def accepted(t):
                expected = t["expected"]
                if meta["lane"].startswith("aeonic-"):
                    return expected["result"]["outcome"]["outcome"] == "value"
                return expected["ok"]
            self.assertEqual({accepted(t) for t in tests}, {False, True}, meta["lane"])
            for test in tests:
                req = request(meta, test)
                self.assertNotIn("expected", req)
                reply = {k: req[k] for k in ("protocol", "case_id", "capability")}
                reply.update(deepcopy(test["expected"]))
                self.assertIsNone(compare(req, test["expected"], reply))
                reply["result"] = {"unexpected": True}
                self.assertTrue(compare(req, test["expected"], reply))

    def test_subprocess_observes_input_only(self):
        meta, tests = load_target("inspect")
        case = next(t for t in tests if t["id"] == "hp-inspect-prose-control")
        req = request(meta, case)
        script = """
import json, sys
r = json.load(sys.stdin)
assert 'expected' not in r and r['fixture'] == {'source': 'x=>`  Hello`'}
response = {k: r[k] for k in ('protocol','case_id','capability')}
response.update(ok=True, errors=[], warnings=[], result=dict(declared_mode=None,
    events=[dict(path='$.x', kind='ProseLiteral', value='Hello')]))
print(json.dumps(response))
"""
        response = invoke(req, [sys.executable, "-c", script], None, None)
        self.assertIsNone(compare(req, case["expected"], response))
        response["result"]["events"][0]["kind"] = "StringLiteral"
        self.assertTrue(compare(req, case["expected"], response))

    def test_artifact_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / BASE, root / BASE)
            shutil.copytree(ROOT / "docs/protocol/v2", root / "docs/protocol/v2")
            lock = json.loads((root / "docs/protocol/v2/downstream-sources.json").read_bytes())
            for name in lock["baselines"]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            check(root)
            (root / BASE / "suites/note.json").write_text("[]")
            with self.assertRaisesRegex(ValueError, "fixture drift"):
                check(root)
            (root / next(iter(lock["baselines"]))).write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "source mismatch"):
                check(root)

    def test_worked_carriers(self):
        self.assertEqual(self.result("film-default-write")["bytes_hex"],
                         "4f5f5fff020012001a09242e6d6573736167650568656c6c6f")
        self.assertEqual(bytes.fromhex(self.result("telex-worked-write")["bytes_hex"]),
                         b"telex.aes=2\nprojection=aeon.document.v1\n\nheader=$.intro\n"
                         b"kind=ProseLiteral\nvalue=Hello\\nworld\n\npath=$.message\nkind=StringLiteral\nvalue=hello\n")
        for lane in ("events", "film", "telex"):
            passes = self.result(lane + "-mixed-cycle")["passes"]
            self.assertEqual(passes[0], passes[1])
            rows = passes[0]["stream"]["events"]
            self.assertEqual(rows[1]["datatype"], "productDescription")
            self.assertNotIn("datatype", rows[2])
            self.assertEqual(rows[1]["value"], rows[2]["value"])
            self.assertNotEqual(rows[1]["kind"], rows[2]["kind"])

    def test_note_worked_files(self):
        for profile, size, length, prefix in ((1, "3b", "0b", ""), (2, "44", "14", "0b000000000000000a")):
            self.assertEqual(self.result(f"note-p{profile}-header-write")["bytes_hex"],
                             f"4e4f54450d0a1a89020000000{profile}000000{size}000000000000000100000001000100"
                             f"3000000000000000{length}00000000000000{prefix}010102010301781e014100")
        self.assertEqual(self.result("note-p1-number-write")["bytes_hex"][96:], "01000104017800000008023432")

    def test_note_independent_decompression(self):
        for name, case in self.cases.items():
            if not (name.startswith("note-p2-") and name.endswith("-read")):
                continue
            raw = bytes.fromhex(case["input"]["bytes_hex"])
            self.assertEqual(raw[8:13], bytes.fromhex("0200000002"))
            data = bytearray()
            i = 56
            while i < len(raw):
                token = raw[i]
                i += 1
                if token < 128:
                    data += raw[i:i + token + 1]
                    i += token + 1
                else:
                    offset = int.from_bytes(raw[i:i + 2], "little")
                    i += 2
                    for _ in range(token - 125):
                        data.append(data[-offset])
            self.assertEqual(len(data), struct.unpack_from("<Q", raw, 48)[0])
            other = self.cases[name.replace("-p2-", "-p1-")]
            self.assertEqual(data.hex(), other["input"]["bytes_hex"][96:])
            if "present-empty" in name:
                self.assertEqual(data.hex(), "0101020000")
                self.assertFalse(case["expected"]["ok"])

    def test_standalone_validation(self):
        for lane in ("events", "note"):
            samples = [t for key, t in self.cases.items()
                       if key.startswith(lane + "-") and t["operation"] == "validate"]
            for ok in (False, True):
                self.assertTrue(any(t["expected"]["ok"] == ok for t in samples), lane)
        self.assertEqual(self.result("note-empty")["tree"], [1, None, []])
        for profile in ("partial", "complete"):
            for plane in ("header", "body"):
                for label in ("description", "untyped"):
                    key = f"events-{plane}-{profile}-{label}"
                    self.assertFalse(self.cases[key]["expected"]["ok"])
                    self.assertTrue(self.cases[key + "-fixed"]["expected"]["ok"])

    def test_note_interchange_observes_each_native_pass(self):
        for name in ("empty", "number", "header", "typed", "profile", "both", "string", "lines"):
            key = "note-interchange-" + name
            expected = dict(tree=self.result("note-source-" + name)["tree"],
                            stream=self.cases[key]["input"]["stream"])
            self.assertEqual(self.result(key)["passes"], [expected, expected])
        value = self.result("note-interchange-lines")["passes"][1]["stream"]["events"][0]["value"]
        self.assertEqual(value, "A😀\n  B  ")

    def test_aeonic_admission_before_operand(self):
        for lane in ("string", "list"):
            for variant, value, stage, reason in (("number", 0, "admission", "invalid_request"),
                                                   ("boolean", False, "operand", "invalid_operand")):
                key = f"aeonic-{lane}-index-{variant}"
                operand = self.cases[key]["input"]["request"]["input"]["operands"][1]
                self.assertIs(type(operand["value"]), type(value))
                self.assertEqual(self.result(key)["outcome"],
                                 dict(outcome="diagnostic", reason=reason, stage=stage, work="0"))

    def test_inputs_to_hash(self):
        for name, t in self.cases.items():
            if not name.startswith("integrity-"):
                continue
            result = self.result(name)
            if not t["expected"]["ok"]:
                self.assertEqual(result, {"inputs_hex": []})
                continue
            raw, = result["inputs_hex"]
            self.assertEqual(hashlib.sha256(bytes.fromhex(raw)).hexdigest(), result["sha256"])
            if name.endswith("-attached"):
                self.assertEqual(result, self.result(name[:-9] + "-bare"))
        for name, content in (("version", ":aeon = {\n  version:kadot = ^1.0\n}\n"),
                              ("one", "x = 1\n"), ("empty", ""),
                              ("version-one", ":aeon = {\n  version:kadot = ^1.0\n}\n\nx = 1\n")):
            self.assertEqual(self.result(f"integrity-{name}-attached")["inputs_hex"], [content.encode().hex()])
        self.assertEqual(self.result("integrity-intrinsic-bare"), self.result("integrity-typed-bare"))
        self.assertNotEqual(self.result("integrity-intrinsic-bare"), self.result("integrity-omitted-bare"))
        self.assertNotEqual(self.result("integrity-prose-bare"), self.result("integrity-string-bare"))
        self.assertEqual(self.result("integrity-worked-attached")["sha256"],
                         "093c2746330fcb606779617867c046a86775419c7f97abffd9873d2d0c911b53")
        self.assertEqual(self.result("integrity-profile-attached")["sha256"],
                         "604084c038230d421ce48349707e741e0d021713242b13b256a0f86f1032fd25")

    def test_side_effects(self):
        for name, test in self.cases.items():
            result = self.result(name)
            if name.startswith("mutate-"):
                op = test["input"]["operation"]
                self.assertEqual(result["planned"], result["submitted"])
                if "construct_from" in test["input"]:
                    self.assertNotIn("value", op)
                    self.assertEqual(dict(op, value=result["value_after"]), result["submitted"])
                else:
                    self.assertEqual(op, result["submitted"])
                if result["planned"].get("kind") == "prose" and test["expected"]["ok"]:
                    self.assertTrue(fixed_prose(result["value_after"]))
            if not test["expected"]["ok"]:
                if name.startswith(("mutate-", "instruction-")):
                    self.assertTrue(result["unchanged"])
                    self.assertEqual(result["writes"], 0)
                if name.startswith("instruction-"):
                    self.assertEqual((result["plans"], result["flatten_calls"]), ([], 0))
                if name.startswith("poem-") and test["operation"] == "receive":
                    self.assertEqual(result["deliveries"], [])
        for kind in ("prose", "symbol"):
            self.assertTrue(self.cases[f"instruction-list-{kind}-authorized"]["expected"]["warnings"])

    def test_query_descriptors_follow_selected_bindings(self):
        spaced = dict(path="$.content.d", kind="StringLiteral", value="  Hello",
                      datatype="string", generics=[], clarifiers=[])
        self.assertEqual(self.result("query-spaces")["selected"], [spaced])
        stable = self.result("query-stable")["selected"]
        self.assertEqual(stable[0], spaced)
        self.assertEqual([row.get("datatype") for row in stable], ["string", "string", "prose", None])

    def test_explicit_construction_has_no_preset_answer(self):
        for label in ("typed", "custom", "untyped"):
            key = f"mutate-{label}-crlf"
            direct = self.cases[key]
            built = self.cases[key + "-constructed"]
            self.assertEqual(direct["input"]["operation"]["value"], "Hello\r\nWorld")
            self.assertFalse(direct["expected"]["ok"])
            self.assertEqual(built["input"]["construct_from"], "Hello\r\nWorld")
            self.assertNotIn("value", built["input"]["operation"])
            self.assertEqual(built["expected"]["result"]["submitted"]["value"], "Hello\nWorld")

    def test_transport_and_intent(self):
        fifo = self.cases["poem-http-frozen"]["input"]
        self.assertEqual(fifo["selected"], "application/vnd.aeon.poem-experiment+telex")
        self.assertEqual(self.cases["poem-websocket-article"]["input"]["selected"], "poem.telex.v2")
        self.assertEqual(self.result("instruction-direct-prose")["plans"],
                         [dict(op="create", parent="$.article.content", name="introduction", kind="prose", value="Hello")])
        self.assertEqual(self.cases["aeos-either-proseliteral"]["input"]["rules"][0]["constraints"],
                         dict(required=True, min_length=1, any_of=[dict(type="StringLiteral"), dict(type="ProseLiteral")]))

    def test_composer_and_budgets(self):
        for kind in ("prose", "number"):
            rule = self.result(f"aeos-compose-{kind}literal")["rule"]["constraints"]
            self.assertEqual(set(rule), {"required", "any_of"})
            self.assertNotIn("datatype", rule["any_of"][1])
        for name, test in self.cases.items():
            if name.startswith("aeonic-string-"):
                out = self.result(name)["outcome"]
                if out["outcome"] == "value":
                    scalars = sum(len(v["value"]) for v in self.result(name)["operands"]
                                  if v["category"] in ("string", "prose"))
                    self.assertEqual(out["work"], str(scalars + 1))
                else:
                    self.assertEqual(out["work"], "0")
