#!/usr/bin/env python3
"""Run civil-day snapshot 0.1 by default. Mutable next requires --next."""
import argparse
import builtins
from hashlib import sha256
import json
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
LANE = 'aeonic-temporal-wtc-civil-day'
LANE_ROOT = ROOT / 'cts' / LANE / 'v1'
FROZEN = LANE + '-cts.v1.snapshot-0.1.json'
FROZEN_SHA256 = 'bc8bb611e110970a13e3a568d8e99ef54a9697057eac0241f6ce7fd5cfe07bae'
ARCHIVE = ROOT / 'cts/wtc-zone-resolution/v1/fixtures/tzdata2025b.tar.gz'


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('Changed civil-day input: ' + str(path))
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
                 'wtc_civil_day_protocol'):
        path = f'runners/{name}.py'
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / path)
        module.__builtins__ = dict(vars(builtins), __import__=local_import)
        exec(compile(helpers[path], module.__file__, 'exec'), module.__dict__)
        modules[name] = module
    return modules['wtc_civil_day_protocol']


def prepare(root, specs, integration=False, *, working=False):
    """Read once, validate from those bytes and retain identities for the final check."""
    pins = {}
    def acquire(path, digest):
        data = checked(path, digest)
        pins[path] = digest
        return data

    if working:
        from wtc_civil_day_next import MANIFEST, corpus
        import wtc_civil_day_protocol as protocol
        expected = corpus()
        raw = acquire(root / MANIFEST, sha256(expected[MANIFEST]).hexdigest())
        manifest = json.loads(raw)
    else:
        raw = acquire(root / FROZEN, FROZEN_SHA256)
        manifest = json.loads(raw)
        helpers = {name: acquire(ROOT / name, digest)
                   for name, digest in manifest['meta']['checker_sha256'].items()}
        protocol = frozen_protocol(helpers)
    meta = manifest['meta']
    resources = {}
    for key in ('source', 'schema', 'defaults'):
        item = meta[key]
        content = acquire(specs / item['path'], item['sha256'])
        if key != 'source':
            resources[key] = protocol.parse(content)
    files = {item['file']: acquire(root / item['file'], item['content_sha256'])
             for item in manifest['suites']}
    if integration:
        acquire(ARCHIVE, meta['integration_authority']['sha256'])
    programs, defaults = protocol.programs_for(manifest, files, resources, integration)
    return protocol, meta, programs, defaults, pins, sha256(raw).hexdigest()


def run(args, invoke=None):
    working = getattr(args, 'next', False)
    protocol, meta, programs, defaults, pins, digest = prepare(
        LANE_ROOT, args.specs_root, args.integration, working=working)
    report = protocol.execute(args, invoke or protocol.observe, programs, defaults, meta)
    for path, expected in pins.items():
        checked(path, expected)
    report.update(snapshot_id=meta['snapshot_id'], manifest_sha256=digest,
                  specification_revision=meta['specification_revision'],
                  frozen_artifact_execution=not working and report['complete_passing_execution'])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--specs-root', type=Path, required=True)
    parser.add_argument('--cwd', type=Path, default=Path.cwd())
    parser.add_argument('--timeout', type=float, default=20)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--sut')
    mode.add_argument('--check-only', action='store_true')
    parser.add_argument('--next', action='store_true', help='Select the mutable working target')
    parser.add_argument('--integration', action='store_true')
    parser.add_argument('--resolver')
    args = parser.parse_args()
    if not 0 < args.timeout <= 86400 or (args.sut is not None and not args.sut.strip()):
        parser.error('Expected timeout in (0, 86400] and nonempty SUT command')
    if args.resolver is not None and not args.resolver.strip():
        parser.error('Empty resolver command')
    if (args.resolver is not None) != (args.integration and not args.check_only):
        parser.error('Use --resolver only and always for integration execution')
    try:
        report = run(args)
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report['failures']))


if __name__ == '__main__':
    sys.exit(main())
