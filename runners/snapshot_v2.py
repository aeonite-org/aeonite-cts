"""Immutable, explicitly selected AEON 1.0 header and prose CTS candidates."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from stat import S_ISREG

if __package__:
    from .header_prose import OPERATIONS, PROTOCOL, ROOT, decode, require
    from .downstream import BASE, LANES
else:
    from header_prose import OPERATIONS, PROTOCOL, ROOT, decode, require
    from downstream import BASE, LANES

INDEX = Path("cts/header-prose/snapshots/1/index.json")
DIGEST = "8d11c6174e153012b135fcb0e6a8b5c85e8a32748ce23dac76b818af44734118"
REVISION = "276dd88be774194280e0b8fc10bf71910faf7e57"
TARGETS = (*OPERATIONS, *LANES)


def capture(path, limit):
    # Every file in this selection fits below 2 MiB. Bound malformed local
    # inputs before decoding, even if a file grows after the size check.
    info = path.lstat()
    require(S_ISREG(info.st_mode) and info.st_size <= limit, f"invalid snapshot file: {path}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) == info.st_size, f"snapshot size changed: {path}")
    return data


def checked(path, digest):
    data = capture(path, 2 * 1024 * 1024)
    require(sha256(data).hexdigest() == digest, f"snapshot digest mismatch: {path}")
    return decode(data)


def inventory(root=ROOT):
    book = checked(root / INDEX, DIGEST)
    require(book["protocol"] == PROTOCOL and book["specification_revision"] == REVISION
            and set(book["targets"]) == set(TARGETS), "invalid snapshot inventory")
    return book


def verify_specs(book, specs):
    source = checked(specs / book["specification_manifest"], book["specification_sha256"])
    require(source["targets"].keys() == book["targets"].keys(), "specification target set")
    for lane, item in book["targets"].items():
        owner = source["targets"][lane]
        require(owner["spec_snapshot_id"] == item["spec_snapshot_id"]
                and owner["proposed_cts_snapshot_id"] == item["snapshot_id"]
                and owner["selection_clause"] == lane, f"{lane} specification pairing")
    for group in ("base_inputs", "snapshot_inputs"):
        for item in source[group].values():
            path = specs / item["path"]
            require(sha256(capture(path, item["bytes"])).hexdigest()
                    == item["sha256"], f"wrong specification input: {path}")


def suite_rows(folder, ref):
    suite = checked(folder / ref["file"], ref["content_sha256"])
    require(suite["id"] == ref["id"] and not ref["exclude_tests"]
            and len(suite["tests"]) == ref["test_count"] > 0, f"invalid suite {ref['id']}")
    for row in suite["tests"]:
        fixture = row["input"]
        if "environments" in suite and "namespace" in fixture:
            fixture["environment"] = suite["environments"][fixture["namespace"]]
        expected = row["expected"]
        require(row.keys() == {"id", "operation", "input", "expected"} and fixture and row["id"]
                and row["operation"] and expected.keys() == {"ok", "errors", "warnings", "result"}
                and isinstance(expected["errors"], list) and isinstance(expected["warnings"], list)
                and expected["ok"] is (not expected["errors"]), f"invalid test {row['id']}")
        yield row


def load(book, lane, root=ROOT, suite=None, optional=False):
    target = book["targets"][lane]
    path = root / target["manifest"]["path"]
    doc = checked(path, target["manifest"]["sha256"])
    meta = doc["meta"]
    require(meta["snapshot_id"] == target["snapshot_id"] and meta["lane"] == lane
            and meta["spec_snapshot_id"] == target["spec_snapshot_id"]
            and meta["specification_revision"] == REVISION and meta["sut_protocol"] == PROTOCOL
            and meta["specification_manifest_sha256"] == book["specification_sha256"],
            f"wrong {lane} snapshot identity")
    refs = target["optional"] if optional else doc["suites"]
    groups = {ref["id"]: list(suite_rows(path.parent, ref)) for ref in refs}
    require(groups and len(groups) == len(refs), f"missing or duplicate suites for {lane}")
    rows = [row for tests in groups.values() for row in tests]
    require(len({row["id"] for row in rows}) == len(rows), f"duplicate {lane} case")
    if not optional:
        require(len(rows) == meta["expected_test_count"] == target["test_count"]
                and Counter(row["operation"] for row in rows) == meta["operations"], f"{lane} count")
    if suite is not None:
        require(suite in groups, f"unknown suite {suite} for {lane}")
        rows = groups[suite]
    return meta, rows


def validate(root, seen, proposed=()):
    book = inventory(root)
    downstream = root / BASE / "downstream.v1.next.json"
    for entry in decode(downstream.read_bytes())["targets"]:
        key = entry["snapshot_id"]
        require(key not in seen, f"duplicate snapshot id {key}")
        seen[key] = downstream
    ids = set()
    extra = []
    current = {item["snapshot_id"] for item in book["targets"].values()}
    require(len(current) == len(TARGETS), "duplicate target")
    require(len({item["spec_snapshot_id"] for item in book["targets"].values()}) == len(TARGETS),
            "duplicate specification marker")
    require(not current.intersection(proposed), "already proposed snapshot id")
    for lane, target in book["targets"].items():
        require(seen.get(target["snapshot_id"]) == root / target["manifest"]["path"],
                f"{lane} snapshot not uniquely discovered")
        _, rows = load(book, lane, root)
        mandatory = {r["id"] for r in rows}
        optional = set()
        if target["optional"]:
            optional = {r["id"] for r in load(book, lane, root, optional=True)[1]}
        require(not (mandatory & optional or ids & (mandatory | optional)), "duplicate snapshot case")
        ids.update(mandatory | optional)
        cross = target["crosswalk"]
        mapping = checked(root / cross["path"], cross["sha256"])
        require(mapping["source_revision"] == book["source_revision"]
                and mapping["snapshot_id"] == target["snapshot_id"], f"{lane} crosswalk identity")
        counts = Counter()
        seen_cases = set()
        extra.extend(case for group in mapping["supplementary"] for case in group["cases"])
        sources = mapping["sources"]
        require(sources[0]["disposition"] == "carry", f"{lane} development origin")
        replacements = sources[0].get("replacements", {})
        if replacements:
            require(sources[0].get("replacement_reason") and not replacements.keys() & mandatory
                    and len(set(replacements.values())) == len(replacements)
                    and set(replacements.values()) <= mandatory, f"{lane} development replacements")
        manifest = checked(root / target["manifest"]["path"], target["manifest"]["sha256"])
        require(sum(ref["test_count"] for ref in manifest["suites"] if ref["id"] in sources[0]["suites"])
                == sources[0]["count"], f"{lane} carry count")
        for row in mapping["cases"]:
            required = optional if row["disposition"] == "optional" else mandatory
            require(row["reason"] and set(row["successors"]) <= required, f"unbound {lane} successor")
            require(row["disposition"] in {"split", "migrate", "replace", "historical", "optional"}
                    and (row["disposition"] == "historical") == (not row["successors"]),
                    f"{lane} missing disposition")
            require(row["sources"], f"{lane} missing origin")
            for n in row["sources"]:
                key = (n, row["case"])
                require(0 < n < len(sources) and key not in seen_cases, f"{lane} repeated origin")
                seen_cases.add(key)
                counts[n] += 1
        for n, source in enumerate(mapping["sources"][1:], 1):
            require(counts[n] == source["count"], f"{lane} historical count")

    for case in extra:
        require(set(case["successors"]) <= ids and (case["successors"] or case.get("reason")),
                f"unresolved supplemental case {case['case']}")


def select(lane, snapshot, specs, suite=None, optional=False, root=ROOT, available=TARGETS):
    book = inventory(root)
    if lane == "all":
        require(snapshot == "all" and suite is None and not optional, "all requires the entire inventory")
        lanes = available
    else:
        require(lane in available, "wrong snapshot lane")
        require(snapshot == book["targets"][lane]["snapshot_id"], f"wrong snapshot for {lane}")
        lanes = [lane]
    verify_specs(book, specs)
    return [load(book, name, root, suite, optional) for name in lanes]
