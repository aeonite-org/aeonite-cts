#!/usr/bin/env python3
"""Generate only mutable materialization fixtures from exact forms, never SUT captures."""
import argparse
import calendar
import copy
import datetime as dt
import json
from pathlib import Path
import subprocess
from temporal_known_offset_materialization_checks import PROFILE,CAPABILITIES,LIMITS,expected_positive,decode_request
from run_aeonic_temporal_known_offset_materialization import ROOT,LANE,NEXT_TARGET,HELPERS
from generate_temporal_known_offset import write,sha,diagnostic

TARGET=ROOT/'cts'/LANE/'v1'

none={'clamping':'none-declared','approximation':'none-declared'}
def authored(v,**kw): return {'temporal':{'category':'knownOffsetDateTime','value':v},**kw}
def request(v,g='day',c='minute'):return {'operation':'materialize','input':{'value':v,'context':{'profile':PROFILE},'policy':{'dateGranularity':g,'clockForm':c}}}
def derived(pieces,off='+01:00',original='+01:00',date='day',clock='minute',history=None):return {'temporal':{'category':'knownOffsetDateTimeSet','offset':off,'pieces':pieces},'originDateGranularity':date,'originClockForm':clock,'history':copy.deepcopy(history or none),'originalOffset':original}
def interval(start,end,inc=True,exc=False):return {'kind':'interval','start':start,'end':end,'includeStart':inc,'includeEnd':exc}
def point(at):return {'kind':'point','at':at}
def iso(d):return f'{d.year:04}-{d.month:02}-{d.day:02}'
def form(y,m,d,g,c,frac='',off='+01:00',h=9,minute=30,second=0):
    dates=[dt.date(y,m,d)] if g=='day' else [dt.date(y,m,i) for i in range(1,calendar.monthrange(y,m)[1]+1)] if g=='month' else [dt.date(y,1,1)+dt.timedelta(days=i) for i in range(366 if calendar.isleap(y) else 365)]
    fraction=frac.rstrip('0')
    clock=f'{h:02}'+(f':{minute:02}' if c!='hour' else '')+(f':{second:02}'+('.'+fraction if fraction else '') if c=='second' else '')
    date=f'{y:04}-' if g=='year' else f'{y:04}-{m:02}' if g=='month' else f'{y:04}-{m:02}-{d:02}'
    pieces=[]
    for day in dates:
        lo=iso(day)+f'T{h:02}:{minute if c!="hour" else 0:02}:{second if c=="second" else 0:02}'+('.'+fraction if c=='second' and fraction else '')
        if c=='second': pieces.append(point(lo));continue
        base=dt.datetime.combine(day,dt.time(h,minute if c=='minute' else 0))
        try:
            end=base+dt.timedelta(seconds=60 if c=='minute' else 3600)
            hi=iso(end.date())+'T'+end.strftime('%H:%M:%S')
        except OverflowError:hi={'boundary':'endOfDomain'}
        pieces.append(interval(lo,hi))
    return date+'T'+clock+off,pieces


def generate(specs):
    limits=LIMITS
    positives=[];negatives=[]
    def addpos(id,req,literal,pieces,bundle,overrides=None):
        pcount=len(pieces)
        result={'outcome':'value','value':bundle,'literal':literal,'metadata':{'evaluation':'exact-for-policy','clamping':'not-applied','effectivePolicy':{'profile':PROFILE,**req['input']['policy']}}}
        result['metadata']['effectivePolicy'].pop('destinationOffset',None)
        rec={'id':id,'request':req,'expected':{'literal':literal,'semanticPieces':pcount,'firstPiece':pieces[0],'lastPiece':pieces[-1],'originDateGranularity':bundle['originDateGranularity'],'originClockForm':bundle['originClockForm'],'history':bundle['history'],'originalOffset':bundle['originalOffset'],'offset':bundle['temporal']['offset'],'work':2*pcount,'intermediateCandidates':pcount,'literalCharacters':len(literal),'resultBytes':len(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode())}}
        if pcount==1:rec['expectedResult']=result
        if overrides:rec['trustedLimitOverrides']=overrides
        positives.append(rec);return rec,result
    for g in ['year','month','day']:
        for c in ['hour','minute','second']:
            literal,pieces=form(2024,2,29,g,c,frac='125' if c=='second' else '')
            source=literal if c!='hour' else literal[:-6]+':'+literal[-6:]
            req=request(authored(source),g,c)
            addpos('all-selectors-'+g+'-'+c,req,literal,pieces,derived(pieces,date=g,clock=c))
    # Gregorian widths and domain boundary cases.
    for y,m in [(2023,2),(2024,4),(2024,3)]:
        literal,pieces=form(y,m,1,'month','minute')
        addpos(f'month-width-{len(pieces)}',request(authored(literal),'month'),literal,pieces,derived(pieces,date='month'))
    for id,source,literal,off,frac in [('fraction-padding','2024-03-01T09:30:00.1000+01:00','2024-03-01T09:30:00.1+01:00','+01:00','1'),('zero-fraction','2024-03-01T09:30:00.000+00:00','2024-03-01T09:30:00+00:00','+00:00','')]:
        _,pieces=form(2024,3,1,'day','second',frac,off)
        addpos(id,request(authored(source),c='second'),literal,pieces,derived(pieces,off,off,clock='second'))
    for id,y,m,d,h,mi,off in [('lower-local-domain',1,1,1,0,0,'+23:59'),('upper-local-domain',9999,12,31,23,59,'-23:59'),('zero-Z',2024,3,1,9,30,'Z')]:
        literal,pieces=form(y,m,d,'day','minute',off=off,h=h,minute=mi)
        addpos(id,request(authored(literal)),literal,pieces,derived(pieces,off,off))
    literal,pieces=form(2024,3,1,'day','minute',off='+02:00')
    hist={'clamping':'clamping-declared','approximation':'approximation-declared'}
    b=derived(pieces,'+02:00','Z',date='year',clock='second',history=hist)
    metadata_case,_=addpos('derived-history-and-frame',request(copy.deepcopy(b)),literal,pieces,b)
    unknown_original=derived(pieces,'+02:00','undeclared',date='undeclared',clock='undeclared')
    addpos('undeclared-derived-origins',request(copy.deepcopy(unknown_original)),literal,pieces,unknown_original)
    literal,pieces=form(2024,3,1,'day','minute')
    basic=request(authored(literal));base_result=addpos('exact-work-boundary',copy.deepcopy(basic),literal,pieces,derived(pieces),{'maxWork':2,'maxIntermediatePieces':1,'maxOutputPieces':1})[1]
    base_literal=literal
    nbytes=len(json.dumps(base_result,ensure_ascii=False,separators=(',',':')).encode())
    addpos('exact-literal-boundary',copy.deepcopy(basic),literal,pieces,derived(pieces),{'maxOutputCharacters':len(literal)})
    addpos('exact-envelope-boundary',copy.deepcopy(basic),literal,pieces,derived(pieces),{'maxResultBytes':nbytes})
    def neg(id,req,reason,stage,path=None,overrides=None,raw=False):
        rec={'id':id,'requestText' if raw else 'request':req,'expectedDiagnostic':{'outcome':'diagnostic','reason':reason,'context':{'stage':stage,'path':path}}}
        if overrides is not None:rec['trustedLimitOverrides']=overrides
        negatives.append(rec)
    def altered(change):
        r=copy.deepcopy(basic);change(r);return r
    neg('missing-selector-before-profile',altered(lambda r:(r['input']['policy'].pop('dateGranularity'),r['input']['context'].update(profile='unavailable'))),'invalid_policy',3,'/input/policy/dateGranularity')
    neg('missing-policy',altered(lambda r:r['input'].pop('policy')),'invalid_policy',3,'/input/policy')
    neg('missing-effective-profile',altered(lambda r:r['input'].pop('context')),'invalid_policy',3,'/input/policy/profile')
    neg('malformed-overridden-context-profile',altered(lambda r:(r['input']['context'].update(profile=None),r['input']['policy'].update(profile=PROFILE))),'invalid_policy',3,'/input/context/profile')
    neg('context-closure-before-missing-policy',altered(lambda r:(r['input']['context'].update(clockForm='minute'),r['input'].pop('policy'))),'invalid_policy',3,'/input/context/clockForm')
    neg('missing-policy-before-profile-payload',altered(lambda r:(r['input']['context'].update(profile=None),r['input'].pop('policy'))),'invalid_policy',3,'/input/policy')
    neg('bad-selector-before-unavailable-profile',altered(lambda r:(r['input']['policy'].update(clockForm='milliseconds'),r['input']['context'].update(profile='unavailable'))),'invalid_policy',3,'/input/policy/clockForm')
    neg('unavailable-selected-profile',altered(lambda r:r['input']['context'].update(profile='unavailable')),'unsupported_profile',3,'/input/context/profile')
    neg('no-destination-setting',altered(lambda r:r['input']['policy'].update(destinationOffset='Z')),'invalid_policy',3,'/input/policy/destinationOffset')
    neg('no-logical-resource-override',altered(lambda r:r['input']['policy'].update(resourceLimits={})),'invalid_policy',3,'/input/policy/resourceLimits')
    neg('unsupported-operation-before-arity',{'operation':'convert','input':{}},'unsupported_operation',2,'/operation')
    neg('missing-value',{'operation':'materialize','input':{}},'invalid_operand',2,'/input/value')
    neg('escaped-unknown-key',altered(lambda r:r.update({'bad/name~':True})),'invalid_operand',2,'/bad~1name~0')
    neg('unicode-scalar-key-order',altered(lambda r:r.update({'\U0001f600':True,'\ufffd':True})),'invalid_operand',2,'/\ufffd')
    for id,s in [('unknown-offset','2024-03-01T09:30-00:00'),('missing-offset','2024-03-01T09:30'),('date-less','09:30Z'),('second-60','2024-03-01T09:30:60Z'),('zone-context','2024-03-01T09:30Z&Europe/Paris')]:
        neg('deferred-'+id,request(authored(s)),'unsupported_domain',5,'/input/value/temporal/category',{'maxInputPieces':0})
    neg('deferred-timescale',request(authored('2024-03-01T09:30Z',timescale='TAI')),'unsupported_domain',5,'/input/value/temporal/category',{'maxInputPieces':0})
    neg('malformed-timescale-before-domain',request(authored('2024-03-01T09:30-00:00',timescale='')),'invalid_operand',4,'/input/value/timescale')
    neg('authored-original-offset-forbidden',request(authored('2024-03-01T09:30Z',originalOffset='Z')),'invalid_operand',4,'/input/value/originalOffset')
    neg('noncanonical-derived-fraction',request(derived([point('2024-03-01T09:30:00.1000')])),'invalid_operand',4,'/input/value/temporal/pieces/0/at')
    neg('derived-second-60-malformed',request(derived([point('2024-03-01T09:30:60')],off='-00:00')),'invalid_operand',4,'/input/value/temporal/pieces/0/at')
    neg('empty-before-capacity',request(derived([])),'invalid_operand',4,'/input/value/temporal/pieces',{'maxInputPieces':0})
    neg('array-capacity-before-contents',request(derived([None,None])),'resource_limit',4,'/input/value/temporal/pieces',{'maxInputPieces':1})
    neg('included-domain-end-marker',request(derived([interval('9999-12-31T23:59:00',{'boundary':'endOfDomain'},exc=True)])),'invalid_operand',4,'/input/value/temporal/pieces/0/includeEnd')
    neg('zero-width-interval',request(derived([interval('2024-03-01T09:30:00','2024-03-01T09:30:00',exc=True)])),'invalid_operand',4,'/input/value/temporal/pieces/0/end')
    neg('mergeable-neighbors',request(derived([interval('2024-03-01T09:30:00','2024-03-01T09:30:30'),interval('2024-03-01T09:30:30','2024-03-01T09:31:00')])),'invalid_operand',4,'/input/value/temporal/pieces/1/start')
    neg('fraction-capacity-before-canonicality',request(derived([point('2024-03-01T09:30:00.1000')])),'resource_limit',4,'/input/value/temporal/pieces/0/at',{'maxFractionDigits':3})
    neg('authored-zero-fraction-counts',request(authored('2024-03-01T09:30:00.000Z'),c='second'),'resource_limit',4,'/input/value/temporal/value',{'maxFractionDigits':2})
    partial=request(derived([interval('2024-03-01T09:30:00','2024-03-01T09:30:30')]))
    neg('partial-minute',copy.deepcopy(partial),'unrepresentable_result',7)
    neg('excluded-lower',request(derived([interval('2024-03-01T09:30:00','2024-03-01T09:31:00',inc=False)])),'unrepresentable_result',7)
    neg('positive-width-not-second',request(derived([interval('2024-03-01T09:30:00','2024-03-01T09:31:00')]),c='second'),'unrepresentable_result',7)
    neg('missing-boundary-point-not-filled',request(derived([interval('2024-03-01T09:30:00','2024-03-01T09:30:30'),interval('2024-03-01T09:30:30','2024-03-01T09:31:00',inc=False)])),'unrepresentable_result',7)
    neg('budgets-before-mismatch',copy.deepcopy(partial),'resource_limit',6,overrides={'maxWork':1,'maxIntermediatePieces':0,'maxOutputPieces':0})
    neg('candidate-budget-before-mismatch',copy.deepcopy(partial),'resource_limit',6,overrides={'maxWork':2,'maxIntermediatePieces':0,'maxOutputPieces':0})
    neg('mismatch-before-output',copy.deepcopy(partial),'unrepresentable_result',7,overrides={'maxOutputPieces':0,'maxOutputCharacters':0,'maxResultBytes':0})
    neg('output-pieces',copy.deepcopy(basic),'resource_limit',7,overrides={'maxOutputPieces':0,'maxOutputCharacters':0,'maxResultBytes':0})
    neg('literal-character-boundary',copy.deepcopy(basic),'resource_limit',7,overrides={'maxOutputCharacters':len(base_literal)-1})
    neg('envelope-byte-boundary',copy.deepcopy(basic),'resource_limit',7,overrides={'maxResultBytes':nbytes-1})
    compact=json.dumps(basic,ensure_ascii=False,separators=(',',':'))
    neg('raw-request-byte-limit',compact+' ','resource_limit',1,overrides={'maxRequestBytes':len(compact.encode())},raw=True)
    neg('raw-duplicate-key',compact.replace('"operation":"materialize"','"operation":"materialize","operation":"materialize"'),'invalid_operand',2,raw=True)
    neg('raw-depth-limit',compact,'resource_limit',1,overrides={'maxRequestDepth':3},raw=True)
    # Explicit override of an unavailable but well-formed context is a valid selection.
    r=copy.deepcopy(basic);r['input']['context']['profile']='unavailable';r['input']['policy']['profile']=PROFILE
    addpos('effective-profile-override',r,base_literal,base_result['value']['temporal']['pieces'],copy.deepcopy(base_result['value']))

    suites={k:[] for k in ('01-complete-forms','02-metadata-frames','03-operands','04-policy-precedence','05-resources-transport','06-returned-value-chains')}
    def pos(identity,logical,suite='01-complete-forms',overrides=None,raw=False):
        expected=expected_positive(logical,dict(LIMITS,**(overrides or {})))
        case=dict(id=identity,requires=['materialization'],fixture=dict(request=logical),expected=expected)
        if raw:case['fixture']=dict(requestText=json.dumps(logical,ensure_ascii=False,separators=(',',':')))
        if overrides is not None:case['policy']=dict(resourceLimits=overrides)
        suites[suite].append(case);return case
    def negative(identity,logical,expected,suite='03-operands',overrides=None,raw=False):
        decoded=logical
        if raw:
            try:decoded=decode_request(logical)
            except (ValueError,RecursionError):decoded=None
        req=['materialization'] if expected['context']['stage']!=1 and isinstance(decoded,dict) and decoded.get('operation')=='materialize' else []
        case=dict(id=identity,requires=req,fixture={'requestText' if raw else 'request':logical},expected=expected)
        if overrides is not None:case['policy']=dict(resourceLimits=overrides)
        suites[suite].append(case);return case
    for c in positives:
        suite='02-metadata-frames' if any(x in c['id'] for x in ('history','origins','zero-Z','zero-fraction')) else '05-resources-transport' if 'boundary' in c['id'] else '01-complete-forms'
        rec=pos(c['id'],c['request'],suite,c.get('trustedLimitOverrides'))
        if 'expectedResult' in c:assert rec['expected']==c['expectedResult']
    for c in negatives:
        expected=c['expectedDiagnostic'];stage=expected['context']['stage']
        suite='05-resources-transport' if stage in (1,6,7) or c.get('trustedLimitOverrides') else '04-policy-precedence' if stage in (2,3) else '03-operands'
        negative(c['id'],c.get('request',c.get('requestText')),expected,suite,c.get('trustedLimitOverrides'),'requestText' in c)
    # Independent full results, not the roadmap's positive summaries, own every array element.
    for ds,dg in [('2024-','year'),('2024-03','month'),('2024-03-01','day')]:
        for ts,cf in [('09','hour'),('09:','hour'),('09:30','minute'),('09:30:00','second'),('09:30:00.1000','second')]:
            for frame in ('Z','+00:00','+23:59','-23:59'):
                pos('form-'+ds+'-'+ts+'-'+frame,request(authored(ds+'T'+ts+frame),dg,cf))
    for dg in ('year','month','day'):
        for cf in ('hour','minute','second'):
            literal,parts=form(2024,2,29,dg,cf,'125' if cf=='second' else '',off='Z')
            b=derived(parts,'Z','+01:00',date='undeclared',clock='undeclared')
            pos('derived-complete-'+dg+'-'+cf,request(b,dg,cf),'02-metadata-frames')
            pos('raw-positive-'+dg+'-'+cf,request(authored(literal),dg,cf),raw=True)
    for dc in ('year','month','day','undeclared'):
        for cc in ('hour','minute','second','undeclared'):
            pos('descriptive-origins-'+dc+'-'+cc,request(authored('2024-03-01T09:30Z',originDateGranularity=dc,originClockForm=cc)),'02-metadata-frames')
    for cl in ('none-declared','clamping-declared'):
        for ap in ('none-declared','approximation-declared'):
            pos('sticky-history-'+cl+'-'+ap,request(authored('2024-03-01T09:30Z',history=dict(clamping=cl,approximation=ap))),'02-metadata-frames')
    # Reuse all suitable predecessor nominal/canonical negative inputs, not its operations/profile.
    predecessor=ROOT/'cts/aeonic-temporal-known-offset/v1/suites/03-operands.json'
    for c in json.loads(predecessor.read_text())['tests']:
        logical=c.get('fixture',{}).get('request');e=c.get('expected',{})
        if not isinstance(logical,dict) or logical.get('operation')!='convert' or e.get('outcome')!='diagnostic' or e['context']['stage'] not in (4,5):continue
        if not (e['context']['path'] or '').startswith('/input/value'):continue
        overrides=c.get('policy',{}).get('resourceLimits')
        negative('inherited-'+c['id'],request(copy.deepcopy(logical['input']['value'])),copy.deepcopy(e),overrides=overrides)
    resources='05-resources-transport'
    basic=request(authored('2024-03-01T09:30Z'));image=expected_positive(basic)
    def depth(x):
        if isinstance(x,dict):return 1+max((depth(v) for v in x.values()),default=0)
        if isinstance(x,list):return 1+max((depth(v) for v in x),default=0)
        return 0
    boundaries={
        'maxRequestBytes':(len(json.dumps(basic,separators=(',',':'),ensure_ascii=False).encode()),1,None),
        'maxRequestDepth':(depth(basic),1,None),
        'maxTemporalCharacters':(len(basic['input']['value']['temporal']['value']),4,'/input/value/temporal/value'),
        'maxInputPieces':(1,4,'/input/value/temporal'),
        'maxIntermediatePieces':(1,6,None),'maxOutputPieces':(1,7,None),'maxWork':(2,6,None),
        'maxOutputCharacters':(len(image['literal']),7,None),
        'maxResultBytes':(len(json.dumps(image,separators=(',',':'),ensure_ascii=False).encode()),7,None)}
    for key,(n,stage,path) in boundaries.items():
        pos('guard-exact-'+key,basic,resources,{key:n})
        negative('guard-below-'+key,basic,diagnostic('resource_limit',stage,path),resources,{key:n-1})
    precise=request(authored('2024-03-01T09:30:00.125Z'),c='second')
    pos('guard-exact-maxFractionDigits',precise,resources,dict(maxFractionDigits=3))
    negative('guard-below-maxFractionDigits',precise,diagnostic('resource_limit',4,'/input/value/temporal/value'),resources,dict(maxFractionDigits=2))
    pos('raised-precision',request(authored('2024-03-01T09:30:00.'+'0'*300+'1Z'),c='second'),resources,dict(maxFractionDigits=301))
    deep='['*1500+'0'+']'*1500
    negative('deep-raw-before-decoder',deep,diagnostic('resource_limit',1),resources,dict(maxRequestDepth=32),True)
    for text in ('{} {}','{"operation":"materialize",','[] true'):
        negative('strict-standalone-'+str(len(suites[resources])),text,diagnostic('invalid_operand',2),resources,raw=True)
    opaque=request(dict(temporal=dict(category='string',payload=None)))
    raw=json.dumps(opaque,separators=(',',':')).replace('"payload":null','"payload":[-0,1e1000000,1e-1000000]')
    n=len(raw.encode())
    negative('opaque-numeric-spelling-exact-bytes',raw,diagnostic('unsupported_domain',5,'/input/value/temporal/category'),resources,dict(maxRequestBytes=n),True)
    negative('opaque-numeric-spelling-one-byte-below',raw,diagnostic('resource_limit',1),resources,dict(maxRequestBytes=n-1),True)
    dup=json.dumps(opaque,separators=(',',':')).replace('"payload":null','"payload":{"x":1,"x":2}')
    negative('opaque-duplicate-key',dup,diagnostic('invalid_operand',2),resources,raw=True)
    for first,second in [('zeta','alpha'),('alpha','zeta')]:
        r=copy.deepcopy(basic);r['input']['policy'][first]=0;r['input']['policy'][second]=0
        negative('policy-unknown-order-'+first,r,diagnostic('invalid_policy',3,'/input/policy/alpha'),'04-policy-precedence')
    # Actual-returned-value chains; no conversion/arithmetic provider is required.
    for dg,cf in sorted({(d,c) for d in ('year','month','day') for c in ('hour','minute','second')}):
        literal,_=form(2024,2,29,dg,cf,frac='125' if cf=='second' else '',off='+00:00')
        r=request(authored(literal,originDateGranularity='undeclared',originClockForm='undeclared',history=dict(clamping='clamping-declared',approximation='approximation-declared')),dg,cf)
        a=expected_positive(r);b=copy.deepcopy(r);b['input']['value']=copy.deepcopy(a['value'])
        image=expected_positive(b)
        suites['06-returned-value-chains'].append(dict(id='returned-idempotence-'+dg+'-'+cf,kind='chain',requires=['materialization'],steps=[dict(request=r,expected=a),dict(request=b,expected=image)],links=[dict(fromStep=0,toStep=1,input='value')]))
    r=request(authored('2024-03-01T09:30Z',history=dict(clamping='clamping-declared',approximation='approximation-declared')))
    image=expected_positive(r);b=copy.deepcopy(r);b['input']['value']=copy.deepcopy(image['value']);b['input']['policy']['clockForm']='second'
    suites['06-returned-value-chains'].append(dict(id='returned-incompatible-selector',kind='chain',requires=['materialization'],steps=[dict(request=r,expected=image),dict(request=b,expected=diagnostic('unrepresentable_result',7))],links=[dict(fromStep=0,toStep=1,input='value')]))
    schema=json.loads((specs/'resources/aeonic-operations/v1/known-offset-materialization-contract.schema.json').read_text())
    binding=json.loads((ROOT/'cts/aeonic-temporal-known-offset/v1/binding.schema.json').read_text())
    binding['$id']='urn:'+LANE+':cts-binding:v1:working';binding['properties']['lane']['const']=LANE
    binding['properties']['policy']['properties']['resourceLimits']['properties']=schema['$defs']['resourceLimits']['properties']
    write(TARGET/'binding.schema.json',binding)
    manifest=dict(meta=dict(version='0.2.0-dev.0',lane=LANE,profile=PROFILE,capabilities={k:dict(id=v[0],operations=list(v[1])) for k,v in CAPABILITIES.items()},sut_protocol='cts.protocol.v1',conformance=dict(surface='working-next',stable=False),description='Mutable next 0.2 exact known-offset materialization; no stable claim.',snapshot_id=NEXT_TARGET,
        specification_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=specs,text=True).strip(),specification_source='sources/aes/v1/aeonic-temporal-known-offset-materialization-v1.aeon',specification_schema='resources/aeonic-operations/v1/known-offset-materialization-contract.schema.json',binding_schema='binding.schema.json',helpers={p:sha(ROOT/p) for p in HELPERS},resource_limits=LIMITS),suites=[])
    meta=manifest['meta'];meta['specification_source_sha256']=sha(specs/meta['specification_source']);meta['specification_schema_sha256']=sha(specs/meta['specification_schema']);meta['binding_schema_sha256']=sha(TARGET/'binding.schema.json')
    for key,tests in suites.items():
        path=TARGET/'suites'/(key+'.json');write(path,dict(id=key,tests=tests));manifest['suites'].append(dict(id=key,file='suites/'+key+'.json',content_sha256=sha(path)))
    write(TARGET/(LANE+'-cts.v1.next.json'),manifest)
    (TARGET/'.gitattributes').write_text('*.json -text\nsuites/*.json -text\nsnapshots/** -text\n')
    print('Generated',sum(map(len,suites.values())),'mutable cases')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--specs-root',type=Path,required=True)
    generate(p.parse_args().specs_root)
