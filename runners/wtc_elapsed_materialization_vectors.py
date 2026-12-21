"""Mutable materialization programs. Explicit literal oracles, no provider imports."""

from copy import deepcopy
import wtc_elapsed_vectors as e

LANE = e.LANE + "-materialization"
BINDING = "aeonic.operations.temporal.wtc-elapsed-materialization.v1"
PROFILE = "aeon.wtc.elapsed-materialization.v1"
CAPABILITY = "Aeonic.Operations.Temporal.WTC.ElapsedMaterialization"
LOCAL, UTC = "local-wtc", "utc-wtc"
FIRST = e.established(e.assessment(), e.position(e.M1, e.ZERO))
LAST = e.established(e.assessment(e.LAST), e.position(e.M2 - 2, e.LAST))
LEAP = e.shifted(LAST, 1, e.position(e.M2 - 1, e.LAST, inserted=True))
MID = e.position(e.M2, e.MID)
TEXT = e.ZERO + "+00:00&Etc/UTC"
INSERTED = "1972-01-01T23:59:60Z&Etc/UTC"


def pair(record):
    return {k: record["current"][k] for k in ("mappingAuthority", "timezoneAuthority")}


def request(record=FIRST, form=LOCAL, scale="minimal"):
    return dict(
        binding=BINDING,
        operation="materializeElapsed",
        input=dict(instant=record),
        policy=dict(profile=PROFILE, form=form, fractionScale=scale),
    )


def success(req, text, v=1):
    policy = req["policy"]
    return dict(
        outcome="value",
        operation="materializeElapsed",
        value=dict(literal=dict(datatype="wtc", text=text), instant=req["input"]["instant"]),
        metadata=dict(
            profile=PROFILE,
            form=policy["form"],
            fractionScale=policy["fractionScale"],
            evaluation="exact-for-operands",
        ),
        work=e.work(v=v),
    )


def step(req, result, limits=None, **controls):
    fixture = dict(limits=limits or {}, verify="accept")
    fixture.update(controls)
    fixture["raw" if isinstance(req, str) else "request"] = req
    return dict(fixture=fixture, expected=dict(result=result, handle=result["outcome"] == "value"))


def size(value):
    return len(e.compact(value))


def fraction(digits):
    pos = e.position(e.exact(e.M1 * 10 ** len(digits) + int(digits), -len(digits)), e.ZERO, fraction=digits)
    return e.shifted(FIRST, e.amount("0." + digits, e.APPROX), pos)["value"]


def cases():
    suites = {}

    def case(group, key, *steps):
        suites.setdefault(group, []).append(dict(id=group + "-" + key, steps=list(steps)))

    def one(group, key, req, result, limits=None, **controls):
        case(group, key, step(req, result, limits, **controls))

    def literal(key, record, text, form=LOCAL, scale="minimal", **controls):
        req = request(record, form, scale)
        one("literal", key, req, success(req, text), **controls)

    unrep = e.fail("unrepresentable_result", "output", "result", v=1)
    req = request()
    ok = success(req, TEXT)
    literal("local-zero", FIRST, TEXT)
    literal("utc-zero", FIRST, e.ZERO + "Z&Etc/UTC", UTC)
    for i in range(10):
        literal(
            "scale-" + str(i), FIRST, e.ZERO + ("." + "0" * i if i else "") + "+00:00&Etc/UTC", scale=str(i)
        )
    for digits, scale, out in [
        ("125", "minimal", "125"),
        ("125", "4", "1250"),
        ("000000001", "9", "000000001"),
        ("33", "2", "33"),
    ]:
        literal(
            "fraction-" + digits + "-" + scale,
            fraction(digits),
            e.ZERO + "." + out + "+00:00&Etc/UTC",
            scale=scale,
        )
    for form in (LOCAL, UTC):
        one("literal", "short-" + form, request(fraction("125"), form, "2"), unrep)
        one("literal", "ten-" + form, request(fraction("0000000001"), form), unrep)
    east = "Test/East"
    local = "1972-01-02T00:59:59"
    src = e.established(
        e.assessment(local, east, e.LAST, 3600), e.position(e.M2 - 2, e.LAST, east, 3600, local)
    )
    inserted = e.shifted(src, 1, e.position(e.M2 - 1, e.LAST, east, 3600, local, True))["value"]
    literal("east", src, local + "+01:00&Test/East")
    literal("east-utc", src, e.LAST + "Z&Test/East", UTC)
    literal("east-insertion", inserted, "1972-01-02T00:59:60+01:00&Test/East")
    literal("east-insertion-utc", inserted, "1972-01-01T23:59:60.000Z&Test/East", UTC, "3")
    # Synthetic verifier vouches for this additional alias and west projection.
    alias = "Test/WestAlias"
    west = "1971-12-31T20:30:00"
    pin = dict(e.TZ, provider="cts:alias", sha256="a" * 64)
    assessment = dict(e.assessment(west, alias, e.ZERO, -12600, authority=pin), canonicalZone="Test/West")
    west_record = e.established(assessment, e.position(e.M1, e.ZERO, alias, -12600, west, authority=pin))
    literal("alias", west_record, west + "-03:30&" + alias, allow=[pair(west_record)])
    literal("alias-utc", west_record, e.ZERO + "Z&" + alias, UTC, allow=[pair(west_record)])
    zone = "Test/Seconds"
    clock = "1972-01-02T00:19:31"
    historical = e.established(
        e.assessment(clock, zone, e.LAST, 1172), e.position(e.M2 - 2, e.LAST, zone, 1172, clock)
    )
    leap = e.shifted(
        historical, "1.5", e.position(e.exact((e.M2 - 1) * 10 + 5, -1), e.LAST, zone, 1172, clock, True, "5")
    )["value"]
    for key, record, utc in [
        ("seconds", historical, e.LAST),
        ("leap-seconds", leap, "1972-01-01T23:59:60.5"),
    ]:
        one("literal", key, request(record), unrep)
        literal(key + "-utc", record, utc + "Z&" + zone, UTC)

    bad = e.fail("invalid_request", "admission")
    shape = e.fail("invalid_request", "shape")
    policy = e.fail("invalid_policy", "policy", "policy")
    invalid = e.fail("invalid_operand", "operand", "instant")
    raw = e.compact(req).decode()
    one("admission", "raw", raw, ok)
    one("admission", "duplicate", '{"bind\\u0069ng":"x",' + raw[1:], bad)
    one("admission", "invalid-json", raw + "!", bad)
    one("admission", "number", raw.replace('"minimal"', "1"), bad)
    one("admission", "extra", dict(req, handle="x"), shape)
    one("admission", "extra-input", dict(req, input=dict(req["input"], authority=True)), shape)
    one("admission", "binding", dict(req, binding="v2"), e.fail("unsupported_binding", "shape"))
    one(
        "admission",
        "operation",
        dict(req, operation="shiftElapsed"),
        e.fail("unsupported_operation", "shape"),
    )
    one("admission", "disabled", req, e.fail("unsupported_capability", "shape"), disabled=True)
    for key in req["policy"]:
        p = dict(req["policy"])
        del p[key]
        one("policy", "missing-" + key, dict(req, policy=p), policy)
        if key == "profile":
            one("policy", "context", dict(req, policy=p), ok, profile=PROFILE)
    one("policy", "override", req, ok, profile="other")
    one(
        "policy",
        "unsupported",
        dict(req, policy=dict(req["policy"], profile="other")),
        e.fail("unsupported_profile", "policy", "policy"),
        profile=PROFILE,
    )
    for i, p in enumerate(
        [
            dict(form="auto"),
            dict(fractionScale="10"),
            dict(fractionScale="00"),
            dict(fractionScale=None),
            dict(reassess=True),
            dict(round=True),
        ]
    ):
        one("policy", "bad-" + str(i), dict(req, policy=dict(req["policy"], **p)), policy)
    one("policy", "before-operand", dict(req, policy={}, input=dict(instant=None)), policy)
    pos = FIRST["current"]
    for key, value in [
        ("extra", True),
        ("zone", "Test/East"),
        ("local", e.MID),
        ("utc", "1972-02-31T00:00:00Z"),
        ("fraction", "10"),
        ("leap", "inserted"),
        ("tai", e.exact(e.M1) | {"coefficient": "01"}),
    ]:
        one("operand", key, request(dict(FIRST, current=dict(pos, **{key: value}))), invalid)
    for key, value in [
        ("flag", dict(FIRST, timezoneReassessment=True)),
        ("handle", dict(FIRST, handle="x")),
        ("claim", e.claim(e.ZERO)),
        ("missing", None),
    ]:
        one("operand", key, request(value), invalid)

    mismatch = e.fail("assessment_context_mismatch", "trust", "instant", v=1)
    for mode, reason in [
        ("unavailable", "untrusted_provenance"),
        ("reject", "untrusted_provenance"),
        ("throw", "verifier_failure"),
        ("malformed", "invalid_verifier_response"),
        ("extra", "invalid_verifier_response"),
    ]:
        one(
            "trust",
            mode,
            request(fraction("0000000001")),
            e.fail(reason, "trust", "instant", v=int(mode != "unavailable")),
            verify=mode,
            allow=[],
        )
    one("trust", "empty", request(historical), mismatch, allow=[])
    updated = e.position(e.M2, e.LAST, inserted=True, authority=e.TZ2, table=e.ALT)
    reassessed = e.established(
        e.assessment(e.MID),
        MID,
        current=updated,
        previousTimezone=MID,
        previousMapping=MID,
        timezoneReassessment=True,
        utcMappingReassessment=True,
    )
    literal("retired", reassessed, INSERTED, UTC, allow=[pair(reassessed)])
    one("trust", "old", request(reassessed), mismatch)
    one(
        "trust",
        "crossed",
        request(reassessed),
        mismatch,
        allow=[dict(pair(FIRST), timezoneAuthority=e.TZ2), dict(pair(reassessed), timezoneAuthority=e.TZ)],
    )
    one("trust", "before-scale", request(fraction("0000000001")), mismatch, allow=[])
    for when in ["Entry", "Publication"]:
        for stop in ["cancel", "deadline", "both"]:
            one(
                "trust",
                when + "-" + stop,
                req,
                e.fail(
                    "deadline_exceeded" if stop == "deadline" else "cancelled",
                    "execution",
                    v=int(when == "Publication"),
                ),
                **{"stopAt" + when: stop}
            )

    def boundary(key, bound, failure, request_value=req, success_value=ok, **options):
        for label, n, expect in [("exact", bound, success_value), ("below", bound - 1, failure)]:
            one("limits", key + "-" + label, request_value, expect, {key: n}, **options)

    for k in ("verificationInputBytes", "verificationInputBytesTotal"):
        boundary(k, size(dict(record=FIRST, evidence="cts")), e.limited("trust", "instant"))
    for k in ("verificationResponseBytes", "verificationResponseBytesTotal"):
        boundary(k, size(dict(verified=True)), e.limited("trust", "instant", v=1))
    boundary("verificationWork", 1, e.limited("trust", "instant"))
    boundary("literalCharacters", len(TEXT), e.limited("output", "result", v=1))
    boundary("resultBytes", size(ok), e.limited("output", "result", v=1))
    boundary("rawOutputBytes", size(ok), e.limited("output", "result", v=1), raw, textOutput=True)
    boundary("assessmentBytes", size(FIRST["assessment"]), e.limited("operand", "instant"))
    boundary(
        "numericCharacters",
        len(pos["tai"]["coefficient"]) + len(pos["tai"]["exponent"]),
        e.limited("operand", "instant"),
    )
    boundary("coefficientDigits", len(pos["tai"]["coefficient"]), e.limited("operand", "instant"))
    boundary("exponentMagnitude", 1, e.limited("operand", "instant"))
    boundary("exponentDigits", 1, e.limited("operand", "instant"))
    boundary("logicalRequestBytes", size(req), e.limited("admission"))
    boundary("rawInputBytes", len(raw.encode()) + 2, e.limited("admission"), "  " + raw)
    for k in ("depth", "nodes", "textBytes"):
        one("limits", k, req, e.limited("admission"), {k: 0})
    one(
        "limits",
        "ten-before-trust",
        request(fraction("0000000001")),
        e.limited("operand", "instant"),
        dict(fractionDigits=9),
        verify="reject",
    )
    one(
        "limits",
        "ten-admitted",
        request(fraction("0000000001")),
        unrep,
        dict(fractionDigits=10, resultBytes=0),
    )
    one(
        "limits",
        "reply-before-rejection",
        req,
        e.limited("trust", "instant", v=1),
        dict(verificationResponseBytesTotal=17),
        verify="reject",
    )
    # The current instant fits seven coefficient digits, but the original needs eight.
    retained = e.shifted(LAST, 1, e.position(e.M2 - 1, e.LAST, inserted=True))["value"]
    one(
        "limits",
        "retained-position",
        request(retained),
        e.limited("operand", "instant"),
        dict(coefficientDigits=7),
    )
    one(
        "limits",
        "untrusted-before-size",
        req,
        e.fail("untrusted_provenance", "trust", "instant", v=1),
        dict(resultBytes=0),
        verify="reject",
    )
    one(
        "limits",
        "oversize-before-malformed",
        req,
        e.limited("trust", "instant", v=1),
        dict(verificationResponseBytesTotal=1),
        verify="extra",
    )
    one(
        "limits",
        "utf8-evidence",
        req,
        e.limited("trust", "instant"),
        dict(verificationInputBytes=size(dict(record=FIRST, evidence="x"))),
        evidence="é",
    )
    # Reuse the actual prior native handle, including after failed calls.
    case(
        "handles",
        "reuse",
        step(req, ok),
        step(request(), success(req, TEXT, 0), dict(verificationWork=0), fromStep=0, verify="unavailable"),
        step(req, e.limited("operand", "instant"), dict(numericCharacters=0), fromStep=1),
        step(req, mismatch | {"work": e.work()}, fromStep=1, allow=[]),
        step(req, e.limited("output", "result"), dict(resultBytes=0), fromStep=1),
        step(req, success(req, TEXT, 0), fromStep=1),
    )
    case(
        "handles",
        "mismatch",
        step(req, ok),
        step(request(LAST), e.fail("untrusted_provenance", "trust", "instant"), handleOnly=0),
    )
    # Exercise a real shift -> materialize -> shift, retaining original provenance.
    for key, base, start, delta, first, text, target in [
        (
            "ordinary",
            FIRST,
            e.ZERO,
            0,
            e.shifted(FIRST, 0, FIRST["current"]),
            TEXT,
            e.position(e.M1 + 1, "1972-01-01T00:00:01"),
        ),
        ("leap", LAST, e.LAST, 1, LEAP, INSERTED, MID),
    ]:
        record = first["value"]
        materialize = request(record, UTC if key == "leap" else LOCAL)
        case(
            "integration",
            key,
            e.step(e.shift(e.claim(start), delta), first),
            step(materialize, success(materialize, text, 0), fromStep=0, verify="unavailable"),
            e.step(e.shift(record, 1), e.shifted(record, 1, target, e.work(1, 2)), fromStep=1),
        )
    # A chain receives only a placeholder. Never send the prior oracle to the adapter.
    for programs in suites.values():
        for program in programs:
            for item in program["steps"]:
                f = item["fixture"]
                if "fromStep" in f:
                    f["request"] = deepcopy(f["request"])
                    inputs = f["request"]["input"]
                    inputs["source" if "source" in inputs else "instant"] = None
    return deepcopy(suites)
