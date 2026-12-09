#!/usr/bin/env python3
"""Pinned known-offset coordinate arithmetic snapshot and mutable CTS, Python 3.9+."""
import argparse
import copy
import hashlib
import itertools
import json
import re
from pathlib import Path
import sys
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from run_aeonic_arithmetic import decode, digest, equal, require
from run_aeonic_rational_arithmetic import Runner as BoundedTransport
from run_aeonic_temporal_known_offset import Runner as SafeReportRunner
from temporal_known_offset_arithmetic_checks import (PROFILE, CAPABILITIES, LIMITS,
    compact_bytes, coverage, decode_artifact, expected_positive, validate_pointer_text,
    decode_request, law_positions, number_value)

ROOT = Path(__file__).resolve().parents[1]
LANE = 'aeonic-temporal-known-offset-arithmetic'
NEXT_TARGET = LANE + '-cts-v1-snapshot-0.2'
IMMUTABLE_TARGETS = {LANE + '-cts-v1-snapshot-0.1': 'a2ff4d290cbb4d561a9f8e9d7cca955cc1edc4f8a04926bf939d93a5220288b3'}  # Exact recognized manifest bytes.
HELPERS = ['runners/run_aeonic_arithmetic.py', 'runners/run_aeonic_rational_arithmetic.py',
           'runners/run_aeonic_temporal_known_offset.py', 'runners/temporal_civil_date_checks.py',
           'runners/temporal_civil_datetime_checks.py', 'runners/temporal_known_offset_checks.py',
           'runners/temporal_known_offset_arithmetic_checks.py']


class Runner(SafeReportRunner):
    def __init__(self, args):
        self.args = args; self.artifacts = {}; self.attempts = self.executions = self.assertions = 0
        choice = getattr(args, 'capability_set', 'all')
        require(choice in {'arithmetic', 'all'}, 'Unknown capability selection')
        self.selected = set(CAPABILITIES) if choice == 'all' else {choice}
        self.manifest_path = args.manifest.resolve()
        self.manifest = self.read(self.manifest_path)
        meta = self.manifest['meta']
        self.immutable = meta['conformance'] == dict(surface='known-offset-arithmetic', stable=True, publication='local-only')
        if self.immutable:
            require(IMMUTABLE_TARGETS.get(meta['snapshot_id']) == self.artifacts[self.manifest_path],
                    'Unrecognized or modified immutable arithmetic target')
        else:
            require(meta['conformance'] == dict(surface='working-next', stable=False) and meta['conformance']['stable'] is False,
                    'Expected mutable next or recognized immutable arithmetic target')
        require(set(self.manifest) == {'meta', 'suites'}, 'Unknown manifest fields')
        require(set(meta) == {'version', 'lane', 'profile', 'capabilities', 'sut_protocol',
                'conformance', 'description', 'snapshot_id', 'specification_schema',
                'specification_source', 'binding_schema', 'helpers', 'resource_limits',
                'specification_schema_sha256', 'specification_source_sha256',
                'binding_schema_sha256', 'specification_revision'} | ({'spec_snapshot_id'} if self.immutable else set()), 'Unknown or missing target metadata')
        require(meta['version'] == ('0.1.0' if self.immutable else '0.2.0-dev.0') and meta['sut_protocol'] == 'cts.protocol.v1', 'Wrong target version/protocol')
        require(meta['lane'] == LANE and meta['profile'] == PROFILE and (self.immutable or meta['snapshot_id'] == NEXT_TARGET),
                'Wrong known-offset target identity')
        require(meta['capabilities'] == {k: dict(id=v[0], operations=list(v[1])) for k, v in CAPABILITIES.items()},
                'Capability boundaries differ from the working contract')
        require(isinstance(meta['specification_revision'], str) and re.fullmatch('[0-9a-f]{40}', meta['specification_revision']), 'Exact specification revision required')
        root = self.manifest_path.parent

        def pinned(base, relative, sha, json_content=True):
            path = (base / relative).resolve()
            require(base.resolve() in path.parents, 'Pinned artifact escapes its owning root')
            content = path.read_bytes()
            require(hashlib.sha256(content).hexdigest() == sha, 'Artifact digest mismatch: ' + relative)
            self.artifacts[path] = sha
            return decode_artifact(content.decode('utf-8')) if json_content else content

        require(set(meta['helpers']) == set(HELPERS), 'Missing or unexpected checker helper')
        for relative, sha in meta['helpers'].items():
            pinned(ROOT, relative, sha, False)
        self.artifacts[Path(__file__).resolve()] = digest(Path(__file__).resolve())
        schema = pinned(args.specs_root, meta['specification_schema'], meta['specification_schema_sha256'])
        pinned(args.specs_root, meta['specification_source'], meta['specification_source_sha256'], False)
        binding = pinned(root, meta['binding_schema'], meta['binding_schema_sha256'])
        Draft202012Validator.check_schema(schema); Draft202012Validator.check_schema(binding)
        registry = Registry().with_resource(schema['$id'], Resource.from_contents(schema))
        self.request_schema = Draft202012Validator(schema, registry=registry)
        self.bundle_schema = Draft202012Validator({'$ref':schema['$id'] + '#/$defs/bundle'}, registry=registry)
        self.result_schema = Draft202012Validator({'$ref':schema['$id'] + '#/$defs/result'}, registry=registry)
        self.binding_schema = Draft202012Validator(binding)
        self.resource_limits = meta['resource_limits']
        names = set(binding['properties']['policy']['properties']['resourceLimits']['properties'])
        require(isinstance(self.resource_limits, dict) and set(self.resource_limits) == set(LIMITS) == names
                == set(schema['$defs']['resourceLimits']['properties']),
                'Every trusted limit must be explicitly selected')
        self.binding_schema.validate(dict(lane=LANE, case_id='limits', fixture=dict(request={}),
                                         policy=dict(resourceLimits=self.resource_limits)))
        self.tests = []; self.excluded = []; seen = set(); operation_coverage = set()
        require(isinstance(self.manifest['suites'], list) and self.manifest['suites'], 'Empty suite inventory')
        seen_suites = set()
        for suite in self.manifest['suites']:
            require(set(suite) == {'id', 'file', 'content_sha256'}, 'Unknown suite fields; semantic exclusions are not allowed')
            require(suite['id'] not in seen_suites, 'Duplicate suite identity')
            seen_suites.add(suite['id'])
            data = pinned(root, suite['file'], suite['content_sha256'])
            require(set(data) == {'id', 'tests'} and data['id'] == suite['id']
                    and isinstance(data['tests'], list) and data['tests'], 'Invalid or empty suite')
            for test in data['tests']:
                require(isinstance(test.get('id'), str) and test['id'] and test['id'] not in seen,
                        'Missing or duplicate case identity')
                seen.add(test['id']); positive_operation = self.validate_test(test)
                if set(test['requires']) <= self.selected:
                    self.tests.append(test)
                    if positive_operation:
                        operation_coverage.add(positive_operation)
                else:
                    self.excluded.append(test['id'])
        required_ops = {op for key in self.selected for op in CAPABILITIES[key][1]}
        require(required_ops <= operation_coverage, 'Selected capability lacks positive operation coverage')
        require(bool(self.tests), 'Empty capability target cannot validate or pass')
        self.validate_required_coverage()
        self.target_case_ids = tuple(t['id'] for t in self.tests)

    def read(self, path):
        content = path.read_bytes(); self.artifacts[path] = hashlib.sha256(content).hexdigest()
        return decode_artifact(content.decode('utf-8'))

    def validate_required_coverage(self):
        chains = set(); has_laws = False
        for test in self.tests:
            if test.get('kind') == 'laws':
                law_positions(test['values'], self.resource_limits); has_laws = True
            if test.get('kind') == 'chain':
                for link in test['links']:
                    a, b = (test['steps'][link[key]] for key in ('fromStep', 'toStep'))
                    if a['expected']['outcome'] == b['expected']['outcome'] == 'value':
                        if a['request']['operation'] == b['request']['operation'] == 'shiftClock' and link['input'] == 'value':
                            chains.add('shift-shift')
                        if a['request']['operation'] == 'difference' and b['request']['operation'] == 'shiftClock' and link['input'] == 'amount':
                            chains.add('difference-shift')
        require(chains == {'shift-shift', 'difference-shift'}, 'Required actual-result arithmetic chains missing')
        require(has_laws, 'Required non-vacuous arithmetic laws missing')

    def limits(self, policy):
        return dict(self.resource_limits, **policy.get('resourceLimits', {}))

    def validate_result(self, result, limits):
        self.result_schema.validate(result)
        if result['outcome'] == 'diagnostic':
            if isinstance(result['context']['path'], str): validate_pointer_text(result['context']['path'])
            return
        compact_bytes(result, limits['maxResultBytes'])
        if 'temporal' in result['value']:
            coverage(result['value'], limits['maxOutputPieces'], limits, generated=True)
        else:
            number_value(result['value'], limits)

    def validate_positive(self, logical, result, limits):
        image = expected_positive(logical, limits)
        self.request_schema.validate(logical)
        require(equal(result, image), 'Exact arithmetic image or metadata mismatch')

    def validate_operation(self, test):
        policy = test.get('policy', {})
        self.binding_schema.validate(dict(lane=LANE, case_id=test['id'], fixture=test['fixture'], policy=policy))
        limits = self.limits(policy); self.validate_result(test['expected'], limits)
        if test['expected']['outcome'] == 'value':
            fixture = test['fixture']
            if 'requestText' in fixture:
                require(len(fixture['requestText'].encode('utf-8')) <= limits['maxRequestBytes'], 'Positive raw request exceeds bytes')
            logical = fixture['request'] if 'request' in fixture else decode_request(fixture['requestText'])
            self.validate_positive(logical, test['expected'], limits)
            return logical
        return None

    @staticmethod
    def requirements(logical):
        return {'arithmetic'} if isinstance(logical, dict) and logical.get('operation') in CAPABILITIES['arithmetic'][1] else set()

    def validate_test(self, test):
        require(isinstance(test.get('id'), str) and test['id'] and
                not any(0xD800 <= ord(c) <= 0xDFFF for c in test['id']), 'Invalid case identity')
        require(test.get('requires') in ([], ['arithmetic']), 'Invalid complete-capability requirement')
        kind = test.get('kind', 'operation'); required = set(); positive_operation = None
        if kind == 'operation':
            require(set(test) <= {'id','kind','requires','fixture','policy','expected'} and
                    {'fixture','expected'} <= set(test), 'Invalid operation fields')
            logical = self.validate_operation(test)
            if test['expected']['outcome'] == 'diagnostic' and test['expected']['context']['stage'] == 1:
                required = set()  # Admission must reach adapter before deep decoding.
            else:
                if logical is None:
                    fixture = test['fixture']
                    try: logical = fixture['request'] if 'request' in fixture else decode_request(fixture['requestText'])
                    except (ValueError, RecursionError): logical = None
                required = self.requirements(logical)
                if test['expected']['outcome'] == 'value': positive_operation = logical['operation']
        elif kind == 'chain':
            require(set(test) == {'id','kind','requires','steps','links'}, 'Invalid chain fields')
            require(isinstance(test['steps'],list) and test['steps'] and isinstance(test['links'],list) and test['links'], 'Empty/unlinked chain')
            targets = set()
            for link in test['links']:
                require(set(link) == {'fromStep','toStep','input'}, 'Invalid chain link')
                a,b = link['fromStep'],link['toStep']
                require(type(a) is int and type(b) is int and 0 <= a < b < len(test['steps']), 'Invalid chain order')
                source,target = test['steps'][a],test['steps'][b]
                require(source['expected']['outcome'] == 'value', 'Diagnostic cannot feed chain')
                key = link['input']; require(key in target['request']['input'], 'Absent chain destination')
                numeric = 'number' in source['expected']['value']
                require((numeric and key == 'amount' and target['request']['operation'] == 'shiftClock') or
                        (not numeric and key in ({'value'} if target['request']['operation'] == 'shiftClock' else {'left','right'})), 'Incompatible chain value type')
                require((b,key) not in targets, 'Duplicate chain destination'); targets.add((b,key))
            for i,step in enumerate(test['steps']):
                require(set(step) <= {'request','policy','expected'} and {'request','expected'} <= set(step), 'Invalid chain step')
                logical = copy.deepcopy(step['request'])
                for link in test['links']:
                    if link['toStep'] == i: logical['input'][link['input']] = copy.deepcopy(test['steps'][link['fromStep']]['expected']['value'])
                required |= self.requirements(logical)
                self.validate_operation(dict(id=test['id']+'/'+str(i),fixture=dict(request=logical),expected=step['expected'],policy=step.get('policy',{})))
        elif kind == 'laws':
            require(set(test) == {'id','kind','requires','values'}, 'Invalid law fields')
            law_positions(test['values'], self.resource_limits); required = {'arithmetic'}
            for left,right in itertools.product(test['values'], repeat=2):
                logical = dict(operation='difference',input=dict(left=left,right=right,context=dict(profile=PROFILE)))
                self.validate_positive(logical, expected_positive(logical, self.resource_limits), self.resource_limits)
        else: raise ValueError('Unknown case kind')
        require(set(test['requires']) == required, 'Case capability requirements differ from operations: '+test['id'])
        return positive_operation

    def chain(self, test):
        outputs = []
        for i,step in enumerate(test['steps']):
            logical = copy.deepcopy(step['request'])
            for link in test['links']:
                if link['toStep'] == i:
                    source = outputs[link['fromStep']]
                    require(source['outcome'] == 'value', 'Diagnostic cannot continue')
                    logical['input'][link['input']] = copy.deepcopy(source['value'])
            outputs.append(self.operation(dict(id=test['id']+'/'+str(i),fixture=dict(request=logical),
                                              expected=step['expected'],policy=step.get('policy',{}))))

    def laws(self, test):
        law_positions(test['values'], self.resource_limits); observed = {}
        for i,j in itertools.product(range(len(test['values'])),repeat=2):
            logical = dict(operation='difference',input=dict(left=test['values'][i],right=test['values'][j],context=dict(profile=PROFILE)))
            actual = self.operation(dict(id=test['id']+'/%d-%d'%(i,j),fixture=dict(request=logical),expected=expected_positive(logical,self.resource_limits)))
            observed[i,j] = number_value(actual['value'], self.resource_limits)
        require(any(value for value in observed.values()), 'No nonzero difference witnessed')
        for i,j in observed:
            self.assertion(observed[i,j] == -observed[j,i], 'difference antisymmetry')
        for i in range(len(test['values'])):
            self.assertion(observed[i,i] == 0, 'reflexive zero')
        for i,j,k in itertools.product(range(len(test['values'])),repeat=3):
            self.assertion(observed[i,j] + observed[j,k] == observed[i,k], 'additive difference composition')
            self.arithmetic_law_assertions += 1

    def run(self, check_only=False):
        failures=[]; counts=dict(operation_cases=0,chains=0,law_groups=0)
        self.validate_required_coverage()
        start=(self.attempts,self.executions,self.assertions); self.arithmetic_law_assertions=0
        expected=sum(1 if t.get('kind','operation')=='operation' else len(t['steps']) if t['kind']=='chain' else len(t['values'])**2 for t in self.tests)
        for test in self.tests:
            kind=test.get('kind','operation'); counts[{'operation':'operation_cases','chain':'chains','laws':'law_groups'}[kind]]+=1
            if check_only: continue
            try: getattr(self, {'operation':'operation','chain':'chain','laws':'laws'}[kind])(test)
            except Exception as error: failures.append(dict(id=test['id'],failure=str(error)[:1500]))
        attempts=self.attempts-start[0]; executions=self.executions-start[1]; assertions=self.assertions-start[2]
        complete=(not check_only and tuple(t['id'] for t in self.tests)==self.target_case_ids and
                  executions==expected and assertions>=expected and self.arithmetic_law_assertions>0)
        if not check_only and not complete: failures.append(dict(id='execution-completeness',failure='All cases, chains and non-vacuous laws must execute'))
        for path,sha in self.artifacts.items():
            if not path.exists() or digest(path)!=sha: failures.append(dict(id='artifact-integrity',failure='Artifact changed: '+path.name))
        return dict(status='failed' if failures else 'artifacts-validated' if check_only else 'passed',target=self.manifest['meta']['snapshot_id'],
            target_status='immutable-local' if self.immutable else 'mutable-working',stable_conformance_claim=False,semantic_execution=False,
            protocol_execution=executions>0,provider_execution_verified=False,complete_passing_execution=complete and not failures,
            capabilities=['arithmetic'],excluded_unclaimed_capability_cases=0,**counts,
            sut_attempts=attempts,sut_executions=executions,assertions=assertions,
            arithmetic_law_assertions=self.arithmetic_law_assertions,manifest_sha256=self.artifacts[self.manifest_path],
            runner_sha256=digest(Path(__file__).resolve()),specification_source_sha256=self.manifest['meta']['specification_source_sha256'],
            specification_schema_sha256=self.manifest['meta']['specification_schema_sha256'],helper_hashes=self.manifest['meta']['helpers'],
            resource_limits=self.resource_limits,sut=self.args.sut,cwd=str(self.args.cwd.resolve()),failures=failures)

    execute = BoundedTransport.execute

    def invoke(self, case_id, fixture, policy):
        envelope = dict(lane=LANE, case_id=case_id, fixture=fixture, policy=policy)
        self.binding_schema.validate(envelope)
        limits = self.limits(policy); envelope['policy'] = dict(resourceLimits=limits)
        self.attempts += 1
        raw = self.execute(envelope)
        self.executions += 1
        output = decode(raw)
        require(isinstance(output, dict), 'Protocol output must be an object')
        actual = output.get('result'); self.validate_result(actual, limits)
        ok = actual['outcome'] == 'value'
        require(type(output.get('ok')) is bool and output['ok'] == ok, 'Protocol ok mismatch')
        require(output.get('warnings') == [], 'Unexpected warnings')
        errors = output.get('errors')
        if ok:
            require(errors == [], 'Unexpected errors')
        else:
            require(isinstance(errors, list) and len(errors) == 1 and isinstance(errors[0], dict), 'One protocol error required')
            for key, value in dict(code=actual['reason'], path=None, span=None, phase=None).items():
                require(key in errors[0] and equal(errors[0][key], value), 'Protocol diagnostic mismatch')
        return actual

    def operation(self, test):
        actual = self.invoke(test['id'], test['fixture'], test.get('policy', {}))
        expected = test['expected']
        if actual['outcome'] == 'diagnostic':
            actual = {k:v for k,v in actual.items() if k != 'message'}
        if expected['outcome'] == 'diagnostic':
            expected = {k:v for k,v in expected.items() if k != 'message'}
        require(equal(actual, expected), 'Result mismatch: ' + repr(actual)[:300])
        self.assertions += 1
        return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=ROOT / 'cts' / LANE / 'v1' / (LANE + '-cts.v1.snapshot-0.1.json'))
    parser.add_argument('--specs-root', type=Path, required=True)
    parser.add_argument('--capability-set', choices=['arithmetic', 'all'], default='all')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--sut'); parser.add_argument('--cwd', type=Path, default=Path.cwd())
    parser.add_argument('--timeout', type=float, default=20); parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    require(args.check or args.sut, '--sut required unless --check selected')
    require(0 < args.timeout < float('inf'), 'Timeout must be positive and finite')
    runner = Runner(args)
    if args.report:
        runner.validate_report_destination(args.report)
    report = runner.run(check_only=args.check); text = json.dumps(report, indent=2) + '\n'
    if args.report:
        runner.write_report(args.report, text)
    print(text, end=''); return 1 if report['status'] == 'failed' else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        print('CTS harness failure: ' + str(error), file=sys.stderr); sys.exit(2)
