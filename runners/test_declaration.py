"""Artifact integrity and negative adapter controls. No provider is certified."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import declaration
import run_declaration as cli


class DeclarationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta, cls.groups = declaration.load()

    def cases_for(self, selection):
        return list(declaration.exchanges(self.meta, self.groups, selection))

    def test_selection_and_request_boundary(self):
        core = self.cases_for("exchange")
        optional = self.cases_for("purl")
        self.assertEqual(Counter(r["operation"] for r, _ in core),
                         {"validate": 118, "compare": 14, "subject": 8, "lookup": 22})
        self.assertEqual(Counter(r["operation"] for r, _ in optional),
                         {"import-purl": 3, "export-purl": 3})
        self.assertEqual(len({r["case_id"] for r, _ in core + optional}), 168)
        for req, expected in core + optional:
            self.assertEqual(req["specification_revision"], "sha256:" + self.meta["specification_sha256"])
            self.assertNotIn("expected", req)
            self.assertNotIn("expected", req["fixture"])
            self.assertTrue(expected["ok"])
        raw = next(r["fixture"]["text"] for r, _ in core if r["case_id"] == "decl-json-escaped-duplicate")
        self.assertIn(r'\u0069d', raw)
        self.assertEqual(json.loads(raw)["implementation"]["id"], "2461c99b-6a37-427a-9278-0169c90b0397")

    def test_changed_suite_or_manifest_cannot_silently_shrink_selection(self):
        for target in (declaration.MANIFEST, "suites/identity.json"):
            with self.subTest(target=target), TemporaryDirectory() as temp:
                root = Path(temp)
                directory = root / declaration.DIRECTORY
                shutil.copytree(declaration.ROOT / declaration.DIRECTORY, directory)
                (directory / target).write_text("{}", encoding="utf8")
                with self.assertRaisesRegex(ValueError, "byte mismatch"):
                    declaration.load(root)

    def test_wrong_specification_fails_before_adapter(self):
        with TemporaryDirectory() as temp, patch.object(cli, "invoke") as invoke:
            marker = Path(temp) / self.meta["specification_manifest"]
            marker.parent.mkdir(parents=True)
            marker.write_text("{}", encoding="utf8")
            with redirect_stderr(StringIO()):
                self.assertEqual(cli.main(["--specs-root", temp, "--selection", "exchange",
                                           "--sut", "unused"]), 2)
            invoke.assert_not_called()

    def test_sensitivity_to_each_result_and_envelope(self):
        for req, expected in self.cases_for("exchange") + self.cases_for("purl"):
            with self.subTest(case=req["case_id"]):
                actual = {k: req[k] for k in ("protocol", "case_id", "capability")} | deepcopy(expected)
                self.assertIsNone(cli.compare(req, expected, actual))
                field, value = next(iter(actual["result"].items()))
                actual["result"][field] = "unexpected" if value is None else None
                self.assertIsNotNone(cli.compare(req, expected, actual))
                actual["case_id"] += "-wrong"
                with self.assertRaises(ValueError):
                    cli.compare(req, expected, actual)

    def test_cli_failure_and_control(self):
        for selection in ("exchange", "purl"):
            cases = self.cases_for(selection)
            replies = [dict(expected, **{k: req[k] for k in ("protocol", "case_id", "capability")})
                       for req, expected in cases]
            for fault, status in (("none", 0), ("decision", 1), ("envelope", 2)):
                with (self.subTest(selection=selection, fault=fault),
                      patch.object(cli, "load", return_value=(self.meta, self.groups)),
                      patch.object(cli, "invoke") as run, redirect_stdout(StringIO()),
                      redirect_stderr(StringIO())):
                    changed = deepcopy(replies)
                    if fault == "decision":
                        changed[0]["result"] = {}
                    if fault == "envelope":
                        changed[0]["ok"] = 1
                    run.side_effect = changed
                    self.assertEqual(cli.main(["--specs-root", ".", "--selection", selection,
                                               "--sut", "mock"]), status)
                    self.assertEqual(run.call_count, 1 if status else len(cases))
