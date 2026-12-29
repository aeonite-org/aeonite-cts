"""Immutable header/prose selections. No runtime qualification from these tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import downstream
import header_prose
from header_prose import ROOT, decode
from run_header_prose import compare
from snapshot_v2 import DIGEST, INDEX, REVISION, TARGETS, inventory, load, select, validate


class Snapshots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = inventory()
        cls.targets = cls.book["targets"]

    def test_ci_checks_out_paired_specification_revision(self):
        workflow = (ROOT / ".github/workflows/repo-hygiene.yml").read_text(encoding="utf-8")
        steps = [step for step in workflow.split("\n      - name: ")
                 if "path: header-prose-snapshots" in step]
        self.assertEqual(len(steps), 1)
        fields = {line.strip() for line in steps[0].splitlines()}
        self.assertIn("repository: aeonite-org/aeonite-specs", fields)
        self.assertIn("ref: " + REVISION, fields)

    def test_inventory_and_development_separation(self):
        self.assertEqual(len(TARGETS), 23)
        self.assertEqual(sum(x["test_count"] for x in self.targets.values()), 5771)
        self.assertEqual(sum(r["test_count"] for x in self.targets.values() for r in x["optional"]), 56)
        for lane, target in self.targets.items():
            with self.subTest(lane=lane):
                meta, cases = load(self.book, lane)
                self.assertEqual(meta["specification_revision"], REVISION)
                self.assertEqual(meta["status"], "experimental")
                self.assertEqual(meta["snapshot_id"], meta["spec_snapshot_id"].replace("-specs-", "-cts-"))
                path = ROOT / target["manifest"]["path"]
                for ref in decode(path.read_bytes())["suites"]:
                    self.assertTrue(ref["file"].startswith("snapshots/"))
                source = decode((ROOT / target["crosswalk"]["path"]).read_bytes())["sources"][0]
                self.assertEqual(source["count"], sum(
                    r["test_count"] for r in decode(path.read_bytes())["suites"]
                    if r["id"] in source["suites"]))
                self.assertEqual(len(cases), target["test_count"])
        self.assertEqual(len(header_prose.load_target("core")[1]), 276)
        self.assertEqual(len(downstream.load_target("query")[1]), 20)

    def test_note_reference_index_boundaries(self):
        # Include the original valid pointer maximum from note-inherited.
        _, cases = load(self.book, "note")
        selected = [t for t in cases if t["id"].startswith(
            ("snapshot-note-index-", "snapshot-note-u64-"))]
        self.assertEqual(len(selected), 64)
        actual = {(t["operation"], json.dumps(t["input"], sort_keys=True)): t["expected"]
                  for t in selected}

        def check(op, profile, fixture, result):
            key = op, json.dumps(dict(profile=profile, **fixture), sort_keys=True)
            self.assertEqual(actual.pop(key), dict(
                ok=result is not None, result=result, warnings=[],
                errors=[] if result is not None else [{"code": "document"}]))

        def tree(kind, n):
            return [1, None, [[4, "x", None, None, [], [27, kind, [[29, str(n)]]]]]]

        for profile in (1, 2):
            for kind in ("clone", "pointer"):
                for n in (0, 2**53 - 1, 2**53, 2**53 + 1, 2**63 - 1, 2**63, 2**64 - 1):
                    value = tree(kind, n)
                    wire = dict(bytes_hex=downstream.note.note(value, profile))
                    check("write", profile, {"tree": value}, wire)
                    check("read", profile, wire, {"tree": value})
                # Overflow exists at the writer boundary only.
                check("write", profile, {"tree": tree(kind, 2**64)}, None)
            invalid = tree("~", 0)
            check("write", profile, {"tree": invalid}, None)
            check("read", profile, {"bytes_hex": downstream.note.note(invalid, profile)}, None)
        self.assertFalse(actual)

    def test_aeos_candidate_dependencies_and_vocabulary(self):
        root = ROOT / "cts/aeos/v1"
        seen = set()
        for ref in decode((root / "aeos-validator-cts.0.19.next.json").read_bytes())["suites"]:
            # Legacy JSON suites can contain fractional policy values.
            suite = json.loads((root / ref["file"]).read_bytes())
            self.assertEqual(ref["id"], suite["id"])
            self.assertLessEqual(set(suite.get("requires", [])), seen)
            seen.add(ref["id"])
        _, cases = load(self.book, "aeos")
        by_id = {case["id"]: case for case in cases}
        for suffix, code in (("old-type", "unknown_constraint_key"),
                             ("old-container", "unknown_constraint_key"),
                             ("removed-integer", "invalid_schema_policy"),
                             ("removed-float", "invalid_schema_policy")):
            case = by_id["rev-aeos-number-" + suffix]
            self.assertEqual([e["code"] for e in case["expected"]["errors"]], [code])
        for suffix in ("before-canonical", "after-canonical"):
            case = by_id["rev-aeos-number-" + suffix]
            self.assertTrue(case["expected"]["ok"])
            self.assertEqual(case["input"]["aes"][0]["value"]["type"], "NumberLiteral")
            schema = json.loads(case["input"]["schema_json"])
            self.assertEqual(schema["rules"][0]["constraints"], {
                "kind": "NumberLiteral", "number_form": "exponent", "integral": True,
            })

    def test_projected_json_preserves_selection_and_index_spaces(self):
        _, rows = load(self.book, "finalize")
        docs = {t["id"]: t["expected"]["result"]["document"] for t in rows if t["expected"]["ok"]}
        self.assertEqual(docs["rev-finalize-finalize-json-006-node-head-attribute-selection"],
                         {"pill": {"@": {"id": "main"}}})
        prefix = "rev-finalize-projection-"
        self.assertEqual(docs[prefix + "empty-selection"], {})
        self.assertEqual(docs[prefix + "same-numeric-index"], {
            "sizes": ["S", "XL"],
            "@": {"sizes": {"@items": {"1": {"stock": 5}}, "@sourceItems": {"1": {"stock": 2}}}},
        })
        for family in ("list", "tuple", "node"):
            sizes = docs[prefix + family + "-order"]["sizes"]
            self.assertEqual(sizes["$children"] if family == "node" else sizes, ["M", "XL"])

    def test_map_selection_has_independent_entries_in_source_order(self):
        _, rows = load(self.book, "finalize-map")
        paths = {
            row["id"].removeprefix("rev-finalize-map-"):
                [entry["path"] for entry in row["expected"]["result"]["entries"]]
            for row in rows if row["expected"]["ok"]
        }
        address = "$.contact.address"
        subtree = [address, address + ".city", address + ".postcode"]
        self.assertEqual(paths["container"], subtree)
        self.assertEqual(paths["leaf"], [address + ".city"])
        self.assertEqual(paths["overlap"], [*subtree, "$.status"])
        self.assertEqual(paths["root"], ["$.contact", "$.contact.name", *subtree, "$.status"])
        for name in ("empty", "missing", "no-reference-expansion"):
            self.assertEqual(paths[name], [])
        for family in ("list", "tuple", "node"):
            self.assertEqual(paths[family + "-indices"], ["$.sizes[1]", "$.sizes[3]"])
        self.assertEqual(paths["node-attribute-selection"], ["$.pill.@.id", "$.pill.@.meta.keep"])
        self.assertEqual(paths["nested-attribute-selection"],
                         ["$.card.label.@.meta.keep", '$.card.label.@.meta.["x.y"]'])
        self.assertEqual(paths["symbolic-references"], ["$.copy", "$.link"])
        for name, entries in paths.items():
            with self.subTest(case=name):
                self.assertEqual(len(entries), len(set(entries)))

    def test_clone_budget_pairs_change_only_the_limit(self):
        _, rows = load(self.book, "finalize", suite="finalize-clone")
        cases = {row["id"]: row for row in rows}
        below = [key for key in cases if key.endswith("-below")]
        self.assertGreaterEqual(len(below), 20)
        for key in below:
            with self.subTest(case=key):
                passed, failed = cases[key.removesuffix("-below")], cases[key]
                self.assertTrue(passed["expected"]["ok"])
                self.assertFalse(failed["expected"]["ok"])
                self.assertEqual(failed["expected"]["errors"], [
                    {"code": "FINALIZE_REFERENCE_BUDGET_EXCEEDED", "path": "$.copy"}])
                options = dict(passed["input"]["options"])
                options["max_materialized_weight"] -= 1
                self.assertEqual(failed["input"], dict(passed["input"], options=options))
        receiver = cases["rev-finalize-clone-node-receiver-attr-only"]
        self.assertEqual(receiver["input"]["options"]["max_materialized_weight"], 0)
        self.assertEqual(receiver["expected"]["result"]["document"],
                         {"copy": {"@": {"id": "secondary"}}})

    def test_radix_visual_separators_are_source_only(self):
        for lane, case_id in (("core", "rev-core-radix16-strict"),
                              ("aes", "rev-aes-radix16-preserves-datatype"),
                              ("inspect", "rev-inspect-radix-representation")):
            row, = [t for t in load(self.book, lane)[1] if t["id"] == case_id]
            self.assertIn("_", row["input"]["source"])
            values = [e["value"] for e in row["expected"]["result"]["events"] if e["kind"] == "RadixLiteral"]
            expected = ["+00FF.00", "+00FF.00", "FF"] if lane == "inspect" else ["00BE.EF", "00BE.EF"]
            self.assertEqual(values, expected)

    def test_replay_evidence_matches_selection(self):
        record = decode((ROOT / "docs/protocol/v2/snapshot-replay.json").read_bytes())
        self.assertEqual(record["index_sha256"], DIGEST)
        self.assertEqual(record["specification_revision"], REVISION)
        self.assertCountEqual([row["lane"] for row in record["results"]], TARGETS)
        differences = {}
        for entry in record["unresolved"]:
            key = entry["lane"], entry["case_id"]
            self.assertNotIn(key, differences)
            self.assertTrue(entry["first_difference"])
            differences[key] = entry["first_difference"]
        for result in record["results"]:
            lane = result["lane"]
            for group in ("mandatory", "optional"):
                optional = group == "optional"
                tests = (load(self.book, lane, optional=optional)[1]
                         if not optional or self.targets[lane]["optional"] else [])
                matches = result[group + "_matches"]
                self.assertEqual(result[group], len(tests))
                self.assertEqual(bool(matches), bool(tests))
                counts = dict.fromkeys(matches, len(tests))
                for test in tests:
                    for runtime, detail in differences.pop((lane, test["id"]), {}).items():
                        self.assertTrue(detail)
                        counts[runtime] -= 1
                self.assertEqual(counts, matches, (lane, group))
        self.assertFalse(differences)

    def test_no_implicit_snapshot_or_extension(self):
        key = self.targets["query"]["snapshot_id"]
        for lane, wrong in [("query", "sansa-query-parser-cts-v1-snapshot-0.2"),
                            ("core", key), ("query", "all"), ("all", key)]:
            with self.assertRaisesRegex(ValueError, "wrong snapshot|entire inventory"):
                select(lane, wrong, Path("."))
        with self.assertRaisesRegex(ValueError, "inventory"):
            select("all", "all", Path("."), optional=True)
        with self.assertRaisesRegex(ValueError, "unknown suite"):
            load(self.book, "query", suite="query-extensions")
        with self.assertRaisesRegex(ValueError, "missing or duplicate"):
            load(self.book, "core", optional=True)
        with self.assertRaisesRegex(ValueError, "wrong snapshot lane"):
            select("query", key, Path("."), available=header_prose.OPERATIONS)

    def test_changed_revision_suite_and_lock(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target = self.targets["query"]
            manifest = Path(target["manifest"]["path"])
            first = decode((ROOT / manifest).read_bytes())["suites"][0]
            suite = manifest.parent / first["file"]
            for path in [INDEX, manifest, suite]:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes((ROOT / path).read_bytes())
            with (root / suite).open("ab") as output:
                output.write(b" ")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                load(self.book, "query", root)
            for path in [manifest, INDEX]:
                obj = json.loads((root / path).read_bytes())
                obj.get("meta", obj)["specification_revision"] = "0" * 40
                raw = json.dumps(obj).encode()
                (root / path).write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    if path == INDEX:
                        inventory(root)
                    else:
                        load(self.book, "query", root)
            (root / INDEX).write_bytes((ROOT / INDEX).read_bytes())
            with self.assertRaisesRegex(ValueError, "snapshot digest mismatch"):
                spec = root / self.book["specification_manifest"]
                spec.parent.mkdir(parents=True, exist_ok=True)
                spec.write_bytes(b"{}")
                select("query", target["snapshot_id"], root, root=root)

    def test_downstream_id_collisions(self):
        entry = decode((ROOT / downstream.BASE / "downstream.v1.next.json").read_bytes())["targets"][0]
        with self.assertRaisesRegex(ValueError, "duplicate snapshot id"):
            validate(ROOT, {entry["snapshot_id"]: Path("collision")})
        with self.assertRaisesRegex(ValueError, "already proposed"):
            validate(ROOT, {}, {self.targets["query"]["snapshot_id"]})

    def test_query_complete_and_optional_observations(self):
        meta, rows = load(self.book, "query")
        self.assertEqual(meta["capability"], "SANSA.Query")
        self.assertEqual(len(rows), 271)
        self.assertEqual(len(load(self.book, "query", optional=True)[1]), 13)
        self.assertEqual(len(load(self.book, "query", suite="query-clauses")[1]), 15)
        tests = {t["id"]: t for t in rows}
        clauses = [t for t in rows if t["operation"] == "clauses" and t["expected"]["ok"]]
        self.assertEqual(len(clauses), 8)
        for case in clauses:
            expected = case["expected"]
            result = expected["result"]
            trees = result["trees"]
            for key in ("from", "where", "select"):
                if key in result:
                    self.assertEqual(trees[key]["canonical"], result[key])
            self.assertEqual([key["canonical"] for key in trees.get("order", [])],
                             [key["expression"] for key in result.get("order", [])])
            req = downstream.request(meta, case)
            actual = dict(expected, result={k: v for k, v in result.items() if k != "trees"})
            actual.update({k: req[k] for k in ("protocol", "case_id", "capability")})
            self.assertTrue(compare(req, expected, actual))
        self.assertEqual(tests["rev-sansa-query-005-missing-select"]["expected"]["errors"][0]["code"],
                         "SANSA_QUERY_EXPECTED_SELECT")
        for slug, value in [("header", "H"), ("body", "B")]:
            self.assertEqual(tests["hp-query-" + slug]["expected"]["result"]["selected"][0]["value"], value)
        row = next(t for t in rows if t["input"].get("expression") == ".color == #Ff_00_Aa")
        req = downstream.request(meta, row)
        expected = row["expected"]
        self.assertEqual(expected["result"]["canonical"], ".color == #ff00aa")
        self.assertEqual(expected["result"]["right"]["value"], "ff00aa")
        bad = dict(expected, result={"canonical": ".color == #ff00aa"})
        self.assertTrue(compare(req, expected, dict(bad, **{k: req[k] for k in
                                                           ("protocol", "case_id", "capability")})))
        self.assertTrue(any("budget" in e for t in rows for e in t["expected"]["errors"]))
        self.assertTrue(all("environment" in t["input"] for t in rows if t["operation"] == "evaluate"))

    def test_contiguous_reference_addresses(self):
        for lane, count in [("core", 31), ("aes", 1), ("canonical", 1)]:
            _, rows = load(self.book, lane, suite=lane + "-reference-contiguity")
            self.assertEqual(len(rows), count)
            for row in rows:
                source = row["input"]["source"].encode()
                if row["expected"]["ok"]:
                    continue
                error, = row["expected"]["errors"]
                self.assertEqual((error["stage"], error["code"], error["path"]),
                                 ("syntax", "SYNTAX_ERROR", None))
                start, end = error["span"]
                self.assertIn(source[start:end], (b" ", b"\t", b"\n", b"\r", b"\r\n", b"/*gap*/", b"/*\n*/"))
        for lane in ("core", "aes"):
            tests = {t["id"]: t for t in load(self.book, lane)[1]}
            cross = decode((ROOT / self.targets[lane]["crosswalk"]["path"]).read_bytes())
            split, = [r for r in cross["cases"] if "explicit-root-quoted-member-traversal-pass" in r["case"]]
            compact, spaced = [tests[key] for key in split["successors"]]
            self.assertTrue(compact["expected"]["ok"])
            self.assertFalse(spaced["expected"]["ok"])
            self.assertEqual(compact["input"]["source"], spaced["input"]["source"].replace("$. [", "$.["))

    def test_unterminated_literal_boundaries(self):
        for lane, count in [("core", 10), ("canonical", 2)]:
            checked = 0
            for row in load(self.book, lane)[1]:
                errors = row["expected"]["errors"]
                if not errors or errors[0]["code"] not in ("UNTERMINATED_STRING", "UNTERMINATED_SYMBOLIC_LITERAL"):
                    continue
                source = row["input"]["source"].encode()
                if b"^" in source:  # Separator literals have their own quoted segments.
                    continue
                start, end = errors[0]["span"]
                self.assertIn(source[start], b"\"'|")
                self.assertEqual(end, min(source.index(c) for c in (b"\r", b"\n") if c in source))
                checked += 1
            self.assertEqual(checked, count)

    def test_historical_reconciliation_and_first_failure(self):
        previous = decode((ROOT / "docs/protocol/v2/successors.json").read_bytes())
        self.assertEqual(sum(map(len, previous.values())), 1070)
        for lane, entries in previous.items():
            cross = decode((ROOT / self.targets[lane]["crosswalk"]["path"]).read_bytes())
            mapping = {r["case"]: r["successors"] for r in cross["cases"]}
            replacements = cross["sources"][0].get("replacements", {})
            for name, (action, *targets) in entries.items():
                self.assertTrue(mapping[name], name)
                if action != "keep":
                    self.assertEqual(mapping[name], [replacements.get(t, t) for t in targets])
        rows = {t["id"]: t for t in load(self.book, "core")[1]}
        error = rows["rev-core-baseline-006-strict-reserved-datatype-literal-mismatch"]["expected"]["errors"][0]
        self.assertEqual((error["code"], error["path"]), ("DATATYPE_LITERAL_MISMATCH", "$.stroke"))
        self.assertTrue(rows["rev-core-empty-key-empty-node-tag-pass"]["expected"]["ok"])
        for name, span in [("header-absent-tag", [2, 3]), ("empty-wrapper", [9, 10])]:
            self.assertEqual(rows["snapshot-core-" + name]["expected"]["errors"][0]["span"], span)
        self.assertTrue(rows["snapshot-core-header-empty"]["expected"]["result"]["header_present"])
        records = {r["id"]: r["expected"] for r in load(self.book, "aes")[1]}
        for mode in ["validate-aes", "validate-partial"]:
            for plane in ["header", "path"]:
                prefix = f"snapshot-aes-{mode}-{plane}-"
                self.assertTrue(records[prefix + "empty"]["ok"])
                for bad in ["missing", "mismatch", "wrong-key"]:
                    self.assertEqual(records[prefix + bad]["errors"][0]["code"], "AES_INVALID_TAG")
