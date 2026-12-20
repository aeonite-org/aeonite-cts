"""Sensitivity tests. Response doubles exercise the harness, never qualify an engine."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

from check_wtc_zone_resolution import compile_authority, zone
import run_aeonic_temporal_wtc_civil_day as runner
from wtc_civil_day_protocol import observe, verify, decode
from wtc_civil_day_next import serialize, suites, integration, AUTHORITY
from wtc_civil_day_vectors import SOURCE, FIRST, LAST, derived, request, size

SPECS = Path(os.environ.get('AEONIC_CIVIL_DAY_SPECS_ROOT', runner.ROOT.parent / 'aeonite-specs'))


def response(expected):
    ok = 'result' not in expected or expected['result']['outcome'] == 'derived'
    errors = [] if ok else [dict(code=expected['result']['reason'], path=None, span=None, phase=None)]
    return dict(ok=ok, result=deepcopy(expected), warnings=[], errors=errors)


class CivilDayTests(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(next=True, check_only=False, integration=False, specs_root=SPECS,
                                       sut='shift', resolver='resolve', timeout=10, cwd=runner.ROOT)
        self.outputs = {}
        for suite in suites():
            for row in suite['tests']:
                for step in row.get('steps', [row]):
                    self.outputs[step['id']] = response(step['expected'])
        for row in integration()['tests']:
            self.outputs[row['id']] = response(row['projection'])

    def replay(self, command, args, envelope):
        self.assertNotIn('expected', envelope)
        return self.outputs[envelope['case_id']]

    def test_check_only_and_protocol_replay_do_not_certify(self):
        self.args.check_only = True
        result = runner.run(self.args, self.replay)
        self.assertFalse(result['protocol_execution'])
        self.assertFalse(result['complete_passing_execution'])
        self.args.check_only = False
        result = runner.run(self.args, self.replay)
        self.assertTrue(result['complete_passing_execution'])
        self.assertEqual(result['executions'], 119)
        for key in ('provider_execution_verified', 'semantic_execution', 'stable_conformance_claim'):
            self.assertFalse(result[key])

    def test_chain_reuses_real_returned_claim(self):
        def probe(command, args, envelope):
            if envelope['case_id'] == 'known-inverse':
                first = self.outputs['known-forward']['result']['result']['derivedClaim']
                self.assertIs(envelope['fixture']['request']['input']['claim'], first)
                self.assertNotIn('+10:00', first['text'])
            return self.replay(command, args, envelope)
        self.assertTrue(runner.run(self.args, probe)['complete_passing_execution'])
        self.assertEqual(self.outputs['known-zero']['result']['result']['derivedClaim']['text'], SOURCE)
        self.assertNotEqual(self.outputs['known-inverse']['result']['result']['derivedClaim']['text'], SOURCE)
        self.outputs['known-inverse']['result']['result']['derivedClaim']['text'] = SOURCE
        self.assertFalse(runner.run(self.args, probe)['complete_passing_execution'])

    def test_malformed_and_incorrect_observations(self):
        self.outputs['gap']['result']['authorityLookups'] = 1
        self.outputs['ordinary']['result']['authorityLookups'] = False
        self.outputs['alias']['result']['result']['receipt'] = None
        self.outputs['instant']['result']['result']['derivedClaim'] = None
        self.outputs['unknown-profile']['result']['result']['claim'] = {}
        self.outputs['overflow']['result']['result']['work']['calendar'] = '0'
        self.outputs['identity-known']['ok'] = 1
        self.outputs['work-before-bounds']['errors'] = []
        self.outputs['anchor-first']['warnings'] = ['fallback']
        self.assertEqual(len(runner.run(self.args, self.replay)['failures']), 9)

    def test_transport_extensions_do_not_relax_result_matching(self):
        diagnostic = self.outputs['reserved']
        expected = deepcopy(diagnostic['result'])
        diagnostic['extra'] = True
        diagnostic['errors'][0].update(message='Reserved time scale', extension=True)
        verify(diagnostic, expected)
        for key in ('code', 'path', 'phase', 'span'):
            broken = deepcopy(diagnostic)
            del broken['errors'][0][key]
            with self.assertRaises(ValueError):
                verify(broken, expected)
        diagnostic['result']['result']['message'] = 'not portable'
        with self.assertRaises(ValueError):
            verify(diagnostic, expected)

    def test_lookup_count_is_exact_numeric_zero(self):
        ordinary = self.outputs['ordinary']
        text = json.dumps(ordinary)
        for token in ('0.0', '-0', '0e-9', '0', 'false', '1e-9999', '1', '"0"'):
            actual = decode(text.replace('"authorityLookups": 0', '"authorityLookups": ' + token))
            if token in ('0.0', '-0', '0e-9', '0'):
                verify(actual, ordinary['result'])
            else:
                with self.assertRaises(ValueError):
                    verify(actual, ordinary['result'])

    def test_no_missing_chain_or_edited_expected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ['chains', 'limits', 'integration']:
                shutil.copytree(runner.LANE_ROOT, root, dirs_exist_ok=True)
                path = root / 'suites' / (name + '.json')
                value = json.loads(path.read_bytes())
                value['tests'].pop()
                path.write_bytes(serialize(value))
                with self.assertRaises(ValueError):
                    runner.prepare(root, SPECS, working=True)

    def test_capacity_controls(self):
        req = request()
        self.assertEqual(len(req) + 1 + 1 + 2 + 2, 10)
        self.assertEqual(derived(FIRST, '3652058')['derivedClaim']['text'][:10], '9999-12-31')
        self.assertEqual(derived(LAST, '-3652058')['derivedClaim']['text'][:10], '0001-01-01')
        fit = self.outputs['reserve-0']['result']['result']
        self.assertEqual(size(fit), 4096)
        self.assertNotIn('claim', self.outputs['reserve-1']['result']['result'])
        zero = derived(SOURCE, '0')
        self.assertEqual(zero['derivedClaim'], zero['claim'])
        self.assertEqual(size(zero), 296)
        self.assertEqual(self.outputs['node-tie-raw']['result']['result']['reason'], 'resource_limit')
        self.assertEqual(self.outputs['node-scalar-only-native']['result']['result']['reason'], 'invalid_request')

    def test_integration_handoff_and_resolver_mismatch(self):
        self.args.integration = True
        def probe(command, args, envelope):
            if command == 'resolve':
                name = envelope['case_id'][8:]
                prior = self.outputs[name]['result']['result']['derivedClaim']
                self.assertIs(envelope['fixture']['claim'], prior)
                self.assertEqual(envelope['policy']['authority']['sha256'], AUTHORITY['sha256'])
            return self.replay(command, args, envelope)
        result = runner.run(self.args, probe)
        self.assertEqual((result['completed'], result['executions']), (4, 8))
        self.outputs['resolve-gap']['result']['cardinality'] = 'one'
        self.outputs['resolve-overlap']['result']['candidates'].reverse()
        self.assertEqual(len(runner.run(self.args, probe)['failures']), 2)

    @unittest.skipUnless(shutil.which('zic'), 'system zic needed only for integration oracle')
    def test_calendar_mappings_against_pinned_archive(self):
        _, _, programs, _, _, _ = runner.prepare(runner.LANE_ROOT, SPECS, True, working=True)
        with TemporaryDirectory() as tmp:
            directory = compile_authority(runner.ARCHIVE, '2025b', Path(tmp))
            tz = zone(directory, 'Australia/Melbourne')
            for item in programs:
                projection = item['projection']
                text = item['shift']['expected']['result']['derivedClaim']['text']
                self.assertEqual(projection['claim']['text'], text)
                civil = datetime.fromisoformat(text.split('&')[0].removesuffix('-00:00'))
                real = {}
                for fold in (0, 1):
                    instant = civil.replace(tzinfo=tz, fold=fold).astimezone(timezone.utc)
                    local = instant.astimezone(tz)
                    if local.replace(tzinfo=None) == civil:
                        spelling = instant.replace(tzinfo=None).isoformat()
                        if '.' in spelling:
                            spelling = spelling.rstrip('0').rstrip('.')
                        real[instant] = dict(instant=spelling+'Z',
                                             offsetSeconds=str(int(local.utcoffset().total_seconds())))
                self.assertEqual(projection['candidates'], [real[k] for k in sorted(real)])

    def test_subprocess_boundary(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'observe.py'
            path.write_text('import json,sys\nprint(json.dumps(json.load(sys.stdin)))\n', encoding='utf8')
            cmd = '"' + sys.executable + '" "' + str(path) + '"'
            self.assertEqual(observe(cmd, self.args, request()), request())
            path.write_text('print(\'{"x":true,"x":true}\')', encoding='utf8')
            with self.assertRaises(ValueError):
                observe(cmd, self.args, request())


if __name__ == '__main__':
    unittest.main()
