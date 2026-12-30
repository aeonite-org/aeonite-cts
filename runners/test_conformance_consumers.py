"""Check the successor consumer fixtures against the frozen candidate inputs."""
from copy import deepcopy
import unittest

from conformance_consumers import selections
from run_header_prose import compare
from snapshot_v2 import inventory, load


class ConsumerSelections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        book = inventory()
        cls.rows = {lane: load(book, lane)[1] for lane in ("aeos", "finalize-map", "aes")}
        cls.selected = selections(cls.rows)
        cls.maps = {case["id"].removeprefix("finalize-map-records-"): case
                    for _, case in cls.selected["finalize-map/complete"]
                    if case["operation"] == "records"}

    def test_selection_is_additive_except_for_composer(self):
        for lane, count in (("aeos", 301), ("finalize-map", 37)):
            cases = self.selected[f"{lane}/complete"]
            self.assertTrue(all(actual == lane for actual, _ in cases))
            self.assertEqual(len({row["id"] for _, row in cases}), count)
            self.assertEqual(len(cases), count)
            origins = {row["id"] for row in self.rows[lane]}
            self.assertEqual([row for _, row in cases if row["id"] in origins],
                             [row for row in self.rows[lane] if row["operation"] != "compose"])
        self.assertEqual(len(self.maps), 9)

    def test_prepared_schemas(self):
        prepared = [row for _, row in self.selected["aeos/complete"]
                    if row["id"].startswith("aeos-prepared-")]
        self.assertEqual(len(prepared), 8)
        self.assertNotIn("compose", {row["operation"] for _, row in self.selected["aeos/complete"]})
        for kind in ("NumberLiteral", "ProseLiteral"):
            origin = next(row for row in self.rows["aeos"]
                          if row["id"] == "rev-aeos-vocabulary-compose-" + kind.lower())
            selected = [row for row in prepared if row["id"].startswith("aeos-prepared-" + kind.lower())]
            self.assertEqual([row["input"]["stream"] for row in selected], origin["input"]["samples"])
            self.assertEqual([row["expected"]["ok"] for row in selected], [True, True, False, False])
            self.assertEqual([row["expected"]["errors"] for row in selected],
                             [[], [], [{"code": "missing_required_field"}], [{"code": "kind_mismatch"}]])
            for row in selected:
                self.assertEqual(row["operation"], "schema")
                self.assertEqual(set(row["input"]), {"stream", "rules"})
                self.assertEqual(row["input"]["rules"], [{"path": "$.x", "constraints": {
                    "required": True, "any_of": [{"kind": "StringLiteral", "datatype": "string"},
                                                  {"kind": kind}]}}])
                self.assertEqual(row["expected"]["result"], {"events": row["input"]["stream"]["events"]})

    def test_incomplete_origins_fail_closed(self):
        rows = dict(self.rows, aeos=[row for row in self.rows["aeos"]
                                     if row["operation"] != "compose"])
        with self.assertRaisesRegex(ValueError, "missing AEOS"):
            selections(rows)
        rows = deepcopy(self.rows)
        next(row for row in rows["aeos"] if row["operation"] == "compose")["input"]["samples"].pop()
        with self.assertRaisesRegex(ValueError, "unexpected samples"):
            selections(rows)

    def entries(self, name):
        return self.maps[name]["expected"]["result"]["entries"]

    def test_text_descriptors_and_identity(self):
        self.assertEqual(self.entries("text"), [
            {"path": "$.s", "kind": "StringLiteral", "value": "  A\r\n  B"},
            {"path": "$.p", "kind": "ProseLiteral", "value": "A\nB"},
        ])
        self.assertEqual(self.entries("header"), [
            {"path": "$.n", "kind": "NumberLiteral", "identity": "two", "value": "2"}])
        self.assertEqual(self.entries("attributes"), [
            {"path": "$.a.@.x", "kind": "StringLiteral", "identity": "attribute-id", "value": "metadata"}])
        self.assertEqual(self.entries("descriptors"), [{
            "path": "$.duration", "kind": "SymbolicLiteral", "datatype": "symbol",
            "generics": [{"datatype": "time", "generics": [], "clarifiers": []}],
            "clarifiers": [{"kind": "StringLiteral", "value": "minutes"}], "value": "1min",
        }])

    def test_symbolic_references_and_structure(self):
        self.assertEqual([(e["path"], e["kind"], e["value"]) for e in self.entries("references")],
                         [("$.first", "CloneReference", "$.tag[0]"),
                          ("$.second", "PointerReference", "$.tag[1]"),
                          ("$.copy", "CloneReference", "$.tag")])
        self.assertEqual(self.entries("references")[-1]["datatype"], "node")
        self.assertEqual(self.entries("nodes")[0], {"path": "$.tag", "kind": "NodeLiteral",
                                                    "identity": "node-head-id", "tag": "tag"})
        self.assertEqual(self.entries("indexed"), [
            {"path": "$.items", "kind": "ListNode"},
            {"path": "$.items[0]", "kind": "NodeLiteral", "tag": ""},
            {"path": "$.items[1]", "kind": "NodeLiteral", "tag": ""},
        ])
        self.assertEqual([e["path"] for e in self.entries("containers")],
                         ["$.title", "$.title[0]", "$.scores", "$.scores.alice"])

    def test_protocol_detects_lossy_maps(self):
        for name, field in (("scalars", "value"), ("nodes", "identity"), ("nodes", "tag"),
                            ("descriptors", "clarifiers"), ("references", "kind")):
            with self.subTest(name=name, field=field):
                case = self.maps[name]
                req = dict(protocol="cts.protocol.v2", case_id=case["id"], capability="finalize-map.records")
                response = dict(req, **deepcopy(case["expected"]))
                self.assertIsNone(compare(req, case["expected"], response))
                del response["result"]["entries"][0][field]
                self.assertIn(field, compare(req, case["expected"], response))


if __name__ == "__main__":
    unittest.main()
