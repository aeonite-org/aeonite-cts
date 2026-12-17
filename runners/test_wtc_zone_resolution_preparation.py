"""Regression checks for the WTC preparation oracle, with no SUT invocation."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from check_wtc_zone_resolution import ROOT, compare_cases, compile_authority


class WtcPreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        suite = json.loads((ROOT / "suites/01-qualification.json").read_bytes())
        cls.defaults = suite["defaults"]
        cls.cases = {case["id"]: case for case in suite["tests"]}
        cls.authorities = {
            release: compile_authority(
                ROOT / "fixtures" / f"tzdata{release}.tar.gz", release, Path(temp.name)
            )
            for release in suite["authorityInputs"]
        }

    def compare(self, *cases: dict) -> None:
        compare_cases(list(cases), self.authorities, self.defaults)

    def test_gap_checks_the_authored_transition_and_effective_policy(self) -> None:
        case = self.cases["gap-materialize-previousValid"]
        self.compare(case)
        for field, value in {
            "value": "2024-10-06T01:59:59.999+10:00&Australia/Melbourne",
            "resultAuthority": "2024b",
            "effectivePolicy": "nextValid",
        }.items():
            with self.subTest(field=field):
                changed = copy.deepcopy(case)
                changed["input"]["authorityCoverage"] = {"from": "2024-01-01", "untilExclusive": "2026-01-01"}
                changed["expected"][field] = value
                with self.assertRaises(ValueError):
                    self.compare(changed)

    def test_materialization_preserves_the_source_authority_binding(self) -> None:
        case = self.cases["reject-gap-materialization-with-different-release"]
        self.compare(case)
        changed = copy.deepcopy(case)
        changed["expected"] = {
            "disposition": "transformed",
            "value": "2025-10-05T03:00:00.00+11:00&Australia/Melbourne",
            "effectivePolicy": "nextValid",
            "targetFractionDigits": 2,
            "resultAuthority": "2024b",
        }
        with self.assertRaises(ValueError):
            self.compare(changed)

    def test_fractional_precision_and_utc_offset_are_checked(self) -> None:
        case = self.cases["gap-before-offset"]
        self.compare(case)
        for instant in ("2025-10-04T16:30:00.250000001Z", "2025-10-04T16:30:00,250000001Z",
                        "2025-10-05T02:30:00.25+10:00"):
            with self.subTest(instant=instant):
                changed = copy.deepcopy(case)
                changed["expected"]["intrinsicInstant"] = instant
                with self.assertRaises(ValueError):
                    self.compare(changed)
        exact = copy.deepcopy(case)
        exact["input"]["claim"] = exact["input"]["claim"].replace(".25", ".250000001")
        exact["expected"]["intrinsicInstant"] = "2025-10-04T16:30:00.250000001Z"
        self.compare(exact)

    def test_projection_respects_utc_coverage(self) -> None:
        before = self.cases["coverage-refuses-utc-outside-even-if-local-is-inside"]
        after = self.cases["coverage-uses-utc-date-for-projection"]
        self.compare(before, after, self.cases["coverage-uses-authored-local-date"])
        changed = copy.deepcopy(before)
        changed["expected"]["projection"] = {
            "local": "2025-01-01T00:30:00", "offset": "+11:00", "zone": "Australia/Melbourne",
        }
        with self.assertRaises(ValueError):
            self.compare(changed)

    def test_comparison_flags_agree_with_the_calculated_results(self) -> None:
        for case_id, field in (
            ("real-release-drift-paraguay", "interpretationMismatch"),
            ("equal-offset-does-not-establish-zone-equivalence", "sameOffsetAtSample"),
        ):
            with self.subTest(case=case_id):
                case = self.cases[case_id]
                self.compare(case)
                changed = copy.deepcopy(case)
                changed["expected"][field] = False
                with self.assertRaises(ValueError):
                    self.compare(changed)
