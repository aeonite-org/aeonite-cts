"""Observe projections, mutation planning and the write boundary separately."""
from .carriers import PROSE, STRING, SYMBOL, event, stream


def query(add):
    add("query", "invalid", "select", dict(stream=stream(event("x", "  Hello")),
        query='from $.x where . == "Hello" select .'), dict(selected=[], unchanged=True), "AES_INVALID_VALUE")
    source = 'content = {a:string="Hello", b:prose=>`Hello`, c=>`  Hello`, d:string="  Hello"}'
    records = [event("content.a", "Hello", STRING, "string"), event("content.b", "Hello", PROSE, "prose"),
               event("content.c", "Hello"), event("content.d", "  Hello", STRING, "string")]
    for name, suffix, start in (("all", "", 0), ("kind", "%ProseLiteral", 1), ("datatype", "#prose", 1)):
        for side, expr in (("left", '. == "Hello"'), ("right", '"Hello" == .')):
            add("query", f"{name}-{side}", "select",
                dict(source=source, query=f"from $.content.*{suffix} where {expr} select ."),
                dict(selected=records[start:2 if suffix == "#prose" else 3], unchanged=True))
    for name, expr, expected in (
        ("spaces", 'where . == "  Hello"', records[3:]),
        ("stable", "order by . asc", records[3:] + records[:3]),
        ("membership", "where . in $.content.*%ProseLiteral", records[:3]),
    ):
        add("query", name, "select", dict(source=source, query=f"from $.content.* {expr} select ."),
            dict(selected=expected, unchanged=True))
    add("query", "recursive", "select",
        dict(source='a={x="Hello"},b={x=>`Hello`}', query="from $.a where . == $.b select ."),
        dict(selected=[event("a", None, "ObjectNode"), event("a.x", "Hello", STRING)], unchanged=True))
    for key, path, row in (("header", '$.<"aeon">.title', event("title", "H", header=True)),
                           ("body", "$.title", event("title", "B", STRING))):
        add("query", key, "select", dict(source=':title=>`H`\ntitle="B"', query=f"from {path} select ."),
            dict(selected=[row], unchanged=True))
    add("query", "compute-invalid", "compute", dict(stream=stream(event("x", "  Hello")),
        query="from $.x select upper(.)"), dict(values=[], unchanged=True), "AES_INVALID_VALUE")
    for name, expr, value in (
        ("concat", "concat(., $.b)", "HelloWorld"), ("same", 'concat(., "")', "Hello"),
        ("newline", 'concat(., "\\n")', "Hello\n"), ("upper", "upper(.)", "HELLO"),
        ("lower", "lower(.)", "hello"), ("contains", 'contains(., "ell")', True),
    ):
        add("query", name, "compute",
            dict(source="a:prose=>`Hello`, b=>`World`", query=f"from $.a select {expr}"),
            dict(values=[dict(category="boolean" if value is True else "string", value=value)], unchanged=True))


def instruction(add):
    before = "article = {}"
    warning = "SANSA_INSTRUCTION_NESTED_VALUE_INTENT_FLATTENED"
    for label, literal, kind, datatype in (
        ("prose", ">`  Hello`", "prose", None), ("typed", ":prose, >`Hello`", "prose", "prose"),
        ("symbol", "|Hello|", "symbol", None), ("typed-symbol", ":symbol, |Hello|", "symbol", "symbol"),
        ("ordinary", '"Hello"', "string", None), ("typed-string", ':string, "Hello"', "string", "string"),
        ("conflict", ':string, >`Hello`', "prose", "string"),
    ):
        for container, path, payload in (("object", "value.introduction", "{ introduction = " + literal + " }"),
                                          ("list", "value[0]", "[ " + literal + " ]")):
            for lossy in (False, True):
                intent = dict(kind=kind)
                if datatype:
                    intent["datatype"] = datatype
                auth = [dict(path=path, **intent)] if lossy else []
                fixture = dict(target=before, planner="plain", authorize_loss=auth,
                               source="create $.article.content with " + payload)
                name = f"{container}-{label}-" + ("authorized" if lossy else "lossless")
                if label == "conflict" or (label != "ordinary" and not lossy):
                    reason = "SANSA_INSTRUCTION_NESTED_VALUE_INTENT_MISMATCH" if label == "conflict" else "lowering"
                    add("instruction", name, "apply", fixture,
                        dict(path=path, plans=[], flatten_calls=0, writes=0, unchanged=True), reason)
                else:
                    value = dict(introduction="Hello") if container == "object" else ["Hello"]
                    lost = dict(code=warning, path=path, **intent) if label != "ordinary" else None
                    add("instruction", name, "apply", fixture, dict(writes=1, value=value), None, lost)
        if label == "conflict":
            add("instruction", "direct-conflict", "direct",
                dict(source=f"create $.article.content.introduction with {literal}",
                     target="article={content={}}", planner="plain"),
                dict(plans=[], flatten_calls=0, writes=0, unchanged=True), "SANSA_INSTRUCTION_VALUE_INTENT_MISMATCH")
        else:
            target = "$.article.content.introduction"
            plan = dict(op="create", parent="$.article.content", name="introduction", kind=kind, value="Hello")
            if datatype:
                plan["datatype"] = datatype
            add("instruction", "direct-" + label, "direct",
                dict(source=f"create {target} with {literal}", target="article={content={}}", planner="plain"),
                dict(plans=[plan], writes=1, event=event(target[2:], "Hello",
                     {"string": STRING, "prose": PROSE, "symbol": SYMBOL}[kind], datatype)))


def mutate(add):
    def replace(name, value, valid, kind=None, datatype=None, construct=None):
        operation = dict(op="replace", target="$.description", value=value)
        if kind:
            operation["kind"] = kind
        if datatype:
            operation["datatype"] = datatype
        fixture = dict(target="description = >`Old`", operation=operation, allow_custom=True, allow_retype=True)
        if construct is not None:
            # The adapter must construct the text before submitting the operation.
            fixture["operation"] = {k: v for k, v in operation.items() if k != "value"}
            fixture["construct_from"] = construct
        result = dict(submitted=operation, planned=operation, writes=int(valid),
                      value_after=value if valid else "Old", unchanged=not valid)
        add("mutate", name, "replace", fixture, result, None if valid else "SANSA_MUTATE_TARGET_UNSUPPORTED_VALUE")

    for label, datatype in (("untyped", None), ("custom", "productDescription"), ("typed", "prose")):
        for key, text, normalized in (
            ("empty", "", ""), ("spaces", "Hello  ", "Hello  "), ("lines", "Hello\nWorld", "Hello\nWorld"),
            ("blank", "   ", ""), ("indent", "  Hello", "Hello"), ("lf", "Hello\n", "Hello"),
            ("crlf", "Hello\r\nWorld", "Hello\nWorld"),
        ):
            replace(f"{label}-{key}", text, text == normalized, "prose", datatype)
            replace(f"{label}-{key}-constructed", normalized, True, "prose", datatype, text)
    replace("conflict-string", "Hello", False, "prose", "string")
    replace("conflict-prose", "Hello", False, "string", "prose")
    replace("custom-trimtick", "  Hello", True, datatype="trimtick")
    replace("datatype-alone", "  Hello", False, datatype="prose")
    for key, text, valid in (("008", "hello\n", False), ("009", "first\n \t\nlast", False),
                             ("010", "\n  first\n second\n\tlast", False),
                             ("010-control", "  first\n second\n\tlast", True)):
        replace(key, text, valid, datatype="prose")
