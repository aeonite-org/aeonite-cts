"""Materialization artifact/runner controls; response doubles never qualify a SUT."""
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

import run_aeonic_temporal_known_offset_materialization as module
from run_aeonic_temporal_known_offset_materialization import ROOT,LANE,Runner
from temporal_known_offset_materialization_checks import PROFILE,LIMITS,SELECTORS,expected_positive,decode_request,selectors
from generate_temporal_known_offset import authored

SPECS=Path(os.environ.get('AEONIC_KNOWN_OFFSET_MATERIALIZATION_SPECS_ROOT',ROOT.parent/'aeonite-specs'))


class MaterializationRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args=SimpleNamespace(manifest=ROOT/'cts'/LANE/'v1'/(LANE+'-cts.v1.next.json'),specs_root=SPECS,
            capability_set='all',sut=None,cwd=ROOT,timeout=2,report=None)
        cls.r=Runner(cls.args)
        cls.operations={t['id']:t for t in cls.r.tests if t.get('kind','operation')=='operation'}
        cls.chain_results={t['id']+'/'+str(i):step['expected'] for t in cls.r.tests if t.get('kind')=='chain' for i,step in enumerate(t['steps'])}

    @staticmethod
    def output(result):
        ok=result['outcome']=='value'
        return json.dumps(dict(ok=ok,result=result,warnings=[],errors=[] if ok else
            [dict(code=result['reason'],path=None,span=None,phase=None)]))

    def mutation(self,name,mutate):
        case=self.operations[name];result=copy.deepcopy(case['expected']);mutate(result)
        with patch.object(self.r,'execute',return_value=self.output(result)):
            with self.assertRaises(Exception):self.r.operation(case)

    def responding(self,envelope):
        if envelope['case_id'] in self.operations:result=self.operations[envelope['case_id']]['expected']
        else:result=self.chain_results[envelope['case_id']]
        return self.output(result)

    def test_artifacts_and_explicit_capability(self):
        for key in ('all','materialization'):
            args=copy.copy(self.args);args.capability_set=key
            report=Runner(args).run(True)
            self.assertEqual(report['status'],'artifacts-validated');self.assertEqual(report['selector_combinations'],9)
            for flag in ('stable_conformance_claim','complete_passing_execution','protocol_execution','semantic_execution','provider_execution_verified'):self.assertFalse(report[flag])
        args=copy.copy(self.args);args.capability_set='conversion'
        with self.assertRaises(ValueError):Runner(args)

    def test_literal_asserted(self):self.mutation('all-selectors-day-minute',lambda r:r.__setitem__('literal','2024-02-29T09:31+01:00'))
    def test_offset_spelling_asserted(self):self.mutation('zero-Z',lambda r:r.__setitem__('literal',r['literal'][:-1]+'+00:00'))
    def test_fraction_padding_rejected(self):self.mutation('fraction-padding',lambda r:r.__setitem__('literal',r['literal'].replace('.1+','.1000+')))
    def test_missing_literal(self):self.mutation('zero-Z',lambda r:r.pop('literal'))
    def test_missing_value(self):self.mutation('zero-Z',lambda r:r.pop('value'))
    def test_extra_success_field(self):self.mutation('zero-Z',lambda r:r.__setitem__('extension',True))
    def test_wrong_current_frame(self):self.mutation('derived-history-and-frame',lambda r:r['value']['temporal'].__setitem__('offset','Z'))
    def test_wrong_original_offset(self):self.mutation('derived-history-and-frame',lambda r:r['value'].__setitem__('originalOffset','+02:00'))
    def test_rewritten_origin(self):self.mutation('derived-history-and-frame',lambda r:r['value'].__setitem__('originDateGranularity','day'))
    def test_dropped_clamping_history(self):self.mutation('derived-history-and-frame',lambda r:r['value']['history'].__setitem__('clamping','none-declared'))
    def test_dropped_approximation_history(self):self.mutation('derived-history-and-frame',lambda r:r['value']['history'].__setitem__('approximation','none-declared'))
    def test_truncated_year_bundle(self):self.mutation('all-selectors-year-minute',lambda r:r['value']['temporal']['pieces'].pop())
    def test_altered_endpoint_flag(self):self.mutation('all-selectors-day-minute',lambda r:r['value']['temporal']['pieces'][0].__setitem__('includeEnd',True))
    def test_wrong_policy_metadata(self):self.mutation('all-selectors-day-minute',lambda r:r['metadata']['effectivePolicy'].__setitem__('clockForm','hour'))
    def test_missing_policy_metadata(self):self.mutation('all-selectors-day-minute',lambda r:r['metadata'].pop('effectivePolicy'))
    def test_extra_metadata(self):self.mutation('all-selectors-day-minute',lambda r:r['metadata'].__setitem__('rounded',False))
    def test_diagnostic_literal_forbidden(self):self.mutation('partial-minute',lambda r:r.__setitem__('literal','2024-03-01T09:30+01:00'))
    def test_diagnostic_value_forbidden(self):self.mutation('partial-minute',lambda r:r.__setitem__('value',None))
    def test_wrong_diagnostic_stage(self):self.mutation('partial-minute',lambda r:r['context'].__setitem__('stage',6))
    def test_wrong_diagnostic_path(self):self.mutation('partial-minute',lambda r:r['context'].__setitem__('path','/input/value'))

    def test_optional_message_ignored(self):
        case=self.operations['partial-minute'];result=copy.deepcopy(case['expected']);result['message']='application wording'
        with patch.object(self.r,'execute',return_value=self.output(result)):self.r.operation(case)

    def test_protocol_contract(self):
        for field,bad in [('ok',False),('errors',[dict(code='wrong')]),('warnings',['unexpected'])]:
            case=self.operations['zero-Z'];out=json.loads(self.output(case['expected']));out[field]=bad
            with patch.object(self.r,'execute',return_value=json.dumps(out)):
                with self.assertRaises(Exception):self.r.operation(case)
        case=self.operations['partial-minute'];out=json.loads(self.output(case['expected']));out['errors'][0]['code']='other'
        with patch.object(self.r,'execute',return_value=json.dumps(out)):
            with self.assertRaises(Exception):self.r.operation(case)

    def test_complete_fixture_replay_never_claims_semantics(self):
        r=Runner(self.args)
        with patch.object(r,'execute',side_effect=self.responding):report=r.run()
        self.assertEqual(report['status'],'passed',report['failures']);self.assertTrue(report['complete_passing_execution'])
        self.assertTrue(report['protocol_execution'])
        chains=[t for t in r.tests if t.get('kind')=='chain']
        self.assertEqual(report['chains'],len(chains))
        self.assertEqual(report['sut_executions'],report['operation_cases']+sum(len(t['steps']) for t in chains))
        for flag in ('semantic_execution','provider_execution_verified','stable_conformance_claim'):self.assertFalse(report[flag])

    def test_launch_failure_is_not_execution(self):
        r=Runner(self.args)
        with patch.object(r,'execute',side_effect=FileNotFoundError('no adapter')):report=r.run()
        self.assertFalse(report['protocol_execution']);self.assertEqual(report['sut_executions'],0)
        self.assertFalse(report['complete_passing_execution']);self.assertGreater(report['sut_attempts'],0)

    def test_reused_runner_counts_are_independent(self):
        r=Runner(self.args)
        with patch.object(r,'execute',side_effect=self.responding):first=r.run();second=r.run()
        for k in ('sut_attempts','sut_executions','assertions'):self.assertEqual(first[k],second[k])

    def test_actual_returned_bundle_continues(self):
        chain=next(t for t in self.r.tests if t['id']=='returned-idempotence-day-minute')
        actual=copy.deepcopy(chain['steps'][0]['expected']);actual['value']['originalOffset']='-23:59';seen=[]
        def operation(test):
            seen.append(copy.deepcopy(test['fixture']['request']))
            return actual if len(seen)==1 else chain['steps'][1]['expected']
        with patch.object(self.r,'operation',side_effect=operation):self.r.chain(chain)
        self.assertEqual(seen[1]['input']['value'],actual['value'])
        self.assertNotIn('literal',seen[1]['input']['value'])

    def test_runtime_inventory_cannot_shrink(self):
        r=Runner(self.args);r.tests=[t for t in r.tests if t['id']!='zero-Z']
        with patch.object(r,'execute',side_effect=self.responding):report=r.run()
        self.assertFalse(report['complete_passing_execution']);self.assertEqual(report['status'],'failed')

    def disposable(self,mutate):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name)/'target';shutil.copytree(self.args.manifest.parent,root)
        path=root/self.args.manifest.name;m=json.loads(path.read_text())
        for suite in m['suites']:
            p=root/suite['file'];data=json.loads(p.read_text());mutate(m,data);p.write_text(json.dumps(data))
            suite['content_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
        path.write_text(json.dumps(m));args=copy.copy(self.args);args.manifest=path;return args

    def test_chain_suite_cannot_be_removed(self):
        def remove(m,d):m['suites']=[s for s in m['suites'] if s['id']!='06-returned-value-chains']
        with self.assertRaises(ValueError):Runner(self.disposable(remove))

    def test_failure_chain_required(self):
        def remove(m,d):d['tests']=[t for t in d['tests'] if t['id']!='returned-incompatible-selector']
        with self.assertRaises(ValueError):Runner(self.disposable(remove))

    def test_selector_coverage_nonvacuous(self):
        def remove(m,d):
            d['tests']=[t for t in d['tests'] if not (t.get('kind','operation')=='operation' and t['expected']['outcome']=='value' and selectors(t['fixture']['request'] if 'request' in t['fixture'] else decode_request(t['fixture']['requestText']))==('year','hour'))]
        with self.assertRaises(ValueError):Runner(self.disposable(remove))

    def test_positive_literal_fixture_mutation_rejected(self):
        def corrupt(m,d):
            for t in d['tests']:
                if t['id']=='zero-Z':t['expected']['literal']='2024-03-01T09:31Z'
        with self.assertRaises(ValueError):Runner(self.disposable(corrupt))

    def test_raw_positives_count_toward_selectors(self):
        def raw(m,d):
            for t in d['tests']:
                if t.get('kind','operation')=='operation' and t['expected']['outcome']=='value' and 'request' in t['fixture']:
                    t['fixture']={'requestText':json.dumps(t['fixture']['request'],ensure_ascii=False,separators=(',',':'))}
        self.assertEqual(Runner(self.disposable(raw)).run(True)['status'],'artifacts-validated')

    def test_raw_positive_is_standalone(self):
        def corrupt(m,d):
            for t in d['tests']:
                if t['id']=='zero-Z':t['fixture']={'requestText':json.dumps(t['fixture']['request'])+' {}'}
        with self.assertRaises(ValueError):Runner(self.disposable(corrupt))

    def test_deep_raw_reaches_adapter_without_classification_decode(self):
        original=module.decode_request
        def bounded(text):
            if text.startswith('[') and len(text)>1000:raise AssertionError('Deep raw decoded in runner')
            return original(text)
        with patch.object(module,'decode_request',side_effect=bounded):Runner(self.args)

    def test_resource_limits_are_closed(self):
        for bad in (None,[],{'profle':1},{'maxWork':True},{'maxWork':-1},{'maxWork':0.5},{'maxWork':9007199254740992}):
            envelope=dict(lane=LANE,case_id='bad-limits',fixture=dict(request={}),policy=dict(resourceLimits=bad))
            with self.assertRaises(Exception):self.r.binding_schema.validate(envelope)

    def test_positive_oracle_rejects_partial_and_low_budgets(self):
        with self.assertRaises(ValueError):expected_positive(self.operations['partial-minute']['fixture']['request'])
        r=self.operations['zero-Z']['fixture']['request']
        for limits in (dict(maxWork=1),dict(maxIntermediatePieces=0),dict(maxOutputPieces=0),dict(maxOutputCharacters=0),dict(maxResultBytes=0)):
            with self.assertRaises(ValueError):expected_positive(r,dict(LIMITS,**limits))

    def test_predecessor_definitions_retained(self):
        new=json.loads((SPECS/'resources/aeonic-operations/v1/known-offset-materialization-contract.schema.json').read_text())
        old=json.loads((SPECS/'resources/aeonic-operations/v1/snapshots/0.1/known-offset-arithmetic-contract.schema.json').read_text())
        for name in ('coordinate','point','interval','history','context','bundle','outputBundle','authoredBundle','derivedBundle','deferredBundle'):
            self.assertEqual(new['$defs'][name],old['$defs'][name])

    def test_report_protected_before_adapter_launch(self):
        path=self.args.manifest
        command=[sys.executable,str(ROOT/'runners/run_aeonic_temporal_known_offset_materialization.py'),'--specs-root',str(SPECS),'--sut','nonexistent-materialization-adapter','--report',str(path)]
        before=path.read_bytes();r=subprocess.run(command,capture_output=True,text=True)
        self.assertEqual(r.returncode,2);self.assertEqual(path.read_bytes(),before)
        self.assertNotIn('No such file',r.stderr)


    def frozen_args(self,choice='all'):
        args=copy.copy(self.args);args.capability_set=choice
        args.manifest=args.manifest.with_name(LANE+'-cts.v1.snapshot-0.1.json')
        return args

    def test_frozen_artifacts_do_not_qualify_a_provider(self):
        for choice in ('all','materialization'):
            r=Runner(self.frozen_args(choice))
            with patch.object(r,'execute') as execute:report=r.run(True)
            execute.assert_not_called();self.assertTrue(r.immutable)
            self.assertEqual(report['target_status'],'immutable-local')
            self.assertEqual((report['operation_cases'],report['chains']),(248,10))
            self.assertEqual(r.manifest['meta']['spec_snapshot_id'],LANE+'-specs-v1-snapshot-0.1')
            self.assertEqual(report['sut_executions'],0)
            for key in ('protocol_execution','semantic_execution','provider_execution_verified','stable_conformance_claim','complete_passing_execution'):self.assertFalse(report[key])
        self.assertFalse(self.r.immutable)
        self.assertTrue(self.r.manifest['meta']['snapshot_id'].endswith('0.2'))

    def test_frozen_manifest_reencoding_relabel_and_metadata_changes_reject(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.frozen_args();target=Path(temp)/'target';shutil.copytree(args.manifest.parent,target);args.manifest=target/args.manifest.name
            original=args.manifest.read_bytes();m=json.loads(original)
            variants=[original+b'\n',json.dumps(m,separators=(',',':')).encode()]
            for key,value in [('snapshot_id',LANE+'-cts-v1-snapshot-9.9'),('description','different'),('spec_snapshot_id','wrong')]:
                bad=copy.deepcopy(m);bad['meta'][key]=value;variants.append(json.dumps(bad).encode())
            moving=json.loads(self.args.manifest.read_text());moving['meta']['conformance']=m['meta']['conformance'];moving['meta']['snapshot_id']=m['meta']['snapshot_id'];variants.append(json.dumps(moving).encode())
            for raw in variants:
                args.manifest.write_bytes(raw)
                with self.assertRaisesRegex(ValueError,'immutable'):Runner(args)

    def test_frozen_assets_are_isolated_and_integrity_rechecked(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.frozen_args();target=Path(temp)/'target';shutil.copytree(args.manifest.parent,target);args.manifest=target/args.manifest.name;r=Runner(args)
            self.assertTrue(all(x['file'].startswith('snapshots/0.1/suites/') for x in r.manifest['suites']))
            self.assertEqual(r.manifest['meta']['binding_schema'],'snapshots/0.1/cts-binding.schema.json')
            frozen=target/r.manifest['suites'][0]['file'];frozen.write_bytes(frozen.read_bytes()+b'\n')
            report=r.run(True);self.assertEqual(report['status'],'failed')
            self.assertTrue(any(x['id']=='artifact-integrity' for x in report['failures']))
            with self.assertRaisesRegex(ValueError,'digest mismatch'):Runner(args)

    def test_frozen_uses_only_owning_snapshot_source_and_schema(self):
        with tempfile.TemporaryDirectory() as temp:
            args=self.frozen_args();args.specs_root=Path(temp);meta=Runner(self.frozen_args()).manifest['meta']
            for key in ('specification_source','specification_schema'):
                dest=args.specs_root/meta[key];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(SPECS/meta[key],dest)
            work=args.specs_root/'resources/aeonic-operations/v1/known-offset-materialization-contract.schema.json';work.write_text('{}')
            source=args.specs_root/'sources/aes/v1/aeonic-temporal-known-offset-materialization-v1.aeon';source.parent.mkdir(parents=True);source.write_text('not a source')
            self.assertEqual(Runner(args).run(True)['status'],'artifacts-validated')
            (args.specs_root/meta['specification_schema']).write_text('{}')
            with self.assertRaisesRegex(ValueError,'digest mismatch'):Runner(args)

    def test_frozen_replay_pass_is_protocol_evidence_only(self):
        r=Runner(self.frozen_args())
        with patch.object(r,'execute',side_effect=self.responding):report=r.run()
        self.assertEqual(report['status'],'passed',report['failures']);self.assertEqual((report['sut_executions'],report['assertions']),(268,268))
        self.assertTrue(report['protocol_execution']);self.assertTrue(report['complete_passing_execution'])
        for key in ('semantic_execution','provider_execution_verified','stable_conformance_claim'):self.assertFalse(report[key])

    def test_frozen_real_replay_subprocess_never_qualifies_semantics(self):
        r=Runner(self.frozen_args());lookup={}
        for case in r.tests:
            if case.get('kind','operation')=='operation':lookup[case['id']]=case['expected']
            else:
                for i,step in enumerate(case['steps']):lookup[case['id']+'/'+str(i)]=step['expected']
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'answers.json').write_text(json.dumps(lookup));adapter=root/'replay.py'
            adapter.write_text('import json,sys\nfrom pathlib import Path\ne=json.load(sys.stdin);r=json.loads(Path(__file__).with_name("answers.json").read_text())[e["case_id"]];ok=r["outcome"]=="value"\nprint(json.dumps(dict(ok=ok,result=r,warnings=[],errors=[] if ok else [dict(code=r["reason"],path=None,span=None,phase=None)])))\n')
            r.args=copy.copy(r.args);r.args.sut=shlex.quote(sys.executable)+' '+shlex.quote(str(adapter));report=r.run()
        self.assertEqual(report['status'],'passed',report['failures']);self.assertEqual((report['sut_executions'],report['assertions']),(268,268))
        for key in ('semantic_execution','provider_execution_verified','stable_conformance_claim'):self.assertFalse(report[key])

    def test_frozen_incomplete_filtered_wrong_or_unlaunched_execution_cannot_pass(self):
        for variant in ('noop','filtered','wrong','launch'):
            r=Runner(self.frozen_args())
            if variant=='filtered':r.tests=r.tests[1:]
            if variant=='noop':
                with patch.object(r,'operation'),patch.object(r,'chain'):report=r.run()
            elif variant=='launch':
                with patch.object(r,'execute',side_effect=FileNotFoundError('no adapter')):report=r.run()
                self.assertFalse(report['protocol_execution']);self.assertEqual(report['sut_executions'],0)
            else:
                wrong=self.output(dict(outcome='diagnostic',reason='invalid_operand',context=dict(stage=2,path=None)))
                with patch.object(r,'execute',side_effect=self.responding if variant=='filtered' else None,return_value=wrong):report=r.run()
            self.assertEqual(report['status'],'failed');self.assertFalse(report['complete_passing_execution']);self.assertFalse(report['stable_conformance_claim'])

    def test_frozen_cli_default_and_explicit_next_are_distinct(self):
        for manifest,suffix in ((None,'0.1'),(self.args.manifest,'0.2')):
            command=[sys.executable,str(ROOT/'runners/run_aeonic_temporal_known_offset_materialization.py'),'--specs-root',str(SPECS),'--check']
            if manifest:command+=['--manifest',str(manifest)]
            result=subprocess.run(command,text=True,capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr+result.stdout);report=json.loads(result.stdout)
            self.assertTrue(report['target'].endswith(suffix));self.assertEqual(report['sut_executions'],0);self.assertFalse(report['stable_conformance_claim'])

    def capture_projection(self):
        r=Runner(self.frozen_args());meta=r.manifest['meta'];root=r.manifest_path.parent
        capture=json.loads((ROOT/'docs/conformance/known-offset-materialization-snapshot-0.1/verification.json').read_text())['capture_semantics']
        def projection(d,ignore):return hashlib.sha256(json.dumps({k:v for k,v in d.items() if k not in ignore},sort_keys=True,separators=(',',':')).encode()).hexdigest()
        schema=json.loads((SPECS/meta['specification_schema']).read_text());binding=json.loads((root/meta['binding_schema']).read_text())
        self.assertEqual(projection(schema,{'$id','title','description'}),capture['schema_projection_sha256'])
        self.assertEqual(projection(binding,{'$id'}),capture['binding_projection_sha256'])
        self.assertEqual(meta['resource_limits'],capture['resource_limits']);self.assertEqual(meta['helpers'],capture['helpers'])
        self.assertEqual({x['id']:x['content_sha256'] for x in r.manifest['suites']},capture['suite_sha256'])
        return r

    def test_frozen_capture_is_fixed_while_next_can_add_independent_fixtures(self):
        self.capture_projection()
        def extend(m,d):
            if d['id']=='01-complete-forms':
                case=copy.deepcopy(d['tests'][0]);case['id']='independent-next-addition';d['tests'].append(case)
        args=self.disposable(extend);moving=Runner(args)
        baseline=sum(t.get('kind','operation')=='operation' for t in self.r.tests)
        self.assertEqual(moving.run(True)['operation_cases'],baseline+1)
        with patch.object(self,'args',args),patch.object(self,'r',moving):
            self.assert_retained_execution_evidence()
        self.capture_projection()

    def test_mutable_generator_preserves_every_frozen_byte(self):
        import generate_temporal_known_offset_materialization as generator
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);target=root/'cts'/LANE/'v1';shutil.copytree(self.args.manifest.parent,target)
            dependency=root/'cts/aeonic-temporal-known-offset/v1';shutil.copytree(ROOT/'cts/aeonic-temporal-known-offset/v1',dependency)
            for relative in self.r.manifest['meta']['helpers']:
                dest=root/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/relative,dest)
            files=[target/(LANE+'-cts.v1.snapshot-0.1.json'),*(target/'snapshots').rglob('*')];before={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in files if path.is_file()}
            with patch.object(generator,'ROOT',root),patch.object(generator,'TARGET',target):generator.generate(SPECS)
            self.assertEqual({path:hashlib.sha256(path.read_bytes()).hexdigest() for path in before},before)
            meta=json.loads((target/(LANE+'-cts.v1.next.json')).read_text())['meta'];self.assertEqual(meta['version'],'0.2.0-dev.0');self.assertTrue(meta['snapshot_id'].endswith('0.2'));self.assertFalse(meta['conformance']['stable'])

    def assert_retained_execution_evidence(self):
        root=ROOT/'docs/conformance/known-offset-materialization-snapshot-0.1';verification=json.loads((root/'verification.json').read_text());r=self.capture_projection()
        self.assertEqual(verification['manifest_sha256'],r.artifacts[r.manifest_path]);self.assertEqual(verification['runner_sha256'],hashlib.sha256((ROOT/'runners/run_aeonic_temporal_known_offset_materialization.py').read_bytes()).hexdigest())
        captured_bytes=(root/'mutable-manifest-at-capture.json').read_bytes()
        captured_meta=json.loads(captured_bytes)['meta'];captured_hash=hashlib.sha256(captured_bytes).hexdigest()
        self.assertEqual(captured_meta['conformance'],dict(surface='working-next',stable=False))
        self.assertEqual(captured_meta['specification_revision'],verification['specification_revision'])
        self.assertEqual(captured_meta['resource_limits'],verification['resource_limits']);self.assertEqual(captured_meta['helpers'],verification['helpers'])
        self.assertEqual(set(verification['implementations']),{'javascript','python39','python314'})
        for impl in verification['implementations'].values():
            qualification=impl['qualification'];self.assertEqual(qualification['basis'],'reviewed-source-and-controlled-provider-execution');self.assertTrue(qualification['stable_conformance_claim']);self.assertEqual(qualification['provider_revision'],verification['provider_revision'])
            self.assertEqual(set(impl['frozen_reports']),{'all','materialization'})
            self.assertEqual(qualification['report_sha256'],{file:verification['report_sha256'][file] for file in impl['frozen_reports'].values()})
            for file in list(impl['frozen_reports'].values())+[impl['mutable_report'],impl['capacity_report']]:
                report=json.loads((root/file).read_text());self.assertEqual(hashlib.sha256((root/file).read_bytes()).hexdigest(),verification['report_sha256'][file]);self.assertEqual(report['status'],'passed');self.assertFalse(report['stable_conformance_claim'])
                if file==impl['capacity_report']:self.assertEqual(report['checks'],22);self.assertEqual(len(report['covered_dimensions']),10)
                else:
                    self.assertEqual(report['runner_sha256'],verification['runner_sha256'])
                    self.assertTrue(report['complete_passing_execution']);self.assertEqual((report['sut_executions'],report['assertions']),(268,268));self.assertFalse(report['provider_execution_verified']);self.assertFalse(report['semantic_execution']);self.assertEqual(report['helper_hashes'],verification['helpers'])
            mutable=json.loads((root/impl['mutable_report']).read_text());meta=captured_meta
            self.assertEqual(mutable['manifest_sha256'],captured_hash);self.assertEqual(mutable['target'],meta['snapshot_id']);self.assertEqual(mutable['target_status'],'mutable-working');self.assertTrue(mutable['target'].endswith('0.2'))
            self.assertEqual(mutable['specification_source_sha256'],meta['specification_source_sha256']);self.assertEqual(mutable['specification_schema_sha256'],meta['specification_schema_sha256'])
            for file in impl['frozen_reports'].values():
                report=json.loads((root/file).read_text());self.assertEqual(report['specification_source_sha256'],verification['specification_source_sha256']);self.assertEqual(report['specification_schema_sha256'],verification['specification_schema_sha256']);self.assertEqual(report['target_status'],'immutable-local');self.assertEqual(report['target'],verification['target']);self.assertEqual(report['manifest_sha256'],verification['manifest_sha256'])

    def test_retained_execution_evidence_is_bound_to_sources_and_raw_reports(self):
        self.assert_retained_execution_evidence()


if __name__=='__main__':unittest.main()
