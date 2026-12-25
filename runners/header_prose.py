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
LOCK_SHA256 = "c28e67e1b105eeae60f077aeaf36754da0d139f1e222276711c1f2d88f8b1f03"
OPERATIONS = {
    "core": ("inspect",),
    "annotations": ("annotations",),
    "aes": ("project-document", "project-body", "validate-aes"),
    "canonical": ("canonicalize", "reconstruct"),
}
COUNTS = {"core": 11, "annotations": 2, "aes": 7, "canonical": 8}
MODES = ("transport", "strict", "custom")
HEADER = '$.<"aeon">'
DESCRIPTOR = {"datatype", "generics", "clarifiers"}
STAGES = ("input", "syntax", "structure", "declaration", "presence", "family",
          "value", "reference", "capability", "claim", "aes")
# This first scalar observation profile does not claim arbitrary AES coverage.
KINDS = ("NumberLiteral", "StringLiteral", "ProseLiteral", "SymbolicLiteral", "SeparatorLiteral")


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


def records(rows, *, native=None, body=False, established=True):
    require(isinstance(rows, list), "records array")
    seen = set()
    in_body = False
    last_end = 0
    for row in rows:
        require(isinstance(row, dict), "record object")
        address = "header" if native is None and "header" in row else "path"
        fields = {address, "kind", "value"}
        if native is not None:
            fields.update(("binding_span", "literal_span"))
        if DESCRIPTOR.intersection(row):
            fields.update(DESCRIPTOR)
        keys(row, fields, "scalar record")
        if "datatype" in row:
            descriptor(row)
        path = row[address]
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
        seen.add((address, path))
        require(row["kind"] in KINDS and isinstance(row["value"], str), "scalar kind or value")
        if established and row["kind"] == "ProseLiteral":
            require(fixed_prose(row["value"]), "non-fixed established prose")


def check_input(op, fixture):
    require(isinstance(fixture, dict), "input object")
    if op in ("validate-aes", "reconstruct"):
        keys(fixture, ("events",), "complete document")
        records(fixture["events"], established=False)
        return
    carriers = {"source", "bytes_hex", "utf16_units"}.intersection(fixture)
    require(len(carriers) == 1, "exactly one source carrier")
    allowed = carriers.copy()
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
    for d in errors + warnings:
        diagnostic(d, fixture)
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
    if op == "inspect":
        inspection(result, fixture, ok)
        require(bool(warnings) == (result["version_support"] == "unsupported")
                and all(w["code"] == "UNSUPPORTED_VERSION" and w["stage"] == "capability"
                        for w in warnings), "version warning")
    elif not ok:
        require(result is None, "output on failure")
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
        records(result["events"], body=op == "project-body")
        if op == "validate-aes":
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
    require(meta == dict(lane=lane, snapshot_id=stem + "-next-cts-v1-snapshot-0.1",
                         sut_protocol=PROTOCOL, specification_revision=SPEC_REVISION,
                         conformance=dict(surface="experimental", experimental_default="exclude"),
                         test_count=COUNTS[lane]), f"{lane} target metadata")
    refs = manifest["suites"]
    require(isinstance(refs, list) and len(refs) == 1, "expected one required suite")
    ref = refs[0]
    keys(ref, ("id", "file", "content_sha256", "exclude_tests"), "suite reference")
    require(ref["id"] == stem and ref["file"] == f"suites/{stem}.json" and ref["exclude_tests"] == [],
            "suite identity or exclusion")
    raw = (base / ref["file"]).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ref["content_sha256"], "suite digest mismatch")
    suite = decode(raw)
    keys(suite, ("id", "tests"), "suite")
    tests = suite["tests"]
    require(suite["id"] == stem and isinstance(tests, list) and len(tests) == COUNTS[lane],
            "suite identity or count")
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
