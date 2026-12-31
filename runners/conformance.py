"""Exact conformance selection over the immutable header/prose fixture corpus."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from . import conformance_carriers, conformance_consumers, conformance_core, snapshot_v2
    from .header_prose import PROTOCOL, ROOT, decode, require
else:
    import conformance_carriers, conformance_consumers, conformance_core, snapshot_v2
    from header_prose import PROTOCOL, ROOT, decode, require

DIRECTORY = Path("cts/header-prose/conformance/1")
SPEC = "resources/conformance/v1/manifest.json"
SPEC_PIN = "24f39689eeb9273fcfad0dd51222428dbbeaee7055fb36e76db3e199625a4476"
INDEX_PIN = "0ceab68fa50be3e8698582fe78ccc37851bb79b53972ca5e06f42f3632c4f407"


def source_rows(root):
    book = snapshot_v2.inventory(root)
    rows = {}
    for lane, target in book["targets"].items():
        _, tests = snapshot_v2.load(book, lane, root)
        if target["optional"]:
            _, extra = snapshot_v2.load(book, lane, root, optional=True)
            tests.extend(extra)
        require(len({c["id"] for c in tests}) == len(tests), f"duplicate case in {lane}")
        rows[lane] = tests
    return book, rows


def direct(book, rows):
    """Local observations, before prerequisite expansion."""
    selections = {}
    for module in (conformance_core, conformance_carriers, conformance_consumers):
        group = module.selections(rows)
        require(not group.keys() & selections.keys(), "duplicate scope definition")
        selections.update(group)

    for lane in ("annotations", "canonical", "aeonic-string", "aeonic-list",
                 "instruction", "mutate", "finalize"):
        selections[lane + "/complete"] = [(lane, c) for c in rows[lane]]
    selections["profile/admission"] = [("profile", c) for c in rows["profile"]]
    selections["limits/compile"] = [("limits", c) for c in rows["limits"]]

    # Select by the semantics of the operation, including the controls
    # misplaced in the historical optional suite.
    profiles = {
        "aeon.value.string.natural.ascii.v1": "natural-ascii",
        "aeon.value.radix.numeric.same-base.v1": "same-base",
        "aeon.value.radix.numeric.cross-base.v1": "cross-base",
        "aeon.value.default.v1": "default",
        "aeon.value.string.codepoint.v1": "default",
        None: "default",
    }
    for lane in ("integrity", "value-semantics", "aeonic-comparison", "query"):
        total = book["targets"][lane]["test_count"]
        for i, case in enumerate(rows[lane]):
            if lane == "integrity":
                scope = {"gp": "gp-sha256", "aes": "aes-sha256-excluded"}[case["operation"]]
            elif lane == "value-semantics":
                scope = profiles[case["input"].get("arguments", {}).get("profile")]
            elif lane == "aeonic-comparison":
                scope = "baseline" if i < total else "declared-order"
            elif i < total:
                scope = "complete"
            elif "-validation-policy-" in case["id"]:
                scope = "validation-policy"
            else:
                scope = "transform"
            selections.setdefault(lane + "/" + scope, []).append((lane, case))
    return selections


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def compose(rules, groups):
    """Resolve explicit scope prerequisites and deduplicate shared checks by source identity."""
    resolved = {}
    all_cases = {}
    require(set(rules) == set(groups), "wrong selection set")

    def expand(key, active):
        require(key in rules and key not in active, f"invalid prerequisite {key}")
        if key in resolved:
            return resolved[key]
        lane = key.split("/")[0]
        distinct = {}
        for dep in rules[key]["requires"]:
            other = lane + "/" + dep
            require(other in rules and rules[other]["role"] == "scope", f"invalid dependency {other}")
            for owner, row in expand(other, active | {key}):
                distinct[owner, row["id"]] = (owner, row)
        require(groups[key], f"empty selection {key}")
        local = set()
        for owner, row in groups[key]:
            identity = owner, row["id"]
            require(identity not in local, f"duplicate local case {identity}")
            local.add(identity)
            previous = all_cases.setdefault(identity, row)
            require(previous is row or digest(previous) == digest(row), f"conflicting case {identity}")
            distinct[identity] = (owner, row)
        resolved[key] = list(distinct.values())
        return resolved[key]

    for key in rules:
        expand(key, set())
    return resolved, all_cases


def build(targets, root=ROOT):
    book, rows = source_rows(root)
    require(targets.keys() == rows.keys(), "wrong successor target set")
    groups = direct(book, rows)
    rules = {lane + "/" + name: rule for lane, target in targets.items()
             for name, rule in target["scopes"].items()}
    resolved, all_cases = compose(rules, groups)

    # Every prior case is accounted for, including all opt-in suites.
    # Two application-only operations are replaced by their eight observations.
    unused = {(lane, c["id"]) for lane, tests in rows.items() for c in tests
              if (lane, c["id"]) not in all_cases}
    require(unused == {("aeos", "rev-aeos-vocabulary-compose-" + kind)
                       for kind in ("proseliteral", "numberliteral")}, "unaccounted source cases")

    index = {"protocol": PROTOCOL, "inherits": {"path": snapshot_v2.INDEX.as_posix(),
             "sha256": snapshot_v2.DIGEST}, "specification_manifest": SPEC,
             "specification_sha256": SPEC_PIN, "targets": {}}
    for lane, target in targets.items():
        parent = book["targets"][lane]
        scopes = {}
        for name, rule in target["scopes"].items():
            key = lane + "/" + name
            selection = resolved[key]
            scopes[name] = {**rule, "direct_count": len(groups[key]), "test_count": len(selection),
                            "by_lane": dict(Counter(owner for owner, _ in selection)),
                            "cases_sha256": digest(selection)}
        index["targets"][lane] = {
            "snapshot_id": target["proposed_cts_snapshot_id"],
            "spec_snapshot_id": target["spec_snapshot_id"],
            "inherits": parent["snapshot_id"], "scopes": scopes}
    return index, resolved


def verify(specs=None, root=ROOT):
    """Always verify local checks. Cross-check both contracts and all inherited inputs for execution."""
    index = snapshot_v2.checked(root / DIRECTORY / "index.json", INDEX_PIN)
    status = decode(snapshot_v2.capture(root / DIRECTORY / "status.json", 1024))
    require(status == {"lifecycle": "candidate", "stability": "frozen",
                       "index_sha256": INDEX_PIN}, "unexpected CTS status")
    if specs is None:
        targets = {}
        for lane, entry in index["targets"].items():
            scopes = {key: {k: rule[k] for k in ("capability", "role", "requires")}
                      for key, rule in entry["scopes"].items()}
            targets[lane] = dict(spec_snapshot_id=entry["spec_snapshot_id"],
                                 proposed_cts_snapshot_id=entry["snapshot_id"], scopes=scopes)
    else:
        manifest = snapshot_v2.checked(specs / SPEC, SPEC_PIN)
        for contract in manifest["contracts"]:
            path = specs / contract["path"]
            require(sha256(snapshot_v2.capture(path, 1024 * 1024)).hexdigest() == contract["sha256"],
                    f"wrong specification contract: {path}")
        book = snapshot_v2.inventory(root)
        require(manifest["inherits"] == {"path": book["specification_manifest"],
                                        "sha256": book["specification_sha256"]}, "wrong parent pairing")
        snapshot_v2.verify_specs(book, specs)
        targets = manifest["targets"]
        for lane, target in targets.items():
            require(target["inherits"] == book["targets"][lane]["spec_snapshot_id"],
                    f"wrong inherited marker for {lane}")
    rebuilt, resolved = build(targets, root)
    require(index == rebuilt, "selection differs from pinned requirements or case content")
    return index, resolved
