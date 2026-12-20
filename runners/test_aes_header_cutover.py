"""Offline checks for the experimental AES v1 cutover artifacts."""

import hashlib
import json
from pathlib import Path
import unittest

from runners.run_aes_header_cutover import Mismatch, Run


CTS = Path(__file__).resolve().parents[1] / "cts"
AES = CTS / "aes/v1"
FILM = CTS / "film/v1"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sized(data):
    # These golden records only exercise one-byte uvarints.
    if len(data) >= 128:
        raise ValueError("source fixture exceeds short Film field size")
    return bytes([len(data)]) + data


def film_record(row, layout):
    kind = {"NumberLiteral": 0x02, "ObjectNode": 0x11,
            "NodeLiteral": 0x19}[row["kind"]]
    if kind == 0x19 and layout != "tagged":
        raise ValueError("tagged node requires the tagged Film layout")
    plane = "header" if "header" in row else "path"
    fields = bytes([int(plane == "header"), kind])
    fields += sized(row[plane].encode())
    if kind == 0x02:
        fields += sized(row["value"].encode())
    elif kind == 0x19:
        fields += sized(row["tag"].encode())
    return sized(fields)


class HeaderCutoverArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read_json(AES / "aes-header-cutover-cts.v1.next.json")
        (cls.suite_entry,) = cls.manifest["suites"]
        cls.suite_bytes = (AES / cls.suite_entry["file"]).read_bytes()
        cls.suite = json.loads(cls.suite_bytes)
        cls.cases = {case["id"]: case for case in cls.suite["tests"]}

    def test_opt_in_manifest_pins_exact_suite_and_context(self):
        meta = self.manifest["meta"]
        self.assertEqual(meta["status"], "experimental")
        self.assertEqual(meta["conformance"], {
            "surface": "experimental", "experimental_default": "exclude",
        })
        self.assertEqual(meta["expected_test_count"], len(self.cases))
        self.assertEqual(len(self.cases), len(self.suite["tests"]))
        self.assertEqual(self.suite_entry["id"], self.suite["id"])
        self.assertEqual(self.suite_entry["content_sha256"],
                         hashlib.sha256(self.suite_bytes).hexdigest())
        self.assertEqual(self.manifest["header_mappings"], {
            "legacy": {"specification_revision": "7a38fe417835c107e5a0539062120fdccb379bff"},
            "revised": {"specification_revision": "197989f5f30a7181dd57f794f4ffdb96ea02a127", "status": "candidate"},
        })
        self.assertEqual(meta["specification_revision"],
                         "f73c90fc57d4df726e149bee82d5fcc03317c966")
        self.assertEqual(meta["specification_source"], {
            "path": "sources/aes/v1/aes-header-projection-cutover-v1.aeon",
            "sha256": "a500abf8d2c4845ac86f2a40c4d68c27702ceab7697d8ce11cdedcc169392fb4",
        })
        self.assertEqual(self.manifest["core_contract"], {
            "specification_revision": "197989f5f30a7181dd57f794f4ffdb96ea02a127",
            "source": "sources/aeon/v1/structure-syntax-v1.aeon",
        })
        archived_layouts = {
            "legacy": "film-cts.v1.snapshot-0.4.json",
            "tagged": "film-tagged-node-carrier-cts.v1.snapshot-0.2.json",
        }
        self.assertEqual(self.manifest["film_layouts"], {
            layout: {"specification_revision": read_json(FILM / path)["meta"]["specification_revision"]}
            for layout, path in archived_layouts.items()
        })
        self.assertEqual({case["operation"] for case in self.cases.values()}, {
            "project-source", "compare-project-source", "admit-carriers",
            "validate-records", "reproject-records", "decode-film-layout",
            "verify-migration-evidence", "release-staged-transcode",
        })

    def test_source_cases_match_exact_short_carrier_encodings(self):
        sources = [case for case in self.cases.values()
                   if case["operation"] == "project-source"
                   and "native_addresses" in case["expected"]]
        self.assertEqual(len(sources), 11)
        for case in sources:
            context = case["input"]
            self.assertIn(context["film_layout"], ("legacy", "tagged"))
            self.assertEqual(context["decode_carriers"], ["telex", "film_hex"])
            self.assertEqual(set(case["expected"]), {"native_addresses", *context["mappings"]})
            for mapping in context["mappings"]:
                with self.subTest(case=case["id"], mapping=mapping):
                    expected = case["expected"][mapping]
                    profile, projection = context["profile"], context["projection"]
                    first_lines = f"telex.aes=1\nprofile={profile}\nprojection={projection}\n"
                    records = expected["records"]
                    telex_records = []
                    for row in records:
                        plane = "header" if "header" in row else "path"
                        fields = [plane, "kind"]
                        if row["kind"] == "NumberLiteral":
                            fields.append("value")
                        elif row["kind"] == "NodeLiteral":
                            fields.append("tag")
                        self.assertEqual(set(row), set(fields))
                        telex_records.append("\n".join(f"{key}={row[key]}" for key in fields))
                    self.assertEqual(expected["telex"], first_lines + "\n" +
                                     "\n\n".join(telex_records) + "\n")
                    film_prefix = bytes.fromhex("4f5f5fff0103") + sized(profile.encode())
                    film_prefix += sized(projection.encode())
                    self.assertEqual(bytes.fromhex(expected["film_hex"]),
                                     film_prefix + b"".join(
                                         film_record(row, context["film_layout"]) for row in records))

    def test_named_header_source_identity_and_duplicate_rejection(self):
        ordinary = self.cases["named-header-ordinary-node"]
        literal = self.cases["named-header-literal-prefix-node"]
        mixed = self.cases["named-header-distinct-with-body"]
        duplicate = self.cases["named-header-duplicate-decoded-member"]
        self.assertEqual(ordinary["expected"]["native_addresses"], ['$.<"aeon">.extra'])
        self.assertEqual(literal["expected"]["native_addresses"],
                         ['$.<"aeon">.["aeon:extra"]'])
        self.assertEqual(mixed["expected"]["native_addresses"],
                         [*ordinary["expected"]["native_addresses"],
                          *literal["expected"]["native_addresses"], '$.["aeon:extra"]'])
        for mapping in ("legacy", "revised"):
            expected = mixed["expected"][mapping]["records"]
            self.assertEqual(expected[:2],
                             [ordinary["expected"][mapping]["records"][0],
                              literal["expected"][mapping]["records"][0]])
            self.assertEqual(expected[2], {"path": '$.["aeon:extra"]',
                                            "kind": "NumberLiteral", "value": "1"})
            self.assertEqual(duplicate["expected"][mapping],
                             {"ok": False, "stage": "aes",
                              "diagnostic_code": "DUPLICATE_KEY"})
        self.assertEqual(duplicate["input"]["decode_carriers"], [])

    def test_named_source_runner_rejects_wrong_tag_and_duplicate_outcome(self):
        literal = self.cases["named-header-literal-prefix-node"]
        inputs = {**literal["input"], "mappings": ["revised"]}
        expected = {"native_addresses": literal["expected"]["native_addresses"],
                    "revised": literal["expected"]["revised"]}
        wrong_record = {**expected["revised"]["records"][0], "tag": "extra"}

        def wrong_tag(_request):
            return {"ok": True, "errors": [], "warnings": [], "result": {
                "native_addresses": expected["native_addresses"], "records": [wrong_record],
            }}

        with self.assertRaises(Mismatch):
            Run(self.manifest, self.suite, wrong_tag).project(literal["id"], inputs, expected)

        duplicate = self.cases["named-header-duplicate-decoded-member"]

        def response(*, ok=False, code="DUPLICATE_KEY", stage="aes"):
            return {"ok": ok, "errors": [] if ok else [{
                "code": code, "path": None, "span": None, "phase": None,
            }], "warnings": [], "result": {"stage": stage}}

        control = Run(self.manifest, self.suite, lambda _request: response())
        control.project(duplicate["id"], duplicate["input"], duplicate["expected"])
        self.assertEqual(control.calls, 2)
        for incorrect in (response(ok=True), response(code="OTHER"), response(stage="source")):
            with self.subTest(incorrect=incorrect):
                with self.assertRaises(Mismatch):
                    Run(self.manifest, self.suite, lambda _request: incorrect).project(
                        duplicate["id"], duplicate["input"], duplicate["expected"])

    def test_equivalence_preserves_header_and_body_collision(self):
        comparison = self.cases["equivalent-header-spellings"]
        left, right = (self.cases[key]["expected"] for key in comparison["input"]["cases"])
        fields = {"legacy.telex", "legacy.film_hex", "revised.telex", "revised.film_hex"}
        self.assertEqual(set(comparison["expected"]["equal"]), fields)
        for field in fields:
            mapping, wire = field.split(".")
            self.assertEqual(left[mapping][wire], right[mapping][wire])

        collision = self.cases["literal-header-and-body"]["expected"]["revised"]["records"]
        header, body = collision
        self.assertEqual(header["header"], '$.["aeon:poem"]')
        self.assertEqual(body["path"], header["header"])
        self.assertEqual(header["value"], "1")
        self.assertEqual(body["kind"], "ObjectNode")
        self.assertNotIn("value", body)

    def test_same_carrier_bytes_require_external_mapping_context(self):
        relevant = [case for case in self.cases.values() if case["operation"] == "admit-carriers"]
        self.assertEqual({case["input"]["asset"] for case in relevant}, {"mode-overlap"})
        self.assertEqual({case["input"]["film_layout"] for case in relevant}, {"legacy"})
        outcomes = {
            (case["input"]["input_mapping"], case["input"]["route_mapping"]): case["expected"]
            for case in relevant
        }
        self.assertEqual(len(outcomes), len(relevant))
        self.assertEqual(outcomes.pop(("legacy", "legacy")), {
            "ok": True, "native_addresses": ['$.<"aeon">.mode'],
            "canonical_round_trip": ["film_hex"],
        })
        self.assertEqual(outcomes.pop(("revised", "revised")),
                         {"ok": True, "native_addresses": ['$.<"aeon">.["aeon:mode"]']})
        diagnostics = {
            (None, "revised"): "AES_COMPAT_CONTEXT_REQUIRED",
            ("revised", None): "AES_COMPAT_CONTEXT_REQUIRED",
            ("unknown", "revised"): "AES_COMPAT_UNSUPPORTED_CONTRACT",
            ("legacy", "revised"): "AES_COMPAT_MAPPING_MISMATCH",
            ("revised", "legacy"): "AES_COMPAT_MAPPING_MISMATCH",
        }
        self.assertEqual(outcomes, {
            pins: {"ok": False, "stage": "context", "diagnostic_code": diagnostic}
            for pins, diagnostic in diagnostics.items()
        })

    def test_stale_tag_selects_the_tagged_node_rules(self):
        stale = self.cases["stale-tag-under-revised-address"]
        self.assertEqual(stale["input"]["node_layout"], "tagged")
        self.assertEqual(stale["expected"],
                         {"ok": False, "stage": "aes", "diagnostic_code": "AES_INVALID_TAG"})

    def test_film_assets_match_archived_layout_fixtures(self):
        frozen = {
            key: read_json(FILM / file) for key, file in {
                "mode-overlap": "suites/02-records-and-transcoding.json",
                "legacy-node": "suites/02-records-and-transcoding.json",
                "tagged-node": "snapshots/0.2/tagged-node-carriers.json",
            }.items()
        }
        for key, asset in self.suite["assets"].items():
            with self.subTest(asset=key):
                (original,) = [case for case in frozen[key]["tests"]
                               if case["id"] == asset["fixture_id"]]
                self.assertEqual(asset["film_hex"], original["input"]["film_hex"])
                self.assertEqual(asset["stream"], original["expected"]["stream"])
        self.assertEqual(set(self.suite["assets"]), set(frozen))
        overlap = self.suite["assets"]["mode-overlap"]
        self.assertEqual(overlap["telex"], 'telex.aes=1\nprojection=aeon.document.v1\n\n'
                         'header=$.["aeon:mode"]\nkind=StringLiteral\nvalue=strict\n')

        for layout, other in (("legacy", "tagged"), ("tagged", "legacy")):
            asset = f"{layout}-node"
            matching = self.cases[f"{asset}-on-matching-layout"]
            wrong = self.cases[f"{asset}-on-other-layout"]
            self.assertEqual(matching["input"], {"asset": asset, "film_layout": layout})
            self.assertEqual(matching["expected"], {"ok": True, "stream_asset": asset})
            self.assertEqual(wrong["input"], {"asset": asset, "film_layout": other})
            self.assertEqual(wrong["expected"],
                             {"ok": False, "stage": "film", "diagnostic_code": "FILM_INVALID_KIND"})


if __name__ == "__main__":
    unittest.main()
