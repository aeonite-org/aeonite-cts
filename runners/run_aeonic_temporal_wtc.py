#!/usr/bin/env python3
"""Mutable portable Sun-dial binding CTS. Artifact/protocol checks are not stable conformance."""
import argparse
import copy
from datetime import date
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from run_aeonic_arithmetic import decode, digest, equal, require
from run_aeonic_rational_arithmetic import Runner as BoundedTransport

ROOT=Path(__file__).resolve().parents[1]
LANE='aeonic-temporal-wtc'
BINDING='aeonic.operations.temporal.wtc.v1'
PROFILE='aeon.wtc.zone-resolution.v1'
CAPS={'resolution':'resolve','materialization':'materializeGap','export':'export'}
CAP_IDS={k:'Aeonic.Operations.Temporal.WTC.'+v for k,v in [('resolution','Resolution'),('materialization','GapMaterialization'),('export','Export')]}
# Minimum complete working coverage; valid next-only additions remain allowed.
REQUIRED=frozenset(('admission-bad-datatype', 'admission-deep', 'admission-duplicate', 'admission-extra-policy', 'admission-json-number', 'admission-surrogate', 'admission-trailing', 'admission-unknown-operation', 'admission-unknown-root', 'admission-wrong-binding', 'admission-wrong-profile', 'alias-preserved', 'boundary-assessmentBytes-exact', 'boundary-assessmentBytes-one-less', 'boundary-authorityResponseBytes-exact', 'boundary-authorityResponseBytes-one-less', 'boundary-authorityResponseBytesTotal-exact', 'boundary-authorityResponseBytesTotal-one-less', 'boundary-authorityWork-exact', 'boundary-authorityWork-one-less', 'boundary-candidatesPerQuery-exact', 'boundary-candidatesPerQuery-one-less', 'boundary-candidatesTotal-exact', 'boundary-candidatesTotal-one-less', 'boundary-depth-exact', 'boundary-depth-one-less', 'boundary-logicalRequestBytes-exact', 'boundary-logicalRequestBytes-one-less', 'boundary-nodes-exact', 'boundary-nodes-one-less', 'boundary-rawInputBytes-exact', 'boundary-rawInputBytes-one-less', 'boundary-rawOutputBytes-exact', 'boundary-rawOutputBytes-one-less', 'boundary-resultBytes-exact', 'boundary-resultBytes-one-less', 'boundary-textBytes-exact', 'boundary-textBytes-one-less', 'boundary-verificationInputBytes-exact', 'boundary-verificationInputBytes-one-less', 'boundary-verificationInputBytesTotal-exact', 'boundary-verificationInputBytesTotal-one-less', 'boundary-verificationResponseBytes-exact', 'boundary-verificationResponseBytes-one-less', 'boundary-verificationResponseBytesTotal-exact', 'boundary-verificationResponseBytesTotal-one-less', 'boundary-verificationWork-exact', 'boundary-verificationWork-one-less', 'cache-still-charged', 'chain-boundary-export', 'chain-changed-context', 'chain-compatible-context', 'chain-null-export', 'chain-resolution-export', 'conditional-projection-budget', 'context-mismatch', 'exception', 'export-null', 'export-offset', 'export-preserve', 'export-provenance', 'export-resolved', 'export-zone', 'fraction-canonical-exact', 'fraction-nonzero-loss-refused', 'gap-next', 'gap-null', 'gap-preserveClaim', 'gap-previous', 'gap-previous-nanosecond', 'gap-reject', 'gap-two-unit-guard', 'gp-context-retains-intrinsic', 'historical-second-offset', 'host-config-negative', 'host-config-null', 'host-config-over-capacity', 'host-config-unknown', 'limit-authority-response', 'limit-authority-zero', 'limit-authorityResponseBytesTotal', 'limit-candidate-total', 'limit-candidate-zero', 'limit-depth-zero', 'limit-logical-zero', 'limit-nodes-zero', 'limit-raw-output-zero', 'limit-raw-zero', 'limit-result-zero', 'limit-text-zero', 'limit-verificationInputBytesTotal', 'limit-verificationResponseBytesTotal', 'loss-refusal-offset', 'loss-refusal-provenance', 'loss-refusal-zone', 'malformed', 'native-accessor', 'native-cross-realm', 'native-cycle', 'native-scalarSubclass', 'native-shared-DAG-12', 'native-shared-DAG-8', 'native-shared-DAG-small', 'native-sparseArray', 'no-trust', 'noncanonical-assessment-before-trust', 'normal-is-not-gap', 'null-without-receipt', 'omitted-is-not-gap', 'overlap-earlier', 'overlap-later', 'overlap-offset-matches', 'overlap-reject', 'profile-reject-precision', 'profile-reject-second', 'projection-only-year-overflow', 'reassessment-does-not-authorize-null', 'reassessment-explicitly-allowed', 'reassessment-provider-unavailable', 'resolution-conflict-preserve', 'resolution-conflict-reference', 'resolution-conflict-reject', 'resolution-conflict-temporal', 'resolution-gap', 'resolution-normal', 'resolution-overlap', 'resolution-z-projection', 'seconds-suffix-refused', 'stop-cancel', 'stop-cancel-after', 'stop-deadline', 'stop-tie', 'threshold-logicalRequestBytes-1', 'threshold-logicalRequestBytes0', 'threshold-rawInputBytes-1', 'threshold-rawInputBytes0', 'unresolved-authority', 'unresolved-context', 'unresolved-coverage', 'unresolved-zone', 'verifier-refuses', 'verify-assessment-only', 'verify-pair-one', 'verify-pair-success', 'verify-size-input', 'verify-size-response'))
GROUPS={'resolution','materialization','export','admission','resources','trust-controls','chains'}
HELPERS=['runners/run_aeonic_temporal_wtc.py','runners/run_aeonic_arithmetic.py','runners/run_aeonic_rational_arithmetic.py']
DEFAULT=ROOT/'cts'/LANE/'v1'/f'{LANE}-cts.v1.next.json'

def logical_bytes(value):
    # Portable records have no JSON numeric scalars; permit only schema scalars.
    def valid(x):
        if type(x) is dict:return all(type(k) is str and valid(k) and valid(v) for k,v in x.items())
        if type(x) is list:return all(valid(v) for v in x)
        if type(x) is str:return not any(0xD800<=ord(c)<=0xDFFF for c in x)
        return x is None or type(x) is bool
    require(valid(value),'Nonportable scalar in logical record')
    return len(json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'))

def coordinate(text):
    text=text.removesuffix('Z') if hasattr(text,'removesuffix') else text[:-1] if text.endswith('Z') else text
    d,t=text.split('T');y,m,day=map(int,d.split('-'));h,mi,sec=t.split(':')
    return (date(y,m,day).toordinal()*86400+int(h)*3600+int(mi)*60+Fraction(sec))

def temporal_text(value):
    local,separator,zone=value.partition('&')
    match=re.fullmatch(r'([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?)(Z|[+-][0-9]{2}:[0-9]{2})?',local)
    require(match is not None,'Invalid full temporal target/claim')
    clock=match[1].split('T')[1].split(':');require(int(clock[0])<24 and int(clock[1])<60 and Fraction(clock[2])<60,'Invalid clock')
    coordinate(match[1]);offset=match[2]
    if offset and offset!='Z':require(int(offset[1:3])<24 and int(offset[4:])<60,'Invalid offset')
    return match[1],offset,zone if separator else None

def offset_seconds(value):
    if value=='Z':return 0
    return (-1 if value[0]=='-' else 1)*(int(value[1:3])*3600+int(value[4:])*60)

def validate_target(result):
    a=result['assessment'];t=result['target'];p=result['outputPolicy'];claim=a['claim']['text']
    require(p.get('action')!='reject','Rejected gap action cannot produce a value')
    require((t['kind']=='typedNull')==(p.get('action')=='null' or p.get('mode')=='preserve-null'),'Target kind differs from explicit null policy')
    require(a['profileStatus']=='admitted','Rejected profile cannot produce target')
    require(result['losses']==[x for x in ['authoredOffset','authoredZone','authorityProvenance'] if x in result['losses']],'Noncanonical loss ordering')
    if t['kind']=='typedNull':
        require(t['reason'] and t['reason'] not in ('none','notSet'),'Invalid null reason')
        require(p.get('action')=='null' or p.get('mode')=='preserve-null','Null not explicitly selected')
        if p.get('action')=='null':require(t['of']==p['nullType'] and t['reason']==p['reason'],'Null type/reason mismatch')
        require(t['authority']==a['authority'] and result['transformations']==['typedNull'],'Null provenance/derivation mismatch')
        return
    local,offset,zone=temporal_text(t['text'])
    require((t['datatype']=='wtc')==(zone is not None),'Target datatype/context mismatch')
    mode=p.get('mode');expected=claim
    if mode=='omit-zone':expected=claim.partition('&')[0]
    elif mode=='omit-offset':
        cl,co,cz=temporal_text(claim);expected=cl+'&'+cz
    if mode in ('preserve','omit-offset','omit-zone','omit-provenance') or p.get('action')=='preserveClaim':require(t['text']==expected,'Preserving/drop mode changed unrelated spelling')
    if mode=='resolved-wtc' and not result['transformations']:
        require(a['selected'] is not None and offset not in (None,'-00:00'),'Unresolved target produced')
        require(coordinate(local)-offset_seconds(offset)==coordinate(a['selected']['instant']),'Resolved target changed instant')
        require(zone==claim.partition('&')[2],'Resolved target changed authored zone')
    require(t['authority']==(None if mode=='omit-provenance' else a['authority']),'Outbound provenance mismatch')

def validate_assessment(a):
    require(a['selected'] is not None if a['disposition']=='selected' else a['selected'] is None,'Selection/disposition mismatch')
    m=a['zoneMapping']
    if a['profileStatus']=='admitted':
        local,offset,zone=temporal_text(a['claim']['text']);require(bool(zone),'WTC context missing')
        require((m is None)==(offset=='Z'),'Mapping applicability differs from authored anchor')
        if a['intrinsicInstant'] is not None and offset not in (None,'-00:00'):require(coordinate(local)-offset_seconds(offset)==coordinate(a['intrinsicInstant']),'Intrinsic offset arithmetic mismatch')
    if m is not None:
        n=len(m['candidates'])+int(m['omittedOutOfRange'])
        require((m['cardinality']=='unresolved' and n==0) or m['cardinality']==('zero' if n==0 else 'one' if n==1 else 'many'),'Raw cardinality mismatch')
        xs=[coordinate(v['instant']) for v in m['candidates']]
        if a['profileStatus']=='admitted':
            for v in m['candidates']:require(coordinate(v['instant'])+int(v['offsetSeconds'])==coordinate(local),'Candidate offset arithmetic mismatch')
        require(all(x<y for x,y in zip(xs,xs[1:])),'Candidate order/uniqueness')
    selected=a['selected']
    if selected:
        coordinate(selected['instant'])
        if selected['origin']=='zoneCandidate':require(m is not None and {k:selected[k] for k in ('instant','offsetSeconds')} in m['candidates'],'Selection not in raw mapping')
        else:require(selected['instant']==a['intrinsicInstant'],'Intrinsic selection mismatch')
    if a['intrinsicInstant']:coordinate(a['intrinsicInstant'])
    if a['projection']:
        p=a['projection'];local=coordinate(p['local'])
        require(selected is not None and local-int(p['offsetSeconds'])==coordinate(selected['instant']),'Projection does not preserve selected instant')
    if a['authorityAssessment'] in ('confirmed','contradicted'):require(a['authority'] is not None,'Authority evidence missing pin')
    if a['authority']:
        c=a['authority']['coverage'];require(c['from']<c['untilExclusive'],'Invalid authority coverage')
        date.fromisoformat(c['from'])
        if c['untilExclusive']!='10000-01-01':date.fromisoformat(c['untilExclusive'])

class Runner(BoundedTransport):
    def __init__(self,args):
        self.args=args;self.artifacts={};self.manifest_path=args.manifest.resolve()
        self.manifest=self.pinned(self.manifest_path,None)
        require(set(self.manifest)=={'meta','suites'},'Unknown manifest fields')
        m=self.manifest['meta'];require(set(m)=={'lane','binding','profile','target','snapshot_id','conformance','capabilities','specification_revision','source','schema','defaults','transport','authority','helpers','resource_limits'},'Unknown/missing target metadata')
        require(m['lane']==LANE and m['binding']==BINDING and m['profile']==PROFILE,'Wrong binding target')
        require(m['conformance']=={'surface':'working-next','stable':False} and m['target']==LANE+'-v1-next' and m['snapshot_id']==LANE+'-cts-v1-snapshot-0.1','Only mutable next supported')
        require(m['capabilities']=={k:{'id':CAP_IDS[k],'operation':v} for k,v in CAPS.items()},'Capability declaration mismatch')
        require(re.fullmatch('[0-9a-f]{40}',m['specification_revision']) is not None,'Exact owning revision required')
        schema=self.pin_relative(args.specs_root,m['schema']);self.pin_relative(args.specs_root,m['source'],False)
        defaults=self.pin_relative(args.specs_root,m['defaults']);require(defaults==m['resource_limits'],'Resource defaults differ')
        require(set(m['helpers'])==set(HELPERS),'Missing/extra checker helper')
        for name,sha in m['helpers'].items():self.pin_relative(ROOT,{'path':name,'sha256':sha},False)
        Draft202012Validator.check_schema(schema);self.schema=schema
        registry=Registry().with_resource(schema['$id'],Resource.from_contents(schema))
        self.validators={name:Draft202012Validator({'$ref':schema['$id']+'#/$defs/'+name},registry=registry) for name in ('request','result','assessment','providerResponse','verificationResponse','resourceLimits')}
        self.binding=self.pin_relative(self.manifest_path.parent,m['transport']);Draft202012Validator.check_schema(self.binding)
        self.transport=Draft202012Validator(self.binding,registry=registry)
        self.authority=self.pin_relative(self.manifest_path.parent,m['authority'])
        require(self.authority['kind']=='synthetic' and self.authority['profile']==PROFILE,'Not a synthetic profile authority')
        self.tests=[];groups=set();ids=set()
        for item in self.manifest['suites']:
            require(set(item)=={'id','file','content_sha256'},'Unknown/missing suite reference fields')
            group=self.pin_relative(self.manifest_path.parent,{'path':item['file'],'sha256':item['content_sha256']})
            require(group['id']==item['id'],'Suite identity mismatch')
            require(set(group)=={'id','tests'} and isinstance(group['tests'],list) and group['tests'],'Invalid/empty suite')
            require(group['id'] not in groups,'Duplicate suite');groups.add(group['id'])
            for case in group['tests']:
                require(case['id'] not in ids,'Duplicate case id');ids.add(case['id']);self.validate_case(case);self.tests.append(case)
                if group['id']=='chains' or case['id'].startswith('chain-'):require(len(case['fixture']['steps'])>=2 and any(step.get('use') for step in case['fixture']['steps'][1:]),'A chain must consume actual earlier native state')
        require(groups==GROUPS and REQUIRED<=ids,'Required capability/chain/guard coverage missing')
        self.validate_policy_coverage()
        self.ids=tuple(t['id'] for t in self.tests)
        self.selected=set(CAPS) if args.capability_set=='all' else {args.capability_set}

    def pinned(self,path,sha,json_data=True):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        require(sha is None or actual==sha,'Artifact hash mismatch: '+path.name)
        self.artifacts[path]=actual
        return decode(raw.decode('utf8')) if json_data else raw

    def pin_relative(self,base,item,json_data=True):
        require(set(item)=={'path','sha256'},'Invalid pinned reference')
        require(isinstance(item['path'],str) and bool(item['path']),'Invalid artifact path')
        require(isinstance(item['sha256'],str) and re.fullmatch('[0-9a-f]{64}',item['sha256']) is not None,'Invalid artifact digest')
        base=Path(base).resolve();p=(base/item['path']).resolve();require(base in p.parents,'Artifact escapes owning root')
        return self.pinned(p,item['sha256'],json_data)

    def validate_result(self,value):
        self.validators['result'].validate(value)
        if value['outcome']!='failure':
            validate_assessment(value['assessment'])
            if value['outcome']=='value':validate_target(value)
        else:require(logical_bytes(value)<=4096,'Failure reserve exceeded')
        for x in value['work'].values():require(int(x)<=2147483647,'Unbounded counter')

    def validate_case(self,t):
        require(set(t)=={'id','requires','fixture','policy','expected'},'Unknown/missing case field')
        require(isinstance(t['id'],str) and t['id'] and not any(0xD800<=ord(c)<=0xDFFF for c in t['id']),'Empty case identity')
        require(isinstance(t['requires'],list) and len(set(t['requires']))==len(t['requires']) and set(t['requires'])<=set(CAPS),'Invalid capability requirement')
        self.transport.validate({'lane':LANE,'case_id':t['id'],'fixture':t['fixture'],'policy':t['policy']})
        if not t['fixture'].get('hostConfigurationTest'):self.validators['resourceLimits'].validate(t['policy'].get('resourceLimits',{}))
        else:require(not self.validators['resourceLimits'].is_valid(t['policy'].get('resourceLimits',{})), 'Host configuration control is not invalid')
        steps=t['fixture']['steps'];require(len(steps)==len(t['expected']) and len(steps)>0,'Empty/mismatched program')
        required=set()
        for i,(step,expected) in enumerate(zip(steps,t['expected'])):
            require(set(expected) in ({'result','native','trace'},{'hostError','native','trace'}),'Expected observation fields incomplete')
            if 'result' in expected:self.validate_result(expected['result'])
            self.validate_observation(expected)
            if 'result' in expected:
                limits=dict(self.manifest['meta']['resource_limits'],**t['policy'].get('resourceLimits',{}))
                require(int(expected['result']['work']['authority'])<=limits['authorityWork'] and int(expected['result']['work']['verification'])<=limits['verificationWork'],'Expected work exceeds admitted allowance')
                if expected['result']['outcome']!='failure':
                    require(logical_bytes(expected['result'])<=min(limits['resultBytes'],limits['rawOutputBytes']),'Positive envelope exceeds output allowance')
            for key,index in step.get('use',{}).items():
                require(int(index)<i,'Continuation must use an earlier actual result')
                prior=t['expected'][int(index)];field={'assessmentFrom':'assessment','materializationFrom':'materialization','receiptFrom':'receipt'}[key]
                require(prior['native'][field] in ('new','reused'),'Continuation references unavailable native state')
                require('result' in prior and prior['result']['outcome']!='failure','Failure cannot supply a continuation')
            try:r=copy.deepcopy(step['request']) if 'request' in step else decode(step['requestText'])
            except (ValueError,RecursionError):
                require(expected['result']['outcome']=='failure','Raw positive is not standalone JSON');continue
            if isinstance(r,dict) and step.get('nativeRecipe') in (None,'crossRealmLosses'):required|={k for k,v in CAPS.items() if r.get('operation')==v}
            if 'result' in expected and expected['result']['outcome']!='failure':
                r=self.fill(r,step.get('use',{}),t['expected'][:i]);self.validators['request'].validate(r)
                if 'requestText' in step:require(len(step['requestText'].encode('utf8'))<=limits['rawInputBytes'],'Positive raw request exceeds transport allowance')
                if 'assessment' in r['input']:require(logical_bytes(r['input']['assessment'])<=limits['assessmentBytes'],'Positive consumed assessment exceeds allowance')
                consumed=r['input'].get('assessment',r['input'].get('materialization',{}).get('assessment'))
                if consumed is not None and not step.get('allowReassess',False):require(equal(consumed,expected['result']['assessment']),'Unpermitted assessment replacement')
                claim=r['input'].get('claim')
                if claim:require(expected['result']['assessment']['claim']==claim,'Authored claim echo mismatch')
                require(logical_bytes(r)<=dict(self.manifest['meta']['resource_limits'],**t['policy'].get('resourceLimits',{}))['logicalRequestBytes'],'Positive request exceeds byte allowance')
        require(required==set(t['requires']),'Misclassified capability requirement')

    @staticmethod
    def fill(request,use,prior):
        for key,index in use.items():
            result=prior[int(index)]['result']
            if key=='assessmentFrom':request['input']['assessment']=copy.deepcopy(result['assessment'])
            elif key=='materializationFrom':request['input']['materialization']={k:copy.deepcopy(result[k]) for k in ['assessment','target','outputPolicy','transformations','losses']};request['input']['materialization']['record']='materialization.v1'
            # receiptFrom links opaque native authorization state, never copies JSON as trust.
        return request

    @staticmethod
    def validate_observation(x):
        require(set(x['native'])=={'assessment','materialization','receipt'},'Unknown/missing native-state field')
        if 'hostError' in x:
            require(x['hostError']=='configuration' and set(x['native'].values())=={'none'} and x['trace']==[], 'Invalid host-error observation')
            return
        require(set(x['native'])=={'assessment','materialization','receipt'} and all(v in ('new','reused','none') for v in x['native'].values()),'Invalid native-state observation')
        require(isinstance(x['trace'],list) and all(v in ('mapLocal','projectInstant','gapBounds','verifyAssessment','verifyReceipt') for v in x['trace']),'Invalid logical query trace')
        result=x['result'];native=x['native']
        if result['outcome']!='failure':
            require(native['assessment'] in ('new','reused'),'Success lacks corresponding native assessment')
            if result['outcome']=='assessment':require(native['materialization']=='none' and native['receipt']=='none','Assessment cannot mint materialization/receipt')
            elif result['target']['kind']=='typedNull':require(native['receipt'] in ('new','reused'),'Null success lacks trusted receipt')
            else:require(native['receipt']=='none','Temporal value cannot supply null receipt')
            if native['materialization']=='new':require(result['outcome']=='value' and 'action' in result['outputPolicy'],'Only explicit gap action produces new materialization')
        work=x['result']['work'];require(int(work['authority'])==sum(v in ('mapLocal','projectInstant','gapBounds') for v in x['trace']),'Authority attempt count differs from trace')
        require(int(work['verification'])==sum(v in ('verifyAssessment','verifyReceipt') for v in x['trace']),'Verification count differs from trace')
        if x['result']['outcome']=='failure':require(set(x['native'].values())=={'none'},'Failure creates trusted state')

    def validate_policy_coverage(self):
        conflicts=set();overlaps=set();gaps=set();exports=set()
        for t in self.tests:
            for step,expected in zip(t['fixture']['steps'],t['expected']):
                try:r=step['request'] if 'request' in step else decode(step['requestText'])
                except (ValueError,RecursionError):continue
                result=expected.get('result',{});a=result.get('assessment',{})
                if not isinstance(r,dict):continue
                if r.get('operation')=='resolve' and a.get('authorityAssessment')=='contradicted' and a.get('offsetAgreement')=='nonmatching':conflicts.add(a['effectivePolicies']['conflictAuthority'])
                m=a.get('zoneMapping')
                if r.get('operation')=='resolve' and m and m['cardinality']=='many' and a.get('offsetAgreement') in ('absent','unknown'):overlaps.add(a['effectivePolicies']['disambiguation'])
                if r.get('operation')=='materializeGap' and (result.get('outcome')=='value' or result.get('reason')=='zone_gap'):gaps.add(r['outputPolicy']['action'])
                if r.get('operation')=='export' and result.get('outcome')=='value':exports.add(r['outputPolicy']['mode'])
        require(conflicts=={'reject','preserve','temporal','reference'},'Incomplete conflict policy branches')
        require(overlaps=={'preserve','earlier','later','reject'},'Incomplete overlap policy branches')
        require(gaps=={'preserveClaim','reject','null','previousValid','nextValid'},'Incomplete gap actions')
        require(exports=={'preserve','resolved-wtc','omit-offset','omit-zone','omit-provenance','preserve-null'},'Incomplete successful export modes')

    def run(self,check_only=False):
        counts=dict(attempts=0,executions=0,assertions=0,operations=0);failures=[]
        require(tuple(t['id'] for t in self.tests)==self.ids,'Selected inventory changed after validation')
        chosen=[t for t in self.tests if set(t['requires'])<=self.selected]
        for t in chosen:
            if check_only:continue
            counts['attempts']+=1
            try:
                policy=copy.deepcopy(t['policy']);policy['capabilities']=sorted(self.selected)
                if not t['fixture'].get('hostConfigurationTest'):policy['resourceLimits']=dict(self.manifest['meta']['resource_limits'],**policy.get('resourceLimits',{}))
                envelope={'lane':LANE,'case_id':t['id'],'fixture':t['fixture'],'policy':policy}
                raw=self.execute(envelope);counts['executions']+=1;out=decode(raw)
                require(isinstance(out,dict) and out.get('warnings')==[],'Invalid protocol warnings')
                actual=out.get('result');require(isinstance(actual,list) and len(actual)==len(t['expected']),'Incomplete program results')
                for i,item in enumerate(actual):
                    require(set(item) in ({'result','native','trace'},{'hostError','native','trace'}),'Unexpected result observation fields')
                    if 'result' in item:self.validate_result(item['result'])
                    self.validate_observation(item)
                    require(equal(item,t['expected'][i]),'Result, native state or trace mismatch at step '+str(i))
                    counts['operations']+=1;counts['assertions']+=3
                ok=all('result' in x and x['result']['outcome']!='failure' for x in actual)
                require(type(out.get('ok')) is bool and out['ok']==ok,'Protocol ok mismatch')
                errors=[dict(code='host_configuration_error' if 'hostError' in x else x['result']['reason'],path=None,span=None,phase=None) for x in actual if 'hostError' in x or x['result']['outcome']=='failure']
                require(equal(out.get('errors'),errors),'Protocol errors mismatch')
            except Exception as error:failures.append(dict(id=t['id'],failure=str(error)[:600]))
        for path,sha in self.artifacts.items():
            if not path.is_file() or digest(path)!=sha:failures.append(dict(id='integrity',failure=path.name+' changed'))
        complete=not check_only and not failures and counts['executions']==len(chosen) and counts['operations']==sum(len(t['expected']) for t in chosen)
        return dict(status='failed' if failures else 'artifacts-validated' if check_only else 'passed',target=self.manifest['meta']['target'],manifest_sha256=self.artifacts[self.manifest_path],capabilities=sorted(self.selected),selected_programs=len(chosen),excluded_programs=len(self.tests)-len(chosen),**counts,failures=failures,protocol_execution=counts['executions']>0,complete_passing_execution=complete,stable_conformance_claim=False,semantic_execution=False,provider_execution_verified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--specs-root',type=Path,required=True);p.add_argument('--manifest',type=Path,default=DEFAULT);p.add_argument('--capability-set',choices=['all']+list(CAPS),default='all');p.add_argument('--check',action='store_true');p.add_argument('--sut');p.add_argument('--cwd',type=Path,default=Path.cwd());p.add_argument('--timeout',type=float,default=20)
    a=p.parse_args()
    try:
        require(a.check or bool(a.sut),'--sut required for execution');require(0<a.timeout<float('inf'),'Positive finite timeout required')
        report=Runner(a).run(a.check);print(json.dumps(report,indent=2));return int(bool(report['failures']))
    except Exception as e:print(json.dumps({'status':'harness-error','failure':str(e)[:600],'stable_conformance_claim':False}));return 2
if __name__=='__main__':sys.exit(main())
