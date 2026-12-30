"""Directional observations over the pinned carrier and delivery fixtures."""

if __package__:
    from .header_prose import require
else:
    from header_prose import require


def derived(source, operation, result):
    return {"id": operation + "-" + source["id"], "operation": operation,
            "input": source["input"],
            "expected": {"ok": True, "errors": [], "warnings": [], "result": result}}


def _reader(lane, case):
    op = case["operation"]
    if lane == "film" and op == "decode" and case["expected"]["ok"]:
        # Only the combined codec must also prove byte-for-byte re-encoding.
        return derived(case, "decode-stream", {"stream": case["expected"]["result"]["stream"]})
    if lane == "telex" and op == "canonicalize":
        # Retain the original rejection stage and line. Successful parse
        # acceptance needs no emitter. Combined assesses the canonical bytes.
        if case["expected"]["ok"]:
            return derived(case, "accept-input", {"accepted": True})
        return dict(case, id="accept-input-" + case["id"], operation="accept-input")
    return case


def _interchange(rows, fmt):
    # The two independent frozen directions agree on complete indexed
    # documents. A cycle has to feed the import result into the exporter.
    exports = {case["expected"]["result"]["bytes_hex"]: case["input"]["tree"]
               for case in rows if case["operation"] == "export"
               and case["input"]["format"] == fmt and case["expected"]["ok"]}
    for case in rows:
        if (case["operation"] == "import" and case["input"]["format"] == fmt
                and case["expected"]["ok"]):
            wire = case["input"]["bytes_hex"]
            tree = case["expected"]["result"]["tree"]
            require(exports.pop(wire, None) == tree, f"unpaired {fmt} import")
            yield derived(case, "wire-cycle", {"tree": tree, "bytes_hex": wire})
    require(not exports, f"unpaired {fmt} exports")


def selections(rows):
    """Local checks per scope. The common resolver adds named prerequisites."""
    groups = {}

    def select(lane, scope, *ops):
        group = [(lane, case) for case in rows[lane] if case["operation"] in ops]
        groups[lane + "/" + scope] = group
        return group

    shared = [("events", c) for c in rows["events"] if c["operation"] in ("validate", "diagnostics")]
    for lane in ("events", "telex", "film"):
        source = rows[lane]
        reader = [(lane, _reader(lane, c)) for c in source
                  if c["operation"] in ("read", "parse", "canonicalize", "decode")
                  or (lane == "telex" and c["operation"] == "diagnostics")]
        writer = select(lane, "writer", "write", "encode")
        if lane in ("events", "telex"):
            reader.extend(shared)
            writer.extend(shared)
        groups[lane + "/reader"] = reader
        combined = select(lane, "combined", "cycle", "canonicalize", "reencode")
        # Keep the original canonical bytes observation for all successes.
        if lane == "film":
            combined.extend((lane, c) for c in source
                            if c["operation"] == "decode" and c["expected"]["ok"])
    select("film", "transcode", "transcode")

    select("note", "storage.reader", "read", "validate", "equal")
    select("note", "storage.writer", "write", "validate")
    select("note", "storage.combined", "cycle")
    note = rows["note"]
    for fmt in ("aeon", "events", "telex", "film"):
        for op in ("import", "export"):
            groups[f"note/{fmt}.{op}"] = [
                ("note", c) for c in note if c["operation"] == op and c["input"]["format"] == fmt]
    select("note", "aeon.combined", "recompile")
    # Observe successful exports using a reference reader external to
    # the subject. The original export-only corpus has only rejections.
    groups["note/aeon.export"].extend(
        ("note", derived(c, "export-source", c["expected"]["result"]))
        for c in note if c["operation"] == "recompile" and c["expected"]["ok"])
    select("note", "events.combined", "interchange")
    for fmt in ("telex", "film"):
        groups[f"note/{fmt}.combined"] = [("note", c) for c in _interchange(note, fmt)]

    for c in rows["poem"]:
        fixture = c["input"]
        key = f"poem/binding{fixture['binding']}.{fixture['transport']}." + c["operation"]
        groups.setdefault(key, []).append(("poem", c))
        if c["operation"] == "encode" and c["expected"]["ok"]:
            result = dict(c["expected"]["result"], deliveries=[
                {"path": "$.article", "kind": "ProseLiteral", "value": "Hello"}])
            groups.setdefault("poem/binding2.http.combined", []).append(
                ("poem", derived(c, "http-cycle", result)))
    return groups
