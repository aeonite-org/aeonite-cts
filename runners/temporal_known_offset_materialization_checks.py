"""Bounded positive materialization oracle; not an adapter or staged diagnostic engine."""
from datetime import date
from run_aeonic_arithmetic import require
from temporal_known_offset_checks import (LIMITS as BASE_LIMITS, coverage, mapped,
    origin, original, render, decode_request, compact_bytes, decode_artifact,
    validate_pointer_text)
from temporal_civil_datetime_checks import history, period, template

PROFILE = 'aeonic.operations.temporal.known-offset-materialization.v1'
CAPABILITIES = {'materialization':
    ('Aeonic.Operations.Temporal.KnownOffset.Materialization', ('materialize',))}
LIMITS = dict(BASE_LIMITS, maxOutputCharacters=1024)
SELECTORS = {(d,c) for d in ('year','month','day') for c in ('hour','minute','second')}


def selectors(logical):
    policy = logical['input']['policy']
    return policy['dateGranularity'], policy['clockForm']


def expected_positive(logical, limits=LIMITS):
    """Check successful fixtures by complete exact sets; do not synthesize failures."""
    compact_bytes(logical, limits['maxRequestBytes'])
    stack = [(logical,1)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node,(dict,list)):
            require(depth <= limits['maxRequestDepth'], 'Request exceeds depth')
            stack.extend((v,depth+1) for v in (node.values() if isinstance(node,dict) else node)
                         if isinstance(v,(dict,list)))
    data=logical['input']; policy=data['policy']; dg,cf=selectors(logical)
    require(logical['operation']=='materialize' and (dg,cf) in SELECTORS, 'Unavailable operation/selectors')
    require(policy.get('profile',data.get('context',{}).get('profile'))==PROFILE, 'Unavailable effective profile')
    bundle=data['value']; spans=coverage(bundle,limits['maxInputPieces'],limits)
    first=date.fromordinal(int(spans[0][0]//86400)+1); S=period(first,dg)[1]
    require(len(spans)+S<=limits['maxWork'], 'Matching work exceeds allowance')
    require(S<=limits['maxIntermediatePieces'], 'Matching candidates exceed allowance')
    candidate, extent=template(logical,spans,S,limits)
    require(extent==spans, 'Selected complete form does not match exact input')
    require(len(spans)<=limits['maxOutputPieces'], 'Output pieces exceed allowance')
    frame=mapped(bundle)[1]; o=origin(bundle)
    literal=candidate['temporal']['value']+frame
    require(len(literal)<=limits['maxOutputCharacters'], 'Literal exceeds output characters')
    value=dict(temporal=dict(category='knownOffsetDateTimeSet',offset=frame,pieces=render(spans)),
        originDateGranularity=o['dateGranularity'],originClockForm=o['clockForm'],
        history=history(bundle),originalOffset=original(bundle))
    result=dict(outcome='value',value=value,literal=literal,metadata=dict(
        evaluation='exact-for-policy',clamping='not-applied',effectivePolicy=dict(
            profile=PROFILE,dateGranularity=dg,clockForm=cf)))
    compact_bytes(result,limits['maxResultBytes'])
    return result
