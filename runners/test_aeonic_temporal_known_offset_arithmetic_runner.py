"""Arithmetic CTS harness controls. Response doubles never qualify an implementation."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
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


if __name__=='__main__':unittest.main()
