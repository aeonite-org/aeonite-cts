"""Check or run Conformance Declaration v1 independently of provider scopes."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys

from declaration import exchanges, load
from run_header_prose import cancel, compare, invoke


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-root", required=True, type=Path)
    parser.add_argument("--selection", required=True, choices=("exchange", "purl"))
    parser.add_argument("--cwd", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--sut", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.sut == []:
        parser.error("missing adapter command")
    label = "inputs"
    try:
        meta, groups = load(specs=args.specs_root)
        cases = list(exchanges(meta, groups, args.selection))
        if not cases:
            raise ValueError("empty selection")
        print(f"{meta['snapshot_id']} {args.selection}: {len(cases)} cases")
        if args.check:
            print("Verified pinned inputs. No adapter executed.")
            return 0
        for req, expected in cases:
            label = req["case_id"]
            actual = invoke(req, args.sut, args.cwd, os.environ)
            mismatch = compare(req, expected, actual)
            if mismatch:
                print(f"FAIL {label} {mismatch}. Incomplete assessment.", file=sys.stderr)
                return 1
        print(f"{len(cases)} matched, 0 skipped. No declaration issued.")
        return 0
    except (OSError, ValueError, RecursionError, subprocess.TimeoutExpired) as exc:
        print(f"Harness error ({label}): {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if os.name == "posix":
        signal.signal(signal.SIGTERM, cancel)
        signal.signal(signal.SIGHUP, cancel)
    sys.exit(main())
