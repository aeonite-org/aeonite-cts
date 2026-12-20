"""Capture evidence assertions independent of future mutable suite/helper bytes."""
import hashlib,json,os,re,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'cts/aeonic-temporal-wtc/v1'
EVIDENCE=ROOT/'docs/conformance/wtc-snapshot-0.1'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Evidence(unittest.TestCase):
 def record(self):return json.loads((EVIDENCE/'verification.json').read_text())
 def test_complete_report_inventory_and_exact_hashes(self):
  v=self.record();expected={r+'-'+c+'-'+t+'.json' for r in ['javascript','python39','python314'] for c in ['all','resolution','materialization','export'] for t in ['snapshot-0.1','next-0.2']};self.assertEqual(set(v['reports']),expected)
  counts={'all':(146,152,456),'resolution':(85,85,255),'materialization':(20,20,60),'export':(60,60,180)}
  for name,entry in v['reports'].items():
   self.assertEqual(digest(EVIDENCE/name),entry['sha256']);x=json.loads((EVIDENCE/name).read_text());self.assertEqual((x['selected_programs'],x['operations'],x['assertions']),counts[entry['capability_set']]);self.assertEqual(x['status'],'passed');self.assertTrue(x['complete_passing_execution']);self.assertEqual(x['failures'],[])
   for field in ['stable_conformance_claim','semantic_execution','provider_execution_verified']:self.assertIs(x[field],False)
   self.assertEqual(x['capabilities'],['export','materialization','resolution'] if entry['capability_set']=='all' else [entry['capability_set']])
   self.assertEqual(x['manifest_sha256'],v['frozen_manifest_sha256'] if entry['target']=='snapshot-0.1' else v['archived_next_manifest_sha256'])
   if entry['target']=='snapshot-0.1':self.assertIs(x['frozen_artifact_execution'],True)
 def test_frozen_and_archived_next_identities(self):
  v=self.record();self.assertEqual(digest(BASE/'aeonic-temporal-wtc-cts.v1.snapshot-0.1.json'),v['frozen_manifest_sha256']);self.assertEqual(digest(BASE/'snapshots/0.1/mutable-manifest-at-capture.json'),v['archived_next_manifest_sha256']);self.assertEqual(digest(BASE/'snapshots/0.1/authority.json'),v['authority']['sha256']);self.assertEqual(v['authority']['kind'],'synthetic-test-fixture');self.assertIs(v['automatic_stable_claim'],False)
  archive=json.loads((BASE/'snapshots/0.1/mutable-manifest-at-capture.json').read_text());frozen=json.loads((BASE/'aeonic-temporal-wtc-cts.v1.snapshot-0.1.json').read_text());self.assertFalse(archive['meta']['conformance']['stable']);self.assertEqual(archive['meta']['snapshot_id'],'aeonic-temporal-wtc-cts-v1-snapshot-0.2');self.assertEqual({s['id']:s['content_sha256'] for s in archive['suites']},{s['id']:s['content_sha256'] for s in frozen['suites']})
 def test_reviewed_source_identity_and_provenance(self):
  v=self.record();source=v['implementation'];self.assertEqual(source['tree'],source['reviewed_tree']);self.assertEqual(source['commit'],'a69c21b57b42c5ae86e28a1115a63035b5b1d1a5');self.assertEqual(source['reviewed_head'],'19c58ba090fe99b9d087442118dfa287373e0807');self.assertTrue(source['independent_review'].startswith('https://github.com/AltoPelago/aeonic/'));self.assertGreater(len(source['files_sha256']),10)
  for sha in source['files_sha256'].values():self.assertRegex(sha,r'^[0-9a-f]{64}$')
  provider=os.environ.get('AEONIC_WTC_PROVIDER_ROOT')
  if provider:
   p=Path(provider);self.assertEqual(subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip(),source['commit'])
   for name,sha in source['files_sha256'].items():self.assertEqual(digest(p/name),sha,name)
 def test_archived_evidence_does_not_read_live_next_files(self):
  # Every historical next report is checked only against the archived immutable
  # manifest hash; live mutable metadata/helper hashes are intentionally excluded.
  v=self.record();a=json.loads((BASE/'snapshots/0.1/mutable-manifest-at-capture.json').read_text());self.assertEqual(a['meta']['specification_revision'],v['specification_revision']);self.assertEqual(a['meta']['resource_limits'],json.loads((BASE/'aeonic-temporal-wtc-cts.v1.snapshot-0.1.json').read_text())['meta']['resource_limits'])
if __name__=='__main__':unittest.main()
