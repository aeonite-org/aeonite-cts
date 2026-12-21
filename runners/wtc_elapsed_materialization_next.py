"""Mutable materialization inputs. Never imported for frozen execution."""
from hashlib import sha256
import json
import wtc_elapsed_materialization_vectors as v

MANIFEST = v.LANE + "-cts.v1.next.json"
REVISION = "9a5716a44918873199cd09666ca2ec619c88eb53"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-temporal-wtc-elapsed-materialization-v1.aeon",
        "sha256": "fd0bc65c39cdb4da4ea1f77375f77f4b1d4c5dedd56b67c488e052f97c18438b"
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-materialization-contract.schema.json",
        "sha256": "fe676f865d198df9a75277be2516816b645370e28e40173a540bc787022d5ed1"
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-materialization-resource-defaults.json",
        "sha256": "da9d60b8b19dc843e9b4586d35f2ac3ec0fac33057638d4e6017955f618c36b5"
    },
    "elapsed": {
        "path": "resources/aeonic-operations/v1/snapshots/0.1/wtc-elapsed-contract.schema.json",
        "sha256": "fe71a0badd84ce6c369b0e9ada6cb37ebea8f12f95d8c6b554d77ff272f878fa"
    },
    "elapsed_defaults": {
        "path": "resources/aeonic-operations/v1/snapshots/0.1/wtc-elapsed-resource-defaults.json",
        "sha256": "4d12ac00e2d904946381665bc8b3b5b42061c226090f2ccb7f7231ae3fce0cd1"
    }
}


def render(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def corpus():
    files = {}
    suites = []
    for name, programs in v.cases().items():
        filename = "suites/" + name + ".json"
        files[filename] = render(dict(id=name, tests=programs))
        suites.append(dict(id=name, file=filename, content_sha256=sha256(files[filename]).hexdigest()))
    meta = dict(
        lane=v.LANE,
        binding=v.BINDING,
        profile=v.PROFILE,
        capability=v.CAPABILITY,
        target=v.LANE + "-v1-next",
        snapshot_id=v.LANE + "-cts-v1-snapshot-0.2",
        conformance=dict(surface="working-next", stable=False),
        specification_revision=REVISION,
        resources=PINS,
    )
    files[MANIFEST] = render(dict(meta=meta, suites=suites))
    return files


def controls():
    return dict(allow=[v.pair(v.FIRST)], evidence="cts", mapping=v.e.MAP,
                zones=v.e.ZONES, authorities=[v.e.TZ])
