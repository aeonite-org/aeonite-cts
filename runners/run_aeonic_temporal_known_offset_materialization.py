#!/usr/bin/env python3
"""Pinned exact known-offset materialization snapshot and mutable CTS; Python 3.9+."""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
import sys
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from run_aeonic_arithmetic import decode, digest, equal, require
from run_aeonic_rational_arithmetic import Runner as BoundedTransport
from run_aeonic_temporal_known_offset import Runner as SafeReportRunner
from temporal_known_offset_materialization_checks import (PROFILE,CAPABILITIES,LIMITS,
    SELECTORS,selectors,compact_bytes,coverage,decode_artifact,expected_positive,
    validate_pointer_text,decode_request)

ROOT=Path(__file__).resolve().parents[1]
LANE='aeonic-temporal-known-offset-materialization'
NEXT_TARGET=LANE+'-cts-v1-snapshot-0.2'
IMMUTABLE_TARGETS = {LANE+'-cts-v1-snapshot-0.1': 'faf69df91a86f048f5291f7c5018322838606c95d413b762705e95121bf31a67'}  # Exact recognized bytes.
HELPERS=['runners/run_aeonic_arithmetic.py','runners/run_aeonic_rational_arithmetic.py',
    'runners/run_aeonic_temporal_known_offset.py','runners/temporal_civil_date_checks.py',
    'runners/temporal_civil_datetime_checks.py','runners/temporal_known_offset_checks.py',
    'runners/temporal_known_offset_materialization_checks.py']


class Runner(SafeReportRunner):
    def __init__(self,args):
        self.args=args;self.artifacts={};self.attempts=self.executions=self.assertions=0
        choice=getattr(args,'capability_set','all')
        require(choice in {'all','materialization'}, 'Unknown capability selection')
        self.selected={'materialization'}
        self.manifest_path=args.manifest.resolve();self.manifest=self.read(self.manifest_path)
        require(set(self.manifest)=={'meta','suites'}, 'Unknown manifest fields')
        meta=self.manifest['meta']
        self.immutable=meta['conformance']==dict(surface='known-offset-materialization',stable=True,publication='local-only')
        if self.immutable:
            require(IMMUTABLE_TARGETS.get(meta['snapshot_id'])==self.artifacts[self.manifest_path],
                    'Unrecognized or modified immutable materialization target')
        else:
            require(meta['conformance']==dict(surface='working-next',stable=False) and meta['conformance']['stable'] is False,
                    'Expected mutable next or recognized immutable materialization target')
        require(set(meta)=={'version','lane','profile','capabilities','sut_protocol','conformance',
            'description','snapshot_id','specification_schema','specification_source','binding_schema',
            'helpers','resource_limits','specification_schema_sha256','specification_source_sha256',
            'binding_schema_sha256','specification_revision'} | ({'spec_snapshot_id'} if self.immutable else set()), 'Unknown or missing target metadata')
        require(meta['version']==('0.1.0' if self.immutable else '0.2.0-dev.0') and meta['sut_protocol']=='cts.protocol.v1', 'Wrong version/protocol')
        require(meta['lane']==LANE and meta['profile']==PROFILE and (self.immutable or meta['snapshot_id']==NEXT_TARGET), 'Wrong target identity')
        require(meta['capabilities']=={k:dict(id=v[0],operations=list(v[1])) for k,v in CAPABILITIES.items()}, 'Capability boundary mismatch')
        require(isinstance(meta['specification_revision'],str) and re.fullmatch('[0-9a-f]{40}',meta['specification_revision']), 'Exact specification revision required')
        def pinned(base,relative,sha,json_content=True):
            path=(base/relative).resolve();require(base.resolve() in path.parents, 'Artifact escapes owning root')
            raw=path.read_bytes();require(hashlib.sha256(raw).hexdigest()==sha, 'Artifact digest mismatch: '+relative)
            self.artifacts[path]=sha
            return decode_artifact(raw.decode('utf-8')) if json_content else raw
        require(set(meta['helpers'])==set(HELPERS), 'Missing or unexpected checker helper')
        for relative,sha in meta['helpers'].items():pinned(ROOT,relative,sha,False)
        self.artifacts[Path(__file__).resolve()]=digest(Path(__file__).resolve())
        schema=pinned(args.specs_root,meta['specification_schema'],meta['specification_schema_sha256'])
        pinned(args.specs_root,meta['specification_source'],meta['specification_source_sha256'],False)
        binding=pinned(self.manifest_path.parent,meta['binding_schema'],meta['binding_schema_sha256'])
        Draft202012Validator.check_schema(schema);Draft202012Validator.check_schema(binding)
        registry=Registry().with_resource(schema['$id'],Resource.from_contents(schema))
        self.request_schema=Draft202012Validator(schema,registry=registry)
        self.bundle_schema=Draft202012Validator({'$ref':schema['$id']+'#/$defs/bundle'},registry=registry)
        self.result_schema=Draft202012Validator({'$ref':schema['$id']+'#/$defs/result'},registry=registry)
        self.binding_schema=Draft202012Validator(binding);self.resource_limits=meta['resource_limits']
        names=set(binding['properties']['policy']['properties']['resourceLimits']['properties'])
        require(isinstance(self.resource_limits,dict) and set(self.resource_limits)==set(LIMITS)==names==set(schema['$defs']['resourceLimits']['properties']), 'Complete ten-field resource map required')
        self.binding_schema.validate(dict(lane=LANE,case_id='limits',fixture=dict(request={}),policy=dict(resourceLimits=self.resource_limits)))
        self.tests=[];self.excluded=[];seen=set();seen_suites=set()
        require(isinstance(self.manifest['suites'],list) and self.manifest['suites'], 'Empty suite inventory')
        for suite in self.manifest['suites']:
            require(set(suite)=={'id','file','content_sha256'} and suite['id'] not in seen_suites, 'Invalid/duplicate suite')
            seen_suites.add(suite['id']);data=pinned(self.manifest_path.parent,suite['file'],suite['content_sha256'])
            require(set(data)=={'id','tests'} and data['id']==suite['id'] and isinstance(data['tests'],list) and data['tests'], 'Invalid/empty suite')
            for test in data['tests']:
                require(isinstance(test.get('id'),str) and test['id'] and test['id'] not in seen, 'Missing/duplicate case identity')
                seen.add(test['id']);self.validate_test(test);self.tests.append(test)
        self.validate_required_coverage();self.target_case_ids=tuple(t['id'] for t in self.tests)

    def read(self, path):
        content = path.read_bytes(); self.artifacts[path] = hashlib.sha256(content).hexdigest()
        return decode_artifact(content.decode('utf-8'))

    def limits(self,policy):
        return dict(self.resource_limits,**policy.get('resourceLimits',{}))

    def validate_result(self,result,limits):
        self.result_schema.validate(result)
        if result['outcome']=='diagnostic':
            if isinstance(result['context']['path'],str):validate_pointer_text(result['context']['path'])
            return
        require(len(result['literal'])<=limits['maxOutputCharacters'], 'Output literal exceeds characters')
        coverage(result['value'],limits['maxOutputPieces'],limits,generated=True)
        compact_bytes(result,limits['maxResultBytes'])

    def validate_positive(self,logical,result,limits):
        self.request_schema.validate(logical)
        require(equal(result,expected_positive(logical,limits)), 'Exact materialized extent/literal/metadata mismatch')

    def validate_operation(self,test):
        policy=test.get('policy',{});fixture=test['fixture']
        self.binding_schema.validate(dict(lane=LANE,case_id=test['id'],fixture=fixture,policy=policy))
        limits=self.limits(policy);self.validate_result(test['expected'],limits)
        if test['expected']['outcome']=='value':
            if 'requestText' in fixture:require(len(fixture['requestText'].encode('utf-8'))<=limits['maxRequestBytes'], 'Positive raw request exceeds bytes')
            logical=fixture['request'] if 'request' in fixture else decode_request(fixture['requestText'])
            self.validate_positive(logical,test['expected'],limits);return logical
        return None

    @staticmethod
    def requirements(logical):
        return {'materialization'} if isinstance(logical,dict) and logical.get('operation')=='materialize' else set()

    def validate_test(self,test):
        require(isinstance(test.get('id'),str) and test['id'] and not any(0xD800<=ord(c)<=0xDFFF for c in test['id']), 'Invalid case identity')
        require(test.get('requires') in ([],['materialization']), 'Invalid complete-capability requirement')
        kind=test.get('kind','operation');required=set()
        if kind=='operation':
            require(set(test)<={'id','kind','requires','fixture','policy','expected'} and {'fixture','expected'}<=set(test), 'Invalid operation fields')
            logical=self.validate_operation(test)
            if test['expected']['outcome']!='diagnostic' or test['expected']['context']['stage']!=1:
                if logical is None:
                    try:logical=test['fixture']['request'] if 'request' in test['fixture'] else decode_request(test['fixture']['requestText'])
                    except (ValueError,RecursionError):logical=None
                required=self.requirements(logical)
        elif kind=='chain':
            require(set(test)=={'id','kind','requires','steps','links'}, 'Invalid chain fields')
            require(isinstance(test['steps'],list) and len(test['steps'])>=2 and isinstance(test['links'],list) and test['links'], 'Empty/unlinked chain')
            targets=set()
            for link in test['links']:
                require(set(link)=={'fromStep','toStep','input'}, 'Invalid chain link')
                a,b=link['fromStep'],link['toStep']
                require(type(a) is int and type(b) is int and 0<=a<b<len(test['steps']) and link['input']=='value', 'Invalid chain order/destination')
                require(test['steps'][a]['expected']['outcome']=='value', 'Diagnostic cannot continue')
                require((b,'value') not in targets, 'Duplicate chain destination');targets.add((b,'value'))
            for i,step in enumerate(test['steps']):
                require(set(step)<={'request','policy','expected'} and {'request','expected'}<=set(step), 'Invalid chain step')
                logical=copy.deepcopy(step['request'])
                require(self.requirements(logical)=={'materialization'}, 'Chain requires an external capability')
                for link in test['links']:
                    if link['toStep']==i:logical['input']['value']=copy.deepcopy(test['steps'][link['fromStep']]['expected']['value'])
                required|=self.requirements(logical)
                self.validate_operation(dict(id=test['id']+'/'+str(i),fixture=dict(request=logical),expected=step['expected'],policy=step.get('policy',{})))
        else:raise ValueError('Unknown case kind')
        require(set(test['requires'])==required, 'Capability requirements differ from operations: '+test['id'])

    def validate_required_coverage(self):
        choices=set();stages=set();chains=set()
        for test in self.tests:
            if test.get('kind','operation')=='operation':
                if test['expected']['outcome']=='value':
                    fixture=test['fixture'];logical=fixture['request'] if 'request' in fixture else decode_request(fixture['requestText'])
                    choices.add(selectors(logical))
                else:stages.add(test['expected']['context']['stage'])
            else:
                for link in test['links']:
                    a,b=(test['steps'][link[k]] for k in ('fromStep','toStep'))
                    if a['expected']['outcome']=='value' and b['expected']['outcome']=='value':
                        require(selectors(a['request'])==selectors(b['request']), 'Success continuation must preserve selected extent')
                        require(equal(a['expected'],b['expected']), 'Idempotence chain must assert entire unchanged result')
                        chains.add('idempotence')
                    if a['expected']['outcome']=='value' and b['expected']['outcome']=='diagnostic' and b['expected']['reason']=='unrepresentable_result':
                        require(selectors(a['request'])!=selectors(b['request']), 'Mismatch chain needs a different selector')
                        chains.add('mismatch')
        require(choices==SELECTORS, 'All nine positive selector combinations required')
        require(stages==set(range(1,8)), 'Every validation stage needs diagnostic coverage')
        require(chains=={'idempotence','mismatch'}, 'Required returned-value success and mismatch chains missing')

    def chain(self,test):
        outputs=[]
        for i,step in enumerate(test['steps']):
            logical=copy.deepcopy(step['request'])
            for link in test['links']:
                if link['toStep']==i:
                    source=outputs[link['fromStep']];require(source['outcome']=='value','Diagnostic cannot continue')
                    logical['input']['value']=copy.deepcopy(source['value'])
            outputs.append(self.operation(dict(id=test['id']+'/'+str(i),fixture=dict(request=logical),expected=step['expected'],policy=step.get('policy',{}))))

    def run(self,check_only=False):
        self.validate_required_coverage();start=(self.attempts,self.executions,self.assertions)
        inventory=tuple(t['id'] for t in self.tests);expected=sum(len(t['steps']) if t.get('kind')=='chain' else 1 for t in self.tests)
        failures=[];counts=dict(operation_cases=0,chains=0)
        for test in self.tests:
            kind=test.get('kind','operation');counts['chains' if kind=='chain' else 'operation_cases']+=1
            if check_only:continue
            try:getattr(self,'chain' if kind=='chain' else 'operation')(test)
            except Exception as error:failures.append(dict(id=test['id'],failure=str(error)[:1500]))
        attempts=self.attempts-start[0];executions=self.executions-start[1];assertions=self.assertions-start[2]
        complete=(not check_only and inventory==self.target_case_ids and executions==expected and assertions>=expected)
        if not check_only and not complete:failures.append(dict(id='execution-completeness',failure='Every operation and returned-value chain must execute'))
        for path,sha in self.artifacts.items():
            if not path.exists() or digest(path)!=sha:failures.append(dict(id='artifact-integrity',failure='Artifact changed: '+path.name))
        return dict(status='failed' if failures else 'artifacts-validated' if check_only else 'passed',
            target=self.manifest['meta']['snapshot_id'],target_status='immutable-local' if self.immutable else 'mutable-working',stable_conformance_claim=False,
            semantic_execution=False,protocol_execution=executions>0,provider_execution_verified=False,
            complete_passing_execution=complete and not failures,capabilities=['materialization'],
            excluded_unclaimed_capability_cases=0,selector_combinations=9,**counts,sut_attempts=attempts,
            sut_executions=executions,assertions=assertions,manifest_sha256=self.artifacts[self.manifest_path],
            runner_sha256=digest(Path(__file__).resolve()),helper_hashes=self.manifest['meta']['helpers'],
            specification_source_sha256=self.manifest['meta']['specification_source_sha256'],
            specification_schema_sha256=self.manifest['meta']['specification_schema_sha256'],
            resource_limits=self.resource_limits,sut=self.args.sut,cwd=str(self.args.cwd.resolve()),failures=failures)

    execute=BoundedTransport.execute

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
    parser.add_argument('--capability-set', choices=['materialization', 'all'], default='all')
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
