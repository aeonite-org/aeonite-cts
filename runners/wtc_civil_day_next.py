"""Mutable civil-day 0.2 matrix. Frozen execution never imports this generator."""
from hashlib import sha256
import json
from wtc_civil_day_vectors import LANE, BINDING, PROFILE, CAPABILITY, suites, integration

MANIFEST = LANE + '-cts.v1.next.json'
SPEC_REVISION = '9425a2a23aca415da977f538005d87ddff182e8a'
SPEC_FILES = {
    'source': 'sources/aes/v1/' + LANE + '-v1.aeon',
    'schema': 'resources/aeonic-operations/v1/wtc-civil-day-contract.schema.json',
    'defaults': 'resources/aeonic-operations/v1/wtc-civil-day-resource-defaults.json',
}
PINS = {
    "source": "e80d386772e5d668d55876034427ead85a679a54d2dc139108ff0c2f4ce25c44",
    "schema": "a1df61a07b97e31897fa416467b453cd571ff7d03375e62999bc40e1b6fc2e7e",
    "defaults": "8a50804ed7f742a2930387349f25d81ad16433e6f104fcbeac8ce92dea2d6183"
}
AUTHORITY = dict(provider='iana:tzdb', release='2025b', sha256='11810413345fc7805017e27ea9fa4885fd74cd61b2911711ad038f5d28d71474',
                 coverage={'from': '2025-01-01', 'untilExclusive': '2026-01-01'})


def serialize(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def corpus():
    """The checked-in files are a reviewable expansion of the mandatory matrix."""
    files = {}
    refs = []
    for suite in suites() + [integration()]:
        path = 'suites/' + suite['id'] + '.json'
        files[path] = serialize(suite)
        refs.append(dict(id=suite['id'], file=path, content_sha256=sha256(files[path]).hexdigest()))
    meta = dict(lane=LANE, binding=BINDING, profile=PROFILE, capability=CAPABILITY,
                target=LANE + '-v1-next', snapshot_id=LANE + '-cts-v1-snapshot-0.2',
                conformance=dict(surface='working-next', stable=False),
                specification_revision=SPEC_REVISION, integration_authority=AUTHORITY)
    for key, path in SPEC_FILES.items():
        meta[key] = dict(path=path, sha256=PINS[key])
    files[MANIFEST] = serialize(dict(meta=meta, suites=refs))
    return files
