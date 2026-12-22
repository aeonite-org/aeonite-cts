#!/usr/bin/env python3
"""Validate or exercise the working string binding. Never issue a stable claim."""

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError, SchemaError
from run_aeonic_arithmetic import require, decode, equal
from run_aeonic_rational_arithmetic import Runner as Transport
from string_vectors import LANE, PROFILE, BINDING, examples, failures, guards

ROOT = Path(__file__).resolve().parents[1] / "cts" / LANE / "v1"
MANIFEST = LANE + "-cts.v1.next.json"
SPEC_REVISION = "4320bd3af2126335471bbb75b2b58b3e460096c9"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-string-v1.aeon",
        "sha256": "fd1f7d9d2b9b96fb57fe6f7e1b1ca5a27fddb0d68e852e77bcc249b896cf98fb",
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/string-contract.schema.json",
        "sha256": "4c45fcf26e57586eafe95f27bed5e519a26477a516df7a873977670e3d04be7d",
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/string-resource-defaults.json",
        "sha256": "b5970ce07a77f17947766048d29ff80b61a483641c8d41d905cccc80c633aa0b",
    },
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def corpus():
    """Keep the complete manifest, expectations and all suites reproducible."""
    meta = dict(
        lane=LANE,
        sut_protocol="cts.protocol.v1",
        binding=BINDING,
        profile=PROFILE,
        capability="StringOperations",
        target=LANE + "-v1-next",
        snapshot_id=LANE + "-cts-v1-snapshot-0.1",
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


def prepare(root, specs):
    checked = {}

    def read(path, expected):
        data = path.read_bytes()
        require(digest(data) == expected, "Content mismatch: " + str(path))
        checked[path] = expected
        return data

    inputs = {k: read(specs / v["path"], v["sha256"]) for k, v in PINS.items()}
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
    for path, data in corpus().items():
        artifact = decode(read(root / path, digest(data)))
        if path == MANIFEST:
            continue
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
    return rows, defaults, checked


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


def execute(args, rows, defaults, checked):
    transport = Transport.__new__(Transport)
    transport.args = args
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
                verify(decode(transport.execute(envelope)), row["expected"])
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
        target=LANE + "-v1-next",
        manifest_sha256=checked[ROOT / MANIFEST],
        cases=len(rows),
        executions=completed,
        artifact_validation=True,
        complete_passing_execution=completed == len(rows) > 0,
        stable_conformance_claim=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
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
        report = execute(args, *prepare(ROOT, args.specs_root))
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
