"""Bounded positive arithmetic oracle for CTS artifacts, never an adapter/diagnostic engine."""
from fractions import Fraction
from run_aeonic_arithmetic import require
from run_aeonic_rational_arithmetic import decimal_integer
from temporal_known_offset_checks import (LIMITS as BASE_LIMITS, coverage, mapped,
    offset, origin, original, render, decode_request, compact_bytes, decode_artifact,
    validate_pointer_text)
from temporal_civil_datetime_checks import (B, history, decimal_properties,
    decimal_factors, decimal_text)

PROFILE = 'aeonic.operations.temporal.known-offset-arithmetic.v1'
CAPABILITIES = {'arithmetic': ('Aeonic.Operations.Temporal.KnownOffset.Arithmetic',
                             ('shiftClock', 'difference'))}
LIMITS = dict(BASE_LIMITS, maxNumericCharacters=4096, maxCoefficientDigits=1024,
              maxExponentMagnitude=1000000, maxWorkspaceDigits=4096)


def fraction_digits(value):
    return max(decimal_factors(value.denominator))


def number_value(bundle, limits=LIMITS):
    """Only normalized scalar results; numeric-input characters are not an output limit."""
    number = bundle['number']
    require(number['category'] == 'exactNumber', 'Expected exactNumber output')
    c, e = decimal_properties(bundle, dict(limits, maxNumericCharacters=
        len(number['coefficient']) + len(number['exponent'])))
    require(13 + max(0, -e) <= limits['maxWorkspaceDigits'], 'Result exceeds admitted workspace')
    require(len(c.lstrip('-')) + max(0, e) <= 12 + max(0, -e), 'Result exceeds coordinate-difference magnitude bound')
    c = decimal_integer(c)
    return Fraction(c * 10**e) if e >= 0 else Fraction(c, 10**(-e))


def number_bundle(value, marker):
    if not value:
        c, e = '0', 0
    else:
        scale = fraction_digits(value)
        c = decimal_text(value.numerator * (10**scale // value.denominator))
        removed = len(c) - len(c.rstrip('0')); c = c.rstrip('0'); e = -scale + removed
    return dict(number=dict(category='exactNumber', coefficient=c, exponent=str(e)), history=marker)


def approximation(*markers):
    return 'approximation-declared' if 'approximation-declared' in markers else 'none-declared'


def effective(logical):
    data = logical['input']
    return dict(profile=data.get('policy', {}).get('profile', data.get('context', {}).get('profile')))


def metadata():
    return dict(evaluation='exact-for-policy', clamping='not-applied',
                effectivePolicy=dict(profile=PROFILE))


def expected_positive(logical, limits=LIMITS):
    """Validate positive fixtures by exact mathematical construction after guards."""
    compact_bytes(logical, limits['maxRequestBytes'])
    stack = [(logical, 1)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, (dict, list)):
            require(depth <= limits['maxRequestDepth'], 'Request exceeds depth')
            stack.extend((v, depth+1) for v in (node.values() if isinstance(node, dict) else node)
                         if isinstance(v, (dict, list)))
    require(effective(logical)['profile'] == PROFILE, 'Unavailable profile')
    data = logical['input']; op = logical['operation']
    require(op in CAPABILITIES['arithmetic'][1], 'Unavailable operation')
    operands = [data['value']] if op == 'shiftClock' else [data['left'], data['right']]
    remaining = limits['maxInputPieces']; spans = []
    for bundle in operands:
        parts = coverage(bundle, remaining, limits); remaining -= len(parts); spans.append(parts)
    require(sum(map(len, spans)) <= limits['maxWork'], 'Work exceeds allowance')
    meta = metadata()
    if op == 'shiftClock':
        require(len(spans[0]) <= limits['maxIntermediatePieces'], 'Candidates exceed allowance')
        c, e = decimal_properties(data['amount'], limits)
        f = max(fraction_digits(x) for piece in spans[0] for x in piece[:2])
        if c != '0':
            q = max(f, max(0, -e)); w = max(12+q, len(c.lstrip('-'))+e+q)+1
            require(w <= limits['maxWorkspaceDigits'], 'Workspace exceeds allowance')
            require(q <= limits['maxFractionDigits'], 'Generated fraction exceeds allowance')
            coefficient = decimal_integer(c)
            amount = Fraction(coefficient * 10**e) if e >= 0 else Fraction(coefficient, 10**(-e))
        else:
            amount = Fraction(0)
        translated = [(lo+amount, hi+amount, il, ih) for lo, hi, il, ih in spans[0]]
        require(all(lo >= 0 and hi <= B and (hi < B or not ih) for lo, hi, il, ih in translated),
                'Shift outside local domain')
        require(len(translated) <= limits['maxOutputPieces'], 'Output pieces exceed allowance')
        o = origin(data['value']); h = history(data['value'])
        h['approximation'] = approximation(h['approximation'], data['amount'].get('history', 'none-declared'))
        value = dict(temporal=dict(category='knownOffsetDateTimeSet', offset=mapped(data['value'])[1],
                                  pieces=render(translated)),
                     originDateGranularity=o['dateGranularity'], originClockForm=o['clockForm'],
                     history=h, originalOffset=original(data['value']))
    else:
        require(all(len(parts) == 1 and parts[0][0] == parts[0][1] for parts in spans), 'Non-singleton difference')
        q = max(fraction_digits(parts[0][0]) for parts in spans)
        require(13+q <= limits['maxWorkspaceDigits'], 'Difference workspace exceeds allowance')
        require(q <= limits['maxFractionDigits'], 'Difference fraction exceeds allowance')
        common = [parts[0][0] - offset(mapped(bundle)[1]) for bundle, parts in zip(operands, spans)]
        value = number_bundle(common[0]-common[1], approximation(*(history(b)['approximation'] for b in operands)))
        n = value['number']
        require(len(n['coefficient'].lstrip('-')) <= limits['maxCoefficientDigits'], 'Result coefficient exceeds allowance')
        require(abs(int(n['exponent'])) <= limits['maxExponentMagnitude'], 'Result exponent exceeds allowance')
        for name, get in [('operandHistory', history), ('operandOrigin', origin),
                          ('operandOffset', lambda b: mapped(b)[1]), ('operandOriginalOffset', original)]:
            meta[name] = dict(left=get(operands[0]), right=get(operands[1]))
    result = dict(outcome='value', value=value, metadata=meta)
    compact_bytes(result, limits['maxResultBytes'])
    return result


def law_positions(values, limits=LIMITS):
    require(3 <= len(values) <= 8, 'Law group needs 3–8 singleton bundles')
    positions = []
    for bundle in values:
        spans = coverage(bundle, limits['maxInputPieces'], limits)
        require(len(spans) == 1 and spans[0][0] == spans[0][1], 'Law input must be singleton')
        positions.append(spans[0][0] - offset(mapped(bundle)[1]))
    require(len(set(positions)) >= 3, 'Law group needs three distinct common positions')
    return positions
