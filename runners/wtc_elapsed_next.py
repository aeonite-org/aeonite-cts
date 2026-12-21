"""Working elapsed target. Frozen validation never imports this generator."""
import hashlib
import json
import wtc_elapsed_vectors as v

MANIFEST = v.LANE + "-cts.v1.next.json"
TARGET = v.LANE + "-v1-next"
REVISION = "a6e38169799564e5d135f5367656cf0ea306f0a2"
PINS = {
    "source": {
        "path": "sources/aes/v1/aeonic-temporal-wtc-elapsed-v1.aeon",
        "sha256": "8f0752387a1ed2d4d080c54365e564e4569ffd44f49429e538f349993ad31cd1"
    },
    "authority": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-authority.schema.json",
        "sha256": "2ed7c27a14a65593a780f516da2517b1532d83efc9366dadcf8dea9165672f1c"
    },
    "schema": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-contract.schema.json",
        "sha256": "d5add7e4404f27a51d82ddeed7f0f0aa11259100637ed6358caf292e94434a97"
    },
    "defaults": {
        "path": "resources/aeonic-operations/v1/wtc-elapsed-resource-defaults.json",
        "sha256": "4d12ac00e2d904946381665bc8b3b5b42061c226090f2ccb7f7231ae3fce0cd1"
    }
}


def render(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def corpus():
    """The committed suites must exactly expand the reviewed matrix, including chains."""
    files = {}
    suites = []
    for name, cases in v.suites().items():
        path = "suites/" + name + ".json"
        files[path] = render(dict(id=name, tests=cases))
        suites.append(dict(id=name, file=path, content_sha256=hashlib.sha256(files[path]).hexdigest()))
    meta = dict(
        lane=v.LANE,
        binding=v.BINDING,
        profile=v.PROFILE,
        capability=v.CAPABILITY,
        target=TARGET,
        snapshot_id=v.LANE + "-cts-v1-snapshot-0.2",
        conformance=dict(surface="working-next", stable=False),
        specification_revision=REVISION,
        **PINS
    )
    files[MANIFEST] = render(dict(meta=meta, suites=suites))
    return files
