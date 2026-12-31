"""Exercise the Core scope selections and v2 observations without a runtime."""

from collections import Counter
from copy import deepcopy
from itertools import product
import json
import unittest

from conformance_core import selections
from run_header_prose import compare, request
from snapshot_v2 import inventory, load


class CoreScopes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        book = inventory()
        cls.rows = {lane: load(book, lane)[1] for lane in ("core", "aes", "limits", "inspect")}
        original = deepcopy(cls.rows)
        cls.scopes = selections(cls.rows)
        if original != cls.rows:
            raise AssertionError("scope derivation changed a frozen input")
        cls.complete = cls.scopes["core/complete"]
        cls.validation = cls.scopes["core/validation"]
        cls.by_id = {case["id"]: case for lane, case in cls.validation}

    def test_dependencies_and_ownership(self):
        self.assertEqual(set(self.scopes),
                         {"core/validation", "core/complete", "aes/complete", "inspect/complete"})
        for lane in ("aes", "inspect"):
            self.assertEqual(self.scopes[lane + "/complete"], [(lane, c) for c in self.rows[lane]])
        self.assertEqual(Counter(c["operation"] for _, c in self.scopes["inspect/complete"]),
                         {"modes": 11, "inspect": 5})
        self.assertEqual([case for lane, case in self.complete if lane == "limits"], self.rows["limits"])
        self.assertEqual([case for lane, case in self.complete if lane == "core"
                          and case["operation"] != "validate-boundary"], self.rows["core"])
        self.assertEqual(Counter(case["operation"] for lane, case in self.complete if lane == "aes"),
                         {"project-body": 217, "project-document": 282})
        for scope in self.scopes.values():
            self.assertEqual(len(scope), len({(lane, c["id"]) for lane, c in scope}))

    def test_validity_observes_all_carriers_and_preserves_inputs(self):
        self.assertEqual(len(self.complete), len(self.validation))
        counts = Counter()
        decisions = Counter()
        for (lane, src), (dst_lane, dst) in zip(self.complete, self.validation):
            self.assertEqual(dst_lane, "core")
            if src["operation"] == "validate-boundary":
                self.assertEqual(src, dst)
                continue
            self.assertEqual(dst["id"], f"validate-decision-{lane}-{src['id']}")
            fixture = dict(src["input"])
            if src["operation"] == "aeos-gate":
                fixture["check_claim"] = True
            self.assertEqual(dst["input"], fixture)
            req = request(dict(lane="core", snapshot_id="test", specification_revision="test"), dst)
            counts[req["capability"]] += 1
            observed = dst["expected"]
            self.assertIs(observed["ok"], True)
            self.assertEqual((observed["errors"], observed["warnings"]), ([], []))
            if "frames" in fixture:
                self.assertEqual(observed["result"], {"frames": [True] * len(fixture["frames"])})
            else:
                self.assertIs(observed["result"]["valid"], src["expected"]["ok"])
                decisions[observed["result"]["valid"]] += 1
        self.assertEqual(counts, {"validate-decision.source": 1782, "validate-decision.chunks": 9,
                                  "validate-decision.bytes_hex": 3, "validate-decision.utf16_units": 1,
                                  "validate-decision.frames": 1})
        self.assertEqual(decisions, {True: 1020, False: 775})

    def test_decisions_agree_across_operations(self):
        # Reject evidence from a failed output operation unrelated to Core
        # validity. The same carrier, options and claim check must agree.
        seen = {}
        for (_, src), (_, dst) in zip(self.complete, self.validation):
            if dst["operation"] != "validate-decision":
                continue
            key = json.dumps(dst["input"], sort_keys=True)
            result = dst["expected"]["result"]
            self.assertEqual(seen.setdefault(key, result), result, dst["id"])
            expected = src["expected"]
            if src["operation"] == "inspect":
                self.assertIs(expected["result"]["parse_ok"], result["valid"])
            if src["operation"] in ("project-document", "project-body"):
                for err in expected["errors"]:
                    self.assertIn(err["stage"], {"structure", "policy", "family",
                                                 "reference", "syntax", "presence"})
            if src["operation"] == "source-spans":
                self.assertIs(result["valid"], True)
        self.assertEqual(len(seen), 1443)

    def test_effective_mode_and_claim_are_separate(self):
        effective = self.by_id["validate-decision-core-hp-core-failed-claim"]
        claim = self.by_id["validate-decision-core-hp-core-gate-strict"]
        self.assertEqual(claim["input"], dict(effective["input"], check_claim=True))
        self.assertEqual(effective["expected"]["result"], {"valid": True})
        self.assertEqual(claim["expected"]["result"], {"valid": False})
        modes = ("transport", "strict", "custom")
        policies = ("reserved_only", "allow_custom")
        matrix = {(f["mode"], f["datatype_policy"]): c["expected"]["result"]["valid"]
                  for _, c in self.validation if c["operation"] == "validate-decision"
                  for f in (c["input"],) if f.get("source") == "s:myToggle = on" and "datatype_policy" in f}
        self.assertEqual(matrix, {(m, p): p == "allow_custom" for m, p in product(modes, policies)})

    def test_completed_rejections_only(self):
        case = self.by_id["validate-decision-core-hp-core-invalid-byte"]
        self.assertIn("bytes_hex", case["input"])
        req = request(dict(lane="core", snapshot_id="test", specification_revision="test"), case)
        expected = case["expected"]
        self.assertEqual(expected["result"], {"valid": False})
        response = {key: req[key] for key in ("protocol", "case_id", "capability")}
        response.update(expected)
        self.assertIsNone(compare(req, expected, response))
        for invalid in ({"ok": False, "errors": [{"code": "timeout"}], "result": None},
                        {"result": None}, {"result": {"valid": 0}}, {"result": {"valid": True}}):
            self.assertTrue(compare(req, expected, dict(response, **invalid)))

    def test_logical_stops_are_mandatory_in_both_scopes(self):
        stops = [case for _, case in self.validation if case["operation"] == "validate-boundary"]
        self.assertEqual(len(stops), 196)
        self.assertEqual(len({c["expected"]["result"]["limit"] for c in stops}), 16)
        self.assertEqual(stops, [c for _, c in self.complete if c["operation"] == "validate-boundary"])
        for suffix, limit, at in (
            ("core-rev-core-path-depth-precedence", "max_events", 6),
            ("core-rev-core-list-items-unicode", "max_list_items", 14),
            ("core-rev-core-input-budget-before-syntax", "max_input_bytes", None),
            ("limits-hp-limits-proseliteral-1", "max_string_codepoints", 2),
            ("limits-hp-limits-stringliteral-1", "max_string_codepoints", 2),
            ("limits-rev-limits-core-limits-018-string-codepoints-one-over", "max_string_codepoints", 4),
        ):
            stop = self.by_id["validate-boundary-" + suffix]
            self.assertEqual(stop["expected"]["result"], {"valid": False, "limit": limit, "at": at})
            self.assertEqual(stop["input"], self.by_id["validate-decision-" + suffix]["input"])


if __name__ == "__main__":
    unittest.main()
