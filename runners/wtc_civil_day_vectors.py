"""Deterministic working vectors. No production implementation or host timezone."""
from datetime import date, timedelta
import json
import re

LANE = 'aeonic-temporal-wtc-civil-day'
BINDING = 'aeonic.operations.temporal.wtc-civil-day.v1'
PROFILE = 'aeon.wtc.civil-day.v1'
CAPABILITY = 'Aeonic.Operations.Temporal.WTC.CivilDayShift'
ZONE = '&Australia/Melbourne'
SOURCE = '2025-10-04T09:00:00.250+10:00' + ZONE
FIRST = '0001-01-01T00:00:00&Etc/UTC'
LAST = '9999-12-31T23:59:59.999999999&Etc/UTC'


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def size(value):
    return len(compact(value).encode('utf-8'))


def claim(text):
    return dict(datatype='wtc', text=text)


def request(text=SOURCE, count='1'):
    return dict(binding=BINDING, operation='shiftCivilDay', input=dict(claim=claim(text)),
                policy=dict(profile=PROFILE, count=count))


def derived(text=SOURCE, count='1'):
    # Only used for positive, bounded inputs. Preserve clock spelling independently.
    target = date.fromisoformat(text[:10]) + timedelta(days=int(count))
    clock, zone = text[10:].split('&')
    disposition = 'preserved'
    if count != '0':
        if clock.endswith('-00:00'):
            disposition = 'unknownPreserved'
        elif re.search(r'[+-][0-9]{2}:[0-9]{2}$', clock):
            clock = clock[:-6]
            disposition = 'knownOffsetOmitted'
        else:
            disposition = 'absent'
    return dict(outcome='derived', operation='shiftCivilDay', count=count, claim=claim(text),
                derivedClaim=claim(target.isoformat() + clock + '&' + zone),
                offsetDisposition=disposition, work=dict(calendar='1'))


def failure(reason, where='input/claim', text=SOURCE):
    stage, location = where.split('/')
    obj = dict(outcome='diagnostic', reason=reason, stage=stage, location=location,
               work=dict(calendar='1' if location in ('target', 'result') else '0'))
    if stage in ('calendar', 'output') and size(dict(obj, claim=claim(text))) <= 4096:
        obj['claim'] = claim(text)
    return obj


def program(name, steps):
    return dict(id=name, tests=steps)


def case(name, result, req=None, *, raw=None, context=None, **limits):
    fixture = dict(requestText=raw) if raw is not None else dict(request=request() if req is None else req)
    if context is not None:
        fixture['context'] = context
    return dict(id=name, fixture=fixture, policy=dict(resourceLimits=limits),
                expected=dict(result=result, authorityLookups=0))


def positive(name, text, count='1'):
    return case(name, derived(text, count), request(text, count))


def shifts():
    ordinary = '2025-01-14T09:00:00' + ZONE
    return [
        positive('ordinary', ordinary),
        positive('known', SOURCE),
        positive('gap', '2025-10-04T02:30:00' + ZONE),
        positive('overlap', '2025-04-05T02:30:00-00:00' + ZONE),
        positive('alias', '2025-01-01T09:00:00&US/Eastern', '-1'),
        positive('identity-known', SOURCE, '0'),
        positive('unregistered', '2025-01-14T09:00:00&Example/Unknown'),
        positive('positive-zero', '2024-02-28T23:59:59.000+00:00&Etc/UTC'),
        positive('negative-offset', '2024-03-01T00:00:00.000000001-23:59&A/B', '-1'),
        positive('identity-unknown', '2024-03-01T00:00:00-00:00&A/B', '0'),
        positive('identity-absent', FIRST, '0'),
        positive('century', '1900-02-28T01:02:03.0&A/B'),
        positive('leap-century', '2000-02-28T01:02:03&A/B'),
        positive('long-forward', FIRST, '3652058'),
        positive('long-backward', LAST, '-3652058'),
        case('raw-escaped', derived(), raw='  ' + compact(request()).replace('&', r'\u0026')),
        case('context-profile', derived(), dict(request(), policy=dict(count='1')),
             context=dict(profile=PROFILE)),
    ]


def refusals():
    rows = []
    for name, text, reason in [
        ('reserved', '2025-01-14T09:00:00&UTC', 'unsupported_temporal_context'),
        ('instant', '2025-01-14T09:00:00Z' + ZONE, 'unsupported_temporal_anchor'),
        ('minute', '2025-01-14T09:00' + ZONE, 'incomplete_civil_fields'),
        ('month', '2025-01T09:00:00' + ZONE, 'incomplete_civil_fields'),
        ('year', '2025-T09:00:00' + ZONE, 'incomplete_civil_fields'),
        ('hour', '2025-01-14T09:&Etc/UTC', 'incomplete_civil_fields'),
        ('bad-hour', '2025-01T25:00&Etc/UTC', 'malformed_wtc'),
        ('invalid-day', '2023-02-29T12:00:00&A/B', 'malformed_wtc'),
        ('invalid-year', '0000-01-01T12:00:00&A/B', 'malformed_wtc'),
        ('bad-offset', '2025-03-14T09:00:00+24:00&A/B', 'malformed_wtc'),
        ('leap', '2016-12-31T23:59:60&A/B', 'unsupported_second'),
        ('fraction', '2024-01-01T00:00:00.0000000000&A/B', 'unsupported_fraction_precision'),
        ('local', '2025-01-01T09:00:00&local', 'unsupported_temporal_context'),
        ('geo', '2025-01-01T09:00:00&-33.8/+151.2', 'unsupported_temporal_context'),
        ('place', '2025-01-01T09:00:00&+/Sydney', 'unsupported_temporal_context'),
        ('anchor-first', '2025-01-01T09:00:00Z&local', 'unsupported_temporal_anchor'),
        ('precision-first', '2025-01-01T09:00Z&local', 'incomplete_civil_fields'),
        ('malformed-first', '2025-01T09:70Z&local', 'malformed_wtc'),
        ('missing-context', '2025-01-01T09:00:00', 'malformed_wtc'),
    ]:
        rows.append(case(name, failure(reason), request(text, '0' if name == 'anchor-first' else '1')))
    for name, text, count in [('overflow', '9999-12-31T09:00:00' + ZONE, '1'),
                              ('underflow', '0001-01-01T09:00:00' + ZONE, '-1'),
                              ('large', SOURCE, '-9999999')]:
        rows.append(case(name, failure('target_year_out_of_range', 'calendar/target', text),
                         request(text, count)))
    return rows


def settings():
    rows = []
    for i, count in enumerate(['+1', '-0', '01', '1.5', '', '1\n', None, True, '00000000']):
        rows.append(case('bad-count-' + str(i), failure('invalid_policy', 'policy/policy'),
                         request('2025-T09:00&local', count)))
    for name, edit, reason, location in [
        ('no-count', dict(policy=dict(profile=PROFILE)), 'invalid_policy', 'policy/policy'),
        ('unknown-policy', dict(policy=dict(request()['policy'], gapPolicy='reject')),
         'invalid_policy', 'policy/policy'),
        ('no-profile', dict(policy=dict(count='1')), 'invalid_policy', 'policy/policy'),
        ('unknown-profile', dict(policy=dict(count='1', profile='other')), 'unsupported_profile', 'policy/policy'),
        ('binding', dict(binding='other'), 'unsupported_binding', 'shape/root'),
        ('operation', dict(operation='resolve'), 'unsupported_operation', 'shape/root'),
        ('extra-root', dict(receipt='trusted'), 'invalid_request', 'shape/root'),
        ('extra-input', dict(input=dict(request()['input'], handle=True)), 'invalid_request', 'shape/root'),
        ('extra-claim', dict(input=dict(claim=dict(claim(SOURCE), receipt=True))), 'invalid_operand', 'input/claim'),
        ('wrong-type', dict(input=dict(claim=dict(datatype='datetime', text=SOURCE))), 'invalid_operand', 'input/claim'),
    ]:
        rows.append(case(name, failure(reason, location), dict(request(), **edit)))
    rows.append(case('override', failure('unsupported_profile', 'policy/policy'),
                     dict(request(), policy=dict(profile='other', count='1')), context=dict(profile=PROFILE)))
    for name, raw in [('duplicate', compact(request()).replace('"count":"1"', r'"count":"1","co\u0075nt":"1"')),
                      ('truncated', compact(request())[:-1]), ('number', compact(request(count=1))),
                      ('surrogate', r'{"s":"\ud800"}'), ('bom', '\ufeff' + compact(request()))]:
        rows.append(case(name, failure('invalid_request', 'admission/root'), raw=raw))
    for name, scalar, cap, reason in [
        ('tie', 1, 1, 'resource_limit'),
        ('scalar-only', 1, 2, 'invalid_request'),
        ('budget-only', True, 1, 'resource_limit'),
    ]:
        value = {'binding': scalar}
        for mode in ('raw', 'native'):
            rows.append(case('node-' + name + '-' + mode, failure(reason, 'admission/root'),
                             value, raw=compact(value) if mode == 'raw' else None, nodes=cap))
    # The capability switch represents an intentionally disabled test context.
    rows.append(case('disabled', failure('unsupported_capability', 'shape/root'),
                     context=dict(capabilities=[])))
    missing = request()
    del missing['policy']
    rows.append(case('missing-policy', failure('invalid_request', 'shape/root'), missing))
    rows.append(case('invalid-policy-object', failure('invalid_policy', 'policy/policy'),
                     dict(request(), policy=None)))
    rows.append(case('profile-type', failure('invalid_policy', 'policy/policy'),
                     dict(request(), policy=dict(profile=None, count='1'))))
    rows.append(case('digits-without-sign', derived(SOURCE, '-1'), request(SOURCE, '-1'), countDigits=1))
    rows.append(case('work-before-zero', failure('resource_limit', 'calendar/work'),
                     request(SOURCE, '0'), calendarWork=0))
    rows.append(case('input-before-work', failure('malformed_wtc'), request('bad'), calendarWork=0))
    rows.append(case('bounds-before-output', failure('target_year_out_of_range', 'calendar/target', LAST),
                     request(LAST), resultBytes=0))
    rows.append(case('malformed-before-second', failure('malformed_wtc'),
                     request('2025-02-29T23:59:60&A/B')))
    rows.append(case('noncanonical-zero', failure('invalid_policy', 'policy/policy'),
                     request(SOURCE, '-0'), countDigits=0))
    for value in ('UT1', 'TAI', 'TT', 'GPS'):
        rows.append(case('reserved-' + value.lower(), failure('unsupported_temporal_context'),
                         request('2025-01-01T00:00:00&' + value)))
    return rows


def limits():
    rows = []
    req = request()
    good = derived()
    raw = ' ' + compact(req).replace('&', r'\u0026')
    text_size = sum(len(x.encode()) for x in re.findall('"([^"]*)"', compact(req)))
    for key, amount in dict(rawInputBytes=len(raw.encode()), logicalRequestBytes=size(req),
                            nodes=10, depth=3, textBytes=text_size, countDigits=1,
                            calendarWork=1, resultBytes=size(good), rawOutputBytes=size(good)).items():
        loc = {'countDigits':'policy/policy', 'calendarWork':'calendar/work',
               'resultBytes':'output/result', 'rawOutputBytes':'output/result'}.get(key, 'admission/root')
        for delta, result in [(0, good), (-1, failure('resource_limit', loc))]:
            rows.append(case(key + ('-exact' if not delta else '-short'), result, raw=raw,
                             **{key:amount + delta}))
    for name, text, count, key, limit, loc in [
        ('count-before-input', 'bad', '10000000', 'countDigits', 7, 'policy/policy'),
        ('count-before-year', LAST, '-10000000', 'countDigits', 7, 'policy/policy'),
        ('work-before-bounds', LAST, '1', 'calendarWork', 0, 'calendar/work'),
        ('zero-work', SOURCE, '0', 'calendarWork', 0, 'calendar/work'),
        ('zero-result', SOURCE, '0', 'resultBytes', size(derived(SOURCE, '0'))-1, 'output/result'),
        ('zero-output', SOURCE, '1', 'resultBytes', 0, 'output/result'),
    ]:
        rows.append(case(name, failure('resource_limit', loc, text), request(text,count), **{key:limit}))
    # Exact diagnostic reserve, then one byte over. Never truncate the source.
    prefix = '2025-01-01T00:00:00&'
    room = 4096 - size(failure('resource_limit', 'calendar/work', prefix))
    for extra in (0, 1):
        text = prefix + 'A' * (room + extra)
        rows.append(case('reserve-' + str(extra), failure('resource_limit', 'calendar/work', text),
                         request(text), calendarWork=0))
    return rows


def chains():
    rows = []
    for name, text in [('known', SOURCE), ('unknown', SOURCE.replace('+10:00','-00:00')),
                       ('absent', SOURCE.replace('+10:00',''))]:
        forward = positive(name+'-forward', text)
        back = positive(name+'-inverse', forward['expected']['result']['derivedClaim']['text'], '-1')
        zero = positive(name+'-zero', text, '0')
        rows.append(dict(id='chain-'+name, steps=[forward, back, zero]))
    return rows


def suites():
    return [program(name, build()) for name, build in [
        ('shifts', shifts), ('refusals', refusals), ('settings', settings),
        ('limits', limits), ('chains', chains)]]



# Optional Sun-dial projection. Offsets are signed integer seconds and
# instants use canonical derived precision. Authored claim remains exact.
def integration():
    def selected(instant):
        return [dict(instant=instant, offsetSeconds='39600')]

    mappings = {
        'ordinary': selected('2025-01-14T22:00:00Z'),
        'known': selected('2025-10-04T22:00:00.25Z'),
        'gap': [],
        'overlap': selected('2025-04-05T15:30:00Z') + [
            dict(instant='2025-04-05T16:30:00Z', offsetSeconds='36000')],
    }
    rows = []
    for row in shifts():
        if row['id'] not in mappings:
            continue
        candidates = mappings[row['id']]
        expected = dict(claim=row['expected']['result']['derivedClaim'],
                        cardinality=['zero', 'one', 'many'][len(candidates)],
                        disposition='selected' if len(candidates) == 1 else 'preserved',
                        selected=candidates[0] if len(candidates) == 1 else None,
                        candidates=candidates)
        rows.append(dict(id='resolve-' + row['id'], shift=row, projection=expected))
    return program('integration', rows)
