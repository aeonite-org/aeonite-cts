"""Artifact checks for the opt-in AEON 1.0 header and prose targets."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "cts.protocol.v2"
SPEC_REVISION = "6ff3df3916ccb33beb8ad2a57982e69283674c77"
LOCK_SHA256 = "08098a5956add0aec3842062af0a95eb3887dec947556748ca9598ad14deb458"
OPERATIONS = {
    "core": ("inspect", "validate-core", "inspect-frames", "source-spans", "aeos-gate"),
    "annotations": ("annotations",),
    "aes": ("project-document", "project-body", "validate-aes", "validate-partial",
            "construct-prose", "convert-prose"),
    "canonical": ("canonicalize", "reconstruct"),
}
SUITE_COUNTS = {
    "core": {"": 11, "roots": 55, "modes": 58, "references": 42, "transport": 28, "vectors": 82},
    "annotations": {"": 2, "attachments": 28},
    "aes": {"": 7, "planes": 136, "vectors": 525},
    "canonical": {"": 8, "layout": 82, "vectors": 331, "legacy": 338},
}
COUNTS = {lane: sum(groups.values()) for lane, groups in SUITE_COUNTS.items()}
MODES = ("transport", "strict", "custom")
HEADER = '$.<"aeon">'
DESCRIPTOR = {"datatype", "generics", "clarifiers"}
STAGES = ("input", "syntax", "structure", "declaration", "presence", "family",
          "policy", "value", "reference", "capability", "claim", "aes")
CONTAINERS = ("ObjectNode", "ListNode", "TupleLiteral", "NodeLiteral")
KINDS = ("NumberLiteral", "StringLiteral", "ProseLiteral", "SymbolicLiteral",
         "SeparatorLiteral", "CloneReference", "PointerReference")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique_members(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate JSON member {key!r}")
        obj[key] = value
    return obj


def invalid_number(token):
    raise ValueError(f"non-integer JSON number {token}")


def decode(data: bytes):
    value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_members,
                       parse_constant=invalid_number, parse_float=invalid_number)
    # Escaped lone surrogates can survive json.loads even on a strict byte stream.
    json.dumps(value, ensure_ascii=False).encode("utf-8")
    return value


def keys(obj, names, label):
    if not isinstance(obj, dict) or obj.keys() != set(names):
        raise ValueError(f"{label}: expected {sorted(names)}")


def hex_bytes(s):
    require(isinstance(s, str) and re.fullmatch(r"(?:[0-9a-f]{2})*", s), "invalid octet hex")
    return bytes.fromhex(s)


def host_bytes(fixture):
    # This conversion is only for checking fixture oracles. Pass the authored
    # units to the SUT unchanged, including invalid units and any initial BOM.
    raw = b"".join(unit.to_bytes(2, "little") for unit in fixture["utf16_units"])
    return raw.decode("utf-16-le").encode("utf-8")


def check_span(span, fixture):
    require(isinstance(span, list) and len(span) == 2 and all(type(x) is int for x in span),
            "expected integer span pair")
    start, end = span
    if "utf16_units" in fixture:
        try:
            data = host_bytes(fixture)
        except UnicodeDecodeError:
            require(0 <= start < end <= len(fixture["utf16_units"]), "invalid host-unit span")
            return
    else:
        data = fixture["source"].encode() if "source" in fixture else hex_bytes(fixture["bytes_hex"])
    size = len(data)
    try:
        data.decode()
    except UnicodeDecodeError:
        pass  # The offending octets need not themselves be UTF-8.
    else:
        for pos in span:
            require(not (0 <= pos < size and 128 <= data[pos] < 192), "split scalar in span")
    require(0 <= start < end <= size, "span outside input or empty")


def path_text(s):
    return isinstance(s, str) and s.startswith("$.") and not s.endswith(".")


def diagnostic(d, fixture):
    keys(d, ("stage", "code", "path", "span"), "diagnostic")
    require(d["stage"] in STAGES, "unknown error stage")
    require(isinstance(d["code"], str) and re.fullmatch("[A-Z][A-Z_0-9]*", d["code"]), "code")
    require(d["path"] is None or path_text(d["path"]), "diagnostic path")
    if "events" in fixture:
        require(d["span"] is None, "no source span for records")
    else:
        check_span(d["span"], fixture)


def descriptor(d):
    require(isinstance(d["datatype"], str) and re.fullmatch("[A-Za-z_][A-Za-z0-9_]*", d["datatype"]),
            "invalid datatype")
    require(isinstance(d["generics"], list) and isinstance(d["clarifiers"], list), "descriptor arrays")
    for arg in d["generics"]:
        keys(arg, DESCRIPTOR, "generic")
        descriptor(arg)
    for arg in d["clarifiers"]:
        keys(arg, ("kind", "value"), "clarifier")
        require(arg["kind"] in ("NumberLiteral", "StringLiteral") and isinstance(arg["value"], str),
                "clarifier payload")


def fixed_prose(s):
    # N(s) = s iff the boundaries and blanks are canonical and the common
    # horizontal prefix is empty. Never replace an observed value with N(s).
    if not s:
        return True
    lines = s.split("\n")
    return ("\r" not in s and bool(lines[0]) and bool(lines[-1])
            and all(not line or line.strip(" \t") for line in lines)
            and not os.path.commonprefix([line for line in lines if line]).startswith((" ", "\t")))


def records(rows, *, native=None, body=False, established=True, partial=False, invalid_root=False):
    require(isinstance(rows, list), "records array")
    seen = set()
    in_body = False
    last_end = 0
    for row in rows:
        require(isinstance(row, dict), "record object")
        address = "header" if native is None and "header" in row else "path"
        fields = {address, "kind"}
        if row.get("kind") not in CONTAINERS:
            fields.add("value")
        if row.get("kind") == "NodeLiteral":
            fields.add("tag")
            require(isinstance(row.get("tag"), str), "node tag")
        if "identity" in row:
            fields.add("identity")
            require(isinstance(row["identity"], str) and row["identity"], "structural identity")
        if native is not None:
            fields.update(("binding_span", "literal_span"))
        if DESCRIPTOR.intersection(row):
            fields.update(DESCRIPTOR)
        keys(row, fields, "record")
        if "datatype" in row:
            descriptor(row)
        path = row[address]
        if invalid_root and address == "header" and path == "$":
            require(rows == [{"header": "$", "kind": "ObjectNode"}], "invalid root control")
            continue
        require(path_text(path) and path != HEADER, "member address required")
        is_header = address == "header"
        if native is not None:
            is_header = path.startswith(HEADER + ".")
            for name in ("binding_span", "literal_span"):
                check_span(row[name], native)
            a, b = row["binding_span"]
            c, d = row["literal_span"]
            require(last_end <= a <= c < d == b, "binding and literal span order")
            last_end = b
        else:
            require(not path.startswith(HEADER + "."), "native address in portable plane")
        require(not is_header or not (body or in_body), "header plane or order")
        in_body |= not is_header
        require((address, path) not in seen, "duplicate address")
        if row["kind"] == "NodeLiteral" and not re.search(r"\[\d+\]$", path):
            segment = re.search(r'\.(\["[^"]*"\]|\w+)$', path)
            require(segment is not None, "named node address")
            last = segment[1]
            name = json.loads(last[1:-1]) if last.startswith('["') else last
            require(row["tag"] == name, "named node tag mismatch")
        if native is None and established and (is_header or not partial):
            # This observation subset uses simple members, attributes and indices.
            parent = re.sub(r'(?:\.(?:@\.)?(?:\w+|\["[^"]*"\])|\[\d+\])$', '', path)
            require(parent == "$" or (address, parent) in seen, "missing parent")
        seen.add((address, path))
        require((native is None and row["kind"] in CONTAINERS) or
                (row["kind"] in KINDS and isinstance(row.get("value"), str)), "record kind or value")
        if established and row["kind"] == "ProseLiteral":
            require(fixed_prose(row["value"]), "non-fixed established prose")


def check_input(op, fixture):
    require(isinstance(fixture, dict), "input object")
    if op == "source-spans":
        require(isinstance(fixture.get("source"), str), "authored source")
    if op == "inspect-frames":
        keys(fixture, ("frames",), "framed input")
        require(isinstance(fixture["frames"], list) and len(fixture["frames"]) >= 2, "frames")
        for frame in fixture["frames"]:
            check_input("inspect", frame)
            require("bytes_hex" in frame and "mode" not in frame, "frame input")
        return
    if op == "construct-prose":
        keys(fixture, ("text",), "decoded text")
        require(isinstance(fixture["text"], str), "decoded text")
        return
    if op in ("validate-aes", "validate-partial", "reconstruct", "convert-prose"):
        keys(fixture, ("events",), "records")
        records(fixture["events"], established=False, invalid_root=op == "validate-aes")
        if op == "convert-prose":
            rows = fixture["events"]
            require(len(rows) == 1 and rows[0] == dict(path="$.p", kind="StringLiteral",
                                                       value=rows[0].get("value")), "conversion source")
        return
    carriers = {"source", "bytes_hex", "utf16_units"}.intersection(fixture)
    require(len(carriers) == 1, "exactly one source carrier")
    allowed = carriers.copy()
    if "max_value_nesting_depth" in fixture:
        allowed.add("max_value_nesting_depth")
        limit = fixture["max_value_nesting_depth"]
        require(op in ("validate-core", "canonicalize") and type(limit) is int and limit >= 0,
                "value nesting limit")
    if "mode" in fixture:
        allowed.add("mode")
        require(fixture["mode"] in MODES, "external mode")
    if "source" in fixture:
        require(isinstance(fixture["source"], str), "source must be scalar text")
    elif "utf16_units" in fixture:
        units = fixture["utf16_units"]
        require(op == "inspect" and isinstance(units, list)
                and all(type(x) is int and 0 <= x <= 65535 for x in units), "host UTF-16 units")
    else:
        data = hex_bytes(fixture["bytes_hex"])
        if "chunk_ends" in fixture:
            allowed.add("chunk_ends")
            ends = fixture["chunk_ends"]
            require(isinstance(ends, list) and ends and all(type(x) is int for x in ends)
                    and all(0 < x < len(data) for x in ends) and ends == sorted(set(ends)),
                    "expected strictly increasing internal byte boundaries")
    keys(fixture, allowed, "input")


def inspection(result, fixture, ok):
    keys(result, ("parse_ok", "format_id", "header_present", "declared_mode", "effective_mode",
                  "mode_source", "version", "version_support", "claim", "claim_error", "bindings"),
         "inspection")
    require(result["parse_ok"] is ok, "parse status")
    fmt = result["format_id"]
    require(fmt is None or isinstance(fmt, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]*", fmt),
            "format identifier")
    records(result["bindings"], native=fixture)
    require(type(result["header_present"]) is bool or not ok and result["header_present"] is None,
            "header presence")
    if ok:
        header = {b["path"]: b["value"] for b in result["bindings"] if b["path"].startswith(HEADER + ".")}
        require(result["header_present"] == bool(header), "header presence mismatch")
        require(result["declared_mode"] == header.get(HEADER + ".mode"), "mode binding mismatch")
        require(result["version"] == header.get(HEADER + ".version"), "version binding mismatch")
    else:
        require(not result["bindings"], "partial bindings")
    decl = result["declared_mode"]
    require(decl is None or decl in MODES, "declared mode")
    if ok or result["effective_mode"] is not None:
        source = "external" if "mode" in fixture else "declared" if decl else "default"
        require(result["mode_source"] == source
                and result["effective_mode"] == fixture.get("mode", decl or "transport"), "mode resolution")
    else:
        require(result["mode_source"] is None, "unresolved mode")
    support, version = result["version_support"], result["version"]
    if support in ("supported", "unsupported"):
        require(isinstance(version, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version)
                and (version == "1.0") == (support == "supported"), "version support")
    else:
        require(version is None and (support == "absent" or not ok and support in ("invalid", "undiscovered")),
                "version status")
    claim = result["claim"]
    require(claim in (("verified", "failed", "unchecked") if decl else ("absent",)), "claim status")
    require(not ok or claim != "unchecked", "unchecked declaration")
    if claim == "failed":
        diagnostic(result["claim_error"], fixture)
        require(result["claim_error"]["stage"] == "claim", "claim stage")
    else:
        require(result["claim_error"] is None, "unexpected claim diagnostic")


def check_expected(op, fixture, expected):
    keys(expected, ("ok", "errors", "warnings", "result"), "expected")
    ok, errors, warnings, result = (expected[k] for k in ("ok", "errors", "warnings", "result"))
    require(isinstance(errors, list) and len(errors) <= 1 and isinstance(warnings, list)
            and len(warnings) <= 1 and ok is (not errors), "status")
    # These operations have no top-level source coordinates. Frame spans
    # are relative to individual byte fixtures and checked below.
    if op in ("inspect-frames", "construct-prose"):
        require(ok, f"{op} requires a successful expectation")
    require(op == "inspect" or not warnings, "unexpected warning")
    for d in errors + warnings:
        diagnostic(d, fixture)
    if op in ("validate-aes", "validate-partial", "reconstruct"):
        for event in fixture["events"]:
            path = event.get("header", event.get("path"))
            if path == "$":
                require(not ok and errors[0]["code"] == "AES_INVALID_HEADER_PATH", "root rejection")
            if event["kind"] == "ProseLiteral" and not fixed_prose(event["value"]):
                require(not ok and errors[0] == dict(stage="aes", code="AES_INVALID_VALUE",
                                                      path=path, span=None), "established prose rejection")
    if "bytes_hex" in fixture:
        # Cross-check the oracle only. Never send decoded bytes to the adapter.
        try:
            hex_bytes(fixture["bytes_hex"]).decode("utf-8")
        except UnicodeDecodeError:
            require(not ok and errors[0]["stage"] == "input" and errors[0]["code"] == "INVALID_UTF8",
                    "malformed bytes must fail at input")
    if "utf16_units" in fixture:
        try:
            host_bytes(fixture)
        except UnicodeDecodeError as exc:
            first = exc.start // 2
            require(not ok and errors[0] == dict(stage="input", code="INVALID_UNICODE_SCALAR",
                                                  path=None, span=[first, first + 1]),
                    "invalid host text must identify the offending UTF-16 unit at input")
    if op == "inspect-frames":
        keys(result, ("frames",), "framed result")
        frames = result["frames"]
        require(ok and not warnings and isinstance(frames, list)
                and len(frames) == len(fixture["frames"]), "frame count or status")
        for frame, item in zip(fixture["frames"], frames):
            check_expected("inspect", frame, dict(ok=True, warnings=[], errors=[], result=item))
    elif op == "inspect":
        inspection(result, fixture, ok)
        require(bool(warnings) == (result["version_support"] == "unsupported")
                and all(w["code"] == "UNSUPPORTED_VERSION" and w["stage"] == "capability"
                        for w in warnings), "version warning")
    elif not ok:
        require(result is None, "output on failure")
    elif op == "source-spans":
        keys(result, ("wrapper_span", "bindings"), "authored spans")
        wrapper = result["wrapper_span"]
        if wrapper is not None:
            check_span(wrapper, fixture)
            data = fixture["source"].encode()
            authored = data[wrapper[0]:wrapper[1]]
            require(authored.startswith(b":aeon") and authored.endswith(b"}"), "expanded wrapper endpoints")
        require(isinstance(result["bindings"], list) and result["bindings"], "span bindings")
        end = 0
        for item in result["bindings"]:
            keys(item, ("path", "binding_span", "literal_span"), "authored binding")
            require(path_text(item["path"]), "binding path")
            for name in ("binding_span", "literal_span"):
                check_span(item[name], fixture)
            a, b = item["binding_span"]
            c, d = item["literal_span"]
            require(end <= a <= c < d == b, "authored span order")
            if item["path"].startswith(HEADER + "."):
                colon = fixture["source"].encode()[a:a+1] == b":"
                require(colon == (wrapper is None), "authored header form")
            if wrapper:
                inside = wrapper[0] < a and b < wrapper[1]
                require(inside == item["path"].startswith(HEADER + "."), "wrapper membership")
            end = b
    elif op in ("validate-core", "aeos-gate"):
        keys(result, ("valid",), "validation")
        require(result["valid"] is True, "validation success")
    elif op in ("canonicalize", "reconstruct"):
        keys(result, ("canonical_hex",), "canonical result")
        data = hex_bytes(result["canonical_hex"])
        data.decode()
        if data:
            require(data.endswith(b"\n") and not data.endswith(b"\n\n") and b"\r" not in data
                    and not data.startswith((b"\xef\xbb\xbf", b"\n", b" ", b"\t")), "canonical framing")
        if fixture.get("source") == "" or fixture.get("bytes_hex") == "" or fixture.get("events") == []:
            require(not data, "empty input must emit zero bytes")
        if fixture.get("events"):
            require(data, "nonempty document records require canonical bytes")
    elif op == "annotations":
        keys(result, ("annotations",), "annotation stream")
        require(isinstance(result["annotations"], list), "annotations array")
        end = 0
        for item in result["annotations"]:
            keys(item, ("kind", "form", "span", "raw", "target"), "annotation")
            require(item["kind"] in ("doc", "annotation", "hint", "structure", "profile", "instructions")
                    and item["form"] in ("line", "block"), "annotation kind or form")
            keys(item["target"], ("kind", "path"), "annotation target")
            require(item["target"]["kind"] == "path" and path_text(item["target"]["path"]), "target path")
            check_span(item["span"], fixture)
            start, stop = item["span"]
            raw = fixture["source"].encode() if "source" in fixture else hex_bytes(fixture["bytes_hex"])
            require(end <= start and item["raw"] == raw[start:stop].decode(), "annotation order or raw")
            end = stop
    else:
        keys(result, ("events",), "portable stream")
        records(result["events"], body=op == "project-body", partial=op == "validate-partial")
        if op in ("construct-prose", "convert-prose"):
            rows = result["events"]
            require(len(rows) == 1 and rows[0] == dict(path="$.p", kind="ProseLiteral",
                                                       value=rows[0].get("value")), "constructed prose")
        if op in ("validate-aes", "validate-partial"):
            require(fixture["events"] == result["events"], "repair during validation")


def verify_sources(root, specs):
    lock = (root / "docs/protocol/v2/spec-sources.json").read_bytes()
    require(hashlib.sha256(lock).hexdigest() == LOCK_SHA256, "source lock digest")
    data = decode(lock)
    require(data["specification_revision"] == SPEC_REVISION, "specification revision")
    if specs is not None:
        for name, digest in data["sources"].items():
            require(hashlib.sha256((specs / name).read_bytes()).hexdigest() == digest,
                    f"specification digest mismatch: {name}")


def load_target(lane, root=ROOT):
    require(lane in OPERATIONS, "unknown lane")
    stem = lane + "-header-prose"
    base = root / "cts" / lane / "v1"
    manifest = decode((base / (stem + "-cts.v1.next.json")).read_bytes())
    keys(manifest, ("meta", "suites"), "manifest")
    meta = manifest["meta"]
    require(meta == dict(lane=lane, snapshot_id=stem + "-next-cts-v1-snapshot-0.2",
                         sut_protocol=PROTOCOL, specification_revision=SPEC_REVISION,
                         conformance=dict(surface="experimental", experimental_default="exclude"),
                         test_count=COUNTS[lane]), f"{lane} target metadata")
    refs = manifest["suites"]
    groups = SUITE_COUNTS[lane]
    require(isinstance(refs, list) and len(refs) == len(groups), "required suite count")
    tests = []
    for ref, (group, count) in zip(refs, groups.items()):
        name = stem + ("-" + group if group else "")
        keys(ref, ("id", "file", "content_sha256", "exclude_tests"), "suite reference")
        require(ref["id"] == name and ref["file"] == f"suites/{name}.json" and ref["exclude_tests"] == [],
                "suite identity or exclusion")
        raw = (base / ref["file"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == ref["content_sha256"], "suite digest mismatch")
        suite = decode(raw)
        keys(suite, ("id", "tests"), "suite")
        require(suite["id"] == name and isinstance(suite["tests"], list) and len(suite["tests"]) == count,
                "suite identity or count")
        tests.extend(suite["tests"])
    ids = set()
    for case in tests:
        keys(case, ("id", "operation", "input", "expected"), "test")
        name, op = case["id"], case["operation"]
        require(isinstance(name, str) and re.fullmatch(f"hp-{lane}-[a-z0-9-]+", name)
                and name not in ids, f"invalid or duplicate case ID {name!r}")
        ids.add(name)
        try:
            require(op in OPERATIONS[lane], "operation outside selected lane")
            check_input(op, case["input"])
            check_expected(op, case["input"], case["expected"])
        except ValueError as exc:
            raise ValueError(f"{name}: {exc}") from exc
    require({test["operation"] for test in tests} == set(OPERATIONS[lane]), "missing operation")
    return meta, tests
