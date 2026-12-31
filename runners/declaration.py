"""Pinned, standalone conformance declaration exchange fixtures."""
from hashlib import sha256
from pathlib import Path

if __package__:
    from .header_prose import PROTOCOL, ROOT, decode, require
else:
    from header_prose import PROTOCOL, ROOT, decode, require

DIRECTORY = Path("cts/conformance-declaration/v1")
MANIFEST = "conformance-declaration-cts.v1.next.json"
PIN = "ab13905dc018be5a496556a360143baf6eaa946d7fa73a0d2cc290d20749dd23"


def checked(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, f"byte mismatch: {path}")
    return raw


def load(root=ROOT, specs=None):
    """The manifest pins every suite and the independent specification marker."""
    directory = root / DIRECTORY
    manifest = decode(checked(directory / MANIFEST, PIN))
    meta = manifest["meta"]
    require(meta["sut_protocol"] == PROTOCOL, "wrong exchange protocol")
    if specs is not None:
        marker = decode(checked(specs / meta["specification_manifest"], meta["specification_sha256"]))
        require(marker["spec_snapshot_id"] == meta["spec_snapshot_id"], "wrong exchange pair")
        for path, digest in marker["inputs"].items():
            checked(specs / path, digest)

    groups = {}
    ids = set()
    for suite in manifest["suites"]:
        data = decode(checked(directory / suite["file"], suite["content_sha256"]))
        name = data["id"]
        tests = data["tests"]
        require(name == suite["id"] and name not in groups, "wrong or duplicate suite")
        require(len(tests) == suite["test_count"] > 0, f"wrong test count: {name}")
        for test in tests:
            require(test["id"] and test["id"] not in ids, "duplicate or empty case id")
            ids.add(test["id"])
        groups[name] = tests
    return meta, groups


def exchanges(meta, groups, selection):
    """Keep the expected decision outside the adapter's request."""
    require(selection in ("exchange", "purl"), "unknown selection")
    for name, tests in groups.items():
        if (name == "purl") != (selection == "purl"):
            continue
        for test in tests:
            op = test["operation"]
            yield {
                "protocol": PROTOCOL, "lane": meta["lane"], "snapshot_id": meta["snapshot_id"],
                "specification_revision": "sha256:" + meta["specification_sha256"],
                "case_id": test["id"], "operation": op, "capability": "declaration." + op,
                "fixture": test["input"],
            }, test["expected"]
