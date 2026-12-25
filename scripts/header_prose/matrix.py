"""Authoring helpers for the v2 header and prose examples. No AEON implementation."""
from collections import defaultdict
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SUITES = defaultdict(list)
H = '$.<"aeon">'
NUM, STR, PROSE = "NumberLiteral", "StringLiteral", "ProseLiteral"
SEP, SYM = "SeparatorLiteral", "SymbolicLiteral"
UNTYPED = "UNTYPED_VALUE_IN_STRICT_MODE"
MISMATCH = "DATATYPE_LITERAL_MISMATCH"


def historical(lane):
    base = ROOT / "cts" / lane / "v1"
    name = "annotation-stream" if lane == "annotations" else lane
    manifest = json.loads((base / f"{name}-cts.v1.next.json").read_bytes())
    for ref in manifest["suites"]:
        suite = json.loads((base / ref["file"]).read_bytes()) if "file" in ref else ref
        for test in suite["tests"]:
            if test["id"] not in ref.get("exclude_tests", []):
                yield test


def span(source, needle, start=0):
    data, part = source.encode(), needle.encode()
    first = data.index(part, start)
    return [first, first + len(part)]


def diagnostic(stage, code, path=None, location=None):
    return dict(stage=stage, code=code, path=path, span=location)


def error(source, stage, code, token, path=None, start=0):
    return diagnostic(stage, code, path, span(source, token, start))


def add(lane, group, name, op, fixture, result=None, err=None, warning=None):
    expected = dict(ok=err is None, errors=[err] if err else [],
                    warnings=[warning] if warning else [], result=result)
    test = dict(id=f"hp-{lane}-{name}", operation=op, input=fixture, expected=expected)
    SUITES[lane, group].append(test)
    return test


def row(path, kind, value=None, datatype=None, **extra):
    record = dict(header="$" + path[len(H):]) if path.startswith(H + ".") else dict(path=path)
    record.update(kind=kind, **extra)
    if datatype:
        record.update(datatype=datatype, generics=[], clarifiers=[])
    if value is not None:
        record.update(value=value)
    return record


def inspect(name, source, fields=(), *, group="roots", mode=None, decl=None, version=None,
            fmt=None, claim_error=None, fixture=None, err=None, status=None, present=None):
    # Each field is (record, original binding spelling, literal spelling).
    bindings, offset = [], 0
    for record, binding, literal in fields:
        start, offset = span(source, binding, offset)
        item = dict(record, binding_span=[start, offset],
                    literal_span=[offset - len(literal.encode()), offset])
        if not binding.endswith(literal):
            raise ValueError(binding)
        if "header" in item:
            item["path"] = H + item.pop("header")[1:]
        bindings.append(item)
    if fixture is None:
        fixture = dict(source=source)
    if mode:
        fixture["mode"] = mode
    resolved = not err or err["stage"] not in ("syntax", "input", "structure", "declaration")
    if not err:
        present = any(r["path"].startswith(H + ".") for r in bindings)
    warning = None
    if version:
        status = "supported" if version == "1.0" else "unsupported"
        if status == "unsupported":
            warning = error(source, "capability", "UNSUPPORTED_VERSION", "^" + version, H + ".version")
    result = dict(parse_ok=not err, format_id=fmt, header_present=present, declared_mode=decl,
                  effective_mode=(mode or decl or "transport") if resolved else None,
                  mode_source=("external" if mode else "declared" if decl else "default") if resolved else None,
                  version=version, version_support=status or "absent",
                  claim=("failed" if claim_error else "verified" if decl else "absent"),
                  claim_error=claim_error, bindings=bindings)
    return add("core", group, name, "inspect", fixture, result, err, warning)


def core(name, source, err=None, group="roots", **options):
    add("core", group, name, "validate-core", dict(source=source, **options),
        None if err else dict(valid=True), err)


def project(name, fixture, rows, group="planes", err=None):
    for plane in ("document", "body"):
        selected = rows if plane == "document" else [r for r in rows if "path" in r]
        add("aes", group, name + "-" + plane, "project-" + plane, fixture,
            None if err else dict(events=selected), err)


def validate(name, rows, err=None, partial=False, group="planes"):
    add("aes", group, name, "validate-partial" if partial else "validate-aes",
        dict(events=rows), None if err else dict(events=rows), err)


def canonical(name, fixture, text=None, err=None, group="layout"):
    add("canonical", group, name, "reconstruct" if "events" in fixture else "canonicalize",
        fixture, None if err else dict(canonical_hex=text.encode().hex()), err)


def annotations(name, source, items=(), fixture=None):
    result, offset = [], 0
    for kind, raw, path in items:
        start, offset = span(source, raw, offset)
        result.append(dict(kind=kind, raw=raw, form="line" if raw.startswith("//") else "block",
                           span=[start, offset], target=dict(kind="path", path=path)))
    add("annotations", "attachments", name, "annotations", fixture or dict(source=source),
        dict(annotations=result))
