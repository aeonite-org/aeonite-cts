"""Document checks, observed GP inputs and binding-specific POEM delivery."""
import hashlib

from .carriers import COMPLETE, NUMBER, OBJECT, PROSE, STRING, SYMBOL, event, stream, telex


def integrity(add):
    typed = ":aeon = {\n  mode:symbol = |transport|\n  version:kadot = ^1.0\n}\n"
    omitted = typed.replace(":symbol", "").replace(":kadot", "")
    examples = {
        "intrinsic": (":version = ^1.0\n:mode = |transport|", typed),
        "typed": (":aeon = {version:kadot=^1.0,mode:symbol=|transport|}", typed),
        "omitted": (":aeon = {version=^1.0,mode=|transport|}", omitted),
        "version": (":version = ^1.0", ":aeon = {\n  version:kadot = ^1.0\n}\n"),
        "one": ("x = 1", "x = 1\n"),
        "version-one": (":version = ^1.0, x = 1", ":aeon = {\n  version:kadot = ^1.0\n}\n\nx = 1\n"),
        "profile": (':profile = "core"', ':aeon = {\n  profile:string = "core"\n}\n'),
        "worked": (':profile = "core"\n:summary = >`  First\\n    Second`\nn=^1',
                   ':aeon = {\n  profile:string = "core"\n  summary = >`\n    First\n      Second\n  `\n}\n\nn = ^1\n'),
        "empty": ("", ""), "payload": ('n=^1,s="a b"', 'n = ^1\ns = "a b"\n'),
        "ordered": ("b=2,a=1", "a = 1\nb = 2\n"),
        "dependency": ("z=1,a=~z", "z = 1\na = ~z\n"),
        "header": (":n=3", ":aeon = {\n  n = 3\n}\n"),
        "both": (":n=3\nx=42", ":aeon = {\n  n = 3\n}\n\nx = 42\n"),
        "string": ('x="Hello"', 'x = "Hello"\n'),
        "prose": ("x=>`  Hello`", "x = >`Hello`\n"),
        "declared": ("x:prose=>`Hello`", "x:prose = >`Hello`\n"),
        "significant": (":x=>`  Hello  `", ":aeon = {\n  x = >`Hello  `\n}\n"),
        "ordinary": (':envelope = "keep"', ':aeon = {\n  envelope = "keep"\n}\n'),
        "nested": ('x={"aeon:envelope"=1}', 'x = {\n  "aeon:envelope" = 1\n}\n'),
    }
    envelope = '"aeon:envelope":securityEnvelope = {integrity:integrityBlock = {alg:string = "sha256", hash:bytes = #%s}}'
    for name, (source, text) in examples.items():
        raw = text.encode()
        digest = hashlib.sha256(raw).hexdigest()
        for attached in (False, True):
            original = source + ("\n" + envelope % digest + "\n// end" if attached else "")
            add("integrity", name + ("-attached" if attached else "-bare"), "gp",
                dict(source=original, mode="transport"), dict(inputs_hex=[raw.hex()], sha256=digest))
    for name, source, stage in (
        ("shape", '"aeon:envelope":securityEnvelope = 1', "envelope"),
        ("placement", envelope % ("00" * 32) + "\nb = 1", "envelope"),
        ("claim", ':mode=|strict|\nx="Hello"', "claim"),
        ("profile-family", ":profile = >`core`", "family"),
        ("reference", "a=~z,z=1", "reference"),
    ):
        add("integrity", name, "gp", dict(source=source, mode="transport"), dict(inputs_hex=[]), stage)
    add("integrity", "established", "gp", dict(stream=stream(event("x", "  Hello")), mode="transport"),
        dict(inputs_hex=[]), "AES_INVALID_VALUE")


def aeos(add):
    for name, source, mode, error, path in (
        ("body", ':mode=|strict|\nname="Example"', "transport", "UNTYPED_VALUE_IN_STRICT_MODE", "$.name"),
        ("header", ':aeon={mode=|strict|}\nname:string="Example"', "transport",
         "UNTYPED_VALUE_IN_STRICT_MODE", '$.<"aeon">.mode'),
        ("external", ':mode=|transport|\nname="Example"', "strict", "UNTYPED_VALUE_IN_STRICT_MODE", "$.name"),
        ("verified", ':aeon={mode:symbol=|strict|}\nname:string="Example"', "transport", None, None),
        ("absent", 'name="Example"', "transport", None, None),
    ):
        for schema in ("empty", "matching"):
            rules = [] if schema == "empty" else [dict(path="$.name", constraints=dict(required=True, type=STRING))]
            add("aeos", name + "-" + schema, "document", dict(source=source, mode=mode, rules=rules),
                dict(schema_checked=False, path=path) if error else dict(schema_checked=True), error)
    # The adapter obtains evidence by processing the first source under
    # its indicated mode, then requests validation of the second.
    strict = ':mode=|strict|\nname:string="Example"'
    untyped = ':mode=|strict|\nname="Example"'
    for label, prior, mode, current, error in (
        ("same", strict, "strict", strict, None),
        ("different-input", strict, "strict", untyped, "UNTYPED_VALUE_IN_STRICT_MODE"),
        ("effective-only", untyped, "transport", untyped, "UNTYPED_VALUE_IN_STRICT_MODE"),
    ):
        add("aeos", "evidence-" + label, "document",
            dict(source=current, mode="transport", prior=dict(source=prior, mode=mode), rules=[]),
            dict(schema_checked=False, path="$.name") if error else dict(schema_checked=True), error)
    bare = stream(event("name", "Example", STRING), document=False)
    add("aeos", "unavailable", "document", dict(stream=bare, rules=[]), dict(schema_checked=False), "unavailable")
    add("aeos", "body-only", "schema", dict(stream=bare, rules=[]), dict(events=bare["events"]))

    def check(name, rows, constraints, passed, path="$.x", error="type_mismatch"):
        rule = dict(path=path, constraints=constraints)
        add("aeos", name, "schema", dict(stream=stream(*rows), rules=[rule]), dict(events=rows),
            None if passed else error)

    for family in (STRING, PROSE):
        for datatype in (None, "description", family[:-7].lower()):
            rows = [event("x", "Hello", family, datatype)]
            prefix = f"{family.lower()}-{datatype or 'omitted'}-"
            for required in (STRING, PROSE):
                check(prefix + required.lower(), rows, dict(type=required), family == required)
            check(prefix + "declared", rows, dict(datatype="description"), datatype == "description")
        for length in (1, 2):
            check(f"{family.lower()}-emoji-{length}", [event("x", "😀", family)],
                  dict(min_length=length, max_length=length), length == 2, error="string_length_violation")
    for name, literal, length in (("constructed", ">`  Hello`", 5), ("exact", '"  Hello"', 7)):
        for label, rule, passed in (("length", dict(min_length=length, max_length=length), True),
                                    ("pattern", dict(pattern="Hello"), length == 5)):
            add("aeos", name + "-" + label, "document",
                dict(source="x = " + literal, mode="transport", rules=[dict(path="$.x", constraints=rule)]),
                dict(schema_checked=True), None if passed else "pattern_mismatch")
    either = dict(required=True, min_length=1, any_of=[dict(type=k) for k in (STRING, PROSE)])
    for family in (STRING, PROSE, SYMBOL):
        check(f"either-{family.lower()}", [event("x", "Hello", family)], either, family != SYMBOL)
        if family != SYMBOL:
            check(f"empty-{family.lower()}", [event("x", "", family)], either, False, error="string_length_violation")
    check("missing", [], either, False, error="missing_required_field")
    check("invalid", [event("x", "  Hello")], either, False, error="AES_INVALID_VALUE")
    header = [event("schema", "Hello", STRING, header=True)]
    check("plane", header, dict(required=True), False, "$.schema", "missing_required_field")
    check("native", header, dict(required=True), True, '$.<"aeon">.schema')
    for kind, value in ((NUMBER, "42"), (PROSE, "Hello")):
        first = dict(type=STRING, datatype="string")
        second = dict(type=kind)
        rule = dict(required=True, any_of=[first, second])
        samples = [[event("x", "Hello", STRING, "string")], [event("x", value, kind)], [],
                   [event("x", "Hello", STRING)]]
        add("aeos", "compose-" + kind.lower(), "compose",
            dict(path="$.x", initial=dict(required=True, **first), alternative=second,
                 samples=[stream(*rows) for rows in samples]),
            dict(rule=dict(path="$.x", constraints=rule), accepted=[True, True, False, False]))
        check("outer-" + kind.lower(), samples[1], dict(**rule, datatype="string"), False)


def poem(add, frozen):
    for transport, old in frozen.items():
        ws = transport == "websocket"
        tokens = {1: "poem.telex.v1" if ws else "application/vnd.aeon.poem-experiment+telex",
                  2: "poem.telex.v2" if ws else "application/vnd.aeon.poem-experiment.v2+telex"}
        fields = [event("poem", None, OBJECT, header=True),
                  event("poem.protocol", "poem.v1", STRING, header=True),
                  event("poem.policy", "poem.oneway.v1", STRING, header=True),
                  event("poem.role", "initiation", STRING, header=True)]
        if ws:
            fields.append(event("poem.interaction", "574f9552-ccce-4611-a742-5adaed4acb9f", STRING, header=True))
        fifo = event("message", "café", STRING)
        article = event("article", "Hello\nWorld  ")

        def dispatch(label, body, error=None, binding=2, version=2, selected=2, headers=fields, profile=COMPLETE,
                     document=True):
            raw = telex(stream(*headers, body, profile=profile, document=document), version)
            if label == "frozen" and raw != old:
                raise ValueError("historical POEM wire drift")
            add("poem", transport + "-" + label, "receive",
                dict(transport=transport, binding=binding, selected=tokens[selected], bytes_hex=raw.hex(),
                     application="fifo" if body["path"] == "$.message" else "article"),
                dict(deliveries=[] if error else [body]), error)

        dispatch("frozen", fifo, binding=1, version=1, selected=1)
        dispatch("old-kind", dict(fifo, kind=PROSE), "carrier", 1, 1, 1)
        dispatch("old-wire", fifo, "carrier", version=1)
        dispatch("new-wire", fifo, "carrier", binding=1, selected=1)
        dispatch("negotiation", article, "binding", selected=1)
        dispatch("profile", article, "carrier", profile=None)
        dispatch("projection", article, "carrier", document=False)
        dispatch("fifo", fifo)
        dispatch("fifo-prose", dict(fifo, kind=PROSE), "application")
        dispatch("article", article)
        dispatch("invalid", dict(article, value="  Hello"), "carrier")
        for i, row in enumerate(fields[1:], 1):
            for kind in ([PROSE, SYMBOL] if i == 3 else [PROSE]):
                changed = fields.copy()
                changed[i] = dict(row, kind=kind)
                dispatch(row["header"].split(".")[-1] + "-" + kind.lower(), article, "envelope", headers=changed)
        if not ws:
            obj = '{protocol="poem.v1",policy="poem.oneway.v1",role="initiation"}'
            add("poem", "invalid-source", "encode", dict(transport=transport, binding=2, application="article",
                source=":poem=" + obj.replace('"initiation"', '>`initiation`') + "\narticle = >`Hello`"),
                None, "envelope")
            for name, source in (("short", ":poem=" + obj), ("expanded", ":aeon={poem=" + obj + "}")):
                add("poem", name, "encode", dict(transport=transport, binding=2, application="article",
                    source=source + "\narticle = >`  Hello`"),
                    dict(bytes_hex=telex(stream(*fields, event("article", "Hello"), profile=COMPLETE)).hex()))


def structural(value):
    """AES Integrity section 7 for the string/list/map subset."""
    if isinstance(value, str):
        raw = value.encode()
        return f"s{len(raw)}:".encode() + raw
    if isinstance(value, list):
        return f"l{len(value)}:".encode() + b"".join(map(structural, value))
    return f"m{len(value)}:".encode() + b"".join(structural(k) + structural(value[k]) for k in sorted(value))


def aes_integrity(add):
    for order in ("exact", "canonical-semantic"):
        for scope in ("body", "document"):
            for name, h, body in (
                ("string", "Hello", event("x", "Hello", STRING)),
                ("prose", "Hello", event("x", "Hello")),
                ("typed", "Hello", event("x", "Hello", PROSE, "prose")),
                ("invalid", " Hello", event("x", "Hello")),
            ):
                data = stream(event("z", h, header=True), event("a", "😀", header=True), body)
                opts = dict(scope=f"aes.scope.{scope}.v1", ordering=f"aes.order.{order}.v1",
                            provenance="aes.provenance.excluded.v1", digest="sha256")
                rows = data["events"] if scope == "document" else [body]
                if order != "exact":
                    rows = sorted(rows, key=lambda row: ("path" in row, row.get("header") or row["path"]))
                covered = dict(integrity="aes.integrity.v1", events="aes.events.v1", profile=COMPLETE,
                               projection=data["context"]["projection"], records=rows, **opts)
                raw = b"aes.integrity.v1\0" + structural(covered)
                result = dict(inputs_hex=[raw.hex()], sha256=hashlib.sha256(raw).hexdigest())
                add("integrity", f"aes-{order}-{scope}-{name}", "aes", dict(stream=data, **opts),
                    dict(inputs_hex=[]) if name == "invalid" else result,
                    "AES_INVALID_VALUE" if name == "invalid" else None)


def consumers(add):
    for lane in ("finalize", "finalize-map", "inspect"):
        fixture = dict(source=":profile=>`Hello`\nx=1")
        if lane != "inspect":
            fixture.update(mode="transport", options=dict(scope="payload", materialization="projected",
                                                         include_paths=["$.x"]))
        add(lane, "invalid-header", "inspect" if lane == "inspect" else "project", fixture, None,
            "DATATYPE_LITERAL_MISMATCH")

    for name, prefix in (("absent", ""), ("supplied", ":x=>`H`\n")):
        source = prefix + 'x:prose=>`  Hello  `\ny:string="  Hello  "'
        for lane in ("finalize", "finalize-map"):
            options = dict(scope="payload", materialization="projected", include_paths=["$.x"])
            result = dict(document=dict(x="Hello  ")) if lane == "finalize" else dict(entries=[dict(path="$.x")])
            add(lane, name, "project", dict(source=source, options=options, mode="transport"), result)
        rows = [event("x", "Hello  ", PROSE, "prose"), event("y", "  Hello  ", STRING, "string")]
        if prefix:
            rows.insert(0, event("x", "H", header=True))
        add("inspect", name, "inspect", dict(source=source), dict(events=rows, declared_mode=None))
    for label, source, rows in (
        ("header-control", ":n=3\nx=42", [event("n", "3", NUMBER, header=True), event("x", "42", NUMBER)]),
        ("prose-control", "x=>`  Hello`", [event("x", "Hello")]),
    ):
        add("inspect", label, "inspect", dict(source=source), dict(events=rows, declared_mode=None))
    for family, literal in ((PROSE, ">`A😀`"), (STRING, '"A😀"')):
        for count in (1, 2):
            add("limits", f"{family.lower()}-{count}", "compile",
                dict(source="x=" + literal, max_string_codepoints=count),
                dict(events=[event("x", "A😀", family)]) if count == 2 else None,
                None if count == 2 else "max_string_codepoints")
    for name, source, error in (("match", "x:prose=>`Hello`", None),
                                ("string", 'x:prose="Hello"', "DATATYPE_LITERAL_MISMATCH"),
                                ("prose", "x:string=>`Hello`", "DATATYPE_LITERAL_MISMATCH"),
                                ("header", ":profile=>`Hello`", "DATATYPE_LITERAL_MISMATCH")):
        add("profile", name, "validate", dict(source=source, mode="strict"),
            None if error else dict(bindings=[dict(path="$.x", datatype="prose", kind="binding")]), error)
