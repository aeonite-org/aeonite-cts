"""Small wire constructors for the scalar and container subset in C3."""

PROSE = "ProseLiteral"
STRING = "StringLiteral"
SYMBOL = "SymbolicLiteral"
NUMBER = "NumberLiteral"
OBJECT = "ObjectNode"
DOCUMENT = "aeon.document.v1"
COMPLETE = "aes.complete.v1"
PARTIAL = "aes.partial.v1"


def event(name, value=None, kind=PROSE, datatype=None, header=False):
    row = {"header" if header else "path": "$." + name, "kind": kind}
    if datatype is not None:
        row.update(datatype=datatype, generics=[], clarifiers=[])
    if value is not None:
        row["value"] = value
    return row


def stream(*events, document=True, profile=None):
    context = {}
    if profile:
        context["profile"] = profile
    if document:
        context["projection"] = DOCUMENT
    return dict(context=context, events=list(events))


def telex(data, version=2):
    lines = [f"telex.aes={version}"]
    for row in [data["context"], *data["events"]]:
        if row is not data["context"]:
            lines.append("")
        for key, text in row.items():
            if key in ("generics", "clarifiers"):
                assert text == []
                continue
            escaped = text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")
            lines.append(f"{key}={escaped}")
    return ("\n".join(lines) + "\n").encode()


def frame(raw):
    assert len(raw) < 128
    return bytes([len(raw)]) + raw


def film(data, version=2, override=None):
    ctx = data["context"]
    flags = int("profile" in ctx) + 2 * int("projection" in ctx)
    wire = bytes.fromhex("4f5f5fff") + bytes([version, flags])
    for field in ctx.values():
        wire += frame(field.encode())
    kinds = {PROSE: 26, STRING: 1, NUMBER: 2, OBJECT: 17, SYMBOL: 24}
    for row in data["events"]:
        control = int("header" in row) + 2 * int("datatype" in row)
        code = override if override is not None else kinds[row["kind"]]
        record = bytes([control, code]) + frame((row.get("header") or row["path"]).encode())
        if "datatype" in row:
            assert row["generics"] == row["clarifiers"] == []
            record += frame(frame(row["datatype"].encode()) + b"\0\0")
        if "value" in row:
            record += frame(row["value"].encode())
        wire += frame(record)
    return wire


def cases(add):
    sample = stream(event("message", "hello"), document=False)
    good = {
        "default": sample,
        "worked": stream(event("intro", "Hello\nworld", header=True), event("message", "hello", STRING)),
        "empty": stream(),
        "body": stream(event("message", "")),
        "header": stream(event("message", "", header=True)),
        "mixed": stream(event("intro", None, OBJECT, header=True),
                        event("intro.x", "A😀\n  B  ", PROSE, "productDescription", True),
                        event("x", "A😀\n  B  ", STRING), event("y", "A\\nB", PROSE, "prose"),
                        event("z", "  Hello", STRING, "string"), profile=COMPLETE),
        "partial": stream(event("x", "A", header=True), event("x", "A"), profile=PARTIAL),
        "generic": stream(event("profile", "x", PROSE, "string", True),
                          event("x", "  Hello", STRING, "prose")),
    }
    bad = {
        "root": (stream({"header": "$", "kind": OBJECT}), "AES_INVALID_HEADER_PATH"),
        "late": (stream(event("x", "X"), event("h", "H", header=True)), "AES_HEADER_ORDER"),
        "parent": (stream(event("h.x", "H", header=True), profile=PARTIAL), "AES_MISSING_PARENT"),
        "unknown": (stream(event("x", "a", "FutureLiteral")), "AES_UNKNOWN_KIND"),
    }
    for plane in ("header", "body"):
        for mode in ("partial", "complete"):
            row = event("x", "  Hello", header=plane == "header")
            data = stream(row, profile=PARTIAL if mode == "partial" else COMPLETE)
            bad[f"{plane}-{mode}"] = (data, "AES_INVALID_VALUE")
    for lane, encode in (("events", None), ("telex", telex), ("film", film)):
        def wire(data, version=2):
            if not encode:
                return dict(stream=data)
            return dict(bytes_hex=encode(data, version).hex())

        opts = {} if not encode else dict(version=2, nodes="indexed")
        for name, data in good.items():
            for op, src, dst in (("read", wire(data), dict(stream=data)),
                                 ("write", dict(stream=data), wire(data)),
                                 ("cycle", wire(data), dict(passes=[dict(stream=data, wire=wire(data))] * 2))):
                add(lane, name + "-" + op, op, dict(**opts, **src), dst)
        for name, (data, error) in bad.items():
            add(lane, name + "-write", "write", dict(**opts, stream=data), None, error)
            if lane == "film" and name == "unknown":
                continue
            add(lane, name + "-read", "read", dict(**opts, **wire(data)), None, error)
        add(lane, "invalid-cycle", "cycle", dict(**opts, **wire(bad["header-complete"][0])),
            None, "AES_INVALID_VALUE")
        incomplete = event("x", "Hello", PROSE, "prose")
        del incomplete["clarifiers"]
        add(lane, "descriptor", "write", dict(**opts, stream=stream(incomplete)), None, "AES_DATATYPE_COMPONENTS")
        missing = stream(event("x"))
        add(lane, "missing", "write", dict(**opts, stream=missing), None, "AES_MISSING_VALUE")
        if not encode:
            continue
        for version in (1, 3):
            add(lane, f"preamble-{version}", "read", dict(**opts, **wire(sample, version)), None,
                lane.upper() + "_INVALID_PREAMBLE")
        add(lane, "old-writer", "write", dict(version=1, nodes="indexed", stream=sample), None, "unsupported-kind")
        for nodes in ("indexed", "tagged"):
            add(lane, "old-reader-" + nodes, "read", dict(version=1, nodes=nodes, **wire(sample, 1)), None,
                "FILM_INVALID_KIND" if lane == "film" else "AES_UNKNOWN_KIND")
            add(lane, "current-" + nodes, "read", dict(version=2, nodes=nodes, **wire(sample)), dict(stream=sample))
    for plane in ("header", "body"):
        for profile in (COMPLETE, PARTIAL):
            for datatype in (None, "description"):
                row = event("x", "  Hello", PROSE, datatype, plane == "header")
                label = f"{plane}-{profile.split('.')[1]}-{datatype or 'untyped'}"
                add("events", label, "validate", dict(stream=stream(row, profile=profile)),
                    dict(original=row, emitted=[]), "AES_INVALID_VALUE")
                fixed = dict(row, value="Hello  ")
                add("events", label + "-fixed", "validate", dict(stream=stream(fixed, profile=profile)),
                    dict(original=fixed, emitted=[]))
    for code, nodes in ((255, "indexed"), (25, "indexed"), (20, "tagged"), (21, "tagged")):
        add("film", f"reserved-{code}", "read", dict(version=2, nodes=nodes, bytes_hex=film(sample, override=code).hex()),
            None, "FILM_INVALID_KIND")
