"""Canonical mutable examples. Expected scalar results are specified by hand."""

import json

BINDING = "aeonic.operations.string.v1"
PROFILE = "aeon.string.scalar.v1"
LANE = "aeonic-string"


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


def success(op, args, value):
    work = 1 + sum(len(a) for a in args if isinstance(a, str))
    if op == "contains":
        out = dict(category="boolean", value=value)
    elif op == "length":
        out = number(value)
    else:
        out = string(value)
    return dict(outcome="value", operation=op, value=out, work=str(work))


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


def examples():
    def ok(name, op, args, value, **policy):
        return case(name, request(op, args, **policy), success(op, args, value))

    yield ok("join", "concat", ["A", "", "😀", "e", "\u0301"], "A😀e\u0301")
    yield ok("empty-join", "concat", ["", ""], "")
    yield ok("controls", "concat", ["\0", "\r\n"], "\0\r\n")
    for i, (s, n) in enumerate(
        [
            ("", 0),
            ("😀", 1),
            ("é", 1),
            ("e\u0301", 2),
            ("🇦🇺", 2),
            ("👨‍👩‍👦", 5),
            ("\r\n", 2),
            ("\U0010ffff", 1),
        ]
    ):
        yield ok("length-" + str(i), "length", [s], n)
    for i, (a, b, value) in enumerate(
        [
            ("", "", True),
            ("a", "", True),
            ("", "a", False),
            ("ABC", "a", False),
            ("a\nb", "a\nb", True),
            ("é", "e\u0301", False),
            ("café", "fé", True),
            ("abc", "a.c", False),
            ("abc", ".*", False),
            ("a.*b", ".*", True),
            ("ababa", "aba", True),
            ("a😀b", "😀", True),
            ("I", "ı", False),
            ("abc", "ac", False),
            ("ab", "abc", False),
            ("ab\0cd", "\0c", True),
        ]
    ):
        yield ok("contains-" + str(i), "contains", [a, b], value)
    for i, token in enumerate(["1", "1.0", "1e0", "+.1E+01", "100e-2"]):
        yield ok("integer-" + str(i), "charAt", ["A😀B", number(token)], "😀")
    yield ok("zero", "charAt", ["ab", number("-0.00e-99999")], "a")
    yield ok("negative", "charAt", ["ab", number("-2")], "a")
    yield ok("negative-one", "charAt", ["ab", number("-1")], "b")
    yield ok("derived", "charAt", ["e\u0301", exact("1")], "\u0301")
    yield ok("bundle", "charAt", ["🇦🇺", dict(number=number("1.0"))], "🇺")
    for i, (indices, value) in enumerate(
        [
            (["-2"], "😀B"),
            (["-1", "0"], ""),
            (["-5", "-1"], "A😀"),
            (["1", "1"], ""),
            (["1", "2"], "😀"),
            (["2", "1"], ""),
            (["4", "8"], ""),
            (["-2", "-1"], "😀"),
            (["-1e99999999999999999999", "1e99999999999999999999"], "A😀B"),
        ]
    ):
        yield ok(
            "slice-" + str(i), "slice", ["A😀B"] + list(map(number, indices)), value
        )
    yield ok("derived-bounds", "slice", ["abc", exact("-1", "2"), exact("2")], "ab")
    yield ok("slice-empty", "slice", ["", number("0")], "")
    yield ok("default-trim", "trim", [" \tA B\n"], "A B")
    yield ok("all-space", "trim", [" \t\r\n"], "")
    yield ok("trim-empty", "trim", [""], "")
    for mode, value in [("start", "a "), ("end", " a"), ("both", "a")]:
        yield ok("trim-" + mode, "trim", [" a "], value, mode=mode)
    for cp in [
        *range(9, 14),
        32,
        133,
        160,
        5760,
        *range(8192, 8203),
        8232,
        8233,
        8239,
        8287,
        12288,
    ]:
        ch = chr(cp)
        yield ok("space-%04x" % cp, "trim", [ch + "x" + ch + "x" + ch], "x" + ch + "x")
    for cp in [8, 14, 28, 31, 33, 132, 134, 0x180E, 0x200B, 0x2060, 0xFEFF]:
        ch = chr(cp)
        yield ok("keep-%04x" % cp, "trim", [ch], ch)


def failures():
    def bad(name, op, args, reason, **policy):
        return case(name, request(op, args, **policy), diagnostic("operand", reason))

    for i, (s, index) in enumerate(
        [("", "0"), ("ab", "2"), ("ab", "-3"), ("ab", "1e99999999999999999999")]
    ):
        yield case(
            "bounds-" + str(i),
            request("charAt", [s, number(index)]),
            diagnostic("bounds", "index_out_of_range", 1 + len(s)),
        )
    for i, x in enumerate(
        [
            number("1.5"),
            number("1e-99999999999999999999"),
            exact("1", "-1"),
            exact("5", "-1", "3"),
        ]
    ):
        yield bad(
            "fraction-" + str(i), "slice", ["abc", number("99"), x], "invalid_index"
        )
    yield bad("fraction-char", "charAt", ["a", number("0.1")], "invalid_index")
    for i, x in enumerate(
        [
            number("01"),
            number("١"),
            number("1\n"),
            number("NaN"),
            None,
            exact("10"),
            exact("0", "1"),
            exact("3", "0", "9"),
            exact("1", "0", "2"),
            exact("1")["number"],
            dict(number=exact("1")["number"]),
            dict(category="string"),
        ]
    ):
        yield bad("malformed-" + str(i), "charAt", ["x", x], "invalid_operand")
    for op, args in [
        ("concat", ["a", number("1")]),
        ("length", [dict(category="list")]),
        ("contains", ["abc", dict(category="symbol", value="a")]),
        ("trim", [dict(category="boolean", value=True)]),
        ("slice", ["abc", "1"]),
        ("charAt", ["x", "0"]),
    ]:
        yield bad("wrong-" + op, op, args, "incompatible_operand")
    for i, (op, args) in enumerate(
        [
            ("concat", []),
            ("concat", ["a"]),
            ("slice", ["a"]),
            ("slice", ["a"] * 4),
            ("contains", ["a"]),
            ("length", []),
            ("charAt", ["a"]),
            ("trim", ["a", "b"]),
        ]
    ):
        yield case(
            "arity-" + str(i),
            request(op, args, mode="bad"),
            diagnostic("shape", "invalid_request"),
        )
    r = request("length", ["😀"])
    for name, patch, reason in [
        ("extension", dict(extra=True), "invalid_request"),
        ("binding", dict(binding="other", operation="other"), "unsupported_binding"),
        ("unknown", dict(operation="other"), "unsupported_operation"),
        ("input", dict(input=dict(operands=[], other=True)), "invalid_request"),
    ]:
        yield case(name, dict(r, **patch), diagnostic("shape", reason))
    yield case(
        "unavailable",
        r,
        diagnostic("shape", "unsupported_capability"),
        context=dict(capabilities=[]),
    )
    for i, policy in enumerate(
        [
            None,
            dict(mode="both"),
            dict(profle=PROFILE),
            dict(profile=True),
            dict(regex=True),
        ]
    ):
        yield case(
            "policy-" + str(i),
            dict(r, policy=policy),
            diagnostic("policy", "invalid_policy"),
        )
    yield case(
        "bad-mode",
        request("trim", [None], mode="left"),
        diagnostic("policy", "invalid_policy"),
    )
    yield case(
        "unknown-profile",
        request("trim", [""], mode="bad", profile="other"),
        diagnostic("policy", "unsupported_profile"),
    )
    yield case(
        "context-profile",
        r,
        diagnostic("policy", "unsupported_profile"),
        context=dict(profile="other"),
    )
    yield case(
        "policy-overrides",
        dict(r, policy=dict(profile=PROFILE)),
        success("length", ["😀"], 1),
        context=dict(profile="other"),
    )
    yield case(
        "context-default",
        r,
        success("length", ["😀"], 1),
        context=dict(profile=PROFILE),
    )
    raw = json.dumps(r)
    yield case("escaped-pair", raw, success("length", ["😀"], 1))
    for i, text in enumerate(
        [
            "{",
            '{"x":true,"x":false}',
            r'{"x":true,"\u0078":false}',
            "1",
            "\ufeff" + raw,
            raw.replace(r"\ud83d\ude00", r"\ud800"),
            raw.replace(r"\ud83d\ude00", r"\udfff"),
        ]
    ):
        yield case("raw-" + str(i), text, diagnostic("admission", "invalid_request"))


def guards():
    args = ["A😀B", number("-2")]
    r = request("charAt", args)
    result = success("charAt", args, "😀")
    raw = " " + json.dumps(r)
    # Root, binding, operation, input, operands and two three-node descriptors.
    text = sum(
        len(s.encode())
        for s in [
            "binding",
            BINDING,
            "operation",
            "charAt",
            "input",
            "operands",
            "category",
            "string",
            "value",
            "A😀B",
            "category",
            "finiteNumber",
            "value",
            "-2",
        ]
    )
    for key, n, stage in [
        ("rawInputBytes", len(raw.encode()), "admission"),
        ("logicalRequestBytes", size(r), "admission"),
        ("depth", 4, "admission"),
        ("nodes", 11, "admission"),
        ("textBytes", text, "admission"),
        ("numericBytes", 2, "operand"),
        ("inputScalars", 3, "operand"),
        ("stringWork", 4, "work"),
        ("outputScalars", 1, "output"),
        ("resultBytes", size(result), "output"),
    ]:
        for suffix, delta in [("equal", 0), ("over", 1)]:
            expected = (
                result
                if not delta
                else diagnostic(stage, work=4 if stage == "output" else 0)
            )
            yield case(
                key + "-" + suffix,
                raw if key == "rawInputBytes" else r,
                expected,
                {key: n - delta},
            )
    yield case(
        "arity-at",
        request("concat", ["", ""]),
        success("concat", ["", ""], ""),
        dict(concatOperands=2),
    )
    yield case(
        "arity-before-data",
        request("concat", ["", None]),
        diagnostic("operand"),
        dict(concatOperands=1),
    )
    yield case(
        "scalar-total",
        request("contains", ["abc", "a"]),
        diagnostic("operand"),
        dict(inputScalars=3),
    )
    yield case(
        "needle-cost",
        request("contains", ["abc", "a"]),
        diagnostic("work"),
        dict(stringWork=4),
    )
    yield case(
        "numeric-total",
        request("slice", ["abc", number("1"), number("2")]),
        diagnostic("operand"),
        dict(numericBytes=1),
    )
    yield case(
        "derived-cost",
        request("slice", ["abc", exact("-1")]),
        diagnostic("operand"),
        dict(numericBytes=2),
    )
    yield case(
        "work-first",
        request("charAt", ["", number("0")]),
        diagnostic("work"),
        dict(stringWork=0),
    )
    yield case("byte-first", "{", diagnostic("admission"), dict(rawInputBytes=0))
    yield case(
        "syntax-first", "{", diagnostic("admission", "invalid_request"), dict(nodes=0)
    )
    yield case(
        "data-first",
        request("slice", ["abc", "0", None]),
        diagnostic("operand", "incompatible_operand"),
    )
    yield case(
        "shape-first",
        request("length", []),
        diagnostic("shape", "invalid_request"),
        dict(stringWork=0),
    )
    yield case(
        "zero-output",
        request("length", [""]),
        success("length", [""], 0),
        dict(outputScalars=0, stringWork=1),
    )
    yield case(
        "join-output",
        request("concat", ["😀", "a"]),
        diagnostic("output", work=3),
        dict(outputScalars=1),
    )
