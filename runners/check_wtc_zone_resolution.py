#!/usr/bin/env python3
"""Check the offline WTC fixture preparation target without invoking a SUT."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tarfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "cts/wtc-zone-resolution/v1"
MANIFEST = "wtc-zone-resolution-cts.v1.next.json"
REGIONS = ("africa", "antarctica", "asia", "australasia", "europe",
           "northamerica", "southamerica", "etcetera", "backward")
CLAIM = re.compile(r"(.+?)(Z|[+-]\d\d:\d\d)?&(.+)")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_pinned(entry: dict) -> bytes:
    path = ROOT / entry["file"]
    require(path.resolve().is_relative_to(ROOT), f"Path outside fixture root: {entry['file']}")
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == entry["content_sha256"], f"Digest mismatch: {entry['file']}")
    return data


def compile_authority(archive: Path, release: str, root: Path) -> Path:
    work = root / release
    work.mkdir()
    with tarfile.open(archive, "r:gz") as bundle:
        # Select only named regular files; never extract archive-supplied paths.
        for name in (*REGIONS, "version", "LICENSE"):
            member = bundle.getmember(name)
            require(member.isfile(), f"{release}: {name} is not a regular file")
            with bundle.extractfile(member) as source:
                (work / name).write_bytes(source.read())
    require((work / "version").read_text().strip() == release, f"Release mismatch: {release}")
    output = work / "zoneinfo"
    subprocess.run(["zic", "-d", str(output), *REGIONS], cwd=work, check=True)
    return output


def zone(directory: Path, name: str) -> ZoneInfo:
    path = (directory / name).resolve()
    require(path.is_relative_to(directory.resolve()), f"Zone outside compiled authority: {name}")
    with path.open("rb") as source:
        return ZoneInfo.from_file(source, key=name)


def offset_text(value: datetime) -> str:
    raw = value.strftime("%z")
    return ":".join([raw[:3], raw[3:5]] + ([raw[5:7]] if len(raw) == 7 else []))


def local_candidates(local: datetime, authority: ZoneInfo) -> list[tuple[datetime, str]]:
    matches = {}
    for fold in (0, 1):
        utc = local.replace(tzinfo=authority, fold=fold).astimezone(timezone.utc)
        round_trip = utc.astimezone(authority)
        if round_trip.replace(tzinfo=None) == local:
            matches[utc] = offset_text(round_trip)
    return sorted(matches.items())


def fraction(text: str) -> str:
    match = re.search(r"\.([0-9]+)", text)
    return match[1] if match else ""


def submicroseconds(text: str) -> str:
    require("," not in text, f"Expected dot-delimited fractional seconds: {text}")
    digits = fraction(text)
    require(len(digits) <= 9, f"Expected at most nine fractional digits: {text}")
    return digits.ljust(9, "0")[6:]


def utc_instant(text: str, source_tail: str) -> datetime:
    require(text.endswith(("Z", "+00:00")) and submicroseconds(text) == source_tail,
            f"Expected UTC spelling and exact fractional precision: {text}")
    return datetime.fromisoformat(text)


def candidates(expected: list[dict], source_tail: str) -> list[tuple[datetime, str]]:
    return [(utc_instant(item["instant"], source_tail), item["offset"]) for item in expected]


def covered(date: str, coverage: dict) -> bool:
    return coverage["from"] <= date < coverage["untilExclusive"]


def gap_transition(local: datetime, authority: ZoneInfo) -> datetime:
    # For a nonexistent local reading, the two fold interpretations bracket
    # the transition when projected to UTC. TZif transition instants use seconds.
    before, after = sorted(local.replace(tzinfo=authority, fold=fold)
                           .astimezone(timezone.utc).replace(microsecond=0) for fold in (0, 1))
    old_offset = before.astimezone(authority).utcoffset()
    require(old_offset < after.astimezone(authority).utcoffset(), "Expected a forward transition")
    second = timedelta(seconds=1)
    while after - before > second:
        midpoint = before + ((after - before) // second // 2) * second
        if midpoint.astimezone(authority).utcoffset() == old_offset:
            before = midpoint
        else:
            after = midpoint
    return after


def compare_cases(tests: list[dict], directories: dict[str, Path], defaults: dict) -> Counter:
    default = defaults["authority"]
    checked = Counter()
    for test in tests:
        op, input_data, expected = test["operation"], test["input"], test["expected"]
        if op == "compare-zones":
            seasonal_offsets = {}
            for season in ("summer", "winter"):
                local = datetime.fromisoformat(input_data[season])
                offsets = [local_candidates(local, zone(directories[default], name))[0][1]
                           for name in input_data["zones"]]
                require(offsets == expected[season + "Offsets"], test["id"])
                seasonal_offsets[season] = offsets
                checked["seasonalOffsetComparisons"] += 1
            require(expected["sameOffsetAtSample"] is (len(set(seasonal_offsets["winter"])) == 1)
                    and expected["equivalent"] is False
                    and any(len(set(offsets)) > 1 for offsets in seasonal_offsets.values()), test["id"])
            continue
        if op not in {"resolve", "compare-authorities", "materialize"}:
            continue
        if op == "materialize":
            source_release = input_data.get("authority", default)
            target_release = input_data.get("materializationAuthority", source_release)
            if target_release != source_release:
                require(expected.get("disposition") == "rejected"
                        and expected.get("diagnostic") == "authority_mismatch"
                        and expected.get("value") is None, test["id"])
                checked["materializationAuthorityRefusals"] += 1
                continue
            if expected.get("disposition") != "transformed":
                continue

        if op == "resolve" and not any(expected.get(key) for key in ("zoneMapping", "intrinsicInstant", "projection")):
            continue
        stamp, anchor, name = CLAIM.fullmatch(input_data["claim"]).groups()
        local = datetime.fromisoformat(stamp)
        if op == "compare-authorities":
            require([item["release"] for item in expected["results"]] == input_data["authorities"], test["id"])
            selections = []
            for item in expected["results"]:
                authority = zone(directories[item["release"]], name)
                actual = local_candidates(local, authority)
                require(actual == candidates([item["selected"]], submicroseconds(stamp)), test["id"])
                selections.append(tuple(actual))
                checked["releaseSelections"] += 1
            require(expected["interpretationMismatch"] is (len(set(selections)) > 1), test["id"])
        elif op == "materialize":
            release = source_release
            authority = zone(directories[release], name)
            coverage = input_data.get("authorityCoverage", defaults["authorityCoverage"])
            require(covered(local.date().isoformat(), coverage) and not local_candidates(local, authority), test["id"])
            policy = input_data["gapPolicy"]
            digits = input_data["targetFractionDigits"]
            require(policy in {"previousValid", "nextValid"} and policy == expected["effectivePolicy"]
                    and release == expected["resultAuthority"]
                    and digits == expected["targetFractionDigits"] and 0 <= digits <= 9, test["id"])
            transition = gap_transition(local, authority)
            boundary = transition - timedelta(seconds=1) if policy == "previousValid" else transition
            actual = boundary.astimezone(authority)
            tail = ("9" if policy == "previousValid" else "0") * digits
            if digits:
                tail = "." + tail
            value = f"{actual.replace(tzinfo=None).isoformat()}{tail}{offset_text(actual)}&{name}"
            require(expected["value"] == value, test["id"])
            checked["gapBoundaries"] += 1
        else:
            mapping = expected.get("zoneMapping")
            intrinsic = expected.get("intrinsicInstant")
            source_tail = submicroseconds(stamp)
            if intrinsic:
                require(anchor not in (None, "-00:00") and
                        datetime.fromisoformat(stamp + anchor).astimezone(timezone.utc)
                        == utc_instant(intrinsic, source_tail), test["id"])
                checked["intrinsicInstants"] += 1
            coverage = input_data.get("authorityCoverage", defaults["authorityCoverage"])
            is_covered = covered(local.date().isoformat(), coverage)
            if mapping is not None and mapping["cardinality"] != "unresolved":
                require(is_covered and anchor != "Z", test["id"])
                actual = local_candidates(local, zone(directories[input_data.get("authority", default)], name))
                require(actual == candidates(mapping["candidates"], source_tail), test["id"])
                cardinality = "zero" if not actual else "one" if len(actual) == 1 else "many"
                require(mapping["cardinality"] == cardinality, test["id"])
                checked["localMappings"] += 1
            projection = expected.get("projection")
            if projection is not None:
                require(intrinsic is not None and covered(intrinsic[:10], coverage), test["id"])
                actual = utc_instant(intrinsic, source_tail).astimezone(
                    zone(directories[input_data.get("authority", default)], name))
                require(actual.replace(tzinfo=None) == datetime.fromisoformat(projection["local"])
                        and submicroseconds(projection["local"]) == source_tail
                        and offset_text(actual) == projection["offset"] and projection["zone"] == name,
                        test["id"])
                checked["projections"] += 1
            if expected.get("diagnostic") == "authority_outside_coverage":
                require(not is_covered and projection is None
                        and (mapping is None or mapping["cardinality"] == "unresolved"), test["id"])
                checked["coverageRefusals"] += 1
    return checked


def check() -> dict:
    manifest = json.loads((ROOT / MANIFEST).read_bytes())
    meta = manifest["meta"]
    require(meta["preparation_only"] is True and meta["conformance"]["experimental_default"] == "exclude"
            and meta["conformance"]["stable"] is False, "WTC target must remain preparation-only and excluded")
    suite_entry, = manifest["suites"]
    suite = json.loads(read_pinned(suite_entry))
    require(suite.pop("id") == suite_entry["id"], "Suite ID mismatch")
    tests = suite.pop("tests")
    original = (json.dumps({**suite, "cases": tests}, indent=2) + "\n").encode("utf-8")
    require(hashlib.sha256(original).hexdigest() == manifest["roadmap_source"]["catalogue_sha256"],
            "Reviewed roadmap catalogue mismatch")
    require(len({test["id"] for test in tests}) == len(tests), "Duplicate case ID")

    assets = {item["id"]: item for item in manifest["assets"]}
    require(len(assets) == len(manifest["assets"]), "Duplicate fixture ID")
    for item in assets.values():
        read_pinned(item)
    leap = json.loads(read_pinned(assets["ietf:leap-seconds.list@2017-01-01-fixture"]))
    leap_id = f"{leap['id']}@{leap['version']}"
    require(leap_id == "ietf:leap-seconds.list@2017-01-01-fixture", "Reference leap fixture identity mismatch")
    require(all(test["input"].get("sourceAuthority", leap_id) == leap_id for test in tests),
            "Unpinned source authority")
    with TemporaryDirectory() as temp:
        compiled = {}
        for release, pin in suite["authorityInputs"].items():
            require(re.fullmatch(r"[0-9]{4}[a-z]+", release) is not None, f"Invalid release ID: {release}")
            item = assets[release]
            require(pin["id"] == "iana:tzdb" and pin["release"] == release
                    and item["content_sha256"] == pin["sha256"], f"Authority pin mismatch: {release}")
            compiled[release] = compile_authority(ROOT / item["file"], release, Path(temp))
        checked = compare_cases(tests, compiled, suite["defaults"])
        with tarfile.open(ROOT / assets["2025b"]["file"], "r:gz") as bundle:
            links = [line.partition("#")[0].split()
                     for line in bundle.extractfile("backward").read().decode("utf-8").splitlines()]
        for test in tests:
            expected = test["expected"]
            if "canonicalZone" in expected:
                require(["Link", expected["canonicalZone"], expected["authoredZone"]] in links, test["id"])
                checked["aliasLinks"] += 1
    return {"status": "prepared", "cases": len(tests), "authorityReleases": sorted(compiled),
            "oracleChecks": dict(checked), "sutExecuted": False, "acceptanceQualification": False}


if __name__ == "__main__":
    try:
        print(json.dumps(check(), sort_keys=True))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, tarfile.TarError) as error:
        print(f"WTC fixture preparation failed: {error}", file=sys.stderr)
        sys.exit(1)
