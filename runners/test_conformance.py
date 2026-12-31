"""Selection, pairing and wire checks. These do not certify any implementation."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path, PureWindowsPath
import tempfile
import unittest
from unittest.mock import patch

import conformance as cf
import run_conformance as cli


class ScopeChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index, cls.groups = cf.verify()
        cls.targets = cls.index["targets"]

    def cases(self, key):
        return [case for _, case in self.groups[key]]

    def test_inherited_path_is_portable(self):
        book = cf.snapshot_v2.inventory()
        with patch.object(cf.snapshot_v2, "inventory", return_value=book), \
                patch.object(cf.snapshot_v2, "INDEX", PureWindowsPath(cf.snapshot_v2.INDEX)):
            rebuilt, _ = cf.verify()
        self.assertEqual(rebuilt, self.index)

    def test_all_targets_are_new_and_complete(self):
        base = cf.snapshot_v2.inventory()["targets"]
        self.assertEqual(self.targets.keys(), base.keys())
        self.assertEqual(len(self.groups), 57)
        self.assertEqual(len({m["snapshot_id"] for m in self.targets.values()}), 23)
        self.assertEqual(len({m["spec_snapshot_id"] for m in self.targets.values()}), 23)
        for lane, target in self.targets.items():
            self.assertEqual(target["inherits"], base[lane]["snapshot_id"])
            self.assertNotEqual(target["snapshot_id"], target["inherits"])
            self.assertNotEqual(target["spec_snapshot_id"], base[lane]["spec_snapshot_id"])
            for name, rule in target["scopes"].items():
                key = lane + "/" + name
                expected = self.groups[key]
                selected = cli.select(self.index, self.groups, target["snapshot_id"], name)[1]
                self.assertEqual(selected, expected)
                self.assertEqual(len(expected), rule["test_count"])
                ids = {(k, c["id"]) for k, c in expected}
                self.assertEqual(len(ids), len(expected))
                for dep in rule["requires"]:
                    self.assertTrue(all((k, c["id"]) in ids for k, c in self.groups[lane + "/" + dep]))
                for request, _ in cli.exchanges(self.index, selected):
                    owner = self.targets[request["lane"]]
                    self.assertEqual(request["snapshot_id"], owner["snapshot_id"])
                    self.assertEqual(request["protocol"], "cts.protocol.v2")

    def test_no_implicit_or_obsolete_selection(self):
        for snapshot, name in [(self.targets["query"]["inherits"], "complete"),
                               (self.targets["query"]["snapshot_id"], "parser"),
                               (self.targets["core"]["snapshot_id"], "transport"),
                               (self.targets["limits"]["snapshot_id"], "complete"),
                               (self.targets["integrity"]["snapshot_id"], "complete")]:
            with self.assertRaises(ValueError):
                cli.select(self.index, self.groups, snapshot, name)

    def test_dependency_cycles_and_conflicting_observations_fail(self):
        a = {"id": "one", "expected": True}
        b = {"id": "one", "expected": 1}
        local = {"x/a": [("x", a)], "x/b": [("x", b)]}
        for dep in ["missing", "a", "b"]:
            rules = {"x/a": {"requires": [dep], "role": "scope"},
                     "x/b": {"requires": ["a"], "role": "scope"}}
            with self.assertRaises(ValueError):
                cf.compose(rules, local)
        rules["x/a"]["requires"] = []
        with self.assertRaisesRegex(ValueError, "conflicting"):
            cf.compose(rules, local)
        local["x/b"] = [("x", a)]
        self.assertEqual(len(cf.compose(rules, local)[0]["x/b"]), 1)

    def test_changed_observation_breaks_the_frozen_selection(self):
        changed = deepcopy(self.index)
        changed["targets"]["aeos"]["scopes"]["complete"]["cases_sha256"] = "0" * 64
        read = cf.snapshot_v2.checked
        def replace(path, pin):
            return changed if pin == cf.INDEX_PIN else read(path, pin)
        with patch.object(cf.snapshot_v2, "checked", side_effect=replace):
            with self.assertRaisesRegex(ValueError, "selection differs"):
                cf.verify()

    def test_scope_composition_and_mappings(self):
        for lane in ["events", "telex", "film"]:
            for direction in ["reader", "writer"]:
                scope = self.groups[lane + "/" + direction]
                mappings = {c["input"].get("nodes", "indexed") for owner, c in scope if owner == lane}
                self.assertEqual(mappings, {"tagged", "indexed"})
                self.assertFalse(any(c["operation"] == "cycle" for _, c in scope))
            self.assertTrue(any(c["operation"] == "cycle" for c in self.cases(lane + "/combined")))
        self.assertEqual(Counter(k for k, _ in self.groups["telex/combined"])["events"], 78)
        reader = self.cases("film/reader")
        self.assertEqual(sum(c["operation"] == "decode-stream" for c in reader), 32)
        self.assertTrue(all("canonical_hex" not in (c["expected"]["result"] or {}) for c in reader))
        self.assertTrue(any(c["operation"] == "reencode" for c in self.cases("film/combined")))
        self.assertEqual(sum(c["operation"] == "accept-input" for c in self.cases("telex/reader")), 29)

    def test_note_interchange(self):
        storage = self.cases("note/storage.combined")
        self.assertEqual(Counter(c["operation"] for c in storage),
                         {"read": 165, "write": 126, "cycle": 38, "validate": 18, "equal": 4})
        for fmt, cycle in [("aeon", "recompile"), ("telex", "wire-cycle"),
                           ("film", "wire-cycle"), ("events", "interchange")]:
            for direction in ("import", "export"):
                checks = self.cases(f"note/{fmt}.{direction}")
                self.assertTrue(all(c["operation"] in (direction, "export-source") for c in checks))
                self.assertTrue(any(c["expected"]["ok"] for c in checks))
            combined = self.cases(f"note/{fmt}.combined")
            self.assertTrue(any(c["operation"] == cycle and c["expected"]["ok"] for c in combined))
            self.assertTrue(all(c["input"].get("format", fmt) == fmt for c in combined))

    def test_bindings_and_integrity(self):
        for key, selection in self.groups.items():
            if key.startswith("poem/"):
                for _, c in selection:
                    f = c["input"]
                    self.assertTrue(key.startswith(f"poem/binding{f['binding']}.{f['transport']}."))
        combined = self.cases("poem/binding2.http.combined")
        self.assertEqual(sum(c["operation"] == "http-cycle" for c in combined), 2)
        self.assertTrue(any(not c["expected"]["ok"] and
                            c["input"].get("selected") == "application/vnd.aeon.poem-experiment+telex"
                            for c in combined))
        for name, op, count in [("gp-sha256", "gp", 46), ("aes-sha256-excluded", "aes", 20)]:
            self.assertEqual(Counter(c["operation"] for c in self.cases("integrity/" + name)), {op: count})

    def test_extensions_and_prerequisites(self):
        for key, count in {"value-semantics/default": 69, "value-semantics/natural-ascii": 1,
                           "value-semantics/same-base": 83, "value-semantics/cross-base": 93,
                           "aeonic-comparison/baseline": 151, "aeonic-comparison/declared-order": 168,
                           "query/complete": 271, "query/transform": 7, "query/validation-policy": 6}.items():
            self.assertEqual(len(self.groups[key]), count)
        base = [c["id"] for c in self.cases("value-semantics/default")]
        for case in ["048", "049"]:
            self.assertTrue(any("-" + case + "-" in name for name in base))
        self.assertFalse(any("-047-" in name for name in base))
        self.assertEqual(self.targets["query"]["scopes"]["transform"]["role"], "evidence")
        self.assertEqual(self.targets["limits"]["scopes"]["compile"]["role"], "support")
        self.assertGreaterEqual(sum("resolve-child" in c["id"] for c in self.cases("query/complete")), 8)

    def test_native_export_and_fail_fast(self):
        args = ["--snapshot", self.targets["integrity"]["snapshot_id"],
                "--scope", "gp-sha256", "--specs-root", "fixture"]
        with tempfile.TemporaryDirectory() as path, patch.object(cli, "verify", return_value=(
                self.index, self.groups)), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            target = Path(path) / "out.jsonl"
            self.assertEqual(cli.main(args + ["--export", str(target)]), 0)
            rows = [json.loads(line) for line in target.read_text().splitlines()]
            self.assertEqual(len(rows), 46)
            self.assertEqual(rows[0]["request"]["operation"], "gp")
            self.assertEqual(cli.main(args + ["--export", str(target)]), 2)
            response = dict(rows[0]["expected"], **{k: rows[0]["request"][k]
                                                   for k in ("protocol", "capability", "case_id")})
            response["result"] = None
            with patch.object(cli, "invoke", return_value=response) as invoke:
                self.assertEqual(cli.main(args + ["--sut", "fake"]), 1)
                invoke.assert_called_once()


if __name__ == "__main__":
    unittest.main()
