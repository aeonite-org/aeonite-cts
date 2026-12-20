"""Run the canonical-pinned AES v1 header cutover target through cts.protocol.v1."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import shlex
import signal
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
LANE = "aes-header-cutover"
TARGET = "aes-header-cutover-cts-v1-snapshot-0.1"
MANIFEST = ROOT / "cts/aes/v1/aes-header-cutover-cts.v1.next.json"
CANONICAL_MANIFEST = ROOT / "cts/aes/v1/aes-header-cutover-canonical-cts.v1.next.json"
CANONICAL_TARGET = "aes-header-cutover-canonical-cts-v1-snapshot-0.2"
CANONICAL_REVISION = "08397dcbd5a77ab3357906befac4757b9c07496e"
CANONICAL_SOURCES = {
    "sources/aes/v1/aes-events-v1.aeon": "823eb14b2d25fc538e4c9cb04dda4bf236a95d9471c49388f63e3182f7d7876a",
    "sources/aes/v1/telex-aes-v1.aeon": "331c4d8cc688cdf8bf37b23dfc2df9b31fddb12efe7c8f98f9705a186f6547c7",
    "sources/aes/v1/film-aes-v1.aeon": "e4d807319c8d444812cb9bcc12f4026f26048e21b9becd8ada8a05a64f0838fb",
    "sources/aes/v1/aes-compatibility-v1.aeon": "7171ccb9641f5743cce51d588a08ed19a56e2897371baaead0a30df18079abe7",
    "sources/aes/v1/aes-integrity-v1.aeon": "979061c1882a754d5adb4f4b324b485258fa38483790fd106b11bbb5858c632d",
}
SUITE_FILE = "suites/header-projection-cutover.json"
CARRIERS = ("telex", "film_hex")
PROTOCOL_LIMIT = 32_768
MAX_TIMEOUT = 300
CANCEL_POLL_SECONDS = 0.1
UNKNOWN_MAPPING_REVISION = "f" * 40


class Mismatch(ValueError):
    """A valid observation differs from the expected case result."""


class Cancelled(Exception):
    """A catchable operator signal cancelled the run."""


class Cancellation:
    def __init__(self):
        self.signum = None

    def handle(self, signum, _frame):
        self.signum = signum

    def check(self):
        if self.signum is not None:
            raise Cancelled(self.signum)


def expect(actual, expected, field):
    # Preserve array order and JSON types, and ignore object field order.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise Mismatch(f"{field} differs from the case expectation")


def fields(value, expected):
    for key, item in expected.items():
        if key not in value:
            raise Mismatch(f"missing result field: {key}")
        expect(value[key], item, key)


def wire(value, carrier):
    if not isinstance(value, str):
        raise Mismatch(f"{carrier} wire must be a string")
    if carrier == "film_hex":
        if not re.fullmatch(r"(?:[0-9a-fA-F]{2})*", value):
            raise Mismatch("Film wire must be contiguous hexadecimal bytes")
        return value.lower()
    return value


def unique_pairs(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def reject_constant(value):
    raise ValueError(f"non-JSON constant: {value}")


def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                      parse_constant=reject_constant)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def remaining(deadline, timeout_message):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError(timeout_message)
    return seconds


def exchange(command, cwd, timeout, envelope, cancellation=None):
    if cancellation is None:
        cancellation = Cancellation()
    payload = json.dumps(envelope, ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
    if len(payload) > PROTOCOL_LIMIT:
        raise ValueError("request exceeds adapter byte limit")
    cancellation.check()
    deadline = time.monotonic() + timeout
    # A finite stdin file supplies EOF and lets stdin and stdout make progress independently.
    with tempfile.TemporaryFile() as request:
        request.write(payload)
        request.seek(0)
        with subprocess.Popen(command, cwd=cwd, stdin=request, stdout=subprocess.PIPE,
                              start_new_session=True) as process:
            try:
                fd = process.stdout.fileno()
                output = bytearray()
                with selectors.DefaultSelector() as selector:
                    selector.register(fd, selectors.EVENT_READ)
                    while True:
                        cancellation.check()
                        wait = remaining(deadline, "adapter did not finish stdout before deadline")
                        if not selector.select(min(wait, CANCEL_POLL_SECONDS)):
                            continue
                        chunk = os.read(fd, min(4096, PROTOCOL_LIMIT + 1 - len(output)))
                        if not chunk:
                            break
                        output.extend(chunk)
                        if len(output) > PROTOCOL_LIMIT:
                            raise ValueError("adapter response exceeds byte limit")
                while True:
                    cancellation.check()
                    wait = remaining(deadline, "adapter did not exit before deadline")
                    try:
                        status = process.wait(timeout=min(wait, CANCEL_POLL_SECONDS))
                        break
                    except subprocess.TimeoutExpired:
                        continue
                if status:
                    raise ValueError("adapter exited nonzero")
            finally:
                # The signal handler only records cancellation so group cleanup cannot be interrupted by it.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    return parse_json(output)


def read_response(output, ok, diagnostic):
    if not isinstance(output, dict):
        raise ValueError("adapter response must be an object")
    status, errors = output.get("ok"), output.get("errors")
    warnings, result = output.get("warnings"), output.get("result")
    if (type(status) is not bool or not isinstance(errors, list) or status != (not errors)
            or warnings != [] or not isinstance(result, dict)):
        raise ValueError("invalid adapter response envelope")
    if not status:
        if len(errors) != 1 or not isinstance(errors[0], dict):
            raise ValueError("rejection must contain one diagnostic")
        error = errors[0]
        if (not isinstance(error.get("code"), str) or not error["code"]
                or not {"path", "span", "phase"} <= error.keys()
                or any(error[key] is not None for key in ("path", "span", "phase"))
                or ("message" in error and not isinstance(error["message"], str))):
            raise ValueError("invalid adapter rejection diagnostic")
    expect(status, ok, "ok")
    if diagnostic is not None:
        expect(errors[0]["code"], diagnostic, "diagnostic code")
    return result


class Run:
    def __init__(self, manifest, suite, invoke):
        self.manifest = manifest
        self.assets = suite["assets"]
        self.cases = {case["id"]: case for case in suite["tests"]}
        self.invoke = invoke
        self.projected = {}
        self.calls = 0

    def revision(self, mapping):
        if mapping is None:
            return None
        if mapping == "unknown":
            return UNKNOWN_MAPPING_REVISION
        return self.manifest["header_mappings"][mapping]["specification_revision"]

    def layout(self, name):
        return self.manifest["film_layouts"][name]["specification_revision"]

    def exchange(self, case_id, operation, payload, *, ok=True, diagnostic=None):
        self.calls += 1
        try:
            return read_response(self.invoke({
                "lane": LANE, "case_id": case_id,
                "fixture": {"operation": operation, **payload}, "policy": {},
            }), ok, diagnostic)
        except Mismatch as exc:
            raise Mismatch(f"{operation}: {exc}") from exc

    def context(self, inputs):
        return {key: inputs.get(key, default)
                for key, default in self.manifest["default_context"].items()}

    def encode(self, case_id, carrier, pins, stream):
        result = self.exchange(case_id, "encode-carrier", {"carrier": carrier, **pins, "stream": stream})
        return wire(result.get("wire"), carrier)

    def project(self, case_id, inputs, expected):
        actual = {}
        for mapping in inputs["mappings"]:
            pins = {"mapping_revision": self.revision(mapping),
                    "film_layout_revision": self.layout(inputs["film_layout"])}
            rejection = expected.get(mapping, {}).get("ok") is False
            result = self.exchange(case_id, "project-source", {
                "source": inputs["source"], "provenance": inputs["provenance"],
                "core_revision": self.manifest["core_contract"]["specification_revision"],
                "mapping_revision": pins["mapping_revision"], **self.context(inputs),
            }, ok=not rejection,
                diagnostic=expected[mapping]["diagnostic_code"] if rejection else None)
            if rejection:
                fields(result, {"stage": expected[mapping]["stage"]})
                continue
            fields(result, {"native_addresses": expected["native_addresses"],
                            "records": expected[mapping]["records"]})
            stream = dict(self.context(inputs), records=result["records"],
                          profile_explicit=True, projection_explicit=True)
            actual[mapping] = {}
            for carrier in inputs["decode_carriers"]:
                encoded = self.encode(case_id, carrier, pins, stream)
                expect(encoded, wire(expected[mapping][carrier], carrier), f"{mapping} {carrier} encoding")
                decoded = self.exchange(case_id, "decode-carrier", {
                    "carrier": carrier, "wire": encoded, **pins,
                })
                fields(decoded, {"stream": stream})
                actual[mapping][carrier] = encoded
        if actual:
            self.projected[case_id] = actual

    def compare(self, inputs, expected):
        left, right = [self.projected[case] for case in inputs["cases"]]
        for field in expected["equal"]:
            mapping, carrier = field.split(".")
            expect(left[mapping][carrier], right[mapping][carrier], field)

    def admit(self, case_id, inputs, expected):
        asset = self.assets[inputs["asset"]]
        pins = {"input_mapping_revision": self.revision(inputs["input_mapping"]),
                "route_mapping_revision": self.revision(inputs["route_mapping"]),
                "film_layout_revision": self.layout(inputs["film_layout"])}
        for carrier in CARRIERS:
            observed = self.exchange(case_id, "admit-carriers", {
                "carrier": carrier, "wire": asset[carrier], **pins,
            }, ok=expected["ok"], diagnostic=expected.get("diagnostic_code"))
            if expected["ok"]:
                fields(observed, {"native_addresses": expected["native_addresses"]})
            else:
                fields(observed, {"stage": expected["stage"]})
            if carrier in expected.get("canonical_round_trip", []):
                fields(observed, {"stream": asset["stream"]})
                encoded = self.encode(case_id, carrier, {
                    "mapping_revision": pins["route_mapping_revision"],
                    "film_layout_revision": pins["film_layout_revision"],
                }, observed["stream"])
                expect(encoded, wire(asset[carrier], carrier), "frozen canonical round trip")

    def perform(self, case):
        case_id, op, inputs, expected = (case[key] for key in ("id", "operation", "input", "expected"))
        if op == "project-source":
            self.project(case_id, inputs, expected)
            return
        if op == "compare-project-source":
            self.compare(inputs, expected)
            return

        if op == "admit-carriers":
            self.admit(case_id, inputs, expected)
            return

        payload = dict(inputs)
        for selector in ("mapping", "source_mapping", "target_mapping"):
            if selector in payload:
                payload[selector + "_revision"] = self.revision(payload.pop(selector))
        for selector in ("film_layout", "node_layout"):
            if selector in payload:
                payload[selector + "_revision"] = self.layout(payload.pop(selector))
        if "records" in payload:
            payload.update(self.context(inputs))
        if op == "decode-film-layout":
            payload["wire"] = self.assets[payload.pop("asset")]["film_hex"]
        if op == "verify-migration-evidence":
            asset = self.assets[payload.pop("asset")]
            payload["carriers"] = {carrier: asset[carrier] for carrier in CARRIERS}

        result = self.exchange(case_id, op, payload, ok=expected["ok"],
                               diagnostic=expected.get("diagnostic_code"))
        asserted = {key: value for key, value in expected.items()
                    if key not in ("ok", "diagnostic_code", "stream_asset")}
        if "stream_asset" in expected:
            asserted["stream"] = self.assets[expected["stream_asset"]]["stream"]
        fields(result, asserted)

    def execute(self, selected):
        needed = set(selected or self.cases)
        unknown = needed - self.cases.keys()
        if unknown:
            raise ValueError(f"unknown case: {sorted(unknown)[0]}")
        for case_id in list(needed):
            case = self.cases[case_id]
            if case["operation"] == "compare-project-source":
                needed.update(case["input"]["cases"])

        outcomes = []
        for case_id, case in self.cases.items():
            if case_id not in needed:
                continue
            try:
                if case["operation"] == "compare-project-source" and any(
                        dependency not in self.projected for dependency in case["input"]["cases"]):
                    outcomes.append({"id": case_id, "status": "blocked",
                                     "detail": "source comparison input did not pass"})
                    continue
                self.perform(case)
            except Mismatch as exc:
                outcomes.append({"id": case_id, "status": "mismatch", "detail": str(exc)})
            except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as exc:
                outcomes.append({"id": case_id, "status": "adapter-error", "detail": str(exc)[:300]})
            else:
                outcomes.append({"id": case_id, "status": "pass"})
        return outcomes


OPERATIONS = {
    "project-source", "compare-project-source", "admit-carriers", "validate-records",
    "reproject-records", "decode-film-layout", "verify-migration-evidence", "release-staged-transcode",
}


def load(manifest_path=CANONICAL_MANIFEST, target=CANONICAL_TARGET):
    raw = manifest_path.read_bytes()
    manifest = parse_json(raw)
    meta = manifest["meta"]
    canonical = manifest["canonical_contracts"]
    if (meta["specification_revision"] != CANONICAL_REVISION
            or manifest["header_mappings"]["revised"] != {
                "specification_revision": CANONICAL_REVISION, "status": "canonical"}
            or canonical["specification_revision"] != CANONICAL_REVISION
            or canonical["sources_sha256"] != CANONICAL_SOURCES
            or meta["specification_source"] != {
                "path": "sources/aes/v1/aes-events-v1.aeon",
                "sha256": canonical["sources_sha256"]["sources/aes/v1/aes-events-v1.aeon"]}):
        raise ValueError("canonical source pins are inconsistent")
    (entry,) = manifest["suites"]
    if (meta["lane"], meta["snapshot_id"], meta["status"], meta["sut_protocol"],
            meta["conformance"]["experimental_default"], entry["file"]) != (
                LANE, target, "experimental", "cts.protocol.v1", "exclude", SUITE_FILE):
        raise ValueError("manifest does not select the experimental header cutover suite")
    suite_bytes = (manifest_path.parent / SUITE_FILE).read_bytes()
    if sha256(suite_bytes) != entry["content_sha256"]:
        raise ValueError("suite content digest mismatch")
    suite = parse_json(suite_bytes)
    cases = suite["tests"]
    ids = {case["id"] for case in cases}
    if (suite["id"] != entry["id"] or len(ids) != len(cases)
            or len(ids) != meta["expected_test_count"]
            or {case["operation"] for case in cases} != OPERATIONS):
        raise ValueError("wrong case inventory")
    mapping_pins = manifest["header_mappings"]
    if not isinstance(mapping_pins, dict):
        raise ValueError("header mapping pins must be an object")
    preceding_sources = {}
    for case in cases:
        if case["operation"] == "project-source":
            inputs, expected = case["input"], case["expected"]
            mappings = set(inputs["mappings"])
            rejection = "native_addresses" not in expected
            expected_keys = mappings if rejection else mappings | {"native_addresses"}
            if (not mappings or len(mappings) != len(inputs["mappings"])
                    or not mappings <= mapping_pins.keys() or not isinstance(expected, dict)
                    or expected.keys() != expected_keys):
                raise ValueError("source mappings must match the expected projections")
            if rejection:
                if inputs["decode_carriers"] != [] or any(
                        expected[mapping].keys() != {"ok", "stage", "diagnostic_code"}
                        or expected[mapping]["ok"] is not False
                        or not isinstance(expected[mapping]["stage"], str)
                        or not isinstance(expected[mapping]["diagnostic_code"], str)
                        for mapping in mappings):
                    raise ValueError("source rejection must identify its stage and diagnostic")
            else:
                if tuple(inputs["decode_carriers"]) != CARRIERS or any(
                        not isinstance(expected[mapping], dict)
                        or expected[mapping].keys() != {"records", *CARRIERS} for mapping in mappings):
                    raise ValueError("both source carriers must be encoded and decoded")
                preceding_sources[case["id"]] = mappings
        elif case["operation"] == "compare-project-source":
            left, right = case["input"]["cases"]
            if left == right or not {left, right} <= preceding_sources.keys():
                raise ValueError("comparison must reference two distinct preceding projections")
            shared_mappings = preceding_sources[left] & preceding_sources[right]
            required = {f"{mapping}.{carrier}" for mapping in shared_mappings for carrier in CARRIERS}
            fields_to_compare = case["expected"]["equal"]
            if not required or set(fields_to_compare) != required or len(fields_to_compare) != len(required):
                raise ValueError("source comparison must observe both carriers under every shared mapping")
        elif case["operation"] == "admit-carriers":
            inputs, expected = case["input"], case["expected"]
            legacy_overlap = (inputs["asset"] == "mode-overlap" and
                              inputs["input_mapping"] == inputs["route_mapping"] == "legacy")
            required = ["film_hex"] if legacy_overlap else []
            if ((legacy_overlap and expected["ok"] is not True)
                    or expected.get("canonical_round_trip", []) != required):
                raise ValueError("legacy Film admission must preserve its frozen canonical round trip")
    return manifest, suite, sha256(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="verify the local case inventory without a SUT")
    mode.add_argument("--sut", help="shell-free command for one adapter invocation")
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--timeout", type=float, default=5, help="per-invocation deadline in seconds")
    parser.add_argument("--case", action="append", help="diagnostic subset, repeat for multiple IDs")
    args = parser.parse_args()

    cancellation = Cancellation()
    handlers = {}
    try:
        if not math.isfinite(args.timeout) or not 0 < args.timeout <= MAX_TIMEOUT:
            raise ValueError(f"timeout must be greater than zero and at most {MAX_TIMEOUT} seconds")
        if args.case and args.check:
            raise ValueError("--case requires --sut")
        if args.sut is not None:
            command = shlex.split(args.sut)
            if not command:
                raise ValueError("empty SUT command")
            if os.name != "posix":
                raise ValueError("SUT execution requires a POSIX host")
            for signum in (signal.SIGINT, signal.SIGTERM):
                handlers[signum] = signal.signal(signum, cancellation.handle)
        target = CANONICAL_TARGET
        manifest_path = CANONICAL_MANIFEST
        manifest, suite, manifest_hash = load(manifest_path, target)
        runner = Run(manifest, suite,
                     lambda envelope: exchange(command, args.cwd, args.timeout, envelope, cancellation))
        cases = runner.execute(args.case) if args.sut else []
        cancellation.check()
    except Cancelled as exc:
        print("CTS run cancelled", file=sys.stderr)
        return 128 + exc.args[0]
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(f"CTS harness error: {exc}", file=sys.stderr)
        return 2
    finally:
        for signum, handler in handlers.items():
            signal.signal(signum, handler)

    status = "artifacts-validated"
    exit_code = 0
    if args.sut:
        if any(case["status"] == "adapter-error" for case in cases):
            status, exit_code = "adapter-error", 2
        elif any(case["status"] != "pass" for case in cases):
            status, exit_code = "failed", 1
        else:
            status = "subset-passed" if args.case else "candidate-passed"
    print(json.dumps({
        "status": status, "target": target, "stable_conformance_claim": False,
        "manifest_sha256": manifest_hash, "suite_sha256": manifest["suites"][0]["content_sha256"],
        "specification_revision": manifest["meta"]["specification_revision"],
        "runner_sha256": sha256(Path(__file__).read_bytes()),
        "fixture_cases": len(suite["tests"]), "adapter_calls": runner.calls,
        "timeout_seconds": args.timeout, "adapter_byte_limit": PROTOCOL_LIMIT, "cases": cases,
    }, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
