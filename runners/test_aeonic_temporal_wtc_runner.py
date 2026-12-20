"""Sensitivity controls for the mutable WTC checker; no provider qualification."""
import argparse,copy,hashlib,json,os,sys,tempfile,unittest
from pathlib import Path
from run_aeonic_temporal_wtc import Runner,NEXT as DEFAULT,logical_bytes,validate_assessment
SPECS=Path(os.environ.get('AEONIC_WTC_SPECS_ROOT',Path(__file__).resolve().parents[2]/'aeonite-specs'))

@unittest.skipUnless((SPECS/'resources/aeonic-operations/v1/wtc-contract.schema.json').exists(),'Explicit WTC owning candidate required')
class Controls(unittest.TestCase):
 def args(self,**kw):return argparse.Namespace(**dict(dict(specs_root=SPECS,manifest=DEFAULT,capability_set='all',sut='unused',cwd=Path.cwd(),timeout=2),**kw))
 def runner(self,**kw):return Runner(self.args(**kw))
 def replay(self,r,mutation=None):
  byid={t['id']:t for t in r.tests}
  def execute(envelope):
   x=copy.deepcopy(byid[envelope['case_id']]['expected'])
   if mutation:mutation(x,envelope)
   ok=all('result' in v and v['result']['outcome']!='failure' for v in x)
   errors=[dict(code='host_configuration_error' if 'hostError' in v else v['result']['reason'],path=None,span=None,phase=None) for v in x if 'hostError' in v or v['result']['outcome']=='failure']
   return json.dumps(dict(result=x,ok=ok,warnings=[],errors=errors))
  r.execute=execute;return r
 def rewrite(self,fn):
  import shutil
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);root=Path(tmp.name)/'target';shutil.copytree(DEFAULT.parent,root)
  p=root/DEFAULT.name;m=json.loads(p.read_text());fn(root,m)
  for suite in m['suites']:suite['content_sha256']=hashlib.sha256((root/suite['file']).read_bytes()).hexdigest()
  p.write_text(json.dumps(m));return p
 def test_manifest_uses_repository_conventions(self):
  import validate_cts_repo as repo
  r=self.runner();errors=[]
  repo.validate_manifest_metadata(DEFAULT,r.manifest,{},errors)
  repo.validate_external_suite_manifest(DEFAULT,r.manifest,errors)
  self.assertEqual(errors,[])
 def test_wrong_snapshot_identity_rejected(self):
  p=self.rewrite(lambda root,m:m['meta'].update(snapshot_id='aeonic-temporal-wtc-cts-v1-snapshot-9.9'))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_wrong_suite_identity_rejected(self):
  p=self.rewrite(lambda root,m:m['suites'][0].update(id='wrong-suite'))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_all_artifact_digests_are_required(self):
  refs=[('meta',name,'sha256') for name in ['source','schema','defaults','transport','authority']]
  refs += [('meta','helpers','runners/run_aeonic_arithmetic.py'),('suites',0,'content_sha256')]
  for outer,inner,field in refs:
   for bad in [None,'','0'*63,'G'*64,123]:
    with self.subTest(reference=inner,bad=bad):
     p=self.rewrite(lambda root,m:None);m=json.loads(p.read_text());m[outer][inner][field]=bad;p.write_text(json.dumps(m))
     with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_changed_suite_with_null_digest_rejected(self):
  p=self.rewrite(lambda root,m:None);m=json.loads(p.read_text());item=m['suites'][0]
  suite=p.parent/item['file'];suite.write_bytes(suite.read_bytes()+b'\n');item['content_sha256']=None;p.write_text(json.dumps(m))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_expected_query_refusals_fit_closed_failure_contract(self):
  from jsonschema import Draft202012Validator
  schema=json.loads((SPECS/'resources/aeonic-operations/v1/wtc-contract.schema.json').read_text())
  def validator(name):return Draft202012Validator({'$defs':schema['$defs'],'$ref':'#/$defs/'+name})
  response,failure=validator('providerResponse'),validator('failure')
  work=dict(authority='1',verification='0',providerCallbacks='1',verifierCallbacks='0')
  for kind in ['gapBounds','mapping']:
   for status in ['authority_unavailable','zone_unavailable','authority_outside_coverage','target_year_out_of_range']:
    with self.subTest(kind=kind,status=status):
     response.validate(dict(kind=kind,status=status));failure.validate(dict(outcome='failure',reason=status,stage='output',location='target',work=work))
  self.assertFalse(failure.is_valid(dict(outcome='failure',reason='unregistered_status',stage='output',location='target',work=work)))
 def test_artifacts_do_not_execute(self):
  r=self.runner();o=r.run(True);self.assertEqual(o['status'],'artifacts-validated');self.assertFalse(o['complete_passing_execution']);self.assertFalse(o['protocol_execution'])
 def test_replay_never_qualifies(self):
  o=self.replay(self.runner()).run();self.assertTrue(o['complete_passing_execution']);self.assertFalse(o['stable_conformance_claim']);self.assertFalse(o['semantic_execution']);self.assertFalse(o['provider_execution_verified']);self.assertGreater(o['assertions'],200)
 def test_all_complete_capability_subsets(self):
  for capability in ['resolution','materialization','export']:
   o=self.replay(self.runner(capability_set=capability)).run();self.assertTrue(o['complete_passing_execution'],o);self.assertGreater(o['excluded_programs'],0)
 def test_reused_runner_independent_counts(self):
  r=self.replay(self.runner());a=r.run();b=r.run();self.assertEqual(a,b)
 def test_failed_launch_has_no_protocol_execution(self):
  r=self.runner(sut='/no/such/wtc-adapter');r.tests=r.tests[:1];r.ids=tuple(t['id'] for t in r.tests);o=r.run();self.assertFalse(o['protocol_execution']);self.assertFalse(o['complete_passing_execution']);self.assertEqual(o['executions'],0)
 def test_wrong_work_is_rejected(self):
  r=self.replay(self.runner(),lambda x,e:x[0].get('result',{}).get('work',{}).update(authority='999'));self.assertFalse(r.run()['complete_passing_execution'])
 def test_wrong_native_state_is_rejected(self):
  r=self.replay(self.runner(),lambda x,e:x[0]['native'].update(receipt='new'));self.assertFalse(r.run()['complete_passing_execution'])
 def test_wrong_trace_is_rejected(self):
  r=self.replay(self.runner(),lambda x,e:x[0]['trace'].append('projectInstant'));self.assertFalse(r.run()['complete_passing_execution'])
 def test_unknown_result_field_rejected(self):
  r=self.replay(self.runner(),lambda x,e:x[0].get('result',{}).update(invented=True));self.assertFalse(r.run()['complete_passing_execution'])
 def test_wrong_target_is_rejected(self):
  def mutate(x,e):
   for v in x:
    if 'result' in v and 'target' in v['result'] and v['result']['target']['kind']=='temporal':v['result']['target']['text']='2024-01-01T00:00:00&Test/Constant'
  self.assertFalse(self.replay(self.runner(),mutate).run()['complete_passing_execution'])
 def test_missing_chains_reject(self):
  p=self.rewrite(lambda root,m:m.update(suites=[x for x in m['suites'] if 'chains' not in x['file']]))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_required_conflict_branch_cannot_be_deleted(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests']=[t for t in x['tests'] if t['id']!='resolution-conflict-reject'];p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_mutable_next_can_add_valid_case(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());t=copy.deepcopy(x['tests'][0]);t['id']='future-valid-case';x['tests'].append(t);p.write_text(json.dumps(x))
  self.assertEqual(self.runner(manifest=self.rewrite(mutate)).run(True)['status'],'artifacts-validated')
 def test_every_resource_dimension_has_exact_and_one_less(self):
  r=self.runner();cases={t['id']:t for t in r.tests}
  for name in r.manifest['meta']['resource_limits']:
   a,b=(cases['boundary-'+name+'-'+suffix] for suffix in ['exact','one-less'])
   self.assertEqual(a['policy']['resourceLimits'][name],b['policy']['resourceLimits'][name]+1,name)
   self.assertNotEqual(a['expected'][0]['result']['outcome'],'failure',name)
   self.assertEqual(b['expected'][0]['result']['reason'],'resource_limit',name)
 def test_verification_totals_cross_after_first_record(self):
  r=self.runner();cases={t['id']:t for t in r.tests}
  a=cases['boundary-verificationInputBytesTotal-one-less']['expected'][0]
  b=cases['boundary-verificationResponseBytesTotal-one-less']['expected'][0]
  self.assertEqual(a['trace'],['verifyAssessment']);self.assertEqual(a['result']['work']['verification'],'1')
  self.assertEqual(b['trace'],['verifyAssessment','verifyReceipt']);self.assertEqual(b['result']['work']['verification'],'2')
 def test_named_chain_cannot_be_truncated(self):
  def mutate(root,m):
   p=root/'suites/chains.json';x=json.loads(p.read_text())
   for t in x['tests']:
    t['fixture']['steps']=t['fixture']['steps'][:1];t['expected']=t['expected'][:1];op=t['fixture']['steps'][0]['request']['operation'];t['requires']=[{'resolve':'resolution','materializeGap':'materialization','export':'export'}[op]]
   p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_chain_requires_actual_state_link(self):
  def mutate(root,m):
   p=root/'suites/chains.json';x=json.loads(p.read_text());t=x['tests'][0]
   for i,step in enumerate(t['fixture']['steps']):
    step['request']=Runner.fill(step['request'],step.pop('use',{}),t['expected'][:i])
   p.write_text(json.dumps(x))
  with self.assertRaises(Exception):self.runner(manifest=self.rewrite(mutate))
 def test_continuation_source_must_exist(self):
  def mutate(root,m):
   p=root/'suites/chains.json';x=json.loads(p.read_text());t=next(t for t in x['tests'] if t['id']=='chain-resolution-export');t['fixture']['steps'][1]['use']['receiptFrom']='0';p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_retained_id_cannot_replace_conflict_branch(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());normal=next(t for t in x['tests'] if t['id']=='resolution-normal');i=next(i for i,t in enumerate(x['tests']) if t['id']=='resolution-conflict-reject');replacement=copy.deepcopy(normal);replacement['id']='resolution-conflict-reject';x['tests'][i]=replacement;p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_relocated_truncated_chain_still_rejects(self):
  def mutate(root,m):
   p=root/'suites/chains.json';x=json.loads(p.read_text());t=next(t for t in x['tests'] if t['id']=='chain-resolution-export');x['tests'].remove(t);p.write_text(json.dumps(x))
   t['fixture']['steps']=t['fixture']['steps'][:1];t['expected']=t['expected'][:1];t['requires']=['resolution']
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests'].append(t);p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_empty_suite_cannot_hide_regrouped_valid_chains(self):
  def mutate(root,m):
   p=root/'suites/chains.json';x=json.loads(p.read_text());steps=x['tests'];x['tests']=[];p.write_text(json.dumps(x))
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests'].extend(steps);p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_valid_chain_can_move_between_nonempty_suites(self):
  def mutate(root,m):
   p=root/'suites/chains.json';x=json.loads(p.read_text());t=x['tests'].pop();p.write_text(json.dumps(x))
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests'].append(t);p.write_text(json.dumps(x))
  self.assertEqual(self.runner(manifest=self.rewrite(mutate)).run(True)['status'],'artifacts-validated')
 def test_assessment_cannot_claim_receipt_for_continuation(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests'][0]['expected'][0]['native']['receipt']='new';p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_reassessment_needs_explicit_permission(self):
  def mutate(root,m):
   p=root/'suites/trust-controls.json';x=json.loads(p.read_text());t=next(t for t in x['tests'] if t['id']=='reassessment-explicitly-allowed');t['fixture']['steps'][0].pop('allowReassess');p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_capability_mask_cannot_skip_valid_case(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests'][0]['requires']=[];p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_raw_positive_must_be_standalone_json(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());t=x['tests'][0];t['fixture']['steps'][0]={'requestText':'{} garbage'};p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_valid_raw_positives_count_toward_coverage(self):
  def mutate(root,m):
   for suite in m['suites']:
    p=root/suite['file'];x=json.loads(p.read_text())
    for t in x['tests']:
     for step in t['fixture']['steps']:
      if 'request' in step:step['requestText']=json.dumps(step.pop('request'))
    p.write_text(json.dumps(x))
  self.assertEqual(self.runner(manifest=self.rewrite(mutate)).run(True)['status'],'artifacts-validated')
 def test_positive_output_limit_is_checked(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());x['tests'][0]['policy']={'resourceLimits':{'resultBytes':0}};p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_positive_raw_transport_limit_is_checked(self):
  def mutate(root,m):
   p=root/'suites/resolution.json';x=json.loads(p.read_text());t=x['tests'][0];step=t['fixture']['steps'][0];step['requestText']=json.dumps(step.pop('request'));t['policy']={'resourceLimits':{'rawInputBytes':0}};p.write_text(json.dumps(x))
  with self.assertRaises(ValueError):self.runner(manifest=self.rewrite(mutate))
 def test_fixture_hash_is_enforced(self):
  with tempfile.TemporaryDirectory() as tmp:
   import shutil
   root=Path(tmp);shutil.copytree(DEFAULT.parent,root/'t');(root/'t/suites/resolution.json').write_text('{}')
   with self.assertRaises(ValueError):self.runner(manifest=root/'t'/DEFAULT.name)
 def test_artifacts_rechecked_after_execution(self):
  r=self.replay(self.runner());first=next(iter(r.artifacts));r.artifacts[first]='0'*64;self.assertFalse(r.run()['complete_passing_execution'])
 def test_duplicate_artifact_keys_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'m.json';p.write_text('{"meta":{},"meta":{}}')
   with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_escape_path_is_rejected(self):
  p=self.rewrite(lambda root,m:m['meta']['schema'].update(path='../outside.json'))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_counter_number_instead_of_text_is_rejected(self):
  r=self.runner();x=copy.deepcopy(r.tests[0]['expected'][0]['result']);x['work']['authority']=1
  with self.assertRaises(Exception):r.validate_result(x)
 def test_candidate_arithmetic_independent_of_schema(self):
  x=copy.deepcopy(self.runner().tests[0]['expected'][0]['result']['assessment']);x['zoneMapping']['candidates'][0]['instant']='2024-01-01T08:00:00Z'
  with self.assertRaises(ValueError):validate_assessment(x)
 def test_noncanonical_cardinality_is_rejected(self):
  x=copy.deepcopy(self.runner().tests[0]['expected'][0]['result']['assessment']);x['zoneMapping']['omittedOutOfRange']='1'
  with self.assertRaises(ValueError):validate_assessment(x)
 def test_full_failure_envelope_is_bounded(self):
  r=self.runner();x=copy.deepcopy(next(t for t in r.tests if t['id']=='limit-authority-zero')['expected'][0]['result']);x['work']['authority']='1'*5000
  with self.assertRaises(Exception):r.validate_result(x)
 def test_logical_utf8_examples(self):
  for v,n in [('é',4),('😀',6),('\0',8),('\n',4),('\u2028',5),({'n':'1'},9)]:self.assertEqual(logical_bytes(v),n)
  for v in [1,float('nan'),'\ud800']:
   with self.assertRaises(ValueError):logical_bytes(v)
 def test_real_replay_process_is_only_protocol_evidence(self):
  import shlex
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);r=self.runner();data={t['id']:t['expected'] for t in r.tests}
   (root/'answers.json').write_text(json.dumps(data))
   (root/'replay.py').write_text("import json,sys\ne=json.load(sys.stdin);x=json.load(open(sys.argv[1]))[e['case_id']]\nok=all('result' in v and v['result']['outcome']!='failure' for v in x)\nerrors=[dict(code='host_configuration_error' if 'hostError' in v else v['result']['reason'],path=None,span=None,phase=None) for v in x if 'hostError' in v or v['result']['outcome']=='failure']\nprint(json.dumps(dict(result=x,ok=ok,warnings=[],errors=errors)))\n")
   r.args.sut=' '.join(map(shlex.quote,[sys.executable,str(root/'replay.py'),str(root/'answers.json')]))
   out=r.run();self.assertTrue(out['protocol_execution']);self.assertTrue(out['complete_passing_execution'],out['failures']);self.assertFalse(out['stable_conformance_claim']);self.assertFalse(out['semantic_execution'])
 def test_cli_nonzero_on_wrong_subprocess_reply(self):
  import subprocess
  run=subprocess.run([sys.executable,str(Path(__file__).with_name('run_aeonic_temporal_wtc.py')),'--specs-root',str(SPECS),'--sut',sys.executable+' -c "print(123)"'],capture_output=True,text=True)
  self.assertEqual(run.returncode,1);self.assertFalse(json.loads(run.stdout)['complete_passing_execution'])
if __name__=='__main__':unittest.main()
