#!/usr/bin/env python3
"""Mutable exact WTC materialization tests. Integration is separately selected."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shlex
import sys

from jsonschema import Draft202012Validator, ValidationError, SchemaError
from run_aeonic_arithmetic import decode, require
from wtc_elapsed_protocol import execute_programs
import wtc_elapsed_materialization_vectors as v

ROOT = Path(__file__).resolve().parents[1] / "cts" / v.LANE / "v1"
MANIFEST = v.LANE + "-cts.v1.next.json"
REVISION = "b8e5c52408e8e6da6475ebd70ad9928d352bddba"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-temporal-wtc-elapsed-materialization-v1.aeon",
        "sha256": "97401342d96d8deccb79126ea1a06b462abd7f45f2cf84bee71979e88516f919",
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-materialization-contract.schema.json",
        "sha256": "53b6cde1e8ae8c35afc52427e984fa7e7451eeb06918e2f8491a31bb98ae64df",
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-materialization-resource-defaults.json",
        "sha256": "da9d60b8b19dc843e9b4586d35f2ac3ec0fac33057638d4e6017955f618c36b5",
    },
    "elapsed": {
        "path": "resources/aeonic-operations/v1/snapshots/0.1/wtc-elapsed-contract.schema.json",
        "sha256": "fe71a0badd84ce6c369b0e9ada6cb37ebea8f12f95d8c6b554d77ff272f878fa",
    },
    "elapsed_defaults": {
        "path": "resources/aeonic-operations/v1/snapshots/0.1/wtc-elapsed-resource-defaults.json",
        "sha256": "4d12ac00e2d904946381665bc8b3b5b42061c226090f2ccb7f7231ae3fce0cd1",
    },
}


def render(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def corpus():
    files = {}
    suites = []
    for name, programs in v.cases().items():
        filename = "suites/" + name + ".json"
        files[filename] = render(dict(id=name, tests=programs))
        suites.append(dict(id=name, file=filename, content_sha256=sha256(files[filename]).hexdigest()))
    meta = dict(
        lane=v.LANE,
        binding=v.BINDING,
        profile=v.PROFILE,
        capability=v.CAPABILITY,
        target=v.LANE + "-v1-next",
        snapshot_id=v.LANE + "-cts-v1-snapshot-0.1",
        conformance=dict(surface="working-next", stable=False),
        specification_revision=REVISION,
        resources=PINS,
    )
    files[MANIFEST] = render(dict(meta=meta, suites=suites))
    return files


def prepare(root, specs, integration):
    files = corpus()
    hashes = {}

    def read(path, digest):
        data = path.read_bytes()
        require(sha256(data).hexdigest() == digest, "Changed input: " + str(path))
        hashes[path] = digest
        return data

    for path, data in files.items():
        read(root / path, sha256(data).hexdigest())
    resources = {k: read(specs / pin["path"], pin["sha256"]) for k, pin in PINS.items()}
    schema = json.loads(resources["schema"])
    elapsed = json.loads(resources["elapsed"])
    defaults = json.loads(resources["defaults"])
    for doc in [schema, elapsed]:
        Draft202012Validator.check_schema(doc)

    def check(key, value, doc=schema):
        Draft202012Validator(dict(doc, **{"$ref": "#/$defs/" + key})).validate(value)

    check("defaults", defaults)
    arithmetic = json.loads(resources["elapsed_defaults"])
    check("operationLimits", arithmetic["operation"], elapsed)
    manifest = json.loads(files[MANIFEST])
    programs = []
    seen = set()
    for suite in manifest["suites"]:
        for program in json.loads(files[suite["file"]])["tests"]:
            name = program["id"]
            require(name not in seen and program["steps"], "Duplicate or empty program")
            seen.add(name)
            previous = []
            for item in program["steps"]:
                f = item["fixture"]
                expected = item["expected"]
                result = expected["result"]
                shift = result.get("operation") == "shiftElapsed"
                doc = elapsed if shift else schema
                check("operationLimits", f["limits"], doc)
                check("result", result, doc)
                for entry in f.get("allow", []):
                    check("authorityPair", entry)
                for link in ("fromStep", "handleOnly"):
                    if link in f:
                        index = f[link]
                        require(
                            type(index) is int and 0 <= index < len(previous) and previous[index] is not None,
                            "Invalid handle source",
                        )
                success = result["outcome"] == "value"
                require(expected["handle"] is success, "Inconsistent handle observation")
                if success or "fromStep" in f:
                    request = deepcopy(f["request"]) if "request" in f else decode(f["raw"])
                    key = "source" if shift else "instant"
                    if "fromStep" in f:
                        require(request["input"][key] is None, "Expected chain placeholder")
                        request["input"][key] = previous[f["fromStep"]]
                    check("request", request, doc)
                    src = request["input"][key]
                if success:
                    record = result["value"] if shift else result["value"]["instant"]
                    if not shift:
                        require(record == src, "Materialization changed its input")
                previous.append(record if success else None)
            if (suite["id"] == "integration") == integration:
                programs.append(program)
    require(programs, "Missing programs")
    controls = dict(allow=[v.pair(v.FIRST)], evidence="cts")
    if integration:
        controls.update(mapping=v.e.MAP, zones=v.e.ZONES, authorities=[v.e.TZ], elapsedDefaults=arithmetic)
    return programs, defaults, controls, manifest["meta"], hashes


def run(args, execute=None, root=ROOT):
    programs, defaults, controls, meta, hashes = prepare(root, args.specs_root, args.integration)
    result = execute_programs(args, execute, programs, defaults, controls, meta)
    for path, digest in hashes.items():
        require(sha256(path.read_bytes()).hexdigest() == digest, "Input changed during run: " + str(path))
    result.update(
        surface="integration" if args.integration else "standalone",
        snapshot_id=meta["snapshot_id"],
        manifest_sha256=hashes[root / MANIFEST],
        specification_revision=REVISION,
        frozen_artifact_execution=False,
    )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--specs-root", type=Path, required=True)
    p.add_argument("--integration", action="store_true")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--sut")
    p.add_argument("--timeout", type=float, default=20)
    p.add_argument("--cwd", type=Path)
    args = p.parse_args()
    try:
        if not 0 < args.timeout <= 86400 or (not args.check and not any(shlex.split(args.sut))):
            p.error("Invalid timeout or adapter command")
        report = run(args)
    except (OSError, ValueError, ValidationError, SchemaError) as error:
        print(str(error)[:500], file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0 if args.check or report["complete_passing_execution"] else 1


if __name__ == "__main__":
    sys.exit(main())
