"""Author and check the opt-in downstream header/prose snapshot."""
import hashlib
import json
from pathlib import Path

if "." in __package__:
    from ..header_prose import PROTOCOL, ROOT, SPEC_REVISION, decode, require, verify_sources
else:
    from header_prose import PROTOCOL, ROOT, SPEC_REVISION, decode, require, verify_sources

from . import carriers, documents, note, operations, sansa

BASE = Path("cts/header-prose/downstream")
LOCK = "5a9bbe689f9899a9a5198fc4498ef8d68a135ef069bc62133247c4ac64a40d2a"
LANES = ("events", "telex", "film", "note", "integrity", "aeos", "poem", "value-semantics",
         "aeonic-comparison", "aeonic-string", "aeonic-list", "query", "instruction", "mutate",
         "finalize", "finalize-map", "inspect", "limits", "profile")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_sources(root, specs):
    verify_sources(root, specs)
    raw = (root / "docs/protocol/v2/downstream-sources.json").read_bytes()
    require(digest(raw) == LOCK, "downstream source lock")
    lock = decode(raw)
    require(lock["specification_revision"] == SPEC_REVISION, "downstream revision")
    for base, group in ((root, "baselines"), (specs, "sources")):
        if base is not None:
            for name, expected in lock[group].items():
                require(digest((base / name).read_bytes()) == expected, f"source mismatch: {name}")
    baseline = decode((root / "cts/aes/v1/suites/header-projection-cutover.json").read_bytes())
    require(len(baseline["tests"]) == 37, "header cutover baseline")


def build(root):
    suites = {name: [] for name in LANES}
    ids = set()

    def add(lane, slug, op, fixture, result, error=None, warning=None):
        name = f"hp-{lane}-{slug}"
        require(name not in ids and fixture, f"duplicate or empty case {name}")
        ids.add(name)
        expected = dict(ok=error is None, errors=[dict(code=error)] if error else [],
                        warnings=[warning] if warning else [], result=result)
        suites[lane].append(dict(id=name, operation=op, input=fixture, expected=expected))

    carriers.cases(add)
    trees = decode((root / "cts/note/v1/conformance/documents.json").read_bytes())
    note.cases(add, next(t["tree"] for t in trees if t["id"] == "ordered"))
    documents.integrity(add)
    documents.aes_integrity(add)
    documents.aeos(add)
    documents.poem(add, {k: (root / f"cts/poem/v1/corpus/vectors/{k}/one-way-request.telex").read_bytes()
                         for k in ("http", "websocket")})
    operations.cases(add)
    sansa.query(add)
    sansa.instruction(add)
    sansa.mutate(add)
    documents.consumers(add)
    return suites


def artifacts(root):
    files = {}
    index = []
    for lane, tests in build(root).items():
        require(tests, "empty " + lane)
        rows = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in tests)
        data = ("[\n" + rows + "\n]\n").encode()
        path = f"suites/{lane}.json"
        files[path] = data
        index.append(dict(lane=lane, snapshot_id=f"{lane}-header-prose-cts-v1-snapshot-0.1",
                          specification_revision=SPEC_REVISION, file=path, sha256=digest(data),
                          expected_test_count=len(tests)))
    manifest = dict(protocol=PROTOCOL, status="experimental", default="exclude", source_lock_sha256=LOCK,
                    targets=index)
    files["downstream.v1.next.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return files


def check(root=ROOT, specs=None, write=False):
    check_sources(root, specs)
    base = root / BASE
    files = artifacts(root)
    for name, data in files.items():
        path = base / name
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        require(path.read_bytes() == data, f"downstream fixture drift: {name}")
    require({p.relative_to(base).as_posix() for p in base.rglob("*.json")} == set(files),
            "unexpected downstream file")


def load_target(lane, root=ROOT):
    base = root / BASE
    targets = decode((base / "downstream.v1.next.json").read_bytes())["targets"]
    meta = next(t for t in targets if t["lane"] == lane)
    raw = (base / meta["file"]).read_bytes()
    require(digest(raw) == meta["sha256"], f"{lane} suite digest")
    tests = decode(raw)
    require(meta["expected_test_count"] == len(tests), f"{lane} count")
    return meta, tests


def request(meta, test):
    return dict(protocol=PROTOCOL, lane=meta["lane"], snapshot_id=meta["snapshot_id"],
                specification_revision=meta["specification_revision"], case_id=test["id"],
                operation=test["operation"], capability=f"{meta['lane']}.{test['operation']}", fixture=test["input"])
