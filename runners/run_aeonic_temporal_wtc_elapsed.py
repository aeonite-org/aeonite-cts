#!/usr/bin/env python3
"""Validate the complete mutable elapsed matrix or run a trusted STDIO adapter."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator, ValidationError, SchemaError
from run_aeonic_arithmetic import equal, require, decode
from run_aeonic_rational_arithmetic import Runner as Transport
import wtc_elapsed_vectors as v

ROOT = Path(__file__).resolve().parents[1] / "cts" / v.LANE / "v1"
MANIFEST = v.LANE + "-cts.v1.next.json"
TARGET = v.LANE + "-v1-next"
REVISION = "16c6570e8fbd9f1ff30aca866bf5d659acd0596a"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-temporal-wtc-elapsed-v1.aeon",
        "sha256": "491f7f04483c493af6633e3b361f2593743a98bce71a6d451d483c796fa19e6d",
    },
    "authority": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-authority.schema.json",
        "sha256": "7c6302c07cf6d9609707a0906164ec8861ace796fc6a24e84c3be46c55e260b7",
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-contract.schema.json",
        "sha256": "3331b09993080d35e48340aaaa975fbc519701a8af724cafdbad3eec870642e5",
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-resource-defaults.json",
        "sha256": "4d12ac00e2d904946381665bc8b3b5b42061c226090f2ccb7f7231ae3fce0cd1",
    },
}


def render(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def corpus():
    """The committed suites must exactly expand the reviewed matrix, including chains."""
    files = {}
    suites = []
    for name, cases in v.suites().items():
        path = "suites/" + name + ".json"
        files[path] = render(dict(id=name, tests=cases))
        suites.append(dict(id=name, file=path, content_sha256=hashlib.sha256(files[path]).hexdigest()))
    meta = dict(
        lane=v.LANE,
        binding=v.BINDING,
        profile=v.PROFILE,
        capability=v.CAPABILITY,
        target=TARGET,
        snapshot_id=v.LANE + "-cts-v1-snapshot-0.1",
        conformance=dict(surface="working-next", stable=False),
        specification_revision=REVISION,
        **PINS
    )
    files[MANIFEST] = render(dict(meta=meta, suites=suites))
    return files


def validate(specs, root=ROOT):
    resources = {}
    for key, pin in PINS.items():
        raw = (specs / pin["path"]).read_bytes()
        require(
            hashlib.sha256(raw).hexdigest() == pin["sha256"], "Changed elapsed specification file: " + key
        )
        if key != "source":
            resources[key] = json.loads(raw)
    schema = resources["schema"]
    for doc in [schema, resources["authority"]]:
        Draft202012Validator.check_schema(doc)

    def check(name, record):
        Draft202012Validator(dict(schema, **{"$ref": "#/$defs/" + name})).validate(record)

    authority = Draft202012Validator(resources["authority"])
    authority.validate(v.MAP)
    programs = []
    seen = set()
    for path, expected in corpus().items():
        actual = (root / path).read_bytes()
        require(actual == expected, "Changed elapsed matrix: " + path)
        if path == MANIFEST:
            continue
        for program in json.loads(actual)["tests"]:
            name = program["id"]
            require(name not in seen and program["steps"], "Duplicate or empty elapsed program")
            seen.add(name)
            previous = None
            for item in program["steps"]:
                f = item["fixture"]
                exp = item["expected"]
                if "configuration" in f:
                    check("configurationLimits", f.get("limits", {}))
                    if exp["configured"]:
                        authority.validate(f["configuration"])
                    continue
                check("operationLimits", f["limits"])
                authority.validate(f.get("mapping", v.MAP))
                result = exp["result"]
                check("result", result)
                if result["outcome"] == "value":
                    req = deepcopy(f["request"]) if "request" in f else decode(f["raw"])
                    for k in f.get("reuse", {}):
                        req["input"][k] = previous
                    check("request", req)
                    previous = result["value"]
                    require(
                        exp["handle"] == (req["operation"] == "shiftElapsed")
                        and req["operation"] == result["operation"],
                        "Mismatched result",
                    )
                else:
                    require(exp["handle"] is False, "Diagnostic handle")
                    previous = None
            programs.append(program)
    return programs, resources["defaults"]


def envelope(program, defaults):
    return dict(
        lane=v.LANE,
        case_id=program["id"],
        fixture=dict(steps=[deepcopy(x["fixture"]) for x in program["steps"]]),
        policy=dict(defaults=defaults, mapping=v.MAP, zones=v.ZONES, authorities=[v.TZ, v.TZ2]),
    )


def verify(response, program):
    expected = [item["expected"] for item in program["steps"]]
    require(isinstance(response, dict) and response.get("warnings") == [], "Protocol warnings or response")
    require(equal(response.get("result"), expected), "Incorrect result, work, setup or handle observation")
    errors = []
    for observation in expected:
        if observation.get("configured") is False:
            code = "host_configuration_error"
        elif observation.get("result", {}).get("outcome") == "diagnostic":
            code = observation["result"]["reason"]
        else:
            continue
        errors.append(dict(code=code, path=None, span=None, phase=None))
    require(
        response.get("ok") is (not errors) and equal(response.get("errors"), errors),
        "Incorrect protocol status or diagnostic",
    )


def run(args, execute=None):
    programs, defaults = validate(args.specs_root)
    if execute is None:
        bridge = Transport.__new__(Transport)
        bridge.args = args
        execute = bridge.execute
    attempts = executions = passed = observations = 0
    failures = []
    if not args.check:
        for program in programs:
            try:
                attempts += 1
                raw = execute(envelope(program, defaults))
                executions += 1
                verify(decode(raw), program)
                passed += 1
                observations += len(program["steps"])
            except (ValueError, TypeError, OSError, subprocess.SubprocessError, RecursionError) as exc:
                failures.append(dict(id=program["id"], error=str(exc)[:300]))
                if isinstance(exc, OSError):
                    break
    complete = bool(programs) and passed == len(programs) and not failures and not args.check
    return dict(
        target=TARGET,
        status="artifacts-validated" if args.check else "passed" if complete else "failed",
        programs=len(programs),
        attempts=attempts,
        executions=executions,
        completed=passed,
        observations=observations,
        failures=failures,
        protocol_execution=executions > 0,
        complete_passing_execution=complete,
        provider_execution_verified=False,
        semantic_execution=False,
        stable_conformance_claim=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-root", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--sut")
    parser.add_argument("--cwd", type=Path)
    parser.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args()
    if not 0 < args.timeout <= 86400 or (not args.check and not args.sut.strip()):
        parser.error("Invalid timeout or adapter command")
    try:
        report = run(args)
    except (ValueError, OSError, ValidationError, SchemaError) as exc:
        print(str(exc)[:500], file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(report["status"] == "failed")


if __name__ == "__main__":
    sys.exit(main())
