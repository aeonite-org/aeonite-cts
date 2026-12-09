#!/usr/bin/env python3
"""Rebuild mutable arithmetic fixtures from bounded exact math, never SUT captures."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
from temporal_known_offset_arithmetic_checks import PROFILE, CAPABILITIES, LIMITS, expected_positive
from run_aeonic_temporal_known_offset_arithmetic import HELPERS, LANE, NEXT_TARGET
from generate_temporal_known_offset import authored, derived, point, interval, diagnostic, write, sha

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT/'cts'/LANE/'v1'


def request(op, a, b):
    inp = dict(value=a, amount=b) if op == 'shiftClock' else dict(left=a, right=b)
    inp['context'] = dict(profile=PROFILE)
    return dict(operation=op, input=inp)


def number(text, marker=None):
    out = dict(number=dict(category='finiteNumber', value=text))
    if marker is not None: out['history'] = marker
    return out


def exact(c, e, marker='none-declared'):
    return dict(number=dict(category='exactNumber', coefficient=c, exponent=e), history=marker)


def generate(specs):
    suites = {k:[] for k in ('01-shifts','02-differences','03-operands','04-policy-precedence','05-resources-transport','06-chains-laws')}
    def positive(identity, logical, suite='01-shifts', limits=None, raw=False):
        lim = dict(LIMITS, **(limits or {}))
        t = dict(id=identity,requires=['arithmetic'],fixture=dict(request=logical),expected=expected_positive(logical,lim))
        if raw:t['fixture']=dict(requestText=json.dumps(logical, separators=(',',':'),ensure_ascii=False))
        if limits is not None:t['policy']=dict(resourceLimits=limits)
        suites[suite].append(t); return t
    def negative(identity, logical, reason, stage, path=None, suite='03-operands', limits=None, raw=False):
        if raw:
            try: op=json.loads(logical).get('operation')
            except (ValueError,RecursionError,AttributeError):op=None
        else:op=logical.get('operation') if isinstance(logical,dict) else None
        t=dict(id=identity,requires=['arithmetic'] if stage!=1 and op in ('shiftClock','difference') else [],
            fixture={'requestText' if raw else 'request':logical},expected=diagnostic(reason,stage,path))
        if limits is not None:t['policy']=dict(resourceLimits=limits)
        suites[suite].append(t);return t
    A=authored('2024-03-01T09:00:00.125+01:00'); Z=authored('2024-03-01T08:00:00.125Z')
    for ds in ('2024-','2024-03','2024-03-01'):
        for ts in ('09','09:','09:30','09:30:00','09:30:00.1000'):
            for amount in ('0','0.2','-0.2'):
                positive('completion-'+ds+'-'+ts+'-'+amount,request('shiftClock',authored(ds+'T'+ts+'+01:00'),number(amount)))
    for frame in ('Z','+00:00','+23:59','-23:59'):
        for amount in ('0','1','-1','+0.20','-.5','1e3','-1e-3','-0e1000000'):
            positive('frame-'+frame+'-'+amount,request('shiftClock',authored('2024-03-01T23:59:59.9'+frame),number(amount)))
    for c,e in [('0','0'),('2','-1'),('-25','-2'),('1','3')]:
        positive('derived-amount-'+c+'-'+e,request('shiftClock',A,exact(c,e)))
    gap=derived([interval('2024-03-01T09:00:00','2024-03-01T10:00:00',False,False),interval('2024-03-01T10:00:00','2024-03-01T11:00:00',False,True)],frame='+01:00',original='Z')
    positive('gap-and-original-offset',request('shiftClock',gap,number('0.5')))
    for il in (False,True):
        for ih in (False,True):
            positive('flags-%s-%s'%(il,ih),request('shiftClock',derived([interval('2024-03-01T00:00:00','2024-03-02T00:00:00',il,ih)]),number('1.25')))
    long=derived([interval('2024-01-01T00:00:00','2025-01-01T00:00:00')])
    positive('long-interval-compact',request('shiftClock',long,number('1')),limits=dict(maxWork=1,maxIntermediatePieces=1,maxInputPieces=1,maxOutputPieces=1))
    upper=authored('9999-12-31T23:59Z')
    positive('upper-marker-inward',request('shiftClock',upper,number('-60')))
    positive('upper-marker-zero',request('shiftClock',upper,number('0')),limits=dict(maxWorkspaceDigits=0))
    positive('ordinary-end-to-marker',request('shiftClock',authored('9999-12-31T23:58Z'),number('60')))
    positive('lower-point-zero',request('shiftClock',authored('0001-01-01T00:00:00Z'),number('-0')))
    for tm in ('none-declared','approximation-declared'):
        for nm in ('none-declared','approximation-declared'):
            marked=authored('2024-03-01T09:00:00Z',originDateGranularity='year',originClockForm='hour',history=dict(clamping='clamping-declared',approximation=tm))
            for amount in ('0','1'):
                positive('history-'+tm+'-'+nm+'-'+amount,request('shiftClock',marked,number(amount,nm)))
            positive('difference-history-'+tm+'-'+nm,request('difference',marked,authored('2024-03-01T09:00:00Z',history=dict(clamping='none-declared',approximation=nm))),suite='02-differences')
    pairs=[('cross-offset-zero',A,Z),('positive',A,authored('2024-03-01T07:00:00Z')),
           ('fraction',authored('2024-03-01T00:00:00.125Z'),authored('2024-03-01T00:00:00Z')),
           ('full-span',authored('9999-12-31T23:59:59-23:59'),authored('0001-01-01T00:00:00+23:59')),
           ('common-outside-low',authored('0001-01-01T00:00:00+23:59'),authored('0001-01-01T00:00:00Z')),
           ('common-outside-high',authored('9999-12-31T23:59:59-23:59'),authored('9999-12-31T23:59:59Z')),
           ('derived-singleton',derived([point('2024-03-01T08:00:00.125')],frame='Z',original='+02:00'),A)]
    for name,l,r in pairs:
        positive(name,request('difference',l,r),suite='02-differences')
        positive(name+'-reverse',request('difference',r,l),suite='02-differences')
    positive('difference-no-temporal-output-capacity',request('difference',A,Z),suite='02-differences',limits=dict(maxIntermediatePieces=0,maxOutputPieces=0))
    positive('positive-raw-shift',request('shiftClock',A,number('0.125')),raw=True)
    positive('positive-raw-difference',request('difference',A,Z),suite='02-differences',raw=True)
    fraction='0'*300+'1'
    precise=authored('2024-03-01T00:00:00.'+fraction+'Z')
    positive('raised-precision-shift',request('shiftClock',precise,exact('1','-301')),limits=dict(maxFractionDigits=301))
    positive('raised-precision-difference',request('difference',precise,authored('2024-03-01T00:00:00Z')),suite='02-differences',limits=dict(maxFractionDigits=301))
    # Reuse nominal/canonical/deferred operand negatives without changing frozen assets.
    for suite in ('03-operands',):
        data=json.loads((ROOT/'cts/aeonic-temporal-known-offset/v1/snapshots/0.1/suites'/ (suite+'.json')).read_text())
        for t in data['tests']:
            if t['expected']['outcome']!='diagnostic' or t['expected']['context']['stage'] not in (4,5) or 'request' not in t['fixture']:continue
            logical=copy.deepcopy(t['fixture']['request']);op=logical.get('operation')
            if op=='convert':
                logical['operation']='shiftClock';logical['input'].pop('policy',None);logical['input']['amount']=number('0')
            elif op in ('equal','compare','relate'):logical['operation']='difference'
            else:continue
            logical['input']['context']=dict(profile=PROFILE)
            n=copy.deepcopy(t);n.update(id='inherited-'+t['id'],requires=['arithmetic'],fixture=dict(request=logical));suites['03-operands'].append(n)
    for text in ('NaN','Infinity','1/3','01','1.',' 1','1\n','0x1',''):
        negative('bad-amount-'+repr(text),request('shiftClock',A,number(text)),'invalid_operand',4,'/input/amount/number/value')
    for bundle,path in [(exact('20','-2'),'/input/amount/number/coefficient'),(exact('01','0'),'/input/amount/number/coefficient'),(exact('-0','0'),'/input/amount/number/coefficient'),(exact('1','+0'),'/input/amount/number/exponent'),(exact('0','1'),'/input/amount/number/exponent'),(dict(number=dict(category='exactNumber',coefficient='1',exponent='0')),'/input/amount/history'),(dict(number=dict(category='finiteNumber',value='1'),history=None),'/input/amount/history')]:
        negative('bad-derived-'+str(len(suites['03-operands'])),request('shiftClock',A,bundle),'invalid_operand',4,path)
    for category in ('exactRational','positiveInfinity','nan','civilClock','knownOffsetDateTimeSet'):
        negative('deferred-amount-'+category,request('shiftClock',A,dict(number=dict(category=category,payload={'opaque':[1,2,3]}))),'unsupported_domain',5,'/input/amount/number/category')
    for label,value in [('minute',authored('2024-03-01T09:00Z')),('month-points',authored('2024-03T09:00:00Z')),('interval',long),('two-points',derived([point('2024-03-01T00:00:00'),point('2024-03-02T00:00:00')]))]:
        for side in ('left','right'):
            logical=request('difference',value if side=='left' else A,A if side=='left' else value)
            negative('non-singleton-'+label+'-'+side,logical,'incompatible_operand',6,'/input/'+side+'/temporal')
    for label,temporal,amount in [('low',authored('0001-01-01T00:00:00Z'),'-0.1'),('high',authored('9999-12-31T23:59:59Z'),'1'),('upper-interval',upper,'0.1')]:
        negative('outside-'+label,request('shiftClock',temporal,number(amount)),'unrepresentable_result',6)
    # Configuration, closed shapes and competing validation failures.
    base=request('shiftClock',A,number('1'))
    for field in ('context','policy'):
        for bad in (None,[],{'profle':PROFILE},{'profile':None},{'profile':''}):
            r=copy.deepcopy(base);r['input'][field]=bad
            path='/input/'+field+('/profle' if isinstance(bad,dict) and 'profle' in bad else '/profile' if isinstance(bad,dict) else '')
            negative('configuration-'+field+'-'+repr(bad),r,'invalid_policy',3,path,suite='04-policy-precedence')
    missing=copy.deepcopy(base);missing['input'].pop('context')
    negative('missing-explicit-profile',missing,'invalid_policy',3,'/input/policy/profile',suite='04-policy-precedence')
    for value in ('aeonic.operations.temporal.known-offset.v1','unknown'):
        r=copy.deepcopy(base);r['input']['context']['profile']=value
        negative('unavailable-profile-'+value,r,'unsupported_profile',3,'/input/context/profile',suite='04-policy-precedence')
    override=copy.deepcopy(base);override['input']['context']['profile']='unavailable';override['input']['policy']=dict(profile=PROFILE)
    positive('well-formed-overridden-profile',override,suite='04-policy-precedence')
    bad=copy.deepcopy(override);bad['input']['context']['profile']=False
    negative('malformed-overridden-profile',bad,'invalid_policy',3,'/input/context/profile',suite='04-policy-precedence')
    for key in ('destinationOffset','outputFamily'):
        r=copy.deepcopy(base);r['input']['policy']={key:'Z'}
        negative('unwanted-policy-'+key,r,'invalid_policy',3,'/input/policy/'+key,suite='04-policy-precedence')
    for op in ('convert','add','unknown'):
        r=copy.deepcopy(base);r['operation']=op
        negative('unavailable-op-'+op,r,'unsupported_operation',2,'/operation',suite='04-policy-precedence')
    for key in ('value','amount'):
        r=copy.deepcopy(base);del r['input'][key]
        negative('missing-arity-'+key,r,'invalid_operand',2,'/input/'+key,suite='04-policy-precedence')
    for key in ('left','right','extra'):
        r=copy.deepcopy(base);r['input'][key]={}
        negative('unexpected-input-'+key,r,'invalid_operand',2,'/input/'+key,suite='04-policy-precedence')
    for side in ('left','right'):
        r=request('difference',authored('2024-03-01T09:00:60Z'),A)
        if side=='right':r['input']['right']=authored('2024-02-30T09:00Z')
        else:r['input']['left']=authored('2024-02-30T09:00Z')
        negative('malformed-beats-deferred-'+side,r,'invalid_operand',4,'/input/'+side+'/temporal/value',suite='04-policy-precedence')
    r=request('shiftClock',authored('2024-03-01T09:00-00:00'),number('bad'))
    negative('malformed-amount-beats-deferred-value',r,'invalid_operand',4,'/input/amount/number/value',suite='04-policy-precedence')
    # Resource boundaries: baseline and deliberately small settings.
    resources='05-resources-transport'
    for key,count in [('maxWork',1),('maxIntermediatePieces',1),('maxOutputPieces',1)]:
        positive('boundary-'+key,base,suite=resources,limits={key:count})
        negative('below-'+key,base,'resource_limit',6 if key!='maxOutputPieces' else 7,suite=resources,limits={key:count-1})
    positive('exact-workspace-shift',request('shiftClock',A,number('.2')),suite=resources,limits=dict(maxWorkspaceDigits=16))
    negative('below-workspace-shift',request('shiftClock',A,number('.2')),'resource_limit',6,suite=resources,limits=dict(maxWorkspaceDigits=15))
    positive('exact-workspace-difference',request('difference',A,Z),suite=resources,limits=dict(maxWorkspaceDigits=16))
    negative('equal-still-charges-workspace',request('difference',A,Z),'resource_limit',6,suite=resources,limits=dict(maxWorkspaceDigits=15))
    positive('zero-shift-zero-workspace',request('shiftClock',A,number('-0')),suite=resources,limits=dict(maxWorkspaceDigits=0))
    for amount,w in [('1e1000000',1000002),('1e-1000000',1000013)]:
        negative('compact-extreme-'+amount,request('shiftClock',A,number(amount)),'resource_limit',6,suite=resources)
    for text in ('0e1000001','1e1000001'):
        negative('authored-exponent-admission-'+text,request('shiftClock',A,number(text)),'resource_limit',4,'/input/amount/number/value',suite=resources)
    negative('zero-authored-exponent-still-guarded',request('shiftClock',A,number('0e2')),'resource_limit',4,'/input/amount/number/value',suite=resources,limits=dict(maxExponentMagnitude=1,maxWorkspaceDigits=0))
    for amount,path,limit in [('1.25','/input/amount/number/value',dict(maxCoefficientDigits=2)),('0.001','/input/amount/number/value',dict(maxExponentMagnitude=2)),('12345','/input/amount/number/value',dict(maxNumericCharacters=4))]:
        negative('amount-limit-'+str(limit),request('shiftClock',A,number(amount)),'resource_limit',4,path,suite=resources,limits=limit)
    for lim in (dict(maxCoefficientDigits=2),dict(maxExponentMagnitude=2)):
        negative('difference-output-'+str(lim),request('difference',A,authored('2024-03-01T08:00:00Z')),'resource_limit',7,suite=resources,limits=lim)
    negative('difference-zero-one-digit',request('difference',A,Z),'resource_limit',7,suite=resources,limits=dict(maxCoefficientDigits=0))
    negative('generated-fraction',request('shiftClock',authored('2024-03-01T00:00:00Z'),number('0.001')),'resource_limit',6,suite=resources,limits=dict(maxFractionDigits=2))
    for text in ('2024-03-01T00:00:00.000Z',):
        negative('input-fraction-before-normalize',request('shiftClock',authored(text),number('0')),'resource_limit',4,'/input/value/temporal/value',suite=resources,limits=dict(maxFractionDigits=2))
    for temporal,amount in [(authored('0001-01-01T00:00:00Z'),'-1'),(upper,'1')]:
        negative('work-before-bounds-'+amount,request('shiftClock',temporal,number(amount)),'resource_limit',6,suite=resources,limits=dict(maxWork=0))
        negative('bounds-before-output-'+amount,request('shiftClock',temporal,number(amount)),'unrepresentable_result',6,suite=resources,limits=dict(maxOutputPieces=0,maxResultBytes=0))
    nonsingle=authored('2024-03-01T09:00Z')
    negative('work-before-singleton',request('difference',nonsingle,A),'resource_limit',6,suite=resources,limits=dict(maxWork=0,maxWorkspaceDigits=0))
    negative('singleton-before-workspace',request('difference',nonsingle,A),'incompatible_operand',6,'/input/left/temporal',suite=resources,limits=dict(maxWorkspaceDigits=0))
    negative('aggregate-input-pieces',request('difference',A,Z),'resource_limit',4,'/input/right/temporal',suite=resources,limits=dict(maxInputPieces=1))
    positive('aggregate-input-boundary',request('difference',A,Z),suite=resources,limits=dict(maxInputPieces=2))
    positive('two-leap-year-expansions-work',request('shiftClock',authored('2024-T09:30Z'),number('0')),suite=resources,limits=dict(maxInputPieces=366,maxWork=366,maxIntermediatePieces=366,maxOutputPieces=366))
    negtext='{"operation":"shiftClock","operation":"difference","input":{}}'
    negative('duplicate-raw-keys',negtext,'invalid_operand',2,suite=resources,raw=True)['requires']=[]
    negative('invalid-raw-json','{"operation":"shiftClock",','invalid_operand',2,suite=resources,raw=True)
    negative('raw-byte-before-json',' '*20+'{','resource_limit',1,suite=resources,limits=dict(maxRequestBytes=10),raw=True)
    deep='['*1500+'0'+']'*1500
    negative('deep-raw-before-host-decoder',deep,'resource_limit',1,suite=resources,limits=dict(maxRequestDepth=32),raw=True)
    raw=json.dumps(base,separators=(',',':'))
    n=len(raw.encode())
    positive('structured-byte-boundary',base,suite=resources,limits=dict(maxRequestBytes=n))
    negative('structured-byte-below',base,'resource_limit',1,suite=resources,limits=dict(maxRequestBytes=n-1))
    negative('raw-whitespace-paid',raw+' ','resource_limit',1,suite=resources,limits=dict(maxRequestBytes=n),raw=True)
    result=expected_positive(base);size=len(json.dumps(result,separators=(',',':'),ensure_ascii=False).encode())
    positive('result-byte-boundary',base,suite=resources,limits=dict(maxResultBytes=size))
    negative('result-byte-below',base,'resource_limit',7,suite=resources,limits=dict(maxResultBytes=size-1))
    for op in ('shiftClock','difference'):
        logical=base if op=='shiftClock' else request('difference',A,Z)
        negative('result-bytes-zero-'+op,logical,'resource_limit',7,suite=resources,limits=dict(maxResultBytes=0))
    # Exact shape/precision/amount boundaries and observable competing failures.
    temporal_text=A['temporal']['value']
    positive('temporal-character-boundary',base,suite=resources,limits=dict(maxTemporalCharacters=len(temporal_text)))
    negative('temporal-character-below',base,'resource_limit',4,'/input/value/temporal/value',suite=resources,limits=dict(maxTemporalCharacters=len(temporal_text)-1))
    def depth(x):
        if isinstance(x,dict):return 1+max((depth(v) for v in x.values()),default=0)
        if isinstance(x,list):return 1+max((depth(v) for v in x),default=0)
        return 0
    d=depth(base)
    positive('structured-depth-boundary',base,suite=resources,limits=dict(maxRequestDepth=d))
    negative('structured-depth-below',base,'resource_limit',1,suite=resources,limits=dict(maxRequestDepth=d-1))
    for key,value in [('maxCoefficientDigits',3),('maxExponentMagnitude',3),('maxNumericCharacters',5)]:
        positive('finite-numeric-boundary-'+key,request('shiftClock',A,number('0.125')),suite=resources,limits={key:value})
    positive('derived-text-boundary',request('shiftClock',A,exact('125','-3')),suite=resources,limits=dict(maxNumericCharacters=5))
    negative('derived-text-below',request('shiftClock',A,exact('125','-3')),'resource_limit',4,'/input/amount/number',suite=resources,limits=dict(maxNumericCharacters=4))
    negative('derived-coefficient-below',request('shiftClock',A,exact('125','-3')),'resource_limit',4,'/input/amount/number/coefficient',suite=resources,limits=dict(maxCoefficientDigits=2))
    negative('derived-exponent-below',request('shiftClock',A,exact('125','-3')),'resource_limit',4,'/input/amount/number/exponent',suite=resources,limits=dict(maxExponentMagnitude=2))
    negative('finite-normalized-exponent-growth',request('shiftClock',A,number('1000e2')),'resource_limit',4,'/input/amount/number/value',suite=resources,limits=dict(maxExponentMagnitude=4))
    for input_kind,bundle in [('finite',number('1e12')),('derived',exact('1','12'))]:
        huge=request('shiftClock',A,bundle)
        negative('amount-term-workspace-before-domain-'+input_kind,huge,'resource_limit',6,suite=resources,limits=dict(maxWorkspaceDigits=16))
        negative('amount-term-domain-with-workspace-'+input_kind,huge,'unrepresentable_result',6,suite=resources,limits=dict(maxWorkspaceDigits=17))
    negative('deferred-before-work',request('shiftClock',authored('2024-03-01T09:00-00:00'),number('1')),'unsupported_domain',5,'/input/value/temporal/category',suite=resources,limits=dict(maxWork=0,maxWorkspaceDigits=0))
    positive('normalized-zero-authored-exponent',request('shiftClock',A,number('-0e1000000')),suite=resources,limits=dict(maxWorkspaceDigits=0))
    # Closed-key ordering is independent of JSON object insertion order.
    for keys in [('zeta','alpha'),('alpha','zeta')]:
        r=copy.deepcopy(base)
        for key in keys:r['input'][key]=None
        negative('unknown-order-'+keys[0],r,'invalid_operand',2,'/input/alpha',suite='04-policy-precedence')
    for source in (dict(number=dict(category='wat')),dict(number=dict(category='finiteNumber',value=1))):
        path='/input/amount/number/'+('category' if source['number']['category']=='wat' else 'value')
        negative('numeric-shape-'+str(len(suites['03-operands'])),request('shiftClock',A,source),'invalid_operand',4,path)
    opaque=request('shiftClock',A,dict(number=dict(category='exactRational',payload=None)))
    raw_tokens=json.dumps(opaque,separators=(',',':')).replace('"payload":null','"payload":[-0,1e1000000,1e-1000000]')
    negative('raw-number-spelling-before-domain',raw_tokens,'resource_limit',1,suite=resources,limits=dict(maxRequestBytes=len(raw_tokens.encode())-1),raw=True)
    opaque['input']['amount']['number']['payload']='é😀'
    literal=json.dumps(opaque,separators=(',',':'),ensure_ascii=False)
    escaped=json.dumps(opaque,separators=(',',':'),ensure_ascii=True)
    negative('raw-escapes-paid-before-domain',escaped,'resource_limit',1,suite=resources,limits=dict(maxRequestBytes=len(literal.encode())),raw=True)
    # Typed links use EXPECTED values for artifact checks only; execution injects actuals.
    def chain(identity,requests,links):
        steps=[]
        for i,r in enumerate(requests):
            logical=copy.deepcopy(r)
            for link in links:
                if link['toStep']==i:logical['input'][link['input']]=copy.deepcopy(steps[link['fromStep']]['expected']['value'])
            steps.append(dict(request=r,expected=expected_positive(logical)))
        suites['06-chains-laws'].append(dict(id=identity,kind='chain',requires=['arithmetic'],steps=steps,links=links))
    chain('returned-shift-shift',[request('shiftClock',A,number('.2')),request('shiftClock',A,number('-.2'))],[dict(fromStep=0,toStep=1,input='value')])
    chain('returned-difference-shift',[request('difference',A,authored('2024-03-01T08:00:00Z')),request('shiftClock',Z,number('0'))],[dict(fromStep=0,toStep=1,input='amount')])
    chain('returned-shift-difference',[request('shiftClock',A,number('.125')),request('difference',A,Z)],[dict(fromStep=0,toStep=1,input='left')])
    marked=authored('2024-03-01T08:00:00.125Z',history=dict(clamping='clamping-declared',approximation='approximation-declared'))
    chain('returned-zero-history',[request('difference',marked,Z),request('shiftClock',A,number('0')),request('shiftClock',A,number('0'))],[dict(fromStep=0,toStep=1,input='amount'),dict(fromStep=1,toStep=2,input='value')])
    suites['06-chains-laws'].append(dict(id='singleton-difference-laws',kind='laws',requires=['arithmetic'],values=[authored('2024-03-01T00:00:00Z'),authored('2024-03-01T01:00:00+01:00'),authored('2024-03-01T00:00:00.125Z'),authored('2024-03-01T00:00:01Z')]))
    binding=json.loads((ROOT/'cts/aeonic-temporal-known-offset/v1/binding.schema.json').read_text())
    binding['$id']='urn:'+LANE+':cts-binding:v1:working';binding['properties']['lane']['const']=LANE
    binding['properties']['policy']['properties']['resourceLimits']['properties']=json.loads((specs/'resources/aeonic-operations/v1/known-offset-arithmetic-contract.schema.json').read_text())['$defs']['resourceLimits']['properties']
    write(TARGET/'binding.schema.json',binding)
    manifest=dict(meta=dict(version='0.2.0-dev.0',lane=LANE,profile=PROFILE,capabilities={k:dict(id=v[0],operations=list(v[1])) for k,v in CAPABILITIES.items()},sut_protocol='cts.protocol.v1',conformance=dict(surface='working-next',stable=False),description='Mutable exact coordinate arithmetic; no stable implementation claim.',snapshot_id=NEXT_TARGET,
        specification_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=specs,text=True).strip(),specification_source='sources/aes/v1/aeonic-temporal-known-offset-arithmetic-v1.aeon',specification_schema='resources/aeonic-operations/v1/known-offset-arithmetic-contract.schema.json',binding_schema='binding.schema.json',helpers={p:sha(ROOT/p) for p in HELPERS},resource_limits=LIMITS),suites=[])
    m=manifest['meta'];m['specification_source_sha256']=sha(specs/m['specification_source']);m['specification_schema_sha256']=sha(specs/m['specification_schema']);m['binding_schema_sha256']=sha(TARGET/'binding.schema.json')
    for key,tests in suites.items():
        path=TARGET/'suites'/(key+'.json');write(path,dict(id=key,tests=tests));manifest['suites'].append(dict(id=key,file='suites/'+key+'.json',content_sha256=sha(path)))
    write(TARGET/(LANE+'-cts.v1.next.json'),manifest)
    print('Generated',sum(map(len,suites.values())),'mutable cases')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--specs-root',type=Path,required=True)
    generate(parser.parse_args().specs_root)
