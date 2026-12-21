"""Mutable elapsed-time fixture constructors. No provider, host timezone or SUT import."""

import copy
import hashlib
import json

LANE = "aeonic-temporal-wtc-elapsed"
BINDING = "aeonic.operations.temporal.wtc-elapsed.v1"
PROFILE = "aeon.wtc.elapsed.v1"
CAPABILITY = "Aeonic.Operations.Temporal.WTC.ElapsedArithmetic"
NONE = "none-declared"
APPROX = "approximation-declared"
BASE = dict(conflictAuthority="reject", disambiguation="preserve", gap=dict(action="preserveClaim"))
M1 = 63072010
M2 = 63158411
M3 = 63244810
M4 = 63331210
ZERO = "1972-01-01T00:00:00"
LAST = "1972-01-01T23:59:59"
MID = "1972-01-02T00:00:00"
REMOVED = "1972-01-02T23:59:59"
END = "1972-01-03T00:00:00"


def compact(value):
    # Fixture authority keys are ASCII and numbers are small integers (JCS subset).
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest(value):
    return hashlib.sha256(compact(value)).hexdigest()


def mapping(**updates):
    payload = dict(
        profile="aeon.utc-tai.v1",
        version="1",
        authority="CTS:synthetic",
        release="1",
        epoch="1970-01-01T00:00:00 TAI",
        coverageStart=ZERO + "Z",
        coverageEndExclusive="1972-01-04T00:00:00Z",
        initialTaiMinusUtc=10,
        adjustments=[
            dict(effectiveDate="1972-01-02", adjustment=1),
            dict(effectiveDate="1972-01-03", adjustment=-1),
        ],
    )
    payload.update(updates)
    return dict(payload=payload, sha256=digest(payload))


MAP = mapping()
ALT = mapping(release="2", initialTaiMinusUtc=11)


def zone(initial, *changes):
    return dict(
        initialOffsetSeconds=str(initial),
        transitions=[dict(instant=t + "Z", offsetSeconds=str(o)) for t, o in changes],
    )


ZONES = {
    "Etc/UTC": zone(0),
    "Test/East": zone(3600),
    "Test/Seconds": zone(1172, (MID, 3600), (END, 0)),
    "Test/DST": zone(0, ("1972-01-01T01:00:00", 3600), ("1972-01-02T01:00:00", 0)),
    "Test/Fold": zone(0, (END, -3600)),
    "Test/BoundaryFold": zone(0, ("1972-01-01T01:00:00", 1), ("1972-01-01T01:00:01", 0)),
    "Test/DeletedGap": zone(0, (REMOVED, 3600)),
}


def tz(release="1"):
    data = dict(
        provider="cts:elapsed",
        release=release,
        coverage=dict(**{"from": "1971-12-30"}, untilExclusive="1972-01-06"),
    )
    return dict(data, sha256=digest(dict(data, zones=ZONES)))


TZ = tz()
TZ2 = tz("2")


def exact(c, e=0):
    if not c:
        e = 0
    while c and c % 10 == 0:
        c //= 10
        e += 1
    return dict(category="exactNumber", coefficient=str(c), exponent=str(e))


def amount(value, history=None):
    if isinstance(value, dict):
        return dict(number=value, history=history or NONE)
    v = dict(number=dict(category="finiteNumber", value=str(value)))
    if history:
        v["history"] = history
    return v


def claim(t, name="Etc/UTC"):
    return dict(datatype="wtc", text=t + "&" + name)


def candidate(t, o=0):
    return dict(instant=t + "Z", offsetSeconds=str(o))


def assessment(t=ZERO, name="Etc/UTC", utc=None, offset=0, choices=None, authority=TZ):
    z = t.endswith("Z")
    instant = utc or t.rstrip("Z")
    cs = [candidate(instant, offset)] if choices is None else choices
    selected = dict(cs[0], origin="zoneCandidate") if len(cs) == 1 else None
    return dict(
        record="assessment.v1",
        clockInterpretation="directUTC",
        claim=claim(t, name),
        profile="aeon.wtc.zone-resolution.v1",
        profileStatus="admitted",
        authorityAssessment="confirmed",
        authority=authority,
        canonicalZone=None,
        zoneMapping=(
            None
            if z
            else dict(
                cardinality=["zero", "one", "many"][min(2, len(cs))], candidates=cs, omittedOutOfRange="0"
            )
        ),
        offsetAgreement="notApplicable" if z else "absent",
        disposition="selected" if z or selected else "preserved",
        intrinsicInstant=t if z else None,
        selected=dict(candidate(instant), origin="intrinsic") if z else selected,
        projection=dict(local=instant, offsetSeconds="0", zone=name) if z else None,
        effectivePolicies=dict(
            conflictAuthority="preserve", disambiguation="preserve", gapPolicy="preserveClaim"
        ),
        intrinsicDisposition="retained" if z else "absent",
        diagnostics=[],
    )


def position(
    tai, t, name="Etc/UTC", offset=0, local=None, inserted=False, fraction="0", authority=TZ, table=MAP
):
    ident = {k: table["payload"][k] for k in ("profile", "version", "authority", "release", "epoch")}
    return dict(
        tai=exact(tai) if isinstance(tai, int) else tai,
        utc=t + "Z",
        local=local or t,
        fraction=fraction,
        leap="inserted" if inserted else "ordinary",
        offsetSeconds=str(offset),
        zone=name,
        timezoneAuthority=authority,
        mappingAuthority=dict(ident, sha256=table["sha256"]),
    )


def established(a, pos, **changes):
    v = dict(
        record="elapsedInstant.v1",
        assessment=a,
        resolution=BASE,
        original=pos,
        previousTimezone=None,
        previousMapping=None,
        current=pos,
        timezoneReassessment=False,
        utcMappingReassessment=False,
        gapAdjusted=False,
        history=NONE,
        lastShift=None,
    )
    return dict(v, **changes)


def work(a=0, m=0, v=0, vc=None):
    return dict(
        authority=str(a),
        mapping=str(m),
        verification=str(v),
        providerCallbacks=str(a),
        verifierCallbacks=str(v if vc is None else vc),
    )


def fail(reason, stage, location="root", **charges):
    return dict(outcome="diagnostic", reason=reason, stage=stage, location=location, work=work(**charges))


def limited(stage, location="root", **charges):
    return fail("resource_limit", stage, location, **charges)


def request(op, inputs, **policy):
    return dict(
        binding=BINDING, operation=op + "Elapsed", input=inputs, policy=dict(profile=PROFILE, **policy)
    )


def shift(operand, duration=0, **policy):
    return request(
        "shift",
        dict(source=operand, duration=duration if isinstance(duration, dict) else amount(duration)),
        **policy
    )


def diff(left, right, **policy):
    return request("difference", dict(left=left, right=right), **policy)


def success(value, charges, **sides):
    return dict(
        outcome="value",
        operation="differenceElapsed" if sides else "shiftElapsed",
        value=value,
        metadata=dict(profile=PROFILE, unit="SI-second", evaluation="exact-for-operands", **sides),
        work=charges,
    )


def shifted(src, duration, target, charges=None):
    bundle = duration if isinstance(duration, dict) else amount(duration)
    history = APPROX if APPROX in (src["history"], bundle.get("history")) else NONE
    return success(dict(src, current=target, lastShift=bundle, history=history), charges or work(2, 3))


def difference(l, r, number, charges=None):
    return success(
        amount(number, APPROX if APPROX in (l["history"], r["history"]) else NONE),
        charges or work(2, 3),
        left=l,
        right=r,
    )


def step(req, result, limits=None, **options):
    fixture = dict(request=req, limits=limits or {}, **options)
    if isinstance(req, str):
        fixture["raw"] = fixture.pop("request")
    return dict(
        fixture=fixture, expected=dict(result=result, handle=result.get("operation") == "shiftElapsed")
    )


def suites():
    groups = {}

    def case(group, key, *steps):
        groups.setdefault(group, []).append(dict(id=group + "-" + key, steps=list(steps)))

    def one(group, key, req, result, limits=None, **opts):
        case(group, key, step(req, result, limits, **opts))

    def setup(key, table=MAP, ok=False, **opts):
        case(
            "configuration",
            key,
            dict(fixture=dict(configuration=table, **opts), expected=dict(configured=ok)),
        )

    setup("pinned", ok=True)
    setup("trusted-adapter", ok=True, trust="verified")
    setup("trust-denied", trust="reject")
    setup("untrusted-self-digest", trust="unavailable")
    setup("wrong-pin", pin="0" * 64)
    setup("digest-tamper", dict(MAP, sha256="f" * 64))
    setup("unknown-envelope-field", dict(MAP, extension=True))
    setup("unknown-payload-field", mapping(extra="unknown"))
    setup("invalid-midnight", mapping(coverageStart="1972-01-01T00:00:01Z"))
    setup("before-modern-era", mapping(coverageStart="1971-12-31T00:00:00Z"))
    setup("empty-coverage", mapping(coverageEndExclusive=ZERO + "Z"))
    setup("invalid-calendar", mapping(coverageEndExclusive="1972-02-30T00:00:00Z"))
    events = MAP["payload"]["adjustments"]
    for k, events2 in [
        ("duplicate", events * 2),
        ("unordered", events[::-1]),
        ("at-start", [dict(events[0], effectiveDate="1972-01-01")]),
        ("after-end", [dict(events[0], effectiveDate="1972-01-05")]),
    ]:
        setup(k, mapping(adjustments=events2))
    for i, n in enumerate([0, 2, -2, True]):
        setup("invalid-change-" + str(i), mapping(adjustments=[dict(events[0], adjustment=n)]))
    setup("overflow", mapping(initialTaiMinusUtc=2147483647))
    setup("event-at-exclusive-end", mapping(coverageEndExclusive=END + "Z"), True)
    setup("unicode-jcs", mapping(authority="Test/é"), True)
    for k, n in [
        ("adjustments", 2),
        ("canonicalBytes", len(compact(MAP["payload"]))),
        ("rawBytes", len(compact(MAP))),
        ("verificationWork", 1),
    ]:
        for delta in [-1, 0]:
            setup("setup-" + k + str(delta), ok=delta == 0, trust="verified", limits={k: n + delta})

    first = established(assessment(), position(M1, ZERO))
    last = established(assessment(LAST), position(M2 - 2, LAST))
    midnight = established(assessment(MID), position(M2, MID))
    end = established(assessment(END), position(M3, END))
    leap = position(M2 - 1, LAST, inserted=True)
    leap_result = shifted(last, 1, leap)
    zero = shifted(first, 0, first["current"])
    req = shift(claim(ZERO))
    one("timeline", "identity", req, zero)
    one("timeline", "insert", shift(claim(LAST), 1), leap_result)
    one("timeline", "across-insertion", shift(claim(LAST), 2), shifted(last, 2, midnight["current"]))
    one("timeline", "back-into-insertion", shift(claim(MID), -1), shifted(midnight, -1, leap))
    for key, x, y, n in [
        ("long-day", midnight, first, 86401),
        ("short-day", end, midnight, 86399),
        ("left-minus-right", last, midnight, -2),
        ("both-events", end, first, 172800),
    ]:
        one(
            "timeline",
            key,
            diff(x["assessment"]["claim"], y["assessment"]["claim"]),
            difference(x, y, exact(n)),
        )
    before = "1972-01-02T23:59:58"
    pre = established(assessment(before), position(M3 - 1, before))
    one("timeline", "across-deletion", shift(claim(before), 1), shifted(pre, 1, end["current"]))
    one(
        "timeline",
        "deleted",
        shift(claim(REMOVED)),
        fail("nonexistent_utc_coordinate", "selection", "source", a=1, m=1),
    )
    one(
        "timeline",
        "deleted-z",
        shift(claim(REMOVED + "Z")),
        fail("nonexistent_utc_coordinate", "selection", "source", m=1),
    )
    one(
        "timeline",
        "z-anchor",
        shift(claim(ZERO + "Z")),
        shifted(established(assessment(ZERO + "Z"), first["current"]), 0, first["current"]),
    )
    one(
        "timeline",
        "high-precision",
        shift(claim(ZERO), "1e-12"),
        shifted(first, "1e-12", position(exact(M1 * 10**12 + 1, -12), ZERO, fraction="000000000001")),
    )
    for key, t, source, secs in [
        ("positive-transition", LAST, last, 2),
        ("negative-transition", before, pre, 1),
    ]:
        name = "Test/Seconds"
        local = "1972-01-02T00:19:31" if t == LAST else "1972-01-03T00:59:58"
        off = 1172 if t == LAST else 3600
        src = established(
            assessment(local, name, t, off), position(M2 - 2 if t == LAST else M3 - 1, t, name, off, local)
        )
        target = (
            position(M2, MID, name, 3600, "1972-01-02T01:00:00") if t == LAST else position(M3, END, name)
        )
        if t == before:
            # The rollback repeats 00:59:58. Bind the first occurrence to cross midnight.
            raw = assessment(local, name, choices=[candidate(before, 3600), candidate(local)])
            src = established(raw, src["current"], resolution=dict(BASE, disambiguation="earlier"))
            one(
                "timeline",
                "rollback-preserved",
                shift(claim(local, name), secs),
                fail("unresolved_instant", "selection", "source", a=1, m=2),
            )
            one(
                "timeline",
                key,
                shift(claim(local, name), secs, source=dict(disambiguation="earlier")),
                shifted(src, secs, target, work(2, 4)),
            )
        else:
            one("timeline", key, shift(claim(local, name), secs), shifted(src, secs, target))
        if t == LAST:
            target = position(exact((M2 - 1) * 10 + 5, -1), LAST, name, 1172, local, True, "5")
            one(
                "timeline",
                "insert-historical-offset",
                shift(claim(local, name), "1.5"),
                shifted(src, "1.5", target),
            )
    other = established(
        assessment("1972-01-01T01:00:00", "Test/East", ZERO, 3600, authority=TZ2),
        position(M1, ZERO, "Test/East", 3600, "1972-01-01T01:00:00", authority=TZ2),
    )
    one(
        "timeline",
        "different-zones-authorities",
        diff(claim(ZERO), other["assessment"]["claim"]),
        difference(first, other, exact(0)),
        resolvers={"right": "2"},
    )

    setup("epoch-excluded", mapping(initialTaiMinusUtc=-63072000))
    setup("after-epoch", mapping(initialTaiMinusUtc=-63071999), True)
    setup("positive-at-end", mapping(coverageEndExclusive=MID + "Z", adjustments=events[:1]), True)
    one(
        "timeline",
        "epoch-neighbor",
        shift(claim(ZERO), "0e1000000"),
        shifted(first, "0e1000000", first["current"]),
    )
    one("limits", "zero-exponent-too-large", shift(claim(ZERO), "0e1000001"), limited("operand", "duration"))
    one("limits", "zero-exponent-width", shift(claim(ZERO), "0e00000000"), limited("operand", "duration"))

    gap = claim("1972-01-01T01:30:00", "Test/DST")
    gap_policy = dict(action="nextValid", fractionScale="0")
    gap_req = shift(gap, source=dict(gap=gap_policy))
    one("resolution", "gap", shift(gap), fail("zone_gap", "selection", "source", a=1))
    one(
        "resolution",
        "gap-two-unit-guard",
        gap_req,
        limited("resolution", "source", a=1),
        {"authorityWork": 2},
    )
    gap_pos = position(M1 + 3600, "1972-01-01T01:00:00", "Test/DST", 3600, "1972-01-01T02:00:00")
    raw_gap = assessment("1972-01-01T01:30:00", "Test/DST", choices=[])
    adjusted = established(raw_gap, gap_pos, resolution=dict(BASE, gap=gap_policy), gapAdjusted=True)
    one("resolution", "authorized-gap", gap_req, shifted(adjusted, 0, gap_pos, work(4, 3)))
    one(
        "resolution",
        "gap-to-deletion",
        shift(claim("1972-01-03T00:15:00", "Test/DeletedGap"), source=dict(gap=gap_policy)),
        fail("nonexistent_utc_coordinate", "selection", "source", a=3, m=1),
    )
    fold = "1972-01-02T01:30:00"
    foldclaim = claim(fold, "Test/DST")
    early = "1972-01-02T00:30:00"
    raw = assessment(fold, "Test/DST", choices=[candidate(early, 3600), candidate(fold)])
    one(
        "resolution",
        "preserved-overlap",
        shift(foldclaim),
        fail("unresolved_instant", "selection", "source", a=1, m=2),
    )
    one(
        "resolution",
        "overlap-phase-guard",
        shift(foldclaim),
        limited("mapping", "source", a=1),
        dict(mappingWork=1),
    )
    for mode, instant, index, off in [("earlier", early, 1800, 3600), ("later", fold, 5400, 0)]:
        sel = established(
            raw,
            position(M2 + index, instant, "Test/DST", off, fold),
            resolution=dict(BASE, disambiguation=mode),
        )
        one(
            "resolution",
            "select-" + mode,
            shift(foldclaim, source=dict(disambiguation=mode)),
            shifted(sel, 0, sel["current"], work(2, 4)),
        )
    one(
        "resolution",
        "overlap-unselected-capacity",
        # 63161000 normalizes to 63161, but 63164600 to 631646.
        shift(claim("1972-01-02T01:43:09", "Test/DST"), source=dict(disambiguation="earlier")),
        limited("mapping", "source", a=1, m=2),
        dict(coefficientDigits=5),
    )
    # Local 23:59:59 has two UTC occurrences. The first is deleted.
    fold_src = claim(REMOVED, "Test/Fold")
    selected = shift(claim(REMOVED + "+00:00", "Test/Fold"))
    one(
        "resolution",
        "bound-deleted",
        selected,
        fail("nonexistent_utc_coordinate", "selection", "source", a=1, m=1),
    )
    raw_del = assessment(
        REMOVED, "Test/Fold", choices=[candidate(REMOVED), candidate("1972-01-03T00:59:59", -3600)]
    )
    survivor = position(M3 + 3599, "1972-01-03T00:59:59", "Test/Fold", -3600, REMOVED)
    one(
        "resolution",
        "remaining-occurrence",
        shift(fold_src),
        shifted(established(raw_del, survivor), 0, survivor, work(2, 4)),
    )
    for k, t, n in [("first", ZERO, 1), ("last", REMOVED, 2)]:
        # Fold around Jan 3. A mapping beginning Jan 3 excludes its first occurrence.
        table = (
            mapping(coverageStart=END + "Z", adjustments=[])
            if k == "first"
            else mapping(coverageEndExclusive=END + "Z")
        )
        one(
            "resolution",
            "coverage-" + k,
            shift(fold_src),
            fail("authority_coverage_unavailable", "mapping", "source", a=1, m=n),
            dict(coefficientDigits=1),
            mapping=table,
        )
    one(
        "resolution",
        "coverage-before-capacity",
        shift(claim("1972-01-02T23:30:00", "Test/Fold")),
        fail("authority_coverage_unavailable", "mapping", "source", a=1, m=2),
        dict(coefficientDigits=1),
        mapping=mapping(coverageEndExclusive=END + "Z"),
    )
    one(
        "resolution",
        "zone-missing",
        shift(claim(ZERO, "Test/Missing")),
        fail("zone_unavailable", "resolution", "source", a=1),
    )
    one(
        "resolution",
        "offset-conflict",
        shift(claim("1972-01-01T10:00:00+01:00")),
        fail("offset_zone_conflict", "selection", "source", a=1, m=2),
    )
    one(
        "resolution",
        "explicit-overlap-unused",
        shift(claim(ZERO), source=dict(disambiguation="earlier")),
        shifted(dict(first, resolution=dict(BASE, disambiguation="earlier")), 0, first["current"]),
    )

    for key, src, settings in [
        ("absent", claim(ZERO), dict(conflictAuthority="reject")),
        ("unknown", claim(ZERO + "-00:00"), dict(conflictAuthority="reject")),
        ("fixed", first, dict(disambiguation="later")),
    ] + [("z-" + k, claim(ZERO + "Z"), {k: v}) for k, v in BASE.items()]:
        one(
            "admission",
            "policy-" + key,
            shift(src, source=settings),
            fail("invalid_policy", "policy", "policy"),
        )
    one(
        "admission",
        "later-malformed",
        diff(claim(ZERO, "Test/Missing"), {}),
        fail("invalid_operand", "operand", "right"),
    )
    one(
        "admission",
        "left-stops",
        diff(claim(ZERO, "Test/Missing"), claim(ZERO)),
        fail("zone_unavailable", "resolution", "left", a=1),
    )
    one(
        "admission",
        "malformed-before-domain",
        diff(dict(datatype="wtc", text=ZERO + "Z"), {}),
        fail("invalid_operand", "operand", "right"),
    )
    one(
        "admission",
        "duration-before-gap",
        shift(gap, "1.2.3"),
        fail("invalid_operand", "operand", "duration"),
    )
    one(
        "admission",
        "normalized-pair",
        shift(claim(ZERO), amount(dict(exact(1), coefficient="10"))),
        fail("invalid_operand", "operand", "duration"),
    )
    for k, v in [
        ("authored-leap", "1972-01-01T23:59:60Z&Etc/UTC"),
        ("bare-z", ZERO + "Z"),
        ("offset-only", ZERO + "+01:00"),
        ("reduced", "1972-01-01T00:00&Etc/UTC"),
    ]:
        one(
            "admission",
            k,
            shift(dict(datatype="wtc", text=v)),
            fail("unsupported_domain", "domain", "source"),
        )
    one("admission", "missing-profile", dict(req, policy={}), fail("invalid_policy", "policy", "policy"))
    one("admission", "context-profile", dict(req, policy={}), zero, profile=PROFILE)
    one(
        "admission",
        "misspelled",
        dict(req, policy={"profle": PROFILE}),
        fail("invalid_policy", "policy", "policy"),
    )
    one(
        "admission",
        "profile",
        dict(req, policy={"profile": "other"}),
        fail("unsupported_profile", "policy", "policy"),
    )
    for k, f, v in [
        ("binding", "unsupported_binding", "wrong"),
        ("operation", "unsupported_operation", "other"),
    ]:
        one("admission", k, dict(req, **{k: v}), fail(f, "shape"))
    one("admission", "shape", dict(req, extra=True), fail("invalid_request", "shape"))
    one("admission", "duplicate", '{"policy":{}, "policy":{}}', fail("invalid_request", "admission"))
    one("admission", "syntax", "[", fail("invalid_request", "admission"))
    one("admission", "raw-success", compact(req).decode(), zero)
    one("admission", "unknown-field-scalar", dict(req, extra=1), fail("invalid_request", "admission"))
    one(
        "admission",
        "rational",
        shift(
            claim(ZERO),
            amount(dict(category="exactRational", coefficient="1", exponent="0", denominator="3")),
        ),
        fail("unsupported_domain", "domain", "duration"),
    )
    for key, duration in [("past", -1), ("exact-end", M4 - M1), ("compact-huge", "1e1000000")]:
        one(
            "limits",
            key,
            shift(claim(ZERO), duration),
            fail("authority_coverage_unavailable", "coverage", "result", a=1, m=2),
            dict(workspaceDigits=0),
        )
    for key, limits, stage, loc, a, m in [
        ("no-work", dict(authorityWork=0), "resolution", "source", 0, 0),
        ("no-map", dict(mappingWork=0), "mapping", "source", 1, 0),
        ("no-coverage", dict(mappingWork=1), "coverage", "result", 1, 1),
        ("no-reverse", dict(mappingWork=2), "mapping", "result", 1, 2),
        ("no-projection", dict(authorityWork=1), "projection", "result", 1, 3),
        ("input-capacity", dict(coefficientDigits=6), "mapping", "source", 1, 1),
        ("depth", dict(depth=1), "admission", "root", 0, 0),
        ("nodes", dict(nodes=1), "admission", "root", 0, 0),
        ("text", dict(textBytes=1), "admission", "root", 0, 0),
        ("response", dict(authorityResponseBytes=1), "resolution", "source", 1, 0),
        ("candidate", dict(candidatesPerQuery=0), "resolution", "source", 1, 0),
        ("total-response", dict(authorityResponseBytesTotal=1), "resolution", "source", 1, 0),
    ]:
        one("limits", key, req, limited(stage, loc, a=a, m=m), limits)
    for key, obj, limit, n, refusal in [
        ("raw", compact(req).decode(), "rawInputBytes", len(compact(req)), limited("admission")),
        ("logical", req, "logicalRequestBytes", len(compact(req)), limited("admission")),
        ("output", req, "resultBytes", len(compact(zero)), limited("output", "result", a=2, m=3)),
    ]:
        one("limits", key + "-short", obj, refusal, {limit: n - 1})
        one("limits", key + "-exact", obj, zero, {limit: n})
    one("limits", "no-alignment", req, zero, dict(workspaceDigits=0))
    one(
        "limits",
        "cancel",
        diff(claim(ZERO), claim(ZERO)),
        difference(first, first, exact(0)),
        dict(workspaceDigits=0),
    )
    for n in (8, 9):
        one(
            "limits",
            "workspace-" + str(n),
            shift(claim(ZERO), 1),
            (
                limited("arithmetic", "result", a=1, m=2)
                if n == 8
                else shifted(first, 1, position(M1 + 1, "1972-01-01T00:00:01"))
            ),
            dict(workspaceDigits=n),
        )
    one(
        "limits",
        "normalized-output",
        shift(claim(ZERO), 1),
        limited("arithmetic", "result", a=1, m=2),
        dict(coefficientDigits=7),
    )
    one(
        "limits",
        "duration-precision",
        shift(claim(ZERO), "0.001"),
        limited("operand", "duration"),
        dict(fractionDigits=2),
    )

    conflict = shift(claim("1972-01-01T00:30:00+01:00"), source=dict(conflictAuthority="temporal"))
    one("resolution", "open-conflict-guard", conflict, limited("mapping", "source", a=1), dict(mappingWork=1))
    one(
        "resolution",
        "open-conflict-earliest",
        conflict,
        fail("authority_coverage_unavailable", "mapping", "source", a=1, m=1),
    )
    one(
        "limits",
        "difference-workspace",
        diff(claim(MID), claim(LAST)),
        limited("arithmetic", "result", a=2, m=3),
        dict(workspaceDigits=8),
    )
    for key, settings, reason in [
        ("no-verifier", {}, "untrusted_provenance"),
        ("negative", dict(verify="reject"), "untrusted_provenance"),
        ("malformed", dict(verify="malformed"), "invalid_verifier_response"),
        ("exception", dict(verify="throw"), "verifier_failure"),
    ]:
        one("trust", key, shift(first), fail(reason, "trust", "source", v=int(bool(settings))), **settings)
    one(
        "trust",
        "rejected-even-if-reassess",
        shift(first),
        fail("untrusted_provenance", "trust", "source", v=1),
        verify="reject",
        reassess=True,
    )
    one(
        "trust",
        "assessment",
        shift(raw_gap, source=dict(gap=gap_policy)),
        shifted(adjusted, 0, gap_pos, work(3, 3, 1)),
        verify="accept",
    )
    closed = shift(first["assessment"], source=dict(disambiguation="earlier"))
    one(
        "trust",
        "trust-before-open-check",
        closed,
        fail("untrusted_provenance", "trust", "source", v=1),
        verify="reject",
    )
    one("trust", "closed-decision", closed, fail("invalid_policy", "policy", "policy", v=1), verify="accept")
    for key, limit, v in [
        ("verificationWork", 0, 0),
        ("verificationInputBytes", 1, 0),
        ("verificationResponseBytes", 1, 1),
    ]:
        one("trust", key, shift(first), limited("trust", "source", v=v), {key: limit}, verify="accept")
    one(
        "trust",
        "repeated",
        diff(first, first),
        difference(first, first, exact(0), work(0, 1, 2)),
        verify="accept",
    )
    one(
        "trust",
        "cumulative-verification",
        diff(first, first),
        limited("trust", "right", v=1),
        dict(verificationWork=1),
        verify="accept",
    )
    one(
        "trust",
        "mismatch",
        shift(midnight),
        fail("assessment_context_mismatch", "trust", "source", v=1),
        mapping=ALT,
        verify="accept",
    )
    one(
        "trust",
        "reuse-unchanged",
        shift(first),
        shifted(first, 0, first["current"], work(1, 2, 1)),
        verify="accept",
        reassess=True,
    )
    for change_map, change_zone, key in [
        (True, False, "mapping"),
        (False, True, "zone"),
        (True, True, "both"),
    ]:
        newtable = ALT if change_map else MAP
        newtz = TZ2 if change_zone else TZ
        # On ALT the same TAI coordinate is the inserted second, one second earlier in UTC.
        pos = position(M2, LAST if change_map else MID, inserted=change_map, authority=newtz, table=newtable)
        updated = dict(
            midnight,
            current=pos,
            previousMapping=midnight["current"] if change_map else None,
            previousTimezone=midnight["current"] if change_zone else None,
            timezoneReassessment=change_zone,
            utcMappingReassessment=change_map,
        )
        one(
            "trust",
            "replace-" + key,
            shift(midnight),
            shifted(updated, 0, pos, work(2, 2 + int(change_map), 1)),
            verify="accept",
            reassess=True,
            mapping=newtable,
            resolvers={"source": newtz["release"]},
        )
    for fault, reason in [("throw", "provider_failure"), ("malformed", "invalid_provider_response")]:
        one("trust", "provider-" + fault, req, fail(reason, "resolution", "source", a=1), provider=fault)
    for stop, reason in [("cancel", "cancelled"), ("deadline", "deadline_exceeded"), ("both", "cancelled")]:
        one("trust", stop, req, fail(reason, "execution", a=2, m=3), stopAtPublication=stop)
    case(
        "chains",
        "leap-native",
        step(shift(claim(LAST), 1), leap_result),
        step(
            shift(None, 1),
            shifted(leap_result["value"], 1, midnight["current"], work(1, 2)),
            reuse={"source": "handle"},
        ),
        step(
            diff(None, None),
            difference(
                shifted(leap_result["value"], 1, midnight["current"])["value"],
                shifted(leap_result["value"], 1, midnight["current"])["value"],
                exact(0),
                work(0, 1),
            ),
            reuse={"left": "handle", "right": "handle"},
        ),
    )
    case(
        "chains",
        "portable-leap",
        step(shift(claim(LAST), 1), leap_result),
        step(
            shift(None, -1),
            shifted(leap_result["value"], -1, last["current"], work(1, 2, 1)),
            reuse={"source": "portable"},
            verify="accept",
        ),
    )
    case(
        "chains",
        "difference-as-duration",
        step(diff(claim(MID), claim(LAST)), difference(midnight, last, exact(2))),
        step(
            shift(claim(LAST)),
            shifted(last, amount(exact(2)), midnight["current"]),
            reuse={"duration": "number"},
        ),
    )
    history = amount("0.125", APPROX)
    moved = shifted(first, history, position(exact(M1 * 1000 + 125, -3), ZERO, fraction="125"))
    case(
        "chains",
        "sticky-zero",
        step(shift(claim(ZERO), history), moved),
        step(
            diff(None, None),
            difference(moved["value"], moved["value"], exact(0), work(0, 1)),
            reuse={"left": "handle", "right": "handle"},
        ),
    )
    case(
        "chains",
        "reused-input-limit",
        step(shift(claim(ZERO), history), moved),
        step(shift(None), limited("operand", "source"), dict(fractionDigits=2), reuse={"source": "handle"}),
    )
    materialized = dict(
        record="materialization.v1",
        assessment=raw_gap,
        target=dict(kind="temporal", datatype="wtc", text="1972-01-01T02:00:00+01:00&Test/DST", authority=TZ),
        outputPolicy=gap_policy,
        transformations=["nextValid"],
        losses=[],
    )
    one(
        "trust",
        "authorized-materialization",
        shift(materialized),
        shifted(adjusted, 0, gap_pos, work(1, 3, 2)),
        verify="accept",
    )
    one(
        "trust",
        "two-proof-budget",
        shift(materialized),
        limited("trust", "source"),
        dict(verificationWork=1),
        verify="accept",
    )
    one(
        "trust",
        "failed-second-proof",
        shift(materialized),
        fail("untrusted_provenance", "trust", "source", v=2),
        verify="rejectProof",
    )
    null = dict(
        materialized,
        target=dict(kind="typedNull", datatype="null", of="datetime", reason="zone_gap", authority=TZ),
        outputPolicy=dict(action="null", nullType="datetime", reason="zone_gap"),
        transformations=["typedNull"],
    )
    one("trust", "null-not-instant", shift(null), fail("unsupported_domain", "domain", "source"))
    one(
        "trust",
        "repeated-cached",
        diff(first, first),
        difference(first, first, exact(0), work(0, 1, 2, 1)),
        verify="accept",
        cache=True,
    )
    one(
        "resolution",
        "unknown-policy-gap",
        shift(
            claim("1972-01-01T01:30:00-00:00", "Test/DST"),
            source=dict(disambiguation="later", gap=dict(action="reject")),
        ),
        fail("zone_gap", "selection", "source", a=1),
    )
    one(
        "resolution",
        "bound-known-offset",
        shift(
            claim("1972-01-01T00:00:00+00:00"),
            source=dict(disambiguation="earlier", gap=dict(action="reject"), conflictAuthority="reference"),
        ),
        limited("coverage", "result", a=1, m=1),
        dict(mappingWork=1),
    )
    one(
        "resolution",
        "unknown-overlap",
        shift(claim(fold + "-00:00", "Test/DST"), source=dict(disambiguation="reject")),
        fail("unresolved_instant", "selection", "source", a=1, m=2),
    )
    one(
        "resolution",
        "previous-valid",
        shift(gap, source=dict(gap=dict(action="previousValid", fractionScale="0"))),
        limited("coverage", "result", a=3, m=1),
        dict(mappingWork=1),
    )
    one(
        "resolution",
        "unavailable-authority",
        req,
        fail("authority_unavailable", "resolution", "source"),
        provider="unavailable",
    )
    one(
        "limits",
        "total-candidates",
        diff(claim(ZERO), claim(ZERO)),
        limited("resolution", "right", a=2, m=1),
        dict(candidatesTotal=1),
    )
    one(
        "limits",
        "authority-shared",
        diff(claim(ZERO), claim(ZERO)),
        limited("resolution", "right", a=1, m=1),
        dict(authorityWork=1),
    )
    one(
        "limits",
        "verify-total-response",
        diff(first, first),
        limited("trust", "right", v=2),
        dict(verificationResponseBytesTotal=len(compact(dict(verified=True)))),
        verify="accept",
    )
    one(
        "limits",
        "verify-total-input",
        diff(first, first),
        limited("trust", "right", v=1),
        dict(verificationInputBytesTotal=len(compact(dict(record=first, evidence="cts")))),
        verify="accept",
    )
    one(
        "limits",
        "raw-output",
        compact(req).decode(),
        limited("output", "result", a=2, m=3),
        dict(rawOutputBytes=len(compact(zero)) - 1),
    )
    one(
        "limits",
        "amount-width",
        shift(claim(ZERO), "0.00"),
        limited("operand", "duration"),
        dict(numericCharacters=3),
    )
    one(
        "limits",
        "output-not-input",
        shift(claim(ZERO), "0.00"),
        shifted(first, "0.00", first["current"]),
        dict(fractionDigits=2),
    )
    for stop in ["cancel", "deadline"]:
        one(
            "trust",
            "initial-" + stop,
            req,
            fail("cancelled" if stop == "cancel" else "deadline_exceeded", "execution"),
            stopAtEntry=stop,
        )
    # A one-second jump immediately followed by a rollback creates two valid boundary occurrences.
    one(
        "resolution",
        "ambiguous-gap-boundary",
        shift(claim("1972-01-01T01:00:00", "Test/BoundaryFold"), source=dict(gap=gap_policy)),
        fail("ambiguous_gap_boundary", "selection", "source", a=3, m=2),
    )

    return groups
