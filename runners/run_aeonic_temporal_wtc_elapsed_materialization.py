#!/usr/bin/env python3
"""Exact WTC materialization snapshot 0.1 and mutable next. Integration is separately selected."""

import argparse
import builtins
import types
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shlex
import sys

from jsonschema import Draft202012Validator, ValidationError, SchemaError

ROOT = Path(__file__).resolve().parents[1]
LANE = "aeonic-temporal-wtc-elapsed-materialization"
LANE_ROOT = ROOT / "cts" / LANE / "v1"
FROZEN = LANE + "-cts.v1.snapshot-0.1.json"
FROZEN_SHA256 = "e0af4f5c16d80e8d749a6a4dde64c655a1bd2041d0f8524ce600d8b1d4ed9cd6"


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Changed materialization input: ' + str(path))
    return data


def frozen_protocol(helpers):
    """Resolve the three pinned sources locally, without pyc or global import changes."""
    modules = {}

    def local_import(name, globals=None, locals=None, fromlist=(), level=0):
        if not level and name in modules:
            return modules[name]
        return builtins.__import__(name, globals, locals, fromlist, level)

    # The transport also imports the comparator. Load in dependency order.
    for name in ('run_aeonic_arithmetic', 'run_aeonic_rational_arithmetic',
                 'wtc_elapsed_protocol'):
        path = f'runners/{name}.py'
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / path)
        module.__builtins__ = dict(vars(builtins), __import__=local_import)
        exec(compile(helpers[path], module.__file__, 'exec'), module.__dict__)
        modules[name] = module
    return modules['wtc_elapsed_protocol']


def prepare(root, specs, integration, working=False):
    hashes = {}

    def read(path, digest):
        data = checked(path, digest)
        hashes[path] = digest
        return data

    if working:
        import wtc_elapsed_materialization_next as mutable
        import wtc_elapsed_protocol as protocol
        expected = mutable.corpus()
        manifest_name = mutable.MANIFEST
        manifest = json.loads(read(root / manifest_name, sha256(expected[manifest_name]).hexdigest()))
        policy = mutable.controls()
    else:
        manifest_name = FROZEN
        manifest = json.loads(read(root / manifest_name, FROZEN_SHA256))
        meta = manifest["meta"]
        protocol = frozen_protocol({file: read(ROOT / file, digest)
                                    for file, digest in meta["checker_sha256"].items()})
        pin = meta["controls"]
        policy = json.loads(read(root / pin["path"], pin["sha256"]))

    require, decode = protocol.require, protocol.decode
    files = {item["file"]: read(root / item["file"], item["content_sha256"])
             for item in manifest["suites"]}
    resources = {k: read(specs / pin["path"], pin["sha256"])
                 for k, pin in manifest["meta"]["resources"].items()}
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
    controls = {key: policy[key] for key in ("allow", "evidence")}
    if integration:
        controls = dict(policy, elapsedDefaults=arithmetic)
    return programs, defaults, controls, manifest["meta"], hashes, protocol, hashes[root / manifest_name]


def run(args, execute=None, root=LANE_ROOT):
    programs, defaults, controls, meta, hashes, protocol, digest = prepare(
        root, args.specs_root, args.integration, args.next)
    result = protocol.execute_programs(args, execute, programs, defaults, controls, meta)
    for path, expected in hashes.items():
        checked(path, expected)
    result.update(
        surface="integration" if args.integration else "standalone",
        snapshot_id=meta["snapshot_id"],
        manifest_sha256=digest,
        specification_revision=meta["specification_revision"],
        frozen_artifact_execution=not args.next and result["complete_passing_execution"],
    )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--specs-root", type=Path, required=True)
    p.add_argument("--integration", action="store_true")
    p.add_argument("--next", action="store_true", help="Run working 0.2 instead of snapshot 0.1")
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
