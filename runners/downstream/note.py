"""Note 2 positional fixtures, including deliberately invalid document payloads."""
import struct

from .carriers import STRING, NUMBER, PROSE, event, film, stream, telex

# Only the records used here. Tag 30 contains established prose.
FIELDS = {1: "?n *n", 2: "*n", 3: "t n", 4: "t ?t ?t *n n", 5: "t n",
          6: "?t ?t ?n *n *n", 7: "?t ?t *n n", 8: "t", 12: "t", 14: "t",
          23: "t ?t **n ?t *n", 24: "*n", 25: "*n", 26: "*n", 27: "t *n", 29: "u", 30: "t"}


def positional(x, field="n"):
    if field.startswith("?"):
        return b"\0" if x is None else b"\1" + positional(x, field[1:])
    if field.startswith("*"):
        assert len(x) < 128
        return bytes([len(x)]) + b"".join(positional(i, field[1:]) for i in x)
    if field == "u":
        return struct.pack("<Q", int(x))
    if field == "t":
        raw = x.encode()
        assert len(raw) < 128
        return bytes([len(raw)]) + raw
    fields = FIELDS[x[0]].split()
    assert len(fields) == len(x) - 1
    return bytes([x[0]]) + b"".join(positional(item, f) for item, f in zip(x[1:], fields))


def compact(raw):
    data = bytearray(struct.pack("<Q", len(raw)))
    slots = {}

    def visit(offset):
        key = (struct.unpack_from("<I", raw, offset)[0] * 2654435761 >> 16) & 65535
        prev = slots.get(key)
        slots[key] = offset
        return prev

    def literals(start, end):
        for i in range(start, end, 128):
            part = raw[i:min(i + 128, end)]
            data.append(len(part) - 1)
            data.extend(part)

    pos = start = 0
    while pos + 4 <= len(raw):
        old = visit(pos)
        count = 0
        if old is not None and pos - old <= 65535:
            while count < 130 and pos + count < len(raw) and raw[pos + count] == raw[old + count]:
                count += 1
        if count < 4:
            pos += 1
            continue
        literals(start, pos)
        data.extend(struct.pack("<BH", 125 + count, pos - old))
        start = pos + count
        for offset in range(pos + 1, min(start, len(raw) - 3)):
            visit(offset)
        pos = start
    literals(start, len(raw))
    return bytes(data)


def note(tree, profile, version=2):
    data = positional(tree)
    if profile == 2:
        data = compact(data)
    return (struct.pack("<8sHHIQIHHQQ", bytes.fromhex("4e4f54450d0a1a89"), version, 0,
                        profile, 48 + len(data), 1, 1, 1, 48, len(data)) + data).hex()


def cases(add, ordered):
    def header(x):
        return [1, [2, [[3, "x", x]]], []]

    def body(x):
        return [1, None, [[4, "x", None, None, [], x]]]

    valid = {
        "empty": [1, None, []], "number": body([8, "42"]),
        "ordered": [1, None, ordered[2]], "header": header([30, "A"]),
        "string-header": header([12, "A"]), "hello": body([30, "Hello"]),
        "spaces": body([30, "Hello  "]), "empty-text": body([30, ""]),
        "string": body([12, "  Hello"]), "lines": body([30, "A😀\n  B  "]),
        "both": [1, [2, [[3, "z", [30, ""]], [3, "a", [12, ""]]]], body([30, ""])[2]],
        "typed": header([7, None, "prose", [], [30, "A"]]),
        "profile": [1, [2, [[3, "profile", [7, None, "string", [], [12, "core"]]]]], []],
    }
    invalid = {
        "present-empty": [1, [2, []], []], "bad-header": header([30, " A"]),
        "bad-body": body([30, "  Hello"]), "wrapped": header([7, None, "prose", [], [30, " A"]]),
        "nested": body([25, [[30, "Hello\n"]]]),
    }
    for profile in (1, 2):
        for name, tree in {**valid, **invalid}.items():
            wire = dict(bytes_hex=note(tree, profile))
            doc = dict(tree=tree)
            for op, src, dst in (("read", wire, doc), ("write", doc, wire),
                                 ("cycle", wire, dict(tree=tree, **wire))):
                if op == "cycle" and name in invalid:
                    continue
                add("note", f"p{profile}-{name}-{op}", op, dict(profile=profile, **src),
                    dst if name in valid else None, "document" if name in invalid else None)
        add("note", f"p{profile}-version", "read",
            dict(profile=profile, bytes_hex=note(valid["empty"], profile, 1)), None, "version")
    for name, tree in valid.items():
        add("note", name, "validate", dict(tree=tree), dict(tree=tree))
    for name, tree in invalid.items():
        add("note", name, "validate", dict(tree=tree), None, "document")
        for fmt in ("aeon", "events", "telex", "film"):
            add("note", name + "-" + fmt, "export", dict(tree=tree, format=fmt), None, "document")
    for profile in (1, 2):
        add("note", f"p{profile}-invalid-cycle", "cycle",
            dict(profile=profile, bytes_hex=note(invalid["bad-body"], profile)), None, "document")
    add("note", "recompile-invalid", "recompile", dict(tree=invalid["present-empty"]), None, "document")
    add("note", "equal-invalid", "equal", dict(left_hex=note(valid["empty"], 1),
        right_hex=note(invalid["present-empty"], 2)), None, "document")
    for other in ("header", "string-header", "typed"):
        add("note", "equal-" + other, "equal", dict(left_hex=note(valid["header"], 1),
            right_hex=note(valid[other], 2)), dict(equal=other == "header"))
    for name, source, data in (
        ("empty", "", stream()), ("number", "x = 42", stream(event("x", "42", NUMBER))),
        ("header", ":x = >`A`", stream(event("x", "A", header=True))),
        ("typed", ":x:prose = >`A`", stream(event("x", "A", PROSE, "prose", True))),
        ("profile", ':profile = "core"', stream(event("profile", "core", STRING, "string", True))),
        ("both", ':z = >``\n:a = ""\nx = >``', stream(event("z", "", header=True),
            event("a", "", STRING, header=True), event("x", ""))),
        ("string", 'x = "  Hello"', stream(event("x", "  Hello", STRING))),
        ("lines", "x = >`A😀\\n  B  `", stream(event("x", "A😀\n  B  "))),
    ):
        tree = valid[name]
        doc = dict(tree=tree)
        # Exercise the actual imported document, including any retained metadata.
        add("note", "interchange-" + name, "interchange", dict(stream=data),
            dict(passes=[dict(tree=tree, stream=data)] * 2))
        add("note", "source-" + name, "import", dict(format="aeon", source=source), doc)
        add("note", "recompile-" + name, "recompile", doc, dict(tree=tree, expanded=tree[1] is not None))
        for fmt, encode in (("events", None), ("telex", telex), ("film", film)):
            value = dict(bytes_hex=encode(data).hex()) if encode else dict(stream=data)
            for op, src, dst in (("import", value, doc), ("export", doc, value)):
                add("note", f"{fmt}-{name}-{op}", op, dict(format=fmt, **src,
                    **({"projection": "aeon.document.v1"} if op == "export" else {})), dst)
    add("note", "interchange-invalid", "interchange", dict(stream=stream(event("x", "  Hello"))),
        None, "AES_INVALID_VALUE")
    add("note", "body-only", "export", dict(tree=valid["header"], format="events", projection="body"),
        None, "unrepresentable")
    add("note", "body-import", "import", dict(format="events", stream=stream(event("x", "42", NUMBER),
        document=False)), dict(tree=valid["number"]))


    for fmt, encode in (("events", None), ("telex", telex), ("film", film)):
        for label, data, error in (
            ("invalid", stream(event("x", "  Hello")), "AES_INVALID_VALUE"),
            ("partial", stream(event("x", "Hello"), profile="aes.partial.v1"), "unrepresentable"),
        ):
            value = dict(bytes_hex=encode(data).hex()) if encode else dict(stream=data)
            add("note", f"{fmt}-{label}-import", "import", dict(format=fmt, **value), None, error)
