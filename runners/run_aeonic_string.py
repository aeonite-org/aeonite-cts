#!/usr/bin/env python3
"""Validate or exercise the frozen or working string binding. Never issue a stable claim."""

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError, SchemaError

LANE = "aeonic-string"
ROOT = Path(__file__).resolve().parents[1] / "cts" / LANE / "v1"
MANIFEST = LANE + "-cts.v1.next.json"
FROZEN = LANE + "-cts.v1.snapshot-0.1.json"
MAX_PROTOCOL_BYTES = 8 * 1024 * 1024
FROZEN_SHA256 = "40bde55ed28fd44248f0830646e02ef10f19da99e954442f90519aa9e5774501"
SPEC_REVISION = "c65ba2321adf34793bf26d08e7ae9d345f1ef6a9"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-string-v1.aeon",
        "sha256": "2898c1b84bf63ac6d4f7a32c94308f3c3780c044d1c2a2d60b0ba8fc04877ae1",
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/string-contract.schema.json",
        "sha256": "1cb309eda50163fe2a3978754c5ce867ea55f59ab5ab3ffdae5dedce4d8055da",
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/string-resource-defaults.json",
        "sha256": "b5970ce07a77f17947766048d29ff80b61a483641c8d41d905cccc80c633aa0b",
    },
}


# Keep the string checker independent of mutable arithmetic and vector helpers.
def require(condition, message):
    if not condition:
        raise ValueError(message)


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
    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid, **options)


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
    from string_vectors import PROFILE, BINDING, examples, failures, guards

    meta = dict(
        lane=LANE,
        sut_protocol="cts.protocol.v1",
        binding=BINDING,
        profile=PROFILE,
        capability="StringOperations",
        target=LANE + "-v1-next",
        snapshot_id=LANE + "-cts-v1-snapshot-0.2",
        conformance=dict(surface="working-next", stable=False),
        specification_revision=SPEC_REVISION,
        **PINS
    )
    files = {}
    suites = []
    for name, make in [
        ("operations", examples),
        ("diagnostics", failures),
        ("resources", guards),
    ]:
        path = "suites/" + name + ".json"
        files[path] = encode(dict(id=name, tests=list(make())))
        suites.append(dict(id=name, file=path, content_sha256=digest(files[path])))
    files[MANIFEST] = encode(dict(meta=meta, suites=suites))
    return files


def prepare(root, specs, working=False):
    checked = {}

    def read(path, expected):
        data = path.read_bytes()
        require(digest(data) == expected, "Content mismatch: " + str(path))
        checked[path] = expected
        return data

    if working:
        expected = corpus()
        name = MANIFEST
        manifest = decode(read(root / name, digest(expected[name])))
    else:
        name = FROZEN
        manifest = decode(read(root / name, FROZEN_SHA256))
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
        for row in artifact["tests"]:
            require(row["id"] not in ids, "Duplicate case")
            ids.add(row["id"])
            fixture = row["fixture"]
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
        == {"concat", "length", "charAt", "slice", "trim", "contains"},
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


def execute(args, rows, defaults, checked, meta, manifest_sha256):
    transport = Transport(args)
    completed = 0
    if not args.check_only:
        for row in rows:
            limits = dict(defaults, **row["policy"]["resourceLimits"])
            envelope = dict(
                lane=LANE,
                case_id=row["id"],
                fixture=row["fixture"],
                policy=dict(resourceLimits=limits),
            )
            try:
                verify(
                    decode(transport.execute(envelope), response=True), row["expected"]
                )
            except (
                ValueError,
                OSError,
                subprocess.SubprocessError,
                RecursionError,
            ) as exc:
                raise ValueError(row["id"] + ": " + str(exc)) from exc
            completed += 1
    for path, sha in checked.items():
        require(
            digest(path.read_bytes()) == sha, "Changed during execution: " + str(path)
        )
    return dict(
        target=meta["target"],
        snapshot_id=meta["snapshot_id"],
        specification_revision=meta["specification_revision"],
        manifest_sha256=manifest_sha256,
        frozen_artifact_execution=manifest_sha256 == FROZEN_SHA256
        and completed == len(rows) > 0,
        cases=len(rows),
        executions=completed,
        artifact_validation=True,
        complete_passing_execution=completed == len(rows) > 0,
        stable_conformance_claim=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--next", action="store_true", help="Select working 0.2 instead of frozen 0.1"
    )
    p.add_argument("--specs-root", type=Path, required=True)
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
        report = execute(args, *prepare(ROOT, args.specs_root, args.next))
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
