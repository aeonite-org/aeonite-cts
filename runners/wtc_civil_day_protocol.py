"""Civil-day 0.1 protocol shared with next until the execution rules diverge."""
import argparse
from copy import deepcopy
import json
import subprocess

from jsonschema import Draft202012Validator
from run_aeonic_arithmetic import require, pairs, decode, equal
from run_aeonic_rational_arithmetic import Runner as Transport

LANE = 'aeonic-temporal-wtc-civil-day'


def size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode())


def invalid(value):
    raise ValueError('Non-JSON numeric literal: ' + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def validator(schema, name):
    return Draft202012Validator(dict(schema, **{'$ref': '#/$defs/' + name}))


def programs_for(manifest, files, resources, with_resolution):
    schema = resources['schema']
    Draft202012Validator.check_schema(schema)
    result = validator(schema, 'result')
    request = validator(schema, 'request')
    names = set()
    programs = []
    for entry in manifest['suites']:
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


def execute(args, invoke, programs, defaults, meta):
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
                                    policy=dict(profile='aeon.wtc.zone-resolution.v1', authority=deepcopy(meta['integration_authority']),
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
                target=meta['target'], mode='integration' if args.integration else 'shift',
                programs=len(programs), completed=completed, attempts=attempts, executions=executions,
                failures=failures, protocol_execution=executions > 0, complete_passing_execution=complete,
                provider_execution_verified=False, semantic_execution=False, stable_conformance_claim=False)
