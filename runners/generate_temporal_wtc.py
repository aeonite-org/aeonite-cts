#!/usr/bin/env python3
"""Author-reviewed synthetic vectors; not a resolver and not used by the execution runner."""
import argparse,copy,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LANE='aeonic-temporal-wtc';BASE=ROOT/'cts'/LANE/'v1'
P='aeon.wtc.zone-resolution.v1';B='aeonic.operations.temporal.wtc.v1'
CAPS={'resolution':('Resolution','resolve'),'materialization':('GapMaterialization','materializeGap'),'export':('Export','export')}
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def pin(base,p):return {'path':p,'sha256':hashlib.sha256((base/p).read_bytes()).hexdigest()}
def main():
 a=argparse.ArgumentParser();a.add_argument('--specs-root',type=Path,required=True);args=a.parse_args();s=args.specs_root.resolve()
 authority={'kind':'synthetic','profile':P,'provider':'cts:synthetic-wtc','release':'1','coverage':{'from':'0001-01-01','untilExclusive':'10000-01-01'},'zones':{'Test/Constant':{'initialOffsetSeconds':'3600','transitions':[]},'Test/Seconds':{'initialOffsetSeconds':'36','transitions':[]},'Etc/UTC':{'initialOffsetSeconds':'0','transitions':[]},'Test/Shift':{'initialOffsetSeconds':'3600','transitions':[{'instant':'2024-03-31T01:00:00Z','offsetSeconds':'7200'},{'instant':'2024-10-27T01:00:00Z','offsetSeconds':'3600'}]},'Test/Alias':{'link':'Test/Shift'}}}
 write(BASE/'fixtures/authority.json',authority)
 ap={'provider':authority['provider'],'release':'1','sha256':pin(BASE,'fixtures/authority.json')['sha256'],'coverage':authority['coverage']}
 def assessment(text='2024-01-01T10:00:00&Test/Constant',instant='2024-01-01T09:00:00Z',offset='3600',**kw):
  c={'instant':instant,'offsetSeconds':offset};r={'clockInterpretation':'directUTC','record':'assessment.v1','claim':{'datatype':'wtc','text':text},'profile':P,'profileStatus':'admitted','authorityAssessment':'confirmed','authority':copy.deepcopy(ap),'canonicalZone':None,'zoneMapping':{'cardinality':'one','candidates':[c],'omittedOutOfRange':'0'},'offsetAgreement':'absent','disposition':'selected','intrinsicInstant':None,'selected':dict(c,origin='zoneCandidate'),'projection':None,'effectivePolicies':{'conflictAuthority':'reject','disambiguation':'preserve','gapPolicy':'preserveClaim'},'intrinsicDisposition':'absent','diagnostics':[]};r.update(kw);return r
 normal=assessment();gap=assessment('2024-03-31T02:30:00&Test/Shift',disposition='preserved',selected=None,zoneMapping={'cardinality':'zero','candidates':[],'omittedOutOfRange':'0'})
 overlap=assessment('2024-10-27T02:30:00-00:00&Test/Shift',disposition='preserved',selected=None,offsetAgreement='unknown',zoneMapping={'cardinality':'many','candidates':[{'instant':'2024-10-27T00:30:00Z','offsetSeconds':'7200'},{'instant':'2024-10-27T01:30:00Z','offsetSeconds':'3600'}],'omittedOutOfRange':'0'})
 def req(op,inp,**kw):return dict(binding=B,profile=P,operation=op,input=inp,**kw)
 def resolve(a,**kw):return req('resolve',{'claim':a['claim']},**kw)
 def work(trace,cache=False):return {'authority':str(sum(x in ('mapLocal','projectInstant','gapBounds') for x in trace)),'verification':str(sum(x in ('verifyAssessment','verifyReceipt') for x in trace)),'providerCallbacks':str(0 if cache else sum(x in ('mapLocal','projectInstant','gapBounds') for x in trace)),'verifierCallbacks':str(0 if cache else sum(x in ('verifyAssessment','verifyReceipt') for x in trace))}
 def observed(result,trace=(),state=None,cache=False):
  result=copy.deepcopy(result);result['work']=work(trace,cache)
  return dict(result=result,native=state or {'assessment':'none','materialization':'none','receipt':'none'},trace=list(trace))
 def assessed(a,trace=('mapLocal',),cache=False):return observed({'outcome':'assessment','assessment':a},trace,dict(assessment='new',materialization='none',receipt='none'),cache)
 def failure(reason,stage,location,trace=()):return observed(dict(outcome='failure',reason=reason,stage=stage,location=location),trace)
 def target(a,text=None,datatype='wtc',authority=True):return dict(kind='temporal',datatype=datatype,text=text if text is not None else a['claim']['text'],authority=copy.deepcopy(a['authority']) if authority else None)
 def value(a,t,policy,trace=(),trans=(),losses=(),receipt='none'):
  return observed(dict(outcome='value',assessment=a,target=t,outputPolicy=policy,transformations=list(trans),losses=list(losses)),trace,dict(assessment='reused',materialization='new',receipt=receipt))
 groups={k:[] for k in ['resolution','materialization','export','admission','resources','trust-controls','chains']}
 def case(group,id,request,expected,policy=None,**settings):
  step=dict(request=request,**settings);caps=[] if settings.get('nativeRecipe') not in (None,'crossRealmLosses') else [k for k,(_,op) in CAPS.items() if request.get('operation')==op]
  x=dict(id=id,requires=caps,fixture={'steps':[step]},policy=policy or {},expected=[expected]);groups[group].append(x);return x
 case('resolution','resolution-normal',resolve(normal),assessed(normal))
 case('resolution','resolution-overlap',resolve(overlap),assessed(overlap))
 case('resolution','resolution-gap',resolve(gap),assessed(gap))
 for mode,idx in [('earlier',0),('later',1)]:
  x=copy.deepcopy(overlap);x['effectivePolicies']['disambiguation']=mode;x['selected']=dict(x['zoneMapping']['candidates'][idx],origin='zoneCandidate');x['disposition']='selected';case('resolution','overlap-'+mode,resolve(x,policies={'disambiguation':mode}),assessed(x))
 x=copy.deepcopy(overlap);x['effectivePolicies']['disambiguation']='reject';x['disposition']='rejected';case('resolution','overlap-reject',resolve(x,policies={'disambiguation':'reject'}),assessed(x))
 matched=copy.deepcopy(overlap);matched['claim']['text']=matched['claim']['text'].replace('-00:00','+02:00');matched.update(disposition='selected',selected=dict(matched['zoneMapping']['candidates'][0],origin='zoneCandidate'),offsetAgreement='matching',intrinsicInstant='2024-10-27T00:30:00Z',intrinsicDisposition='retained');case('resolution','overlap-offset-matches',resolve(matched),assessed(matched))
 for mode in ['reject','preserve','temporal','reference']:
  x=assessment('2024-01-01T10:00:00+00:00&Test/Constant',authorityAssessment='contradicted',offsetAgreement='nonmatching',intrinsicInstant='2024-01-01T10:00:00Z',intrinsicDisposition='retained');x['effectivePolicies']['conflictAuthority']=mode
  trace=['mapLocal']
  if mode=='temporal':x.update(selected={'instant':'2024-01-01T10:00:00Z','offsetSeconds':'0','origin':'intrinsic'},projection={'local':'2024-01-01T11:00:00','offsetSeconds':'3600','zone':'Test/Constant'});trace+=['projectInstant']
  elif mode in ('reject','preserve'):x.update(disposition='rejected' if mode=='reject' else 'preserved',selected=None);x['diagnostics']=[dict(reason='offset_zone_conflict',scope='selection')] if mode=='reject' else []
  else:x['intrinsicDisposition']='disregardedByReference'
  case('resolution','resolution-conflict-'+mode,resolve(x,policies={'conflictAuthority':mode}),assessed(x,trace))
 z=assessment('2024-01-01T10:00:00Z&Test/Constant',zoneMapping=None,offsetAgreement='notApplicable',intrinsicInstant='2024-01-01T10:00:00Z',intrinsicDisposition='retained',selected={'instant':'2024-01-01T10:00:00Z','offsetSeconds':'0','origin':'intrinsic'},projection={'local':'2024-01-01T11:00:00','offsetSeconds':'3600','zone':'Test/Constant'})
 case('resolution','resolution-z-projection',resolve(z),assessed(z,['projectInstant']))
 for name,reason in [('context','context_not_named_zone'),('authority','authority_unavailable'),('zone','zone_unavailable'),('coverage','authority_outside_coverage')]:
  x=copy.deepcopy(normal);x.update(authorityAssessment='unresolved',disposition='unresolved',selected=None,zoneMapping=dict(cardinality='unresolved',candidates=[],omittedOutOfRange='0'),diagnostics=[dict(reason=reason,scope='authority')]);x['authority']=None
  if name=='context':x['claim']['text']=x['claim']['text'].replace('Test/Constant','UTC')
  if name=='zone':x['claim']['text']=x['claim']['text'].replace('Test/Constant','Test/Missing')
  case('resolution','unresolved-'+name,resolve(x),assessed(x,[]),contextState=name)
 under=assessment('0001-01-01T00:30:00+01:00&Test/Constant',disposition='rejected',selected=None,intrinsicInstant=None,intrinsicDisposition='absent',offsetAgreement='matching',zoneMapping=dict(cardinality='one',candidates=[],omittedOutOfRange='1'),diagnostics=[dict(reason='target_year_out_of_range',scope='selection')]);case('resolution','omitted-is-not-gap',resolve(under),assessed(under))
 seconds=assessment('2024-01-01T00:00:36&Test/Seconds',instant='2024-01-01T00:00:00Z',offset='36');case('resolution','historical-second-offset',resolve(seconds),assessed(seconds))
 for action in ['preserveClaim','reject','null','previousValid','nextValid']:
  op={'action':action}
  if action=='null':op.update(nullType='datetime',reason='zone_gap')
  if action in ['previousValid','nextValid']:op['fractionScale']='0'
  r=req('materializeGap',{'assessment':gap},outputPolicy=op)
  if action=='reject':exp=failure('zone_gap','output','target')
  elif action=='null':exp=value(gap,dict(kind='typedNull',datatype='null',of='datetime',reason='zone_gap',authority=ap),op,trans=['typedNull'],receipt='new')
  elif action=='preserveClaim':exp=value(gap,target(gap),op)
  else:exp=value(gap,target(gap,'2024-03-31T01:59:59+01:00&Test/Shift' if action=='previousValid' else '2024-03-31T03:00:00+02:00&Test/Shift'),op,['gapBounds','mapLocal'],trans=[action])
  case('materialization',{'null':'gap-null','previousValid':'gap-previous','nextValid':'gap-next'}.get(action,'gap-'+action),r,exp,trust='recognized')
 op={'action':'previousValid','fractionScale':'9'};case('materialization','gap-previous-nanosecond',req('materializeGap',{'assessment':gap},outputPolicy=op),value(gap,target(gap,'2024-03-31T01:59:59.999999999+01:00&Test/Shift'),op,['gapBounds','mapLocal'],trans=['previousValid']),trust='recognized')
 case('materialization','normal-is-not-gap',req('materializeGap',{'assessment':normal},outputPolicy={'action':'null','nullType':'datetime','reason':'zone_gap'}),failure('confirmed_zone_gap_required','output','target'),trust='recognized')
 for mode,id in [('preserve','preserve'),('resolved-wtc','resolved'),('omit-offset','offset'),('omit-zone','zone'),('omit-provenance','provenance')]:
  policy={'mode':mode,'spelling':'canonical' if mode=='resolved-wtc' else 'preserve','fractionScale':'minimal' if mode=='resolved-wtc' else 'authored'}
  x=copy.deepcopy(matched if mode=='omit-offset' else normal)
  losses={'omit-offset':['authoredOffset'],'omit-zone':['authoredZone'],'omit-provenance':['authorityProvenance']}.get(mode,[])
  text={'resolved-wtc':'2024-01-01T10:00:00+01:00&Test/Constant','omit-offset':'2024-10-27T02:30:00&Test/Shift','omit-zone':'2024-01-01T10:00:00'}.get(mode,x['claim']['text'])
  exp=value(x,target(x,text,'datetime' if mode=='omit-zone' else 'wtc',mode!='omit-provenance'),policy,losses=losses);exp['native']['materialization']='none'
  case('export','export-'+id,req('export',{'assessment':x},outputPolicy=policy,permittedLosses=losses),exp,trust='recognized')
  if losses:case('export','loss-refusal-'+id,req('export',{'assessment':x},outputPolicy=policy),failure('loss_not_authorized','output','policy'),trust='recognized')
 np={'action':'null','nullType':'datetime','reason':'zone_gap'};nv=value(gap,dict(kind='typedNull',datatype='null',of='datetime',reason='zone_gap',authority=ap),np,trans=['typedNull'],receipt='new')
 material={k:copy.deepcopy(nv['result'][k]) for k in ['assessment','target','outputPolicy','transformations','losses']};material['record']='materialization.v1'
 ep={'mode':'preserve-null'};en=value(gap,material['target'],ep,trans=['typedNull'],receipt='reused');en['native']['materialization']='reused'
 case('export','export-null',req('export',{'materialization':material},outputPolicy=ep),en,trust='recognized')
 case('export','null-without-receipt',req('export',{'materialization':material},outputPolicy=ep),failure('materialization_authorization_required','trust','receipt'),trust='missingReceipt')
 case('export','seconds-suffix-refused',req('export',{'assessment':seconds},outputPolicy={'mode':'resolved-wtc','spelling':'canonical','fractionScale':'minimal'}),failure('target_offset_precision_loss','output','target'),trust='recognized')
 base=resolve(normal)
 for id,mutation,stage,reason,loc in [
 ('unknown-root',lambda r:r.update(typo=True),'shape','invalid_request','root'),('wrong-profile',lambda r:r.update(profile='other'),'policy','unsupported_profile','policy'),('wrong-binding',lambda r:r.update(binding='other'),'shape','unsupported_binding','root'),('unknown-operation',lambda r:r.update(operation='other'),'shape','unsupported_operation','root'),('bad-datatype',lambda r:r['input']['claim'].update(datatype='datetime'),'input','invalid_operand','claim'),('extra-policy',lambda r:r.update(policies={'unknown':True}),'policy','invalid_policy','policy')]:
  r=copy.deepcopy(base);mutation(r);case('admission','admission-'+id,r,failure(reason,stage,loc))
 for id,raw in [('duplicate','{"operation":"resolve","operation":"export"}'),('trailing','{} {}'),('surrogate','{"claim":"\\ud800"}'),('deep','['*40+'null'+']'*40)]:
  t=case('admission','admission-'+id,{},failure('resource_limit' if id=='deep' else 'invalid_request','admission','root'));t['fixture']['steps'][0]={'requestText':raw}
 for recipe in ['accessor','sparseArray','cycle','scalarSubclass']:
  case('admission','native-'+recipe,base,failure('invalid_request','admission','root'),nativeRecipe=recipe)
 for name,limit,trace,stage,loc in [('authority-zero','authorityWork',[],'query','policy'),('authority-response','authorityResponseBytes',['mapLocal'],'query','authorityResponse'),('candidate-zero','candidatesPerQuery',['mapLocal'],'query','authorityResponse'),('candidate-total','candidatesTotal',['mapLocal'],'query','authorityResponse'),('raw-zero','rawInputBytes',[],'admission','root'),('logical-zero','logicalRequestBytes',[],'admission','root'),('depth-zero','depth',[],'admission','root'),('nodes-zero','nodes',[],'admission','root'),('text-zero','textBytes',[],'admission','root'),('result-zero','resultBytes',['mapLocal'],'output','target'),('raw-output-zero','rawOutputBytes',['mapLocal'],'output','target')]:
  t=case('resources','limit-'+name,base,failure('resource_limit',stage,loc,trace),policy={'resourceLimits':{limit:0}})
  if limit=='rawInputBytes':t['fixture']['steps'][0]={'requestText':json.dumps(base,separators=(',',':'))}
 case('resources','cache-still-charged',base,assessed(normal,['mapLocal'],True),cache=True)
 case('resources','gap-two-unit-guard',req('materializeGap',{'assessment':gap},outputPolicy={'action':'nextValid','fractionScale':'0'}),failure('resource_limit','query','policy'),policy={'resourceLimits':{'authorityWork':1}},trust='recognized')
 nr=req('export',{'materialization':material},outputPolicy=ep)
 case('trust-controls','verify-pair-one',nr,failure('resource_limit','trust','policy'),policy={'resourceLimits':{'verificationWork':1}},trust='verifyBoth')
 exp=copy.deepcopy(en);exp['trace']=['verifyAssessment','verifyReceipt'];exp['result']['work']=work(exp['trace']);exp['native']['assessment']='new';exp['native']['receipt']='new'
 case('trust-controls','verify-pair-success',nr,exp,trust='verifyBoth')
 for id,limit,trace,loc in [('input','verificationInputBytes',[],'verificationInput'),('response','verificationResponseBytes',['verifyAssessment'],'verificationResponse')]:case('trust-controls','verify-size-'+id,nr,failure('resource_limit','trust',loc,trace),policy={'resourceLimits':{limit:0}},trust='verifyBoth')
 for id,trust,reason,stage,loc,trace in [('no-trust','unrecognized','assessment_context_mismatch','trust','assessment',[]),('verifier-refuses','verifyRefuses','assessment_context_mismatch','trust','assessment',['verifyAssessment']),('malformed','verifyMalformed','malformed_adapter_output','trust','verificationResponse',['verifyAssessment']),('exception','verifyThrows','callback_failure','trust','verificationResponse',['verifyAssessment'])]:case('trust-controls',id,req('export',{'assessment':normal},outputPolicy={'mode':'preserve','spelling':'preserve','fractionScale':'authored'}),failure(reason,stage,loc,trace),trust=trust)
 for id,controls,trace in [('cancel',{'cancelAt':'beforeQuery'},[]),('deadline',{'deadlineAt':'beforeQuery'},[]),('cancel-after',{'cancelAt':'afterQuery'},['mapLocal']),('tie',{'cancelAt':'beforeQuery','deadlineAt':'beforeQuery'},[])]:case('trust-controls','stop-'+id,base,failure('deadline_exceeded' if id=='deadline' else 'cancelled','query','controls',trace),controls=controls)
 for id,limits in [('unknown',{'typo':1}),('null',None),('negative',{'authorityWork':-1}),('over-capacity',{'authorityWork':2147483648})]:
  # Host-configuration errors are transport test results, not logical failure values.
  t=case('trust-controls','host-config-'+id,base,{'hostError':'configuration','native':{'assessment':'none','materialization':'none','receipt':'none'},'trace':[]},policy={'resourceLimits':limits});t['fixture']['hostConfigurationTest']=True
 for id,steps,expected,requires in [
 ('chain-resolution-export',[{'request':base},{'request':req('export',{'assessment':{}},outputPolicy={'mode':'resolved-wtc','spelling':'canonical','fractionScale':'minimal'}),'use':{'assessmentFrom':'0'}}],[assessed(normal),copy.deepcopy(groups['export'][1]['expected'][0])],['resolution','export']),
 ('chain-null-export',[{'request':req('materializeGap',{'assessment':gap},outputPolicy=np),'trust':'recognized'},{'request':req('export',{'materialization':{}},outputPolicy=ep),'use':{'materializationFrom':'0','receiptFrom':'0'}},{'request':req('export',{'materialization':{}},outputPolicy=ep),'use':{'materializationFrom':'0','receiptFrom':'0'}}],[nv,en,en],['materialization','export'])]:groups['chains'].append(dict(id=id,requires=requires,fixture={'steps':steps},policy={},expected=expected))
 # Additional guards and native representations; expected facts remain explicit.
 for limit in ['authorityResponseBytesTotal','verificationInputBytesTotal','verificationResponseBytesTotal']:
  verify=limit.startswith('verification');trace=['verifyAssessment'] if 'Response' in limit else []
  if not verify:trace=['mapLocal']
  case('resources','limit-'+limit,nr if verify else base,failure('resource_limit','trust' if verify else 'query','verificationResponse' if verify and 'Response' in limit else 'verificationInput' if verify else 'authorityResponse',trace),policy={'resourceLimits':{limit:0}},**({'trust':'verifyBoth'} if verify else {}))
 for key,n in [('rawInputBytes',len(json.dumps(base,separators=(',',':')).encode('utf8'))),('logicalRequestBytes',len(json.dumps(base,separators=(',',':')).encode('utf8')))]:
  for delta in [0,-1]:
   t=case('resources','threshold-'+key+str(delta),base,assessed(normal) if delta==0 else failure('resource_limit','admission','root'),policy={'resourceLimits':{key:n+delta}})
   if key=='rawInputBytes':t['fixture']['steps'][0]={'requestText':json.dumps(base,separators=(',',':'))}
 preserve={'mode':'preserve','spelling':'preserve','fractionScale':'authored'}
 ex=copy.deepcopy(groups['export'][0]['expected'][0]);case('admission','native-cross-realm',req('export',{'assessment':normal},outputPolicy=preserve,permittedLosses=[]),ex,trust='recognized',nativeRecipe='crossRealmLosses')
 r=resolve(normal);r['policies']={'disambiguation':1};case('admission','admission-json-number',r,failure('invalid_request','admission','root'))
 for name,original,reason in [('precision','2024-T09:30&Test/Constant','unsupported_civil_precision'),('second','2024-01-01T10:00:60&Test/Constant','unsupported_second')]:
  x=copy.deepcopy(normal);x.update(profileStatus='rejected',authorityAssessment='unresolved',authority=None,disposition='rejected',selected=None,zoneMapping=dict(cardinality='unresolved',candidates=[],omittedOutOfRange='0'),diagnostics=[dict(reason=reason,scope='claim')]);x['claim']['text']=original
  case('resolution','profile-reject-'+name,resolve(x),assessed(x,[]))
 # Force conditional projection to be guarded only after its initial mapping.
 temporal=next(t for t in groups['resolution'] if t['id']=='resolution-conflict-temporal')
 case('resources','conditional-projection-budget',temporal['fixture']['steps'][0]['request'],failure('resource_limit','query','policy',['mapLocal']),policy={'resourceLimits':{'authorityWork':1}})
 # Exact scope/metadata cannot be edited while retaining a recognized assessment.
 altered=copy.deepcopy(normal);altered['effectivePolicies']['disambiguation']='later'
 case('trust-controls','context-mismatch',req('export',{'assessment':altered},outputPolicy=preserve),failure('assessment_context_mismatch','trust','assessment'),trust='unrecognized')
 alias=assessment('2024-01-01T10:00:00&Test/Alias',canonicalZone='Test/Shift');case('resolution','alias-preserved',resolve(alias),assessed(alias))
 frac=assessment('2024-01-01T10:00:00.1000&Test/Constant',instant='2024-01-01T09:00:00.1Z')
 fp={'mode':'resolved-wtc','spelling':'canonical','fractionScale':'minimal'}
 fx=value(frac,target(frac,'2024-01-01T10:00:00.1+01:00&Test/Constant'),fp);fx['native']['materialization']='none'
 case('export','fraction-canonical-exact',req('export',{'assessment':frac},outputPolicy=fp),fx,trust='recognized')
 case('export','fraction-nonzero-loss-refused',req('export',{'assessment':frac},outputPolicy=dict(fp,fractionScale='0')),failure('target_precision_loss','output','target'),trust='recognized')
 ve=copy.deepcopy(groups['export'][0]['expected'][0]);ve['trace']=['verifyAssessment'];ve['result']['work']=work(ve['trace']);ve['native']['assessment']='new'
 case('trust-controls','verify-assessment-only',req('export',{'assessment':normal},outputPolicy=preserve),ve,trust='verifyAssessment')
 bad=copy.deepcopy(normal);bad['zoneMapping']['candidates'][0]['instant']='2024-01-01T09:00:00.0Z'
 case('admission','noncanonical-assessment-before-trust',req('export',{'assessment':bad},outputPolicy=preserve),failure('invalid_operand','input','assessment'),trust='unrecognized')
 cross=copy.deepcopy(groups['chains'][0]);cross['id']='chain-compatible-context';cross['fixture']['steps'][1]['contextState']='compatible';groups['chains'].append(cross)
 cross=copy.deepcopy(groups['chains'][0]);cross['id']='chain-changed-context';cross['fixture']['steps'][1]['contextState']='changedPin';cross['expected'][1]=failure('assessment_context_mismatch','trust','assessment');groups['chains'].append(cross)
 boundary=copy.deepcopy(next(t for t in groups['materialization'] if t['id']=='gap-previous'))
 bx=value(gap,boundary['expected'][0]['result']['target'],fp,trans=['previousValid']);bx['native']['materialization']='none'
 groups['chains'].append(dict(id='chain-boundary-export',requires=['materialization','export'],fixture={'steps':[boundary['fixture']['steps'][0],dict(request=req('export',{'materialization':{}},outputPolicy=fp),use={'materializationFrom':'0'})]},policy={},expected=[boundary['expected'][0],bx]))
 uz=copy.deepcopy(z);uz.update(authority=None,authorityAssessment='unresolved',disposition='unresolved',selected=None,projection=None,diagnostics=[dict(reason='context_not_named_zone',scope='authority')]);uz['claim']['text']=uz['claim']['text'].replace('Test/Constant','UTC')
 case('resolution','gp-context-retains-intrinsic',resolve(uz),assessed(uz,[]),contextState='context')
 edge=copy.deepcopy(z);edge.update(intrinsicInstant='9999-12-31T23:30:00Z',selected={'instant':'9999-12-31T23:30:00Z','offsetSeconds':'0','origin':'intrinsic'},projection=None,diagnostics=[dict(reason='target_year_out_of_range',scope='projection')]);edge['claim']['text']='9999-12-31T23:30:00Z&Test/Constant'
 case('resolution','projection-only-year-overflow',resolve(edge),assessed(edge,['projectInstant']))
 # Exact/one-less oracles for every admitted resource dimension. Native setup
 # is outside measurement; all counters below measure the public invocation.
 def size(x):return len(json.dumps(x,ensure_ascii=False,separators=(',',':')).encode('utf8'))
 def shape_metrics(x):
  if isinstance(x,dict):
   m=[shape_metrics(v) for v in x.values()];return (1+sum(v[0] for v in m),1+max((v[1] for v in m),default=0),sum(len(k.encode('utf8')) for k in x)+sum(v[2] for v in m))
  if isinstance(x,list):
   m=[shape_metrics(v) for v in x];return (1+sum(v[0] for v in m),1+max((v[1] for v in m),default=0),sum(v[2] for v in m))
  return (1,0,len(x.encode('utf8')) if isinstance(x,str) else 0)
 def bound(name,n,r,yes,no,settings=None,policy=None):
  for delta,label in [(0,'exact'),(-1,'one-less')]:
   caps=dict(policy or {});caps[name]=n+delta
   t=case('resources','boundary-'+name+'-'+label,copy.deepcopy(r),copy.deepcopy(yes if delta==0 else no),policy={'resourceLimits':caps},**(settings or {}))
   if name=='rawInputBytes':t['fixture']['steps'][0]={'requestText':json.dumps(r,ensure_ascii=False,separators=(',',':'))}
 exreq=req('export',{'assessment':normal},outputPolicy=preserve)
 exvalue=copy.deepcopy(next(t for t in groups['export'] if t['id']=='export-preserve')['expected'][0])
 rn=copy.deepcopy(next(t for t in groups['resolution'] if t['id']=='resolution-normal')['expected'][0])
 bound('rawInputBytes',size(base),base,rn,failure('resource_limit','admission','root'))
 bound('logicalRequestBytes',size(base),base,rn,failure('resource_limit','admission','root'))
 nodes,depth,texts=shape_metrics(exreq)
 for name,n in [('nodes',nodes),('depth',depth),('textBytes',texts)]:bound(name,n,exreq,exvalue,failure('resource_limit','admission','root'),{'trust':'recognized'})
 bound('assessmentBytes',size(normal),exreq,exvalue,failure('resource_limit','eligibility','assessment'),{'trust':'recognized'})
 orq=resolve(overlap);ory=assessed(overlap)
 for name in ['candidatesPerQuery','candidatesTotal']:bound(name,2,orq,ory,failure('resource_limit','query','authorityResponse',['mapLocal']),policy={'candidatesPerQuery':4,'candidatesTotal':4})
 mapreply={'kind':'mapping','status':'ok','mapping':normal['zoneMapping'],'omittedOffsets':[]}
 bound('authorityResponseBytes',size(mapreply),base,rn,failure('resource_limit','query','authorityResponse',['mapLocal']))
 tp=next(t for t in groups['resolution'] if t['id']=='resolution-conflict-temporal');tr=tp['fixture']['steps'][0]['request'];ty=tp['expected'][0]
 projectionreply={'kind':'projection','status':'ok','projection':ty['result']['assessment']['projection']}
 bound('authorityResponseBytesTotal',size(mapreply)+size(projectionreply),tr,ty,failure('resource_limit','query','authorityResponse',['mapLocal','projectInstant']))
 bound('authorityWork',2,tr,ty,failure('resource_limit','query','policy',['mapLocal']))
 vy=copy.deepcopy(next(t for t in groups['trust-controls'] if t['id']=='verify-pair-success')['expected'][0])
 bound('verificationWork',2,nr,vy,failure('resource_limit','trust','policy'),{'trust':'verifyBoth'})
 ai={'kind':'assessment','record':material,'evidence':''};ri={'kind':'receipt','materialization':material,'evidence':''};vr={'accepted':True,'evidence':''}
 bound('verificationInputBytes',max(size(ai),size(ri)),nr,vy,failure('resource_limit','trust','verificationInput',['verifyAssessment']),{'trust':'verifyBoth'})
 bound('verificationInputBytesTotal',size(ai)+size(ri),nr,vy,failure('resource_limit','trust','verificationInput',['verifyAssessment']),{'trust':'verifyBoth'})
 bound('verificationResponseBytes',size(vr),nr,vy,failure('resource_limit','trust','verificationResponse',['verifyAssessment']),{'trust':'verifyBoth'})
 bound('verificationResponseBytesTotal',2*size(vr),nr,vy,failure('resource_limit','trust','verificationResponse',['verifyAssessment','verifyReceipt']),{'trust':'verifyBoth'})
 for name in ['resultBytes','rawOutputBytes']:bound(name,size(rn['result']),base,rn,failure('resource_limit','output','target',['mapLocal']))
 # Two modest shared graphs at the same small allowance plus an admitted small
 # control. Rejection observations do not prove scanner complexity; native
 # provider qualification must separately measure traversal/allocations.
 for depth in [8,12]:case('resources','native-shared-DAG-'+str(depth),base,failure('resource_limit','admission','root'),policy={'resourceLimits':{'nodes':31}},nativeRecipe='sharedDAG'+str(depth))
 case('resources','native-shared-DAG-small',base,failure('invalid_request','shape','root'),policy={'resourceLimits':{'nodes':31}},nativeRecipe='sharedDAG3')
 # Explicitly permitted reassessment is a separate trusted host choice.
 fresh=copy.deepcopy(normal);fresh['authority']['coverage']={'from':'2024-01-01','untilExclusive':'2025-01-01'}
 fres=value(fresh,target(fresh),preserve,['mapLocal']);fres['native']['assessment']='new';fres['native']['materialization']='none'
 case('trust-controls','reassessment-explicitly-allowed',req('export',{'assessment':normal},outputPolicy=preserve),fres,trust='recognized',contextState='changedPin',allowReassess=True)
 case('trust-controls','reassessment-provider-unavailable',req('export',{'assessment':normal},outputPolicy=preserve),failure('assessment_context_mismatch','trust','assessment'),trust='recognized',contextState='changedPin',allowReassess=True,assessmentSourceAvailable=False)
 case('trust-controls','reassessment-does-not-authorize-null',nr,failure('materialization_authorization_required','trust','receipt',['mapLocal']),trust='recognized',contextState='changedPin',allowReassess=True)
 for group,tests in groups.items():write(BASE/('suites/'+group+'.json'),{'id':group,'tests':tests})
 schema=json.loads((s/'resources/aeonic-operations/v1/wtc-contract.schema.json').read_text());uri=schema['$id']
 def obj(props,required=None):return dict(type='object',properties=props,required=list(props) if required is None else required,additionalProperties=False)
 st={'allowReassess':{'type':'boolean'},'assessmentSourceAvailable':{'type':'boolean'},'request':{'type':'object'},'requestText':{'type':'string'},'use':obj({k:{'type':'string','pattern':'^(0|[1-9][0-9]*)$(?![\\s\\S])'} for k in ['assessmentFrom','materializationFrom','receiptFrom']},[]),'trust':{'enum':['recognized','missingReceipt','verifyBoth','verifyAssessment','unrecognized','verifyRefuses','verifyMalformed','verifyThrows']},'cache':{'type':'boolean'},'contextState':{'enum':['context','authority','zone','coverage','compatible','changedPin']},'nativeRecipe':{'enum':['accessor','sparseArray','cycle','scalarSubclass','crossRealmLosses','sharedDAG8','sharedDAG12','sharedDAG3']},'controls':obj({'cancelAt':{'enum':['beforeQuery','afterQuery','beforePublish']},'deadlineAt':{'enum':['beforeQuery','afterQuery','beforePublish']}},[])}
 step=obj(st,[]);step['oneOf']=[{'required':['request'],'not':{'required':['requestText']}},{'required':['requestText'],'not':{'required':['request']}}]
 binding=obj({'lane':{'const':LANE},'case_id':{'type':'string','minLength':1},'fixture':obj({'steps':{'type':'array','minItems':1,'items':step},'hostConfigurationTest':{'type':'boolean'}},['steps']),'policy':obj({'resourceLimits':{},'capabilities':{'type':'array','items':{'enum':list(CAPS)},'uniqueItems':True}},[])})
 binding['$schema']='https://json-schema.org/draft/2020-12/schema';write(BASE/'binding.schema.json',binding)
 meta={'lane':LANE,'binding':B,'profile':P,'target':LANE+'-v1-next','snapshot_id':LANE+'-cts-v1-snapshot-0.2','conformance':{'surface':'working-next','stable':False},'capabilities':{k:{'id':'Aeonic.Operations.Temporal.WTC.'+v[0],'operation':v[1]} for k,v in CAPS.items()},'specification_revision':subprocess.check_output(['git','-C',str(s),'rev-parse','HEAD'],text=True).strip(),'source':pin(s,'sources/aes/v1/aeonic-temporal-wtc-v1.aeon'),'schema':pin(s,'resources/aeonic-operations/v1/wtc-contract.schema.json'),'defaults':pin(s,'resources/aeonic-operations/v1/wtc-resource-defaults.json'),'transport':pin(BASE,'binding.schema.json'),'authority':pin(BASE,'fixtures/authority.json'),'helpers':{k:pin(ROOT,k)['sha256'] for k in ['runners/run_aeonic_temporal_wtc.py','runners/wtc_binding_checks.py','runners/run_aeonic_arithmetic.py','runners/run_aeonic_rational_arithmetic.py']},'resource_limits':json.loads((s/'resources/aeonic-operations/v1/wtc-resource-defaults.json').read_text())}
 write(BASE/(LANE+'-cts.v1.next.json'),dict(meta=meta,suites=[dict(id=g,file='suites/'+g+'.json',content_sha256=pin(BASE,'suites/'+g+'.json')['sha256']) for g in groups]))
 print('Generated',sum(len(v) for v in groups.values()),'programs')
if __name__=='__main__':main()
