#!/usr/bin/env python3
"""Run elapsed snapshot 0.1 by default. Mutable next requires --next."""
import argparse
import builtins
from hashlib import sha256
import json
from pathlib import Path
import sys
import types

from jsonschema import ValidationError, SchemaError

ROOT = Path(__file__).resolve().parents[1]
LANE = 'aeonic-temporal-wtc-elapsed'
LANE_ROOT = ROOT / 'cts' / LANE / 'v1'
FROZEN = LANE + '-cts.v1.snapshot-0.1.json'
FROZEN_SHA256 = '9011bf88954fb42bacb9f196c0aa9915efa233aaf8e925228da60b8a64e3094b'


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Changed elapsed input: ' + str(path))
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


def prepare(root, specs, *, working=False):
    pins = {}

    def acquire(path, digest):
        data = checked(path, digest)
        pins[path] = digest
        return data

    if working:
        from wtc_elapsed_next import MANIFEST, corpus, v
        import wtc_elapsed_protocol as protocol
        expected = corpus()
        raw = acquire(root / MANIFEST, sha256(expected[MANIFEST]).hexdigest())
        manifest = json.loads(raw)
        controls = dict(mapping=v.MAP, zones=v.ZONES, authorities=[v.TZ, v.TZ2])
    else:
        raw = acquire(root / FROZEN, FROZEN_SHA256)
        manifest = json.loads(raw)
        meta = manifest['meta']
        helpers = {name: acquire(ROOT / name, digest)
                   for name, digest in meta['checker_sha256'].items()}
        protocol = frozen_protocol(helpers)
        control = meta['controls']
        controls = json.loads(acquire(root / control['path'], control['sha256']))
    meta = manifest['meta']
    resources = {}
    for key in ('source', 'schema', 'authority', 'defaults'):
        item = meta[key]
        content = acquire(specs / item['path'], item['sha256'])
        if key != 'source':
            resources[key] = json.loads(content)
    files = {item['file']: acquire(root / item['file'], item['content_sha256'])
             for item in manifest['suites']}
    programs = protocol.programs_for(files, resources, controls)
    return protocol, meta, programs, resources['defaults'], controls, pins, sha256(raw).hexdigest()


def run(args, execute=None):
    protocol, meta, programs, defaults, controls, pins, digest = prepare(
        LANE_ROOT, args.specs_root, working=args.next)
    report = protocol.execute_programs(args, execute, programs, defaults, controls, meta)
    for path, expected in pins.items():
        checked(path, expected)
    report.update(snapshot_id=meta['snapshot_id'], manifest_sha256=digest,
                  specification_revision=meta['specification_revision'],
                  frozen_artifact_execution=not args.next and report['complete_passing_execution'])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-root", required=True, type=Path)
    parser.add_argument("--next", action="store_true", help="Use mutable next instead of snapshot 0.1")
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
