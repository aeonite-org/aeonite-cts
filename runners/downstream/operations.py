"""Closed operation requests and exact outcomes under the revised Aeonic contracts."""
from .carriers import PROSE, STRING, SYMBOL, event


def descriptor(category, value):
    return dict(category=category, value=value)


def items(*values):
    return dict(category="list", elements=list(values))


def cases(add):
    def operation(lane, name, op, operands, result, work=0, limits=None, stage="operand"):
        request = dict(binding=f"aeonic.operations.{lane}.v1", operation=op, input=dict(operands=operands))
        if isinstance(result, str):
            outcome = dict(outcome="diagnostic", stage=stage, reason=result, work="0")
        else:
            outcome = dict(outcome="value", operation=op, value=result, work=str(work))
            if lane == "list":
                outcome["metadata"] = dict(referencesPresent=False)
        add("aeonic-" + lane, name, "evaluate", dict(request=request, policy=dict(resourceLimits=limits or {})),
            dict(outcome=outcome, operands=operands))

    p = descriptor("prose", "Hello")
    s = descriptor("string", "Hello")
    invalid = descriptor("prose", "  Hello")
    zero = descriptor("finiteNumber", "0")
    one = descriptor("finiteNumber", "1")
    yes = descriptor("boolean", True)
    for name, op, args, expected, length in (
        ("mixed", "concat", [p, descriptor("string", " World")], descriptor("string", "Hello World"), 11),
        ("astral", "contains", [descriptor("prose", "A😀"), descriptor("prose", "😀")], yes, 3),
        ("same", "concat", [p, descriptor("string", "")], s, 5),
        ("lf", "concat", [p, descriptor("string", "\n")], descriptor("string", "Hello\n"), 6),
        ("all", "concat", [p, descriptor("prose", "World")], descriptor("string", "HelloWorld"), 10),
        ("needle", "contains", [p, descriptor("string", "ell")], yes, 8),
        ("repeated", "contains", [p, p], yes, 10),
        ("index", "charAt", [p, zero], descriptor("string", "H"), 5),
    ):
        operation("string", name, op, args, expected, length + 1)
        for key, limit, stage in (("inputScalars", length, "operand"), ("stringWork", length + 1, "work")):
            operation("string", f"{name}-{key}-exact", op, args, expected, length + 1, {key: limit})
            operation("string", f"{name}-{key}-below", op, args, "resource_limit", limits={key: limit - 1},
                      stage=stage)
    for name, operand in (("valid", descriptor("prose", "0")), ("leading", descriptor("prose", " 0")),
                          ("missing", dict(category="prose")), ("boolean", descriptor("prose", False)),
                          ("number", descriptor("prose", 0))):
        # A bare JSON number fails admission, even deep inside an index.
        # Boolean false passes admission and isolates the prose value check.
        stage, error = {
            "number": ("admission", "invalid_request"),
            "valid": ("operand", "incompatible_operand"),
        }.get(name, ("operand", "invalid_operand"))
        operation("string", "index-" + name, "charAt", [descriptor("string", "A"), operand], error, stage=stage)
        operation("list", "index-" + name, "at", [items(p), operand], error, stage=stage)

    for label, a, b in (("pair", p, s), ("nested", items(dict(p, metadata=dict(datatype="description"))),
                                       items(s)), ("custom", dict(p, metadata=dict(datatype="description")), s)):
        pair = items(a, b)
        for op, args, result, work in (("at", [pair, zero], a, 1), ("at", [pair, one], b, 1),
                                       ("slice", [pair, one], items(b), 2),
                                       ("reverse", [pair], items(b, a), 3),
                                       ("concat", [items(a), items(b)], pair, 3)):
            operation("list", f"{label}-{op}" + (args[1]["value"] if op == "at" else ""), op, args, result, work)
    for name, val in (("invalid", invalid), ("nested-invalid", items(invalid)),
                      ("retired", descriptor("trimtick", "Hello"))):
        operation("list", name, "at", [items(s, val), zero], "invalid_operand")
    spaces = descriptor("string", "  Hello")
    operation("list", "spaces", "at", [items(spaces), zero], spaces, 1)
    operation("list", "wrong-position", "length", [p], "incompatible_operand")

    profile = "aeonic.operations.string.codepoint.v1"
    policy = dict(profile="aeonic.operations.comparison.baseline.v1", domain="string", comparison="string-profile",
                  strings=dict(profile=profile), symbols=dict(mode="string-profile", profile=profile))
    sym = descriptor("symbol", "Hello")
    for name, left, right, relation in (("mixed", p, s, "equal"), ("reverse", s, p, "equal"),
                                        ("prose", p, p, "equal"), ("string", s, s, "equal"),
                                        ("spaces", spaces, p, "less"), ("symbol", sym, p, None),
                                        ("precedence", invalid, sym, None)):
        request = dict(operation="compare", input=dict(left=left, right=right))
        if relation:
            outcome = dict(outcome="value", value=descriptor("symbol", relation), metadata=dict(effectivePolicy=policy))
        elif name == "symbol":
            outcome = dict(outcome="diagnostic", reason="incompatible_comparison", context=dict(stage=5, path="/input"))
        else:
            outcome = dict(outcome="diagnostic", reason="invalid_operand", context=dict(stage=4, path="/input/left/value"))
        add("aeonic-comparison", name, "evaluate", dict(request=request), dict(outcome=outcome, operands=request["input"]))

    for name, left, right, equal in (
        ("typed", event("x", "Hello", PROSE, "prose"), event("x", "Hello", STRING, "string"), True),
        ("custom", event("x", "Hello", PROSE, "description"), event("x", "Hello", STRING), True),
        ("spaces", event("x", "Hello"), event("x", "  Hello", STRING), False),
        ("unicode", event("x", "é"), event("x", "é", STRING), False),
        ("symbol", event("x", "Hello"), event("x", "Hello", SYMBOL), None),
    ):
        result = dict(left=left, right=right)
        if equal is not None:
            result["equal"] = equal
        add("value-semantics", name, "equal", dict(left=left, right=right), result,
            "incompatible" if equal is None else None)
    add("value-semantics", "terminal-lf", "emit-reparse", dict(value=descriptor("string", "Hello\n")),
        dict(event=event("message", "Hello\n", STRING)))
    add("value-semantics", "invalid-established", "emit-reparse", dict(value=invalid), None, "invalid-value")
    for construct in (False, True):
        add("value-semantics", "construct" if construct else "destination", "assign-prose",
            dict(value=descriptor("string", "Hello\n"), construct=construct),
            dict(original="Hello\n", assigned="Hello" if construct else None), None if construct else "incompatible")
