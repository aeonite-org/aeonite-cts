"""Run only the explicitly selected header/prose protocol v2 targets."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

from header_prose import OPERATIONS, PROTOCOL, ROOT, decode, load_target, require, verify_sources


TIMEOUT_SECONDS = 30


def request(meta, test):
    fixture = test["input"]
    carrier = "chunks" if "chunk_ends" in fixture else next(
        name for name in ("source", "bytes_hex", "utf16_units", "events", "frames", "text") if name in fixture
    )
    return dict(protocol=PROTOCOL, lane=meta["lane"], snapshot_id=meta["snapshot_id"],
                specification_revision=meta["specification_revision"], case_id=test["id"],
                operation=test["operation"], capability=test["operation"] + "." + carrier,
                fixture=fixture)


def difference(expected, actual, path="$"):
    """Compare without coercion, subset matching, normalisation or reordering."""
    if type(expected) is not type(actual):
        return f"{path}: expected {type(expected).__name__}, got {type(actual).__name__}"
    if isinstance(expected, dict):
        for name in expected:
            if name not in actual:
                return f"{path}.{name}: missing"
            mismatch = difference(expected[name], actual[name], f"{path}.{name}")
            if mismatch:
                return mismatch
        for name in actual:
            if name not in expected:
                return f"{path}.{name}: unexpected"
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            return f"{path}: expected {len(expected)} items, got {len(actual)}"
        for i, (a, b) in enumerate(zip(expected, actual)):
            mismatch = difference(a, b, f"{path}[{i}]")
            if mismatch:
                return mismatch
    elif expected != actual:
        return f"{path}: expected {expected!r}, got {actual!r}"
    return None


def compare(req, expected, response):
    require(isinstance(response, dict), "expected one response object")
    for name in ("protocol", "case_id", "capability"):
        require(response.get(name) == req[name], f"wrong or unsupported {name}")
    require(type(response.get("ok")) is bool and isinstance(response.get("errors"), list)
            and isinstance(response.get("warnings"), list) and "result" in response
            and response["ok"] == (not response["errors"]), "malformed response envelope")
    return difference(expected, {k: v for k, v in response.items()
                                 if k not in ("protocol", "case_id", "capability")})


def invoke(req, command, cwd, env):
    # A CLI adapter may wait for a worker that holds the response pipe.
    # Keep the adapter group separate from the caller on POSIX.
    with subprocess.Popen(command, cwd=cwd, env=env, start_new_session=os.name == "posix",
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            stdout, _ = proc.communicate(json.dumps(req).encode(), timeout=TIMEOUT_SECONDS)
        except BaseException:
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            raise
    require(proc.returncode == 0, f"adapter exited {proc.returncode}")
    return decode(stdout)


def cancel(signum, frame):
    # Let the active invocation clean up its private session on CLI cancellation.
    raise SystemExit(128 + signum)


def main(argv=None):
    return run_cli(argv, __doc__, OPERATIONS, verify_sources, load_target, request)


def run_cli(argv, description, lanes_available, verify, load, make_request):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--lane", required=True, choices=[*lanes_available, "all"])
    parser.add_argument("--specs-root", required=True, type=Path)
    parser.add_argument("--snapshot", help="exact immutable ID, or all with --lane all")
    parser.add_argument("--suite", help="targeted evidence only")
    parser.add_argument("--optional", action="store_true", help="separate extension selection")
    parser.add_argument("--cwd", type=Path)
    parser.add_argument("--env", action="append", default=[], metavar="NAME=VALUE")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="check artifacts only")
    action.add_argument("--sut", nargs=argparse.REMAINDER, help="adapter and arguments (last)")
    args = parser.parse_args(argv)
    if not args.check and not args.sut:
        parser.error("missing adapter command")
    env = os.environ.copy()
    for item in args.env:
        name, sep, value = item.partition("=")
        if not name or not sep:
            parser.error("--env requires NAME=VALUE")
        env[name] = value

    label = "artifacts"
    failures = 0
    try:
        if args.snapshot is not None:
            if __package__:
                from .snapshot_v2 import select
            else:
                from snapshot_v2 import select
            targets = select(args.lane, args.snapshot, args.specs_root, args.suite, args.optional,
                             ROOT, lanes_available)
            if args.optional or args.suite:
                print(f"Partial evidence only: {args.suite or 'extensions'}", flush=True)
        else:
            require(args.suite is None and not args.optional, "suite selection requires --snapshot")
            verify(ROOT, args.specs_root)
            lanes = lanes_available if args.lane == "all" else [args.lane]
            targets = [load(lane) for lane in lanes]
        for meta, tests in targets:
            group = "optional" if args.optional else "selected" if args.suite else "required"
            print(f"{meta['snapshot_id']} {len(tests)} {group} cases", flush=True)
            if args.check:
                continue
            for test in tests:
                label = test["id"]
                req = make_request(meta, test)
                mismatch = compare(req, test["expected"], invoke(req, args.sut, args.cwd, env))
                if mismatch:
                    failures += 1
                    print(f"FAIL {label}: {mismatch}", file=sys.stderr)
    except (ValueError, OSError, RecursionError, subprocess.TimeoutExpired) as exc:
        print(f"Harness error ({label}): {exc}", file=sys.stderr)
        return 2
    if args.check:
        print("Artifacts verified. No adapter executed.")
    else:
        total = sum(len(tests) for _, tests in targets)
        print(f"{total - failures}/{total} matched, {failures} failed, 0 skipped")
    return int(bool(failures))


if __name__ == "__main__":
    if os.name == "posix":
        signal.signal(signal.SIGTERM, cancel)
        signal.signal(signal.SIGHUP, cancel)
    sys.exit(main())
