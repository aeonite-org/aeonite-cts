"""Arithmetic CTS harness controls. Response doubles never qualify an implementation."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from run_aeonic_temporal_known_offset_arithmetic import ROOT, LANE, Runner
from temporal_known_offset_arithmetic_checks import (PROFILE, LIMITS, expected_positive,
    number_value, law_positions, decode_request)
from generate_temporal_known_offset_arithmetic import request, number, exact
from generate_temporal_known_offset import authored

SPECS=Path(os.environ.get('AEONIC_KNOWN_OFFSET_ARITHMETIC_SPECS_ROOT',ROOT.parent/'aeonite-specs'))


class ArithmeticRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args=SimpleNamespace(manifest=ROOT/'cts'/LANE/'v1'/(LANE+'-cts.v1.next.json'),
            specs_root=SPECS,capability_set='all',sut=None,cwd=ROOT,timeout=2,report=None)
        cls.r=Runner(cls.args)
        cls.operations={t['id']:t for t in cls.r.tests if t.get('kind','operation')=='operation'}

    def case(self,name):return self.operations[name]

    @staticmethod
    def output(result):
        ok=result['outcome']=='value'
        return json.dumps(dict(ok=ok,result=result,warnings=[],errors=[] if ok else
            [dict(code=result['reason'],path=None,span=None,phase=None)]))

    def mutation(self,name,mutate):
        t=self.case(name);bad=copy.deepcopy(t['expected']);mutate(bad)
        with patch.object(self.r,'execute',return_value=self.output(bad)):
            with self.assertRaises(Exception):self.r.operation(t)

    def test_artifacts_and_explicit_capability(self):
        for choice in ('all','arithmetic'):
            args=copy.copy(self.args);args.capability_set=choice
            result=Runner(args).run(True)
            self.assertEqual(result['status'],'artifacts-validated')
            self.assertFalse(result['protocol_execution'])
            self.assertFalse(result['complete_passing_execution'])
            self.assertFalse(result['stable_conformance_claim'])
        args=copy.copy(self.args);args.capability_set='shift'
        with self.assertRaises(ValueError):Runner(args)

    def test_wrong_number(self):
        self.mutation('fraction',lambda x:x['value']['number'].__setitem__('coefficient','126'))

    def test_wrong_sign(self):
        self.mutation('fraction-reverse',lambda x:x['value']['number'].__setitem__('coefficient','125'))

    def test_noncanonical_number(self):
        self.mutation('fraction',lambda x:x['value']['number'].update(coefficient='1250',exponent='-4'))

    def test_negative_zero(self):
        self.mutation('cross-offset-zero',lambda x:x['value']['number'].__setitem__('coefficient','-0'))

    def test_wrong_frame(self):
        self.mutation('gap-and-original-offset',lambda x:x['value']['temporal'].__setitem__('offset','Z'))

    def test_wrong_original_offset(self):
        self.mutation('gap-and-original-offset',lambda x:x['value'].__setitem__('originalOffset','+01:00'))

    def test_filled_gap(self):
        self.mutation('gap-and-original-offset',lambda x:x['value']['temporal']['pieces'][0].__setitem__('includeEnd',True))

    def test_wrong_approximation(self):
        self.mutation('history-none-declared-approximation-declared-0',lambda x:x['value']['history'].__setitem__('approximation','none-declared'))

    def test_dropped_clamping(self):
        self.mutation('history-none-declared-none-declared-0',lambda x:x['value']['history'].__setitem__('clamping','none-declared'))

    def test_wrong_current_operand_offset(self):
        self.mutation('cross-offset-zero',lambda x:x['metadata']['operandOffset'].__setitem__('left','Z'))

    def test_dropped_operand_history(self):
        self.mutation('cross-offset-zero',lambda x:x['metadata'].pop('operandHistory'))

    def test_extra_value_fields(self):
        self.mutation('fraction',lambda x:x['value'].__setitem__('unit','seconds'))

    def test_extra_metadata_fields(self):
        self.mutation('fraction',lambda x:x['metadata'].__setitem__('extra',False))

    def test_diagnostic_no_value(self):
        self.mutation('outside-low',lambda x:x.__setitem__('value',None))

    def test_wrong_diagnostic_stage(self):
        self.mutation('outside-low',lambda x:x['context'].__setitem__('stage',7))

    def test_wrong_diagnostic_path(self):
        self.mutation('outside-low',lambda x:x['context'].__setitem__('path','/input/value'))

    def test_optional_message_is_not_semantic(self):
        t=self.case('outside-low');result=copy.deepcopy(t['expected']);result['message']='optional'
        with patch.object(self.r,'execute',return_value=self.output(result)):self.r.operation(t)

    def test_protocol_ok_and_errors_are_asserted(self):
        t=self.case('fraction');out=json.loads(self.output(t['expected']));out['ok']=False
        with patch.object(self.r,'execute',return_value=json.dumps(out)):
            with self.assertRaises(ValueError):self.r.operation(t)
        t=self.case('outside-low');out=json.loads(self.output(t['expected']));out['errors'][0]['code']='other'
        with patch.object(self.r,'execute',return_value=json.dumps(out)):
            with self.assertRaises(ValueError):self.r.operation(t)

    def test_response_double_complete_pass_never_claims_semantics(self):
        def respond(envelope):
            fixture=envelope['fixture'];logical=fixture.get('request')
            if envelope['case_id'] in self.operations:
                result=self.operations[envelope['case_id']]['expected']
            else:
                result=expected_positive(logical,envelope['policy']['resourceLimits'])
            return self.output(result)
        r=Runner(self.args)
        with patch.object(r,'execute',side_effect=respond):report=r.run()
        self.assertEqual(report['status'],'passed',report['failures'])
        self.assertTrue(report['complete_passing_execution'])
        self.assertTrue(report['protocol_execution'])
        self.assertGreater(report['arithmetic_law_assertions'],0)
        for field in ('stable_conformance_claim','semantic_execution','provider_execution_verified'):
            self.assertFalse(report[field])

    def test_chains_use_actual_numeric_and_temporal_bundles(self):
        for identity,key in [('returned-shift-shift','value'),('returned-difference-shift','amount')]:
            chain=next(t for t in self.r.tests if t['id']==identity);seen=[]
            first=copy.deepcopy(chain['steps'][0]['expected']);first['value']['history']='approximation-declared' if key=='amount' else first['value']['history']
            if key=='value':first['value']['originalOffset']='-23:59'
            def operation(test):
                seen.append(copy.deepcopy(test['fixture']['request']))
                return first if len(seen)==1 else chain['steps'][1]['expected']
            with patch.object(self.r,'operation',side_effect=operation):self.r.chain(chain)
            self.assertEqual(seen[1]['input'][key],first['value'])

    def disposable(self,mutate):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        root=Path(temporary.name)/'target';shutil.copytree(self.args.manifest.parent,root)
        path=root/self.args.manifest.name;m=json.loads(path.read_text())
        for suite in m['suites']:
            p=root/suite['file'];data=json.loads(p.read_text());mutate(m,data);p.write_text(json.dumps(data))
            suite['content_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
        path.write_text(json.dumps(m));args=copy.copy(self.args);args.manifest=path
        return args

    def test_required_chain_suite_cannot_be_removed(self):
        args=self.disposable(lambda m,d:None);m=json.loads(args.manifest.read_text());m['suites']=m['suites'][:-1];args.manifest.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,'chains'):Runner(args)

    def test_laws_cannot_be_removed(self):
        def remove(m,d):d['tests']=[t for t in d['tests'] if t.get('kind')!='laws']
        with self.assertRaisesRegex(ValueError,'laws'):Runner(self.disposable(remove))

    def test_difference_to_amount_chain_required(self):
        def remove(m,d):d['tests']=[t for t in d['tests'] if t['id'] not in ('returned-difference-shift','returned-zero-history')]
        with self.assertRaisesRegex(ValueError,'chains'):Runner(self.disposable(remove))

    def test_vacuous_laws_reject(self):
        value=authored('2024-03-01T00:00:00Z')
        with self.assertRaises(ValueError):law_positions([value,copy.deepcopy(value),copy.deepcopy(value)])
        with self.assertRaises(ValueError):law_positions([value,authored('2024-03-01T01:00:00+01:00'),authored('2024-03-01T00:00:01Z')])

    def test_unlinked_or_mistyped_chain_rejects(self):
        chain=copy.deepcopy(next(t for t in self.r.tests if t['id']=='returned-difference-shift'))
        for variant in ('unlinked','wrong-type'):
            bad=copy.deepcopy(chain)
            if variant=='unlinked':bad['links']=[]
            else:bad['links'][0]['input']='value'
            with self.assertRaises(ValueError):self.r.validate_test(bad)

    def test_independent_math_anchors(self):
        self.assertEqual(self.case('fraction')['expected']['value'],exact('125','-3'))
        self.assertEqual(self.case('fraction-reverse')['expected']['value'],exact('-125','-3'))
        self.assertEqual(self.case('cross-offset-zero')['expected']['value'],exact('0','0'))
        self.assertEqual(self.case('full-span')['expected']['value'],exact('315538070279','0'))
        result=self.case('ordinary-end-to-marker')['expected']['value']['temporal']['pieces'][0]
        self.assertEqual(result['end'],{'boundary':'endOfDomain'});self.assertFalse(result['includeEnd'])

    def test_compact_extreme_amounts_reject_before_scaling(self):
        value=authored('2024-03-01T00:00:00Z')
        for amount in ('1e1000000','1e-1000000'):
            with self.assertRaisesRegex(ValueError,'Workspace'):expected_positive(request('shiftClock',value,number(amount)))

    def test_amount_only_character_limit_not_scalar_output(self):
        t=self.case('fraction');self.r.validate_result(t['expected'],dict(LIMITS,maxNumericCharacters=0))

    def test_unbounded_scalar_response_exponent_rejected(self):
        for e in ('1000000','-1000000'):
            with self.assertRaises(ValueError):number_value(exact('1',e))

    def test_null_and_unknown_trusted_limits_reject(self):
        for setting in (None,[],{'maxWork':True},{'maxWork':-1},{'maxWork':0.5},{'maxWork':9007199254740992},{'typo':1}):
            with self.assertRaises(Exception):self.r.binding_schema.validate(dict(lane=LANE,case_id='x',fixture=dict(request={}),policy=dict(resourceLimits=setting)))

    def test_raw_positives_are_counted_and_standalone(self):
        t=copy.deepcopy(self.case('positive-raw-difference'))
        self.assertEqual(self.r.validate_test(t),'difference')
        raw=t['fixture']['requestText'];t['fixture']['requestText']=raw+',"extra":1'
        with self.assertRaises(ValueError):self.r.validate_test(t)

    def test_deep_stage1_fixture_is_not_decoded(self):
        t=self.case('deep-raw-before-host-decoder')
        with patch('run_aeonic_temporal_known_offset_arithmetic.decode_request',side_effect=AssertionError('decoded')):
            self.assertIsNone(self.r.validate_test(t))

    def test_oracle_against_independent_datetime_microseconds(self):
        from datetime import datetime, timedelta
        from decimal import Decimal
        from random import Random
        rng=Random(20261209);start=datetime(2024,1,1)
        def text(t):return t.isoformat(timespec='microseconds').rstrip('0').rstrip('.')
        for _ in range(100):
            a=start+timedelta(microseconds=rng.randrange(1000000000000))
            b=start+timedelta(microseconds=rng.randrange(1000000000000))
            minutes=rng.randrange(-1439,1440)
            frame=('%s%02d:%02d'%('+' if minutes>=0 else '-',abs(minutes)//60,abs(minutes)%60))
            left=authored(text(a)+frame);right=authored(text(b)+'Z')
            result=expected_positive(request('difference',left,right))
            delta=a-b-timedelta(minutes=minutes)
            micros=(delta.days*86400+delta.seconds)*1000000+delta.microseconds
            self.assertEqual(number_value(result['value']),__import__('fractions').Fraction(micros,1000000))
            move=rng.randrange(-1000000,1000000)
            shifted=expected_positive(request('shiftClock',left,number(str(Decimal(move)/Decimal(1000000)))))
            self.assertEqual(shifted['value']['temporal']['pieces'],[dict(kind='point',at=text(a+timedelta(microseconds=move)))])
            self.assertEqual(shifted['value']['temporal']['offset'],frame)

    def test_all_schema_refs_resolve_and_temporal_definitions_match_snapshot(self):
        schema=json.loads((SPECS/self.r.manifest['meta']['specification_schema']).read_text())
        base=json.loads((SPECS/'resources/aeonic-operations/v1/snapshots/0.1/known-offset-contract.schema.json').read_text())
        for name in ('coordinate','point','interval','bundle','outputBundle','authoredBundle','derivedBundle'):
            self.assertEqual(schema['$defs'][name],base['$defs'][name])
        def visit(x):
            if isinstance(x,dict):
                for key,value in x.items():
                    if key=='$ref':self.assertIn(value.split('/')[-1],schema['$defs'])
                    else:visit(value)
            elif isinstance(x,list):
                for value in x:visit(value)
        visit(schema)

    def test_source_pins_and_closed_schema(self):
        schema=json.loads((SPECS/self.r.manifest['meta']['specification_schema']).read_text())
        self.assertNotIn('symbol',schema['$defs'])
        r=request('shiftClock',authored('2024-03-01T00:00:00Z'),number('1'))
        for name in ('destinationOffset','outputFamily'):
            bad=copy.deepcopy(r);bad['input']['policy']={name:'Z'}
            with self.assertRaises(Exception):self.r.request_schema.validate(bad)

    def test_report_path_protection_reused(self):
        for path in (self.args.manifest,ROOT/'cts'/'new-report.json',SPECS/'new-report.json'):
            with self.assertRaises(ValueError):self.r.validate_report_destination(path)

    def test_invalid_report_parent_rejects_without_touching_sibling(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'file').write_text('file');report=root/'report.json';report.write_text('old')
            with self.assertRaises(OSError):self.r.validate_report_destination(root/'file'/'..'/'report.json')
            self.assertEqual(report.read_text(),'old')

    def test_launch_failure_and_reused_runner_counts(self):
        r=Runner(self.args);r.args=copy.copy(self.args);r.args.sut='/nonexistent/aeonic-arithmetic-sut'
        for _ in range(2):
            report=r.run();self.assertEqual(report['status'],'failed');self.assertEqual(report['sut_executions'],0)
            self.assertEqual(report['assertions'],0);self.assertFalse(report['protocol_execution'])

    def test_mutable_fixture_extension_need_not_match_another_target(self):
        def extend(m,d):
            if d['id']=='01-shifts':
                t=copy.deepcopy(d['tests'][0]);t['id']='valid-next-only-extra';d['tests'].append(t)
        self.assertEqual(Runner(self.disposable(extend)).run(True)['status'],'artifacts-validated')


    def frozen_args(self, choice='all'):
        args=copy.copy(self.args);args.capability_set=choice
        args.manifest=args.manifest.with_name(LANE+'-cts.v1.snapshot-0.1.json')
        return args

    def test_frozen_artifact_checks_are_not_provider_qualification(self):
        for choice in ('all','arithmetic'):
            r=Runner(self.frozen_args(choice))
            with patch.object(r,'execute') as execute:report=r.run(True)
            execute.assert_not_called();self.assertTrue(r.immutable)
            self.assertEqual(report['status'],'artifacts-validated');self.assertEqual(report['target_status'],'immutable-local')
            self.assertEqual((report['operation_cases'],report['chains'],report['law_groups']),(303,4,1))
            self.assertEqual(r.manifest['meta']['spec_snapshot_id'],LANE+'-specs-v1-snapshot-0.1')
            self.assertEqual(report['sut_executions'],0)
            for key in ('protocol_execution','semantic_execution','stable_conformance_claim','provider_execution_verified','complete_passing_execution'):self.assertFalse(report[key])
        self.assertFalse(self.r.immutable);self.assertTrue(self.r.manifest['meta']['snapshot_id'].endswith('0.2'))

    def test_frozen_reencoding_relabel_and_metadata_mutations_reject(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.frozen_args();target=Path(temp)/'target';shutil.copytree(args.manifest.parent,target);args.manifest=target/args.manifest.name
            original=args.manifest.read_bytes();m=json.loads(original)
            variants=[original+b'\n',json.dumps(m,separators=(',',':')).encode()]
            for field,value in [('snapshot_id',LANE+'-cts-v1-snapshot-9.9'),('spec_snapshot_id','other'),('description','changed')]:
                bad=copy.deepcopy(m);bad['meta'][field]=value;variants.append(json.dumps(bad).encode())
            moving=json.loads(self.args.manifest.read_text());moving['meta']['conformance']=m['meta']['conformance'];moving['meta']['snapshot_id']=m['meta']['snapshot_id'];variants.append(json.dumps(moving).encode())
            for content in variants:
                args.manifest.write_bytes(content)
                with self.assertRaisesRegex(ValueError,'immutable'):Runner(args)

    def test_frozen_artifacts_are_isolated_and_rechecked_after_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.frozen_args();target=Path(temp)/'target';shutil.copytree(args.manifest.parent,target);args.manifest=target/args.manifest.name
            r=Runner(args)
            self.assertTrue(all(x['file'].startswith('snapshots/0.1/suites/') for x in r.manifest['suites']))
            self.assertEqual(r.manifest['meta']['binding_schema'],'snapshots/0.1/cts-binding.schema.json')
            frozen=target/r.manifest['suites'][0]['file'];frozen.write_bytes(frozen.read_bytes()+b'\n')
            report=r.run(True);self.assertEqual(report['status'],'failed')
            self.assertTrue(any(x['id']=='artifact-integrity' for x in report['failures']))
            with self.assertRaisesRegex(ValueError,'digest mismatch'):Runner(args)

    def test_frozen_does_not_read_working_specification_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.frozen_args();args.specs_root=Path(temp);meta=Runner(self.frozen_args()).manifest['meta']
            for field in ('specification_source','specification_schema'):
                dest=args.specs_root/meta[field];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(SPECS/meta[field],dest)
            work=args.specs_root/'resources/aeonic-operations/v1/known-offset-arithmetic-contract.schema.json';work.write_text('{}')
            source=args.specs_root/'sources/aes/v1/aeonic-temporal-known-offset-arithmetic-v1.aeon';source.parent.mkdir(parents=True);source.write_text('bad')
            self.assertEqual(Runner(args).run(True)['status'],'artifacts-validated')
            (args.specs_root/meta['specification_schema']).write_text('{}')
            with self.assertRaisesRegex(ValueError,'digest mismatch'):Runner(args)

    def test_frozen_response_replay_is_not_semantic_qualification(self):
        r=Runner(self.frozen_args())
        def respond(envelope):
            if envelope['case_id'] in self.operations:result=self.operations[envelope['case_id']]['expected']
            else:result=expected_positive(envelope['fixture']['request'],envelope['policy']['resourceLimits'])
            return self.output(result)
        with patch.object(r,'execute',side_effect=respond):report=r.run()
        self.assertEqual(report['status'],'passed',report['failures']);self.assertTrue(report['complete_passing_execution'])
        self.assertEqual((report['sut_executions'],report['assertions'],report['arithmetic_law_assertions']),(328,412,64))
        for field in ('semantic_execution','provider_execution_verified','stable_conformance_claim'):self.assertFalse(report[field])

    def test_frozen_real_replay_process_is_only_protocol_evidence(self):
        r=Runner(self.frozen_args());lookup={}
        for t in r.tests:
            kind=t.get('kind','operation')
            if kind=='operation':lookup[t['id']]=t['expected']
            elif kind=='chain':
                for i,step in enumerate(t['steps']):lookup[t['id']+'/'+str(i)]=step['expected']
            else:
                for i,a in enumerate(t['values']):
                    for j,b in enumerate(t['values']):lookup[t['id']+'/%d-%d'%(i,j)]=expected_positive(dict(operation='difference',input=dict(left=a,right=b,context=dict(profile=PROFILE))),r.resource_limits)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);answers=root/'answers.json';answers.write_text(json.dumps(lookup));adapter=root/'replay.py'
            adapter.write_text('import json,sys\nfrom pathlib import Path\ne=json.load(sys.stdin);r=json.loads(Path(__file__).with_name("answers.json").read_text())[e["case_id"]];ok=r["outcome"]=="value"\nprint(json.dumps(dict(ok=ok,result=r,warnings=[],errors=[] if ok else [dict(code=r["reason"],path=None,span=None,phase=None)])))\n')
            r.args=copy.copy(r.args);r.args.sut=shlex.quote(sys.executable)+' '+shlex.quote(str(adapter));report=r.run()
        self.assertEqual(report['status'],'passed',report['failures']);self.assertEqual((report['sut_executions'],report['assertions']),(328,412));self.assertTrue(report['protocol_execution'])
        for field in ('stable_conformance_claim','semantic_execution','provider_execution_verified'):self.assertFalse(report[field])

    def test_frozen_missing_calls_filtered_cases_and_wrong_responses_fail(self):
        for variant in ('noop','filtered','wrong'):
            r=Runner(self.frozen_args())
            if variant=='filtered':r.tests=r.tests[1:]
            if variant=='noop':
                with patch.object(r,'operation'),patch.object(r,'chain'),patch.object(r,'laws'):report=r.run()
            elif variant=='filtered':
                def respond(envelope):
                    if envelope['case_id'] in self.operations:result=self.operations[envelope['case_id']]['expected']
                    else:result=expected_positive(envelope['fixture']['request'],envelope['policy']['resourceLimits'])
                    return self.output(result)
                with patch.object(r,'execute',side_effect=respond):report=r.run()
                self.assertEqual(report['sut_executions'],327)
                self.assertEqual([x['id'] for x in report['failures']],['execution-completeness'])
            else:
                wrong=self.output(dict(outcome='diagnostic',reason='invalid_operand',context=dict(stage=2,path=None)))
                with patch.object(r,'execute',return_value=wrong):report=r.run()
            self.assertEqual(report['status'],'failed');self.assertFalse(report['complete_passing_execution']);self.assertFalse(report['stable_conformance_claim'])

    def test_frozen_cli_default_and_explicit_mutable_target(self):
        for manifest,version in ((None,'0.1'),(self.args.manifest,'0.2')):
            command=[sys.executable,str(ROOT/'runners/run_aeonic_temporal_known_offset_arithmetic.py'),'--specs-root',str(SPECS),'--check']
            if manifest:command+=['--manifest',str(manifest)]
            p=subprocess.run(command,text=True,capture_output=True,timeout=20);self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            report=json.loads(p.stdout);self.assertTrue(report['target'].endswith(version));self.assertFalse(report['stable_conformance_claim']);self.assertEqual(report['sut_executions'],0)

    def capture_projection(self):
        r=Runner(self.frozen_args());root=r.manifest_path.parent;meta=r.manifest['meta']
        capture=json.loads((ROOT/'docs/conformance/known-offset-arithmetic-snapshot-0.1/verification.json').read_text())['capture_semantics']
        def projection(value,ignored):return hashlib.sha256(json.dumps({k:v for k,v in value.items() if k not in ignored},sort_keys=True,separators=(',',':')).encode()).hexdigest()
        schema=json.loads((SPECS/meta['specification_schema']).read_text());binding=json.loads((root/meta['binding_schema']).read_text())
        self.assertEqual(projection(schema,{'$id','title','description'}),capture['schema_projection_sha256'])
        self.assertEqual(projection(binding,{'$id'}),capture['binding_projection_sha256'])
        self.assertEqual(meta['resource_limits'],capture['resource_limits']);self.assertEqual(meta['helpers'],capture['helpers'])
        self.assertEqual({x['id']:x['content_sha256'] for x in r.manifest['suites']},capture['suite_sha256'])
        return r

    def test_capture_projection_is_fixed_without_live_fixture_equality(self):
        self.capture_projection()
        def extend(m,d):
            if d['id']=='01-shifts':
                t=copy.deepcopy(d['tests'][0]);t['id']='independent-next-addition';d['tests'].append(t)
        args=self.disposable(extend);self.assertEqual(Runner(args).run(True)['operation_cases'],304)
        self.capture_projection()

    def test_generator_preserves_every_frozen_byte(self):
        import generate_temporal_known_offset_arithmetic as generator
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);target=root/'cts'/LANE/'v1';shutil.copytree(self.args.manifest.parent,target)
            dependency=root/'cts/aeonic-temporal-known-offset/v1';shutil.copytree(ROOT/'cts/aeonic-temporal-known-offset/v1',dependency)
            for relative in self.r.manifest['meta']['helpers']:
                dest=root/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/relative,dest)
            files=[target/(LANE+'-cts.v1.snapshot-0.1.json'),*(target/'snapshots').rglob('*')];before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}
            with patch.object(generator,'ROOT',root),patch.object(generator,'TARGET',target):generator.generate(SPECS)
            self.assertEqual({p:hashlib.sha256(p.read_bytes()).hexdigest() for p in before},before)
            meta=json.loads((target/(LANE+'-cts.v1.next.json')).read_text())['meta']
            self.assertEqual(meta['version'],'0.2.0-dev.0');self.assertTrue(meta['snapshot_id'].endswith('0.2'));self.assertFalse(meta['conformance']['stable'])

    def test_retained_provider_evidence_is_source_bound_and_separate(self):
        root=ROOT/'docs/conformance/known-offset-arithmetic-snapshot-0.1';verification=json.loads((root/'verification.json').read_text());r=self.capture_projection()
        self.assertEqual(verification['manifest_sha256'],r.artifacts[r.manifest_path]);self.assertEqual(verification['runner_sha256'],hashlib.sha256((ROOT/'runners/run_aeonic_temporal_known_offset_arithmetic.py').read_bytes()).hexdigest())
        self.assertEqual(set(verification['implementations']),{'javascript','python39','python314'})
        for impl in verification['implementations'].values():
            q=impl['qualification'];self.assertEqual(q['basis'],'reviewed-source-and-controlled-provider-execution');self.assertTrue(q['stable_conformance_claim']);self.assertEqual(q['provider_revision'],verification['provider_revision'])
            self.assertEqual(q['report_sha256'],{f:verification['report_sha256'][f] for f in impl['frozen_reports'].values()})
            self.assertEqual(set(impl['frozen_reports']),{'all','arithmetic'})
            for file in list(impl['frozen_reports'].values())+[impl['mutable_report'],impl['capacity_report']]:
                p=root/file;self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),verification['report_sha256'][file]);report=json.loads(p.read_text());self.assertEqual(report['status'],'passed');self.assertFalse(report['stable_conformance_claim'])
                if file!=impl['capacity_report']:
                    self.assertTrue(report['complete_passing_execution']);self.assertEqual((report['sut_executions'],report['assertions']),(328,412));self.assertFalse(report['provider_execution_verified']);self.assertFalse(report['semantic_execution']);self.assertEqual(report['helper_hashes'],verification['helpers'])
                else:self.assertEqual(report['checks'],29);self.assertEqual(len(report['covered_dimensions']),13)
            for file in impl['frozen_reports'].values():
                report=json.loads((root/file).read_text());self.assertEqual(report['target_status'],'immutable-local');self.assertEqual(report['target'],verification['target']);self.assertEqual(report['manifest_sha256'],verification['manifest_sha256'])


if __name__=='__main__':unittest.main()
