"""Optional one-time audit of the case crosswalk against the pinned CTS Git tree."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import PurePosixPath
import subprocess

from header_prose import ROOT, decode, require
from snapshot_v2 import checked, inventory, load


def aeos_successor(row):
    """Only the schema vocabulary and its diagnostic codes change in C3."""
    from copy import deepcopy

    def migrate(constraint):
        if "type" in constraint:
            constraint["kind"] = constraint.pop("type")
        for branch in constraint.get("any_of", []):
            migrate(branch)

    revised = deepcopy(row)
    request = revised["input"]
    if row["operation"] == "compose":
        migrate(request["initial"])
        migrate(request["alternative"])
        migrate(revised["expected"]["result"]["rule"]["constraints"])
    for rule in request.get("rules", []):
        migrate(rule["constraints"])
    for error in revised["expected"]["errors"]:
        if error["code"] == "type_mismatch":
            label = "datatype" in request["rules"][0]["constraints"]
            error["code"] = "datatype_mismatch" if label else "kind_mismatch"
    if revised != row:
        revised["id"] = row["id"].replace("hp-aeos-", "rev-aeos-vocabulary-")
    return revised


def audit():
    book = inventory()

    @lru_cache(maxsize=None)
    def blob(path):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{book['source_revision']}:{path}"],
            cwd=ROOT,
        )

    def original(source, lane):
        path = PurePosixPath(source["manifest"])
        raw = blob(path)
        require(sha256(raw).hexdigest() == source["sha256"], f"source digest: {path}")
        data = json.loads(raw)
        if "targets" in data:
            entry = next(t for t in data["targets"] if t["lane"] == lane)
            require(entry["snapshot_id"] == source["snapshot_id"], f"downstream ID: {lane}")
            payload = blob(path.parent / entry["file"])
            require(sha256(payload).hexdigest() == entry["sha256"], f"downstream digest: {lane}")
            yield from decode(payload)
            return
        require(data["meta"]["snapshot_id"] == source["snapshot_id"], f"source ID: {path}")
        for ref in data["suites"]:
            if "file" in ref:
                payload = blob(path.parent / ref["file"])
                if "content_sha256" in ref:
                    require(sha256(payload).hexdigest() == ref["content_sha256"], f"source suite: {path}")
                rows = json.loads(payload)["tests"]
            else:
                rows = ref["tests"]
            yield from (row for row in rows if row["id"] not in ref.get("exclude_tests", []))

    unchanged = replaced = historical = supplemental = 0
    for lane, target in book["targets"].items():
        ref = target["crosswalk"]
        mapping = checked(ROOT / ref["path"], ref["sha256"])
        current = {row["id"]: row for row in load(book, lane)[1]}
        for index, source in enumerate(mapping["sources"]):
            rows = list(original(source, lane))
            require(len(rows) == source["count"], f"selection count: {lane}")
            if index == 0:
                replacements = source.get("replacements", {})
                require(replacements.keys() <= {row["id"] for row in rows},
                        f"unknown development case: {lane}")
                for row in rows:
                    if row["id"] in replacements:
                        successor = current[replacements[row["id"]]]
                        if lane == "aeos":
                            require(successor == aeos_successor(row),
                                    f"invalid AEOS vocabulary migration: {row['id']}")
                            replaced += 1
                            continue
                        require(successor["input"] == row["input"]
                                and successor["operation"] == row["operation"]
                                and successor["expected"] != row["expected"],
                                f"invalid revised observation: {row['id']}")
                        replaced += 1
                        continue
                    require(json.dumps(current[row["id"]], sort_keys=True) == json.dumps(row, sort_keys=True),
                            f"changed development case: {row['id']}")
                    unchanged += 1
            else:
                prior = {row["id"] for row in rows}
                mapped = {row["case"] for row in mapping["cases"] if index in row["sources"]}
                require(prior == mapped, f"historical reconciliation: {source['manifest']}")
                historical += len(rows)
        for group in mapping["supplementary"]:
            raw = blob(PurePosixPath(group["path"]))
            require(sha256(raw).hexdigest() == group["sha256"], f"corpus digest: {lane}")
            data = json.loads(raw)
            rows = data["tests"] if isinstance(data, dict) else data
            require({t["id"] for t in rows} == {t["case"] for t in group["cases"]},
                    f"corpus reconciliation: {group['path']}")
            supplemental += len(rows)
    print(f"{unchanged} unchanged development cases, {replaced} revised observations, "
          f"{historical} historical manifest occurrences, "
          f"{supplemental} supplemental cases across {blob.cache_info().currsize} blobs.")


if __name__ == "__main__":
    audit()
