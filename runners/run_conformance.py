"""Check or rehearse a complete, explicitly selected candidate scope."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

from conformance import SPEC_PIN, verify
from downstream import request as downstream_request
from header_prose import OPERATIONS, require
from run_header_prose import cancel, compare, invoke, request as source_request


def select(index, groups, snapshot, scope):
    matches = [(lane, entry) for lane, entry in index["targets"].items()
               if entry["snapshot_id"] == snapshot]
    require(len(matches) == 1, "unknown or ambiguous successor snapshot")
    lane, entry = matches[0]
    require(scope in entry["scopes"], f"unknown scope for {snapshot}")
    return entry, groups[lane + "/" + scope]


def exchanges(index, group):
    for owner, test in group:
        make = source_request if owner in OPERATIONS else downstream_request
        meta = {"lane": owner, "snapshot_id": index["targets"][owner]["snapshot_id"],
                "specification_revision": "sha256:" + SPEC_PIN}
        yield make(meta, test), test["expected"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-root", type=Path, required=True, help="verified specification export")
    parser.add_argument("--snapshot", required=True, help="exact successor CTS ID, or all for --check")
    parser.add_argument("--scope", help="exact scope key in that target")
    parser.add_argument("--cwd", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--export", type=Path, help="new JSON Lines file for an equivalent harness")
    action.add_argument("--sut", nargs=argparse.REMAINDER, help="v2 adapter and arguments (last)")
    args = parser.parse_args(argv)
    if args.sut == []:
        parser.error("missing adapter")
    if args.snapshot == "all":
        if not args.check or args.scope is not None:
            parser.error("all requires --check without --scope")
    elif not args.scope:
        parser.error("select one scope with --scope")
    case = "inputs"
    try:
        index, groups = verify(args.specs_root)
        if args.snapshot == "all":
            # Exercise request construction, including imported obligations.
            for group in groups.values():
                for _ in exchanges(index, group):
                    pass
            print(f"Verified {len(index['targets'])} targets, {len(groups)} selections. No adapter executed.")
            return 0
        target, group = select(index, groups, args.snapshot, args.scope)
        selection = target["scopes"][args.scope]
        print(f"Candidate rehearsal only ({selection['role']}) {selection['capability'] or 'support'} "
              f"{args.scope} {target['spec_snapshot_id']} {args.snapshot} {len(group)} checks")
        if args.check:
            for _ in exchanges(index, group):
                pass
            print("Verified artifacts. No adapter executed.")
            return 0
        if args.export:
            with args.export.open("x", encoding="utf8", newline="\n") as output:
                for req, expected in exchanges(index, group):
                    row = {"snapshot": args.snapshot, "specification": target["spec_snapshot_id"],
                           "capability": selection["capability"], "scope": args.scope,
                           "role": selection["role"], "suite": req["lane"] + "." + req["operation"],
                           "request": req, "expected": expected}
                    print(json.dumps(row, ensure_ascii=False), file=output)
            print("Exported fixtures. No adapter executed.")
            return 0
        for req, expected in exchanges(index, group):
            case = req["lane"] + "/" + req["case_id"]
            mismatch = compare(req, expected, invoke(req, args.sut, args.cwd, os.environ))
            if mismatch:
                print(f"FAIL {case} {mismatch}. Incomplete assessment.", file=sys.stderr)
                return 1
        print(f"{len(group)} matched, 0 skipped. No declaration issued.")
        return 0
    except (KeyError, ValueError, OSError, RecursionError, subprocess.TimeoutExpired) as exc:
        print(f"Harness error ({case}): {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if os.name == "posix":
        signal.signal(signal.SIGTERM, cancel)
        signal.signal(signal.SIGHUP, cancel)
    sys.exit(main())
