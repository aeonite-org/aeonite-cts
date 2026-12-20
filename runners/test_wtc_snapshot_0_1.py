"""Immutable WTC target sensitivity; no protocol transcript grants native trust."""
import argparse,copy,hashlib,importlib.util,json,os,shlex,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
import run_aeonic_temporal_wtc as driver
ROOT=Path(__file__).resolve().parents[1]
SPECS=Path(os.environ.get('AEONIC_WTC_SPECS_ROOT',ROOT.parent/'aeonite-specs'))
BASE=driver.DEFAULT.parent

@unittest.skipUnless((SPECS/'resources/aeonic-operations/v1/snapshots/0.1/wtc-contract.schema.json').is_file(),'Frozen owning WTC input required')
class FrozenControls(unittest.TestCase):
 def args(self,**kw):return argparse.Namespace(**dict(dict(specs_root=SPECS,manifest=driver.DEFAULT,capability_set='all',sut='unused',cwd=ROOT,timeout=2),**kw))
 def runner(self,**kw):return driver.Runner(self.args(**kw))
 def clone_lane(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);root=Path(tmp.name)/'lane';shutil.copytree(BASE,root);return root
 def copy_runner_root(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);root=Path(tmp.name)/'repo';(root/'runners').mkdir(parents=True)
  for name in ['run_aeonic_temporal_wtc.py','wtc_binding_checks.py','wtc_snapshot_0_1.py','run_aeonic_arithmetic.py','run_aeonic_rational_arithmetic.py']:shutil.copy2(ROOT/'runners'/name,root/'runners'/name)
  shutil.copytree(BASE,root/'cts/aeonic-temporal-wtc/v1');return root
 def replay(self,r,mutate=None):
  answers={t['id']:t['expected'] for t in r.tests}
  def execute(e):
   values=copy.deepcopy(answers[e['case_id']])
   if mutate:mutate(values)
   ok=all('result' in x and x['result']['outcome']!='failure' for x in values)
   errors=[dict(code='host_configuration_error' if 'hostError' in x else x['result']['reason'],path=None,span=None,phase=None) for x in values if 'hostError' in x or x['result']['outcome']=='failure']
   return json.dumps(dict(result=values,ok=ok,warnings=[],errors=errors))
  r.execute=execute;return r
 def test_default_is_recognized_frozen(self):
  r=self.runner();self.assertEqual(r.manifest['meta']['snapshot_id'],'aeonic-temporal-wtc-cts-v1-snapshot-0.1');self.assertEqual(hashlib.sha256(driver.DEFAULT.read_bytes()).hexdigest(),driver.FROZEN_MANIFEST_SHA256)
 def test_check_only_does_not_execute_or_qualify(self):
  o=self.runner().run(True);self.assertFalse(o['protocol_execution']);self.assertFalse(o['complete_passing_execution']);self.assertFalse(o['frozen_artifact_execution']);self.assertFalse(o['stable_conformance_claim'])
 def test_replay_is_only_frozen_protocol_evidence(self):
  o=self.replay(self.runner()).run();self.assertTrue(o['complete_passing_execution']);self.assertTrue(o['frozen_artifact_execution']);self.assertEqual((o['executions'],o['operations'],o['assertions']),(146,152,456));self.assertFalse(o['stable_conformance_claim']);self.assertFalse(o['semantic_execution']);self.assertFalse(o['provider_execution_verified'])
 def test_each_complete_capability_partition(self):
  for name,count in [('resolution',85),('materialization',20),('export',60)]:
   o=self.replay(self.runner(capability_set=name)).run();self.assertTrue(o['complete_passing_execution']);self.assertEqual(o['selected_programs'],count);self.assertEqual(o['capabilities'],[name]);self.assertFalse(o['stable_conformance_claim'])
 def test_invalid_capability_fails(self):
  for name in ['', 'unknown', None]:
   with self.assertRaises(ValueError):self.runner(capability_set=name)
 def test_reencoded_manifest_refuses(self):
  root=self.clone_lane();p=root/driver.DEFAULT.name;p.write_text(json.dumps(json.loads(p.read_text()),sort_keys=True))
  with self.assertRaisesRegex(ValueError,'immutable WTC manifest'):self.runner(manifest=p)
 def test_modified_frozen_manifest_refuses(self):
  root=self.clone_lane();p=root/driver.DEFAULT.name;m=json.loads(p.read_text());m['meta']['resource_limits']['nodes']+=1;p.write_text(json.dumps(m))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_unknown_frozen_identity_refuses(self):
  root=self.clone_lane();p=root/driver.DEFAULT.name;m=json.loads(p.read_text());m['meta']['snapshot_id']='aeonic-temporal-wtc-cts-v1-snapshot-9.9';p.write_text(json.dumps(m))
  with self.assertRaises(ValueError):self.runner(manifest=p)
 def test_altered_isolated_suites_refuse(self):
  for name in ['resolution','chains','resources']:
   root=self.clone_lane();p=root/'snapshots/0.1/suites'/str(name+'.json');p.write_bytes(p.read_bytes()+b' ')
   with self.assertRaisesRegex(ValueError,'hash mismatch'):self.runner(manifest=root/driver.DEFAULT.name)
 def test_altered_authority_and_transport_refuse(self):
  for name in ['authority.json','cts-binding.schema.json']:
   root=self.clone_lane();p=root/'snapshots/0.1'/name;p.write_bytes(p.read_bytes()+b' ')
   with self.assertRaisesRegex(ValueError,'hash mismatch'):self.runner(manifest=root/driver.DEFAULT.name)
 def test_frozen_runs_without_mutable_lane(self):
  root=self.clone_lane();shutil.rmtree(root/'suites');(root/driver.NEXT.name).unlink();o=self.runner(manifest=root/driver.DEFAULT.name).run(True);self.assertEqual(o['status'],'artifacts-validated')
 def test_next_additions_do_not_change_frozen(self):
  root=self.clone_lane();p=root/'suites/resolution.json';x=json.loads(p.read_text());a=copy.deepcopy(x['tests'][0]);a['id']='next-only-added-positive';x['tests'].append(a);p.write_text(json.dumps(x));m=json.loads((root/driver.NEXT.name).read_text());next(s for s in m['suites'] if s['id']=='resolution')['content_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();(root/driver.NEXT.name).write_text(json.dumps(m))
  self.assertEqual(driver.Runner(self.args(manifest=root/driver.NEXT.name)).run(True)['selected_programs'],147);self.assertEqual(self.runner(manifest=root/driver.DEFAULT.name).run(True)['selected_programs'],146)
 def test_mutating_validated_frozen_inventory_refuses(self):
  for mode in ['empty','filtered','expected']:
   r=self.runner()
   if mode=='empty':r.tests=[];r.ids=()
   elif mode=='filtered':r.tests=r.tests[:1];r.ids=tuple(t['id'] for t in r.tests)
   else:r.tests[0]['expected'][0]['result']['work']['authority']='99'
   with self.assertRaisesRegex(ValueError,'inventory'):r.run()
 def test_wrong_result_native_and_trace_fail(self):
  for field in ['result','native','trace']:
   def mutate(values):
    if field=='result':values[0].get('result',{}).get('work',{}).update(authority='999')
    elif field=='native':values[0]['native']['receipt']='new'
    else:values[0]['trace'].append('projectInstant')
   o=self.replay(self.runner(),mutate).run();self.assertFalse(o['complete_passing_execution']);self.assertFalse(o['frozen_artifact_execution']);self.assertFalse(o['stable_conformance_claim'])
 def test_incomplete_program_responses_fail(self):
  r=self.replay(self.runner(),lambda values:values.pop());self.assertFalse(r.run()['complete_passing_execution'])
 def test_failed_adapter_launch_is_not_execution(self):
  o=self.runner(sut='/no/such/wtc-snapshot-provider').run();self.assertEqual(o['executions'],0);self.assertFalse(o['protocol_execution']);self.assertFalse(o['complete_passing_execution'])
 def test_checker_hash_precedes_import(self):
  root=self.copy_runner_root();(root/'runners/wtc_snapshot_0_1.py').write_text('not valid python [')
  p=subprocess.run([sys.executable,str(root/'runners/run_aeonic_temporal_wtc.py'),'--specs-root',str(SPECS),'--check'],text=True,capture_output=True)
  self.assertEqual(p.returncode,2,p.stderr);self.assertIn('Immutable WTC checker changed',json.loads(p.stdout)['failure'])
 def test_manifest_replacement_during_loading_cannot_change_trusted_facts(self):
  import builtins
  from unittest.mock import patch
  root=self.clone_lane();manifest=root/driver.DEFAULT.name;compiled=[]
  def checkpoint(source,filename,mode):
   compiled.append(hashlib.sha256(source).hexdigest());m=json.loads(manifest.read_text());m['meta']['specification_revision']='0'*40;manifest.write_text(json.dumps(m,indent=2)+'\n');return builtins.compile(source,filename,mode)
  with patch.object(driver,'compile',side_effect=checkpoint,create=True):
   with self.assertRaisesRegex(ValueError,'manifest changed during validation'):self.runner(manifest=manifest)
  self.assertEqual(compiled,[driver.FROZEN_CHECKER_SHA256])
 def test_checker_replacement_does_not_execute_reacquired_source(self):
  import builtins
  from unittest.mock import patch
  root=self.copy_runner_root();checker=root/'runners/wtc_snapshot_0_1.py';compiled=[]
  def checkpoint(source,filename,mode):
   compiled.append(hashlib.sha256(source).hexdigest());checker.write_text('invalid replacement [');return builtins.compile(source,filename,mode)
  with patch.object(driver,'ROOT',root),patch.object(driver,'compile',side_effect=checkpoint,create=True):
   with self.assertRaisesRegex(ValueError,'hash mismatch'):self.runner(manifest=root/'cts/aeonic-temporal-wtc/v1'/driver.DEFAULT.name)
  self.assertEqual(compiled,[driver.FROZEN_CHECKER_SHA256])
 def test_verified_checker_loading_does_not_use_sourcefile_cache(self):
  from unittest.mock import patch
  from importlib.machinery import SourceFileLoader
  with patch.object(SourceFileLoader,'exec_module',side_effect=AssertionError('Unverified loader/cache path')):self.assertEqual(self.runner().run(True)['status'],'artifacts-validated')
 def test_post_run_manifest_integrity_checked(self):
  root=self.clone_lane();p=root/driver.DEFAULT.name;r=self.runner(manifest=p);r=self.replay(r);execute=r.execute
  def changed(e):
   output=execute(e);p.write_bytes(p.read_bytes()+b' ');return output
  r.execute=changed;o=r.run();self.assertFalse(o['complete_passing_execution']);self.assertTrue(any(x['id']=='integrity' for x in o['failures']))
 def test_reused_runner_counts_independent(self):
  r=self.replay(self.runner());self.assertEqual(r.run(),r.run())
 def test_cli_default_and_explicit_next(self):
  for flags,expected in [([], 'aeonic-temporal-wtc-v1-snapshot-0.1'),(['--next'],'aeonic-temporal-wtc-v1-next')]:
   p=subprocess.run([sys.executable,str(ROOT/'runners/run_aeonic_temporal_wtc.py'),'--specs-root',str(SPECS),'--check',*flags],text=True,capture_output=True);self.assertEqual(p.returncode,0,p.stdout+p.stderr);self.assertEqual(json.loads(p.stdout)['target'],expected)
 def test_cli_rejects_ambiguous_target(self):
  p=subprocess.run([sys.executable,str(ROOT/'runners/run_aeonic_temporal_wtc.py'),'--specs-root',str(SPECS),'--check','--next','--manifest',str(driver.DEFAULT)],capture_output=True);self.assertEqual(p.returncode,2)
 def test_real_replay_subprocess_never_qualifies(self):
  with tempfile.TemporaryDirectory() as directory:
   p=Path(directory);r=self.runner();(p/'answers.json').write_text(json.dumps({t['id']:t['expected'] for t in r.tests}));(p/'replay.py').write_text("import sys,json\ne=json.load(sys.stdin);v=json.load(open(sys.argv[1]))[e['case_id']]\nerrors=[dict(code='host_configuration_error' if 'hostError' in x else x['result']['reason'],path=None,span=None,phase=None) for x in v if 'hostError' in x or x['result']['outcome']=='failure']\nprint(json.dumps(dict(result=v,ok=not errors,warnings=[],errors=errors)))\n")
   r.args.sut=shlex.join([sys.executable,str(p/'replay.py'),str(p/'answers.json')]);o=r.run();self.assertTrue(o['complete_passing_execution'],o['failures']);self.assertFalse(o['stable_conformance_claim']);self.assertFalse(o['semantic_execution']);self.assertFalse(o['provider_execution_verified'])
 def test_generator_does_not_write_frozen(self):
  import generate_temporal_wtc as g
  temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup);root=Path(temporary.name)/'repo';(root/'runners').mkdir(parents=True);shutil.copytree(BASE,root/'cts/aeonic-temporal-wtc/v1')
  for name in ['run_aeonic_temporal_wtc.py','wtc_binding_checks.py','run_aeonic_arithmetic.py','run_aeonic_rational_arithmetic.py']:shutil.copy2(ROOT/'runners'/name,root/'runners'/name)
  before={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and ('snapshots/0.1' in str(p) or p.name==driver.DEFAULT.name)}
  prior_root,prior_base,argv=g.ROOT,g.BASE,sys.argv
  try:g.ROOT=root;g.BASE=root/'cts/aeonic-temporal-wtc/v1';sys.argv=['generator','--specs-root',str(SPECS)];g.main()
  finally:g.ROOT=prior_root;g.BASE=prior_base;sys.argv=argv
  after={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and ('snapshots/0.1' in str(p) or p.name==driver.DEFAULT.name)};self.assertEqual(before,after)

if __name__=='__main__':unittest.main()
