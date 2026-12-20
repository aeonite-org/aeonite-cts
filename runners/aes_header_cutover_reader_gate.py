"""Qualify read-only admission against the opt-in AES header cutover snapshot."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import signal
import sys

READ_OPERATIONS = frozenset({"admit-carriers", "validate-records", "decode-film-layout"})
MANIFEST_SHA256 = "f7471d0274d7979a01e9d7e24aa613d83aeb757fa1855421718863bba5933959"
SUITE_SHA256 = "72b6d45807a6a7332bc226455e86f53766bb79efe7fade8e9896743695340a7e"
CANDIDATE_RUNNER_SHA256 = "fbdc25160dad31558535bad3f3c4b5c68a9258f99b63c8e37744693c5155eab4"
ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "cts/aes/v1/aes-header-cutover-cts.v1.next.json"
SUITE_PATH = MANIFEST_PATH.parent / "suites/header-projection-cutover.json"
CANDIDATE_RUNNER_PATH = Path(__file__).with_name("run_aes_header_cutover.py")
READER_CASE_IDS = (
    "overlap-revised-literal-mode",
    "missing-input-mapping",
    "missing-route-mapping",
    "unknown-input-mapping",
    "legacy-input-revised-route-overlap",
    "revised-input-legacy-route-overlap",
    "legacy-rejects-revised-bare-address",
    "partial-body-complete-header",
    "partial-body-orphan-header-with-body-parent",
    "partial-body-allows-missing-body-parent",
    "duplicate-header",
    "late-header",
    "header-without-document-projection",
    "stale-tag-under-revised-address",
    "legacy-node-on-matching-layout",
    "legacy-node-on-other-layout",
    "tagged-node-on-matching-layout",
    "tagged-node-on-other-layout",
)


def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65_536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pinned_inputs():
    """Reject modified candidate artifacts before loading or running the suite."""
    inputs = (
        (MANIFEST_PATH, MANIFEST_SHA256),
        (SUITE_PATH, SUITE_SHA256),
        (CANDIDATE_RUNNER_PATH, CANDIDATE_RUNNER_SHA256),
    )
    for path, expected in inputs:
        if hash_file(path) != expected:
            raise ValueError(f"reader gate input digest changed: {path.name}")


def reader_cases(suite):
    """Freeze this gate's inventory and reject any case that requires a writer."""
    selected = [case for case in suite["tests"] if case["id"] in READER_CASE_IDS]
    if (len(selected) != len(READER_CASE_IDS)
            or tuple(case["id"] for case in selected) != READER_CASE_IDS
            or any(case["operation"] not in READ_OPERATIONS
                   or case["expected"].get("canonical_round_trip")
                   for case in selected)):
        raise ValueError("reader gate inventory changed or requires encoding")
    all_read_only = {case["id"] for case in suite["tests"]
                     if case["operation"] in READ_OPERATIONS
                     and not case["expected"].get("canonical_round_trip")}
    if all_read_only != set(READER_CASE_IDS):
        raise ValueError("reader gate does not cover the candidate read-only cases")
    return READER_CASE_IDS


def invoke_reader(candidate, command, cwd, timeout, cancellation, envelope):
    if envelope["fixture"]["operation"] not in READ_OPERATIONS:
        raise ValueError("reader gate attempted a writer operation")
    return candidate.exchange(command, cwd, timeout, envelope, cancellation)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="verify the pinned reader inventory")
    mode.add_argument("--sut", help="shell-free command for one adapter invocation")
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--timeout", type=float, default=5, help="per-invocation deadline in seconds")
    args = parser.parse_args(argv)

    try:
        pinned_inputs()
    except (OSError, ValueError) as exc:
        print(f"CTS reader gate error: {exc}", file=sys.stderr)
        return 2
    from runners import run_aes_header_cutover as candidate
    if Path(candidate.__file__).resolve() != CANDIDATE_RUNNER_PATH.resolve():
        print("CTS reader gate error: candidate runner import path changed", file=sys.stderr)
        return 2

    cancellation = candidate.Cancellation()
    handlers = {}
    try:
        if not math.isfinite(args.timeout) or not 0 < args.timeout <= candidate.MAX_TIMEOUT:
            raise ValueError("timeout must be greater than zero and at most 300 seconds")
        manifest, suite, manifest_hash = candidate.load()
        selected = reader_cases(suite)
        command = None
        if args.sut is not None:
            command = shlex.split(args.sut)
            if not command:
                raise ValueError("empty SUT command")
            if os.name != "posix":
                raise ValueError("SUT execution requires a POSIX host")
            for signum in (signal.SIGINT, signal.SIGTERM):
                handlers[signum] = signal.signal(signum, cancellation.handle)
        runner = candidate.Run(manifest, suite,
                               lambda envelope: invoke_reader(candidate, command, args.cwd, args.timeout,
                                                              cancellation, envelope))
        cases = runner.execute(selected) if command else []
        cancellation.check()
    except candidate.Cancelled as exc:
        print("CTS reader gate cancelled", file=sys.stderr)
        return 128 + exc.args[0]
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(f"CTS reader gate error: {exc}", file=sys.stderr)
        return 2
    finally:
        for signum, handler in handlers.items():
            signal.signal(signum, handler)

    status, exit_code = "reader-artifacts-validated", 0
    if command:
        if any(case["status"] == "adapter-error" for case in cases):
            status, exit_code = "adapter-error", 2
        elif any(case["status"] != "pass" for case in cases):
            status, exit_code = "failed", 1
        else:
            status = "reader-candidate-passed"
    print(json.dumps({
        "status": status, "target": candidate.TARGET, "reader_only_operations": True,
        "stable_conformance_claim": False, "manifest_sha256": manifest_hash,
        "suite_sha256": manifest["suites"][0]["content_sha256"],
        "specification_revision": manifest["meta"]["specification_revision"],
        "candidate_runner_sha256": CANDIDATE_RUNNER_SHA256,
        "reader_runner_sha256": hash_file(Path(__file__)),
        "fixture_cases": len(suite["tests"]), "selected_cases": len(selected),
        "adapter_calls": runner.calls, "timeout_seconds": args.timeout,
        "adapter_byte_limit": candidate.PROTOCOL_LIMIT, "cases": cases,
    }, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
