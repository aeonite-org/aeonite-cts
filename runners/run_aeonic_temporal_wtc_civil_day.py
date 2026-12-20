#!/usr/bin/env python3
"""Mutable WTC calendar shift. Exact observations, no stable conformance claims."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator
from run_aeonic_arithmetic import require, pairs, decode, equal
from run_aeonic_rational_arithmetic import Runner as Transport
from wtc_civil_day_vectors import (LANE, BINDING, PROFILE, CAPABILITY,
                                   suites, integration, size)

ROOT = Path(__file__).resolve().parents[1]
LANE_ROOT = ROOT / 'cts' / LANE / 'v1'
MANIFEST = LANE + '-cts.v1.next.json'
SPEC_REVISION = '729d7f4ba01be763fb4f34ca2219e96e0c302d58'
SPEC_FILES = {
    'source': 'sources/aes/v1/' + LANE + '-v1.aeon',
    'schema': 'resources/aeonic-operations/v1/wtc-civil-day-contract.schema.json',
    'defaults': 'resources/aeonic-operations/v1/wtc-civil-day-resource-defaults.json',
}
PINS = {
    "source": "3de6f8ad4e58230814196b38e6d78f69004c9a50c274fd27a072ff9a7721ea62",
    "schema": "4a7a572872ed670156ce04f23b8138e76deb364a9c36f4d6120c7df43181156a",
    "defaults": "8a50804ed7f742a2930387349f25d81ad16433e6f104fcbeac8ce92dea2d6183"
}
TZDATA = '11810413345fc7805017e27ea9fa4885fd74cd61b2911711ad038f5d28d71474'
ARCHIVE = ROOT / 'cts/wtc-zone-resolution/v1/fixtures/tzdata2025b.tar.gz'
AUTHORITY = dict(provider='iana:tzdb', release='2025b', sha256=TZDATA,
                 coverage={'from': '2025-01-01', 'untilExclusive': '2026-01-01'})


def invalid(value):
    raise ValueError('Non-JSON numeric literal: ' + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def serialize(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def corpus():
    """The checked-in files are a reviewable expansion of the mandatory matrix."""
    files = {}
    refs = []
    for suite in suites() + [integration()]:
        path = 'suites/' + suite['id'] + '.json'
        files[path] = serialize(suite)
        refs.append(dict(id=suite['id'], file=path, content_sha256=sha256(files[path]).hexdigest()))
    meta = dict(lane=LANE, binding=BINDING, profile=PROFILE, capability=CAPABILITY,
                target=LANE + '-v1-next', snapshot_id=LANE + '-cts-v1-snapshot-0.1',
                conformance=dict(surface='working-next', stable=False),
                specification_revision=SPEC_REVISION, integration_authority=AUTHORITY)
    for key, path in SPEC_FILES.items():
        meta[key] = dict(path=path, sha256=PINS[key])
    files[MANIFEST] = serialize(dict(meta=meta, suites=refs))
    return files


def validator(schema, name):
    return Draft202012Validator(dict(schema, **{'$ref': '#/$defs/' + name}))


def validate(root, specs, with_resolution=False):
    files = corpus()
    for path, content in files.items():
        require((root / path).read_bytes() == content, 'Incomplete or modified matrix: ' + path)
    resources = {}
    for key, path in SPEC_FILES.items():
        raw = (specs / path).read_bytes()
        require(sha256(raw).hexdigest() == PINS[key], 'Different owning input: ' + path)
        if key != 'source':
            resources[key] = parse(raw)
    schema = resources['schema']
    Draft202012Validator.check_schema(schema)
    result = validator(schema, 'result')
    request = validator(schema, 'request')
    names = set()
    programs = []
    for entry in parse(files[MANIFEST])['suites']:
        suite = parse(files[entry['file']])
        is_integration = suite['id'] == 'integration'
        for item in suite['tests']:
            require(item['id'] not in names, 'Duplicate program')
            names.add(item['id'])
            rows = [item['shift']] if is_integration else item.get('steps', [item])
            for step in rows:
                expected = step['expected']['result']
                result.validate(expected)
                limits = step['policy']['resourceLimits']
                require(limits.keys() <= resources['defaults'].keys() and
                        all(type(n) is int and 0 <= n <= 2147483647 for n in limits.values()),
                        'Invalid resource override')
                if expected['outcome'] == 'derived':
                    fixture = step['fixture']
                    req = fixture['request'] if 'request' in fixture else parse(fixture['requestText'])
                    request.validate(req)
                    require(expected['claim'] == req['input']['claim'], 'Lost input')
                    require(expected['count'] == req['policy']['count'], 'Wrong count')
                else:
                    require(size(expected) <= 4096, 'Diagnostic reserve exceeded')
            if is_integration == with_resolution:
                programs.append(item)
    if with_resolution:
        require(sha256(ARCHIVE.read_bytes()).hexdigest() == TZDATA, 'Different integration authority')
    return programs, resources['defaults']


def observe(command, args, envelope):
    bridge = Transport.__new__(Transport)
    bridge.args = argparse.Namespace(sut=command, cwd=args.cwd, timeout=args.timeout)
    return decode(bridge.execute(envelope))


def verify(response, expected, resolving=False):
    require(isinstance(response, dict), 'Invalid protocol response')
    ok = resolving or expected['result']['outcome'] == 'derived'
    errors = response.get('errors')
    require(response.get('ok') is ok and response.get('warnings') == [] and
            isinstance(errors, list) and len(errors) == (0 if ok else 1),
            'Protocol status or diagnostic mismatch')
    if not ok:
        fields = dict(code=expected['result']['reason'], path=None, span=None, phase=None)
        require(isinstance(errors[0], dict) and all(
            key in errors[0] and equal(errors[0][key], value) for key, value in fields.items()
        ), 'Protocol diagnostic mismatch')
    # Transport extensions and messages are non-normative. The observation
    # itself is closed. Exact decoding avoids rounding a tiny nonzero to zero.
    require(equal(response.get('result'), expected),
            'Incorrect resolution projection' if resolving else 'Incorrect shift result or authority count')


def run(args, invoke=observe):
    programs, defaults = validate(LANE_ROOT, args.specs_root, args.integration)
    completed = executions = attempts = 0
    failures = []
    if not args.check_only:
        for item in programs:
            try:
                prior = None
                steps = [item['shift']] if args.integration else item.get('steps', [item])
                for index, step in enumerate(steps):
                    fixture = deepcopy(step['fixture'])
                    if index == 1:
                        # Use the actual first derived claim. Step three is the original zero control.
                        fixture['request']['input']['claim'] = prior
                    limits = dict(defaults, **step['policy']['resourceLimits'])
                    envelope = dict(lane=LANE, case_id=step['id'], fixture=fixture,
                                    policy=dict(resourceLimits=limits))
                    attempts += 1
                    out = invoke(args.sut, args, envelope)
                    executions += 1
                    verify(out, step['expected'])
                    prior = out['result']['result'].get('derivedClaim')
                if args.integration:
                    envelope = dict(lane=LANE + '-integration', case_id=item['id'],
                                    fixture=dict(operation='resolve', claim=prior),
                                    policy=dict(profile='aeon.wtc.zone-resolution.v1', authority=AUTHORITY,
                                                clockInterpretation='directUTC', disambiguation='preserve',
                                                conflictAuthority='reject', gapPolicy='preserveClaim'))
                    attempts += 1
                    out = invoke(args.resolver, args, envelope)
                    executions += 1
                    verify(out, item['projection'], True)
                completed += 1
            except (ValueError, TypeError, OSError, subprocess.SubprocessError, RecursionError) as exc:
                failures.append(dict(id=item['id'], error=str(exc)[:300]))
    complete = bool(programs) and completed == len(programs) and not failures and not args.check_only
    return dict(status='failed' if failures else 'passed' if complete else 'artifacts-validated',
                target=LANE + '-v1-next', mode='integration' if args.integration else 'shift',
                programs=len(programs), completed=completed, attempts=attempts, executions=executions,
                failures=failures, protocol_execution=executions > 0, complete_passing_execution=complete,
                provider_execution_verified=False, semantic_execution=False, stable_conformance_claim=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--specs-root', type=Path, required=True)
    parser.add_argument('--cwd', type=Path, default=Path.cwd())
    parser.add_argument('--timeout', type=float, default=20)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--sut')
    mode.add_argument('--check-only', action='store_true')
    parser.add_argument('--integration', action='store_true')
    parser.add_argument('--resolver')
    args = parser.parse_args()
    if not 0 < args.timeout <= 86400 or (args.sut is not None and not args.sut.strip()):
        parser.error('Expected timeout in (0, 86400] and nonempty SUT command')
    if args.resolver is not None and not args.resolver.strip():
        parser.error('Empty resolver command')
    if (args.resolver is not None) != (args.integration and not args.check_only):
        parser.error('Use --resolver only and always for integration execution')
    try:
        report = run(args)
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report['failures']))


if __name__ == '__main__':
    sys.exit(main())
