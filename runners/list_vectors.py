"""Canonical mutable examples. Expected list results are specified by hand."""

import json

BINDING = "aeonic.operations.list.v1"
PROFILE = "aeon.list.v1"
LANE = "aeonic-list"


def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def size(x):
    return len(compact(x).encode())


def string(x):
    return dict(category="string", value=x)


def number(x):
    return dict(category="finiteNumber", value=str(x))


def exact(c, e="0", d=None):
    n = dict(category="exactNumber", coefficient=c, exponent=e)
    if d is not None:
        n.update(category="exactRational", denominator=d)
    return dict(number=n, history="approximation-declared")


def request(op, args, **policy):
    values = [string(a) if isinstance(a, str) else a for a in args]
    r = dict(binding=BINDING, operation=op, input=dict(operands=values))
    if policy:
        r["policy"] = policy
    return r


def diagnostic(stage, reason="resource_limit", work=0):
    return dict(outcome="diagnostic", stage=stage, reason=reason, work=str(work))


def case(name, req, expected, limits=None, context=None):
    fixture = dict(requestText=req) if isinstance(req, str) else dict(request=req)
    if context is not None:
        fixture["context"] = context
    return dict(
        id=name,
        fixture=fixture,
        policy=dict(resourceLimits=limits or {}),
        expected=expected,
    )


def seq(*values, **metadata):
    result = dict(category="list", elements=list(values))
    if metadata:
        result["metadata"] = metadata
    return result


def entry(key, value):
    return dict(key=key, value=value)


def ref(value="~>items[0]", kind="pointer"):
    return dict(category="reference", kind=kind, value=value)


def ok(op, value, work=1, refs=False):
    return dict(
        outcome="value",
        operation=op,
        value=value,
        metadata=dict(referencesPresent=refs),
        work=str(work),
    )


A = string("é")
B = number("1.0")
C = string("e\u0301")
X = seq(A, B, C, datatype="list", identity="outer")
Y = seq(C, B, A)
P = ref()
ID = dict(B, metadata=dict(identity="item"))
ATTR = dict(A, metadata=dict(attributes=[entry("link", P)]))
NODE = dict(category="node", tag="", children=[B, seq(C)])
OBJ = dict(
    category="object", entries=[entry("é", B), entry("e\u0301", A), entry("", NODE)]
)


def operations():
    for op, args, out, w in [
        ("length", [X], number(3), 1),
        ("at", [X, number(1)], B, 1),
        ("slice", [X, number(1)], seq(B, C), 3),
        ("reverse", [X], Y, 4),
        ("concat", [seq(A), seq(), seq(B, C)], seq(A, B, C), 4),
    ]:
        yield case(op, request(op, args), ok(op, out, w))
    for op, args in [
        ("length", [seq()]),
        ("reverse", [seq()]),
        ("slice", [seq(), number(0)]),
        ("concat", [seq(), seq()]),
    ]:
        yield case(
            op + "-empty",
            request(op, args),
            ok(op, number(0) if op == "length" else seq()),
        )
    yield case(
        "explicit-policy",
        request("reverse", [X], profile=PROFILE, referencePolicy="preservePath"),
        ok("reverse", Y, 4),
    )
    yield case(
        "context",
        request("length", [X]),
        ok("length", number(3)),
        context=dict(profile=PROFILE),
    )


def indexing():
    for i, (n, v) in enumerate(
        [
            (number("-0"), A),
            (number("1e0"), B),
            (number("-1.0"), C),
            (number(-3), A),
            (exact("2"), C),
            (dict(number=number("+.1e1")), B),
        ]
    ):
        yield case("index-" + str(i), request("at", [X, n]), ok("at", v))
    for i, (start, end, v) in enumerate(
        [
            ("-2", "-1", seq(B)),
            ("-1e999999", "1e999999", seq(A, B, C)),
            ("2", "1", seq()),
            ("1", "1", seq()),
            ("-4", "-2", seq(A)),
            ("3", "30", seq()),
        ]
    ):
        yield case(
            "slice-" + str(i),
            request("slice", [X, number(start), number(end)]),
            ok("slice", v, 1 + len(v["elements"])),
        )
    for i, n in enumerate([number("1.1"), exact("1", "-1"), exact("1", "0", "3")]):
        yield case(
            "fraction-" + str(i),
            request("at", [X, n]),
            diagnostic("operand", "invalid_index"),
        )
    for i, n in enumerate(["-4", "3", "1e999999"]):
        yield case(
            "bounds-" + str(i),
            request("at", [X, number(n)]),
            diagnostic("bounds", "index_out_of_range", 1),
        )
    yield case(
        "empty-at",
        request("at", [seq(), number(0)]),
        diagnostic("bounds", "index_out_of_range", 1),
    )


def representation():
    yield case(
        "separators",
        request("at", [seq(number("1_000")), number("0.0_0")]),
        ok("at", number("1_000")),
    )

    for k, v in dict(
        trimtick="a\nb",
        boolean=False,
        toggle="off",
        finiteNumber="-0.00",
        infinity="-Infinity",
        nan="-NaN",
        null="!none",
        hex="#ff00aa",
        radix="%1011",
        encoding="&QmFzZTY0IQ==",
        date="2024-",
        time="09:30:00",
        datetime="2024-02-29T09:30:00Z",
        wtc="2025-10-05T02:30:00&Australia/Melbourne",
        sep="^300x250",
        symbol="|high|",
        sansa="$.contact.name",
        string="\x00😀e\u0301",
    ).items():
        x = dict(category=k, value=v)
        if k == "null":
            x["metadata"] = dict(datatype="null<number>")
        yield case("scalar-" + k, request("at", [seq(x), number(0)]), ok("at", x))
    x = dict(
        B,
        metadata=dict(
            datatype="custom<decimal>",
            identity="weight",
            attributes=[entry("unit", string("kg")), entry("ns", A)],
        ),
    )
    yield case(
        "annotations", request("reverse", [seq(x, A)]), ok("reverse", seq(A, x), 3)
    )


def structures():
    for k, x in [
        ("object", OBJ),
        ("node", NODE),
        ("tuple", dict(category="tuple", elements=[A, B])),
        ("nested", seq(X, OBJ)),
        ("tags", dict(category="node", tag="p", children=[NODE, NODE])),
    ]:
        yield case(
            "nested-" + k, request("reverse", [seq(x, A)]), ok("reverse", seq(A, x), 3)
        )
    yield case("selected-list", request("at", [seq(X), number(0)]), ok("at", X))


def identities():
    for i, x in enumerate(
        [
            seq(ID, seq(ID)),
            seq(ID, identity="item"),
            seq(ID, attributes=[entry("k", ID)]),
        ]
    ):
        yield case(
            "duplicate-" + str(i),
            request("length", [x]),
            diagnostic("operand", "duplicate_identity"),
        )
    joined = request("concat", [seq(ID), seq(ID)])
    yield case(
        "collision",
        joined,
        diagnostic("identity", "duplicate_identity", 3),
        dict(outputElements=0),
    )
    yield case("collision-budget", joined, diagnostic("work"), dict(listWork=2))
    yield case(
        "discarded-roots",
        request("concat", [X, X]),
        ok("concat", seq(A, B, C, A, B, C), 7),
    )
    yield case("retain-id", request("at", [seq(ID), number(0)]), ok("at", ID))


def references():
    clone = ref("~items[0]", "clone")
    for k, x in [
        ("pointer", P),
        ("clone", clone),
        ("attr", ATTR),
        ("nested", seq(ATTR)),
    ]:
        yield case(
            "reference-" + k,
            request("at", [seq(A, x), number(-1)]),
            ok("at", x, 1, True),
        )
    yield case(
        "keep-path",
        request("reverse", [seq(P, A, clone)]),
        ok("reverse", seq(clone, A, P), 4, True),
    )
    yield case(
        "drop-path",
        request("slice", [seq(A, P), number(0), number(1)]),
        ok("slice", seq(A), 2),
    )
    yield case(
        "drop-parent",
        request("reverse", [seq(A, attributes=[entry("x", P)])]),
        ok("reverse", seq(A), 2),
    )
    yield case("length-path", request("length", [seq(P)]), ok("length", number(1)))
    yield case(
        "text-path",
        request("at", [seq(string("~a")), number(0)]),
        ok("at", string("~a")),
    )


def diagnostics():
    r = request("length", [X])
    for name, bad in [
        ("extra", dict(A, extra=True)),
        ("category", dict(category="future")),
        ("tuple-key", dict(category="object", entries=[entry("a", A), entry("a", B)])),
        ("tag", dict(category="node", children=[])),
        ("mismatch", dict(category="object", entries=[entry("a", NODE)])),
        ("nested-index", exact("1")),
        ("id", dict(A, metadata=dict(identity="x y"))),
        (
            "attribute",
            dict(B, metadata=dict(attributes=[entry("k", A), entry("k", B)])),
        ),
        ("bad-kind", ref("~item")),
        ("path", ref("~>")),
        ("generic", dict(A, metadata=dict(datatype="list<"))),
        ("number", number("01")),
        ("bool", dict(category="boolean", value="false")),
        ("null", dict(category="null", value="!oops")),
    ]:
        yield case(
            "bad-" + name,
            request("at", [seq(A, bad), number(0)]),
            diagnostic("operand", "invalid_operand"),
            dict(listWork=0),
        )
    for name, bad, stage, reason in [
        ("duplicate-key", '{"a":true,"a":false}', "admission", "invalid_request"),
        ("raw", "{", "admission", "invalid_request"),
        ("numeric-token", dict(r, extra=1), "admission", "invalid_request"),
        ("field", dict(r, x=True), "shape", "invalid_request"),
        ("binding", dict(r, binding="old"), "shape", "unsupported_binding"),
        ("unknown-op", dict(r, operation="sort"), "shape", "unsupported_operation"),
        ("arity", request("concat", [X]), "shape", "invalid_request"),
        ("missing-index", request("at", [X]), "shape", "invalid_request"),
        (
            "profile",
            dict(r, policy=dict(profile="other")),
            "policy",
            "unsupported_profile",
        ),
        ("policy", dict(r, policy=dict(profle="other")), "policy", "invalid_policy"),
        (
            "collapse",
            dict(r, policy=dict(referencePolicy="collapse")),
            "policy",
            "invalid_policy",
        ),
        (
            "rewrite",
            dict(r, policy=dict(referencePolicy="preserveTarget")),
            "policy",
            "invalid_policy",
        ),
        (
            "tuple",
            request("length", [dict(category="tuple", elements=[A, B])]),
            "operand",
            "incompatible_operand",
        ),
        ("coercion", request("concat", [X, A]), "operand", "incompatible_operand"),
        ("string-index", request("at", [X, "1"]), "operand", "incompatible_operand"),
        ("index-form", request("at", [X, exact("10")]), "operand", "invalid_operand"),
        ("left-first", request("at", [A, {}]), "operand", "incompatible_operand"),
    ]:
        yield case(name, bad, diagnostic(stage, reason))


def resources():
    r = request("concat", [seq(A), seq(B, C)])
    out = ok("concat", seq(A, B, C), 4)
    raw = "  " + compact(r)

    def metrics(x):
        if isinstance(x, str):
            return (1, 0, len(x.encode()))
        children = [metrics(c) for c in (x.values() if isinstance(x, dict) else x)]
        return (
            1 + sum(n for n, d, t in children),
            1 + max((d for n, d, t in children), default=0),
            sum(t for n, d, t in children)
            + (sum(len(k.encode()) for k in x) if isinstance(x, dict) else 0),
        )

    nodes, depth, text = metrics(r)
    for key, amount, stage in [
        ("logicalRequestBytes", size(r), "admission"),
        ("rawInputBytes", len(raw.encode()), "admission"),
        ("depth", depth, "admission"),
        ("nodes", nodes, "admission"),
        ("textBytes", text, "admission"),
        ("numericBytes", 5, "operand"),
        ("inputElements", 3, "operand"),
        ("concatOperands", 2, "operand"),
        ("listWork", 4, "work"),
        ("outputElements", 3, "output"),
        ("resultBytes", size(out), "output"),
    ]:
        req = raw if key == "rawInputBytes" else r
        expected = out
        if key == "numericBytes":
            req = request("slice", [X, number("-2"), number("3.0")])
            expected = ok("slice", seq(B, C), 3)
        yield case(key + "-equal", req, expected, {key: amount})
        yield case(
            key + "-over",
            req,
            diagnostic(stage, work=4 if stage == "output" else 0),
            {key: amount - 1},
        )
    yield case(
        "nested-limit",
        request("at", [seq(X), number(0)]),
        diagnostic("output", work=1),
        dict(outputElements=2),
    )
    yield case(
        "work-before-bounds",
        request("at", [seq(), number(0)]),
        diagnostic("work"),
        dict(listWork=0),
    )
    yield case(
        "slice-work",
        request("slice", [X, number(2)]),
        ok("slice", seq(C), 2),
        dict(listWork=2),
    )
    yield case(
        "no-nested-charge",
        request("reverse", [seq(X)]),
        ok("reverse", seq(X), 2),
        dict(outputElements=1, inputElements=1, listWork=2),
    )


SUITES = (
    operations,
    indexing,
    representation,
    structures,
    identities,
    references,
    diagnostics,
    resources,
)
