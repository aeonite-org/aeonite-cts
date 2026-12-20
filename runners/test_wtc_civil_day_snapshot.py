"""Regression gates for the frozen civil-day lane and its capture evidence."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import run_aeonic_temporal_wtc_civil_day as runner

SPECS = Path(os.environ.get('AEONIC_CIVIL_DAY_SPECS_ROOT', runner.ROOT.parent / 'aeonite-specs'))
LANE = runner.LANE_ROOT
ARCHIVED = LANE / 'snapshots/0.1'


def read(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Capture digest mismatch for ' + str(path))
    return json.loads(data)


def args(**options):
    return argparse.Namespace(**dict(dict(next=False, specs_root=SPECS, integration=False,
                                          check_only=False, sut='shift', resolver='resolve',
                                          timeout=10, cwd=runner.ROOT), **options))


def replay(options, change=None):
    observations = {}
    for item in runner.prepare(LANE, SPECS, options.integration)[2]:
        if options.integration:
            observations[item['id']] = item['projection']
        for row in [item['shift']] if options.integration else item.get('steps', [item]):
            observations[row['id']] = row['expected']

    def invoke(command, settings, envelope):
        result = deepcopy(observations[envelope['case_id']])
        ok = command == 'resolve' or result['result']['outcome'] == 'derived'
        errors = [] if ok else [dict(code=result['result']['reason'], phase=None, path=None, span=None)]
        if change:
            change(command, envelope, result)
        return dict(ok=ok, warnings=[], errors=errors, result=result)
    return runner.run(options, invoke)


class Snapshot(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = shutil.copytree(LANE, Path(directory.name) / 'lane')

    def test_targets_are_independent(self):
        live = self.root / 'suites/chains.json'
        frozen = self.root / 'snapshots/0.1/suites/chains.json'
        for path, working in ((live, True), (frozen, False)):
            content = path.read_bytes()
            path.unlink()
            runner.prepare(self.root, SPECS, working=not working)
            with self.assertRaises(FileNotFoundError):
                runner.prepare(self.root, SPECS, working=working)
            path.write_bytes(content)

    def test_pinned_content(self):
        pins = runner.prepare(self.root, SPECS)[4]
        self.assertEqual(len(pins), 1 + 3 + 6 + 3)
        for path in pins:
            with self.subTest(path=path), patch.object(Path, 'read_bytes', autospec=True,
                                                      side_effect=self.changed_reader(path)):
                with self.assertRaisesRegex(ValueError, 'Changed civil-day input'):
                    runner.prepare(self.root, SPECS)

    @staticmethod
    def changed_reader(target):
        original = Path.read_bytes
        return lambda path: original(path) + (b' ' if path == target else b'')

    def test_frozen_checker_ignores_cached_helpers(self):
        import run_aeonic_arithmetic as common
        import run_aeonic_rational_arithmetic as transport

        with patch.object(common, 'equal', return_value=True), patch.object(transport, 'Runner', None):
            protocol = runner.prepare(LANE, SPECS)[0]
            self.assertFalse(protocol.equal([1], [1, 2]))
            self.assertIsNotNone(protocol.Transport)
            self.assertIs(protocol.Transport.execute.__globals__['equal'], protocol.equal)
            self.assertIsNone(transport.Runner)
            self.assertTrue(common.equal([1], [1, 2]))

    def test_archive_only_required_for_integration(self):
        with patch.object(runner, 'ARCHIVE', self.root / runner.FROZEN):
            runner.prepare(self.root, SPECS)
            with self.assertRaises(ValueError):
                runner.prepare(self.root, SPECS, True)

    def test_inputs_rechecked_after_execution(self):
        def change(command, envelope, result):
            if envelope['case_id'] == 'known-zero':
                (self.root / runner.FROZEN).write_bytes(b'{}')
        with patch.object(runner, 'LANE_ROOT', self.root), self.assertRaisesRegex(ValueError, 'Changed'):
            replay(args(), change)

    def test_replay_is_not_provider_qualification(self):
        for integration in (False, True):
            report = replay(args(integration=integration))
            self.assertTrue(report['frozen_artifact_execution'], report['failures'])
            self.assertEqual(report['executions'], 8 if integration else 119)
            for key in ('provider_execution_verified', 'semantic_execution', 'stable_conformance_claim'):
                self.assertFalse(report[key])
            check = runner.run(args(check_only=True, integration=integration))
            self.assertFalse(check['protocol_execution'] or check['frozen_artifact_execution'])

    def test_broken_observations(self):
        def lookup(command, envelope, result):
            result['authorityLookups'] = 1

        def wrong_claim(command, envelope, result):
            if envelope['case_id'] == 'known-forward':
                result['result']['derivedClaim'] = None

        def wrong_projection(command, envelope, result):
            if command == 'resolve':
                result.clear()

        for change in (lookup, wrong_claim, wrong_projection):
            report = replay(args(integration=change is wrong_projection), change)
            self.assertTrue(report['failures'])
            self.assertFalse(report['frozen_artifact_execution'])

    def test_capture(self):
        folder = runner.ROOT / 'docs/conformance/wtc-civil-day-snapshot-0.1'
        evidence = read(folder / 'verification.json',
                        '8da0cb8b214bee10f1447ee5e512e0e1600cac0a5b37d62c53707516125e0a74')
        provider = evidence['implementation']
        self.assertEqual(provider['tree'], provider['reviewed_tree'])
        frozen = read(LANE / runner.FROZEN, evidence['frozen_manifest_sha256'])
        working = read(ARCHIVED / 'mutable-manifest-at-capture.json', evidence['archived_next_manifest_sha256'])
        before = read(ARCHIVED / 'mutable-manifest-before-freeze.json', evidence['baseline_manifest_sha256'])

        def suites(manifest):
            return {Path(row['file']).name: row['content_sha256'] for row in manifest['suites']}

        self.assertEqual(suites(before), suites(frozen))
        self.assertEqual(suites(working), suites(frozen))
        self.assertEqual(len(evidence['reports']), 12)
        for runtime in ('javascript', 'python39', 'python314'):
            for name, manifest in [('snapshot-0.1', frozen), ('next-0.2', working)]:
                for mode, count, calls in [('shift', 113, 119), ('integration', 4, 8)]:
                    file = f'{runtime}-{name}-{mode}.json'
                    report = read(folder / file, evidence['reports'][file]['sha256'])
                    self.assertEqual(report['snapshot_id'], manifest['meta']['snapshot_id'])
                    self.assertEqual(report['completed'], count)
                    self.assertEqual(report['executions'], calls)
                    self.assertEqual(report['frozen_artifact_execution'], manifest is frozen)
                    self.assertTrue(report['complete_passing_execution'])
                    self.assertFalse(report['stable_conformance_claim'])
