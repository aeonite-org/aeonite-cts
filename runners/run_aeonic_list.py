#!/usr/bin/env python3
"""Validate or exercise ListOperations snapshot 0.1 or working 0.2. Never issue a stable claim."""

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError, SchemaError

LANE = "aeonic-list"
ROOT = Path(__file__).resolve().parents[1] / "cts" / LANE / "v1"
FROZEN = "aeonic-list-cts.v1.snapshot-0.1.json"
FROZEN_SHA256 = "4268b7623a1069960f104c04c37f8fcb751aed013cc3265f9aeb5b8d63312634"
MANIFEST = LANE + "-cts.v1.next.json"
MAX_PROTOCOL_BYTES = 8 * 1024 * 1024
SPEC_REVISION = "30994a435c3ed13166efa3480727cb943e40ae60"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-list-v1.aeon",
        "sha256": "10727719ecc63aa20760195efb4f00c6e276b5ecde0e5c6e5df45bc4878133c5",
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/list-contract.schema.json",
        "sha256": "a5b7f1a2f3816dae39087086b8ee8d6a6fa6d490ba59afb96fd74534ff7c1f50",
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/list-resource-defaults.json",
        "sha256": "7572cc35f61e55dae18cf62793fbada224d35514c047ae49431537c57c32bb62",
    },
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def response_json(text, decoder):
    """Parse nested transport extensions without relying on interpreter stack depth.

    raw_decode handles scalar tokens only. Each frame tracks whether another
    member is mandatory, optional, or requires a preceding comma.
    """
    i = 0
    frames = []

    def space():
        nonlocal i
        while i < len(text) and text[i] in " \n\t\r":
            i += 1

    def take(token):
        nonlocal i
        if text.startswith(token, i):
            i += 1
            space()
            return True
        return False

    space()
    while True:
        key = None
        if frames:
            parent = frames[-1]
            mapping = isinstance(parent, dict)
            if take("}" if mapping else "]"):
                value = frames.pop()
                if frames:
                    continue
                break
            if parent:
                require(take(","), "Missing comma")
            if mapping:
                require(text.startswith('"', i), "Expected object key")
                key, i = decoder.raw_decode(text, i)
                require(key not in parent, "Duplicate JSON key")
                space()
                require(take(":"), "Missing colon")
        if take("{"):
            value = {}
        elif take("["):
            value = []
        else:
            value, i = decoder.raw_decode(text, i)
            space()
        if frames:
            if mapping:
                parent[key] = value
            else:
                parent.append(value)
        if isinstance(value, (dict, list)):
            frames.append(value)
        elif not frames:
            break
    require(i == len(text), "Trailing JSON content")
    return value


def decode(text, *, response=False):
    def pairs(items):
        obj = dict(items)
        require(len(obj) == len(items), "Duplicate JSON key")
        return obj

    def invalid(value):
        raise ValueError("Non-JSON constant: " + value)

    # No asserted response field admits JSON numbers. Keep numeric tokens
    # distinct from strings and Booleans without converting ignored extensions
    # through the host integer or floating-point range. Artifact settings
    # still need real integers for schema checks and adapter dispatch.
    def opaque(token):
        return object()

    options = dict(parse_int=opaque, parse_float=opaque) if response else {}
    if response:
        return response_json(text, json.JSONDecoder(parse_constant=invalid, **options))
    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)


def equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b


class Transport:
    def __init__(self, args):
        self.args = args

    def execute(self, envelope):
        # Trusted command. The output cap is checked after process exit.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.run(
                shlex.split(self.args.sut),
                input=json.dumps(envelope, separators=(",", ":")).encode(),
                stdout=out,
                stderr=err,
                cwd=self.args.cwd,
                timeout=self.args.timeout,
            )
            if proc.returncode:
                err.seek(0)
                raise ValueError(
                    "SUT harness failure: " + err.read(300).decode("utf-8", "replace")
                )
            out.seek(0)
            data = out.read(MAX_PROTOCOL_BYTES + 1)
            require(len(data) <= MAX_PROTOCOL_BYTES, "SUT output exceeds harness cap")
            return data.decode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def corpus():
    """Keep the complete manifest, expectations and all suites reproducible."""
    from list_vectors import PROFILE, BINDING, SUITES

    meta = dict(
        lane=LANE,
        sut_protocol="cts.protocol.v1",
        binding=BINDING,
        profile=PROFILE,
        capability="ListOperations",
        target=LANE + "-v1-next",
        snapshot_id=LANE + "-cts-v1-snapshot-0.2",
        conformance=dict(surface="working-next", stable=False),
        specification_revision=SPEC_REVISION,
        **PINS
    )
    files = {}
    suites = []
    for make in SUITES:
        name = make.__name__
        path = "suites/" + name + ".json"
        files[path] = encode(dict(id=name, tests=list(make())))
        suites.append(dict(id=name, file=path, content_sha256=digest(files[path])))
    files[MANIFEST] = encode(dict(meta=meta, suites=suites))
    return files


def prepare(root, specs, *, working=False):
    checked = {}

    def read(path, expected):
        data = path.read_bytes()
        require(digest(data) == expected, "Content mismatch: " + str(path))
        checked[path] = expected
        return data

    name = MANIFEST if working else FROZEN
    expected = digest(corpus()[name]) if working else FROZEN_SHA256
    manifest = decode(read(root / name, expected))
    meta = manifest["meta"]
    inputs = {
        k: read(specs / meta[k]["path"], meta[k]["sha256"])
        for k in ("source", "schema", "defaults")
    }
    defaults = decode(inputs["defaults"])
    schema = decode(inputs["schema"])
    Draft202012Validator.check_schema(schema)

    def validator(key):
        return Draft202012Validator(dict(schema, **{"$ref": "#/$defs/" + key}))

    limits, result, request = map(validator, ["resourceLimits", "result", "request"])
    limits.validate(defaults)
    require(
        defaults.keys() == schema["$defs"]["resourceLimits"]["properties"].keys(),
        "Incomplete settings",
    )
    ids = set()
    rows = []
    for suite in manifest["suites"]:
        artifact = decode(read(root / suite["file"], suite["content_sha256"]))
        require(artifact["id"] == suite["id"], "Suite identity mismatch")
        require(artifact["tests"], "Empty suite")
        for row in artifact["tests"]:
            require(row["id"] not in ids, "Duplicate case")
            ids.add(row["id"])
            fixture = row["fixture"]
            validator("context").validate(fixture.get("context", {}))
            limits.validate(row["policy"]["resourceLimits"])
            result.validate(row["expected"])
            if row["expected"]["outcome"] == "value":
                req = (
                    fixture["request"]
                    if "request" in fixture
                    else decode(fixture["requestText"])
                )
                request.validate(req)
                require(
                    req["operation"] == row["expected"]["operation"],
                    "Different result operation",
                )
            rows.append(row)
    require(
        {
            r["expected"].get("operation")
            for r in rows
            if r["expected"]["outcome"] == "value"
        }
        == {"concat", "length", "at", "slice", "reverse"},
        "Incomplete operations",
    )
    return rows, defaults, checked, meta, checked[root / name]


def verify(response, expected):
    require(isinstance(response, dict), "Expected protocol object")
    ok = expected["outcome"] == "value"
    require(
        response.get("ok") is ok and response.get("warnings") == [],
        "Status or warnings mismatch",
    )
    errors = response.get("errors")
    require(
        isinstance(errors, list) and len(errors) == (0 if ok else 1),
        "Wrong error count",
    )
    if not ok:
        fields = dict(code=expected["reason"], path=None, span=None, phase=None)
        require(
            isinstance(errors[0], dict)
            and all(
                k in errors[0] and equal(errors[0][k], v) for k, v in fields.items()
            ),
            "Diagnostic mismatch",
        )
    require(equal(response.get("result"), expected), "Operation result mismatch")


def check_laws(call):
    """Use actual successful values as the next operands."""

    # Fixed law inputs, independent of the mutable example generator.
    def number(x):
        return dict(category="finiteNumber", value=str(x))

    def seq(*values):
        return dict(category="list", elements=list(values))

    def request(op, args):
        return dict(
            binding="aeonic.operations.list.v1", operation=op, input=dict(operands=args)
        )

    def ok(op, value, work):
        return dict(
            outcome="value",
            operation=op,
            value=value,
            metadata=dict(referencesPresent=False),
            work=str(work),
        )

    A = dict(category="string", value="é")
    B = number("1.0")
    C = dict(category="string", value="e\u0301")
    X = dict(seq(A, B, C), metadata=dict(datatype="list", identity="outer"))
    Y = seq(C, B, A)

    def step(key, op, args, out, w=1):
        return call("law-" + key, dict(request=request(op, args)), ok(op, out, w), {})

    rev = step("reverse", "reverse", [X], Y, 4)
    twice = step("twice", "reverse", [rev], seq(A, B, C), 4)
    require(equal(twice["elements"], X["elements"]), "Double reversal")
    length = step("length", "length", [X], number(3))
    full = step("full", "slice", [X, number(0), length], seq(A, B, C), 4)
    require(equal(full["elements"], X["elements"]), "Full slice")
    left = seq(A)
    right = seq(B, C)
    n = step("left", "length", [left], number(1))
    m = step("right", "length", [right], number(2))
    joined = step("join", "concat", [left, right], seq(A, B, C), 4)
    size = step("size", "length", [joined], number(3))
    require(
        int(size["value"]) == int(n["value"]) + int(m["value"]), "Concatenated length"
    )
    last = step("last", "at", [X, number(2)], C)
    first = step("first", "at", [rev, number(0)], C)
    require(equal(last, first), "Reverse indexing")
    return 4


def execute(args, rows, defaults, checked, meta, manifest_sha256):
    transport = Transport(args)
    completed = laws = 0

    def call(key, fixture, expected, limits):
        nonlocal completed
        envelope = dict(
            lane=LANE,
            case_id=key,
            fixture=fixture,
            policy=dict(resourceLimits=dict(defaults, **limits)),
        )
        try:
            response = decode(transport.execute(envelope), response=True)
            verify(response, expected)
        except (ValueError, OSError, subprocess.SubprocessError, RecursionError) as exc:
            raise ValueError(key + ": " + str(exc)) from exc
        completed += 1
        return response["result"].get("value")

    if not args.check_only:
        for row in rows:
            call(
                row["id"],
                row["fixture"],
                row["expected"],
                row["policy"]["resourceLimits"],
            )
        laws = check_laws(call)
    for path, sha in checked.items():
        require(
            digest(path.read_bytes()) == sha, "Changed during execution: " + str(path)
        )
    complete = completed == len(rows) + 10 and laws == 4
    return dict(
        target=meta["target"],
        snapshot_id=meta["snapshot_id"],
        specification_revision=meta["specification_revision"],
        manifest_sha256=manifest_sha256,
        law_assertions=laws,
        frozen_artifact_execution=complete and manifest_sha256 == FROZEN_SHA256,
        cases=len(rows),
        executions=completed,
        artifact_validation=True,
        complete_passing_execution=complete,
        stable_conformance_claim=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--specs-root", type=Path, required=True)
    p.add_argument("--next", action="store_true", help="Select mutable working 0.2")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-only", action="store_true")
    mode.add_argument("--sut", help="Trusted cts.protocol.v1 adapter command")
    p.add_argument("--cwd", type=Path)
    p.add_argument("--timeout", type=float, default=20)
    args = p.parse_args()
    if not 0 < args.timeout <= 86400 or (not args.check_only and not args.sut.strip()):
        p.error("Supply a command and positive timeout up to 86400 seconds")
    try:
        if not args.check_only:
            require(bool(shlex.split(args.sut)), "No command")
        report = execute(args, *prepare(ROOT, args.specs_root, working=args.next))
    except (
        OSError,
        ValueError,
        RecursionError,
        subprocess.SubprocessError,
        ValidationError,
        SchemaError,
    ) as exc:
        print(str(exc)[:1024], file=sys.stderr)
        return 1
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
