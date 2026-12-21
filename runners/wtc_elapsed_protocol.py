"""Elapsed program validation and observations. Shared with the pinned 0.1 checker."""
from copy import deepcopy
import json
import subprocess

from jsonschema import Draft202012Validator
from run_aeonic_arithmetic import equal, require, decode
from run_aeonic_rational_arithmetic import Runner as Transport


def programs_for(files, resources, controls):
    schema = resources["schema"]
    for doc in [schema, resources["authority"]]:
        Draft202012Validator.check_schema(doc)

    def check(name, record):
        Draft202012Validator(dict(schema, **{"$ref": "#/$defs/" + name})).validate(record)

    authority = Draft202012Validator(resources["authority"])
    authority.validate(controls["mapping"])
    programs = []
    seen = set()
    for actual in files.values():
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
                authority.validate(f.get("mapping", controls["mapping"]))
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
    return programs


def envelope(program, defaults, controls, lane):
    return dict(
        lane=lane,
        case_id=program["id"],
        fixture=dict(steps=[deepcopy(x["fixture"]) for x in program["steps"]]),
        policy=dict(defaults=deepcopy(defaults), **deepcopy(controls)),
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


def execute_programs(args, execute, programs, defaults, controls, meta):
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
                raw = execute(envelope(program, defaults, controls, meta["lane"]))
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
        target=meta["target"],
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
