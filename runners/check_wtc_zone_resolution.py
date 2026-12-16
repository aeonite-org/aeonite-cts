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


def candidates(expected: list[dict]) -> list[tuple[datetime, str]]:
    return [(datetime.fromisoformat(item["instant"]), item["offset"]) for item in expected]


def compare_cases(tests: list[dict], directories: dict[str, Path], default: str) -> Counter:
    checked = Counter()
    for test in tests:
        op, input_data, expected = test["operation"], test["input"], test["expected"]
        if op == "compare-zones":
            for season in ("summer", "winter"):
                local = datetime.fromisoformat(input_data[season])
                offsets = [local_candidates(local, zone(directories[default], name))[0][1]
                           for name in input_data["zones"]]
                require(offsets == expected[season + "Offsets"], test["id"])
                checked["seasonalOffsetComparisons"] += 1
            continue
        if op not in {"resolve", "compare-authorities", "materialize"}:
            continue
        if op == "materialize" and expected.get("effectivePolicy") not in {"previousValid", "nextValid"}:
            continue

        if op == "resolve" and not any(expected.get(key) for key in ("zoneMapping", "intrinsicInstant", "projection")):
            continue
        stamp, anchor, name = CLAIM.fullmatch(input_data["claim"]).groups()
        local = datetime.fromisoformat(stamp)
        if op == "compare-authorities":
            require([item["release"] for item in expected["results"]] == input_data["authorities"], test["id"])
            for item in expected["results"]:
                authority = zone(directories[item["release"]], name)
                require(local_candidates(local, authority) == candidates([item["selected"]]), test["id"])
                checked["releaseSelections"] += 1
        elif op == "materialize":
            authority = zone(directories[input_data.get("materializationAuthority", default)], name)
            require(not local_candidates(local, authority), test["id"])
            target, target_anchor, target_zone = CLAIM.fullmatch(expected["value"]).groups()
            digits = input_data["targetFractionDigits"]
            require(0 <= digits <= 6, f"{test['id']}: fixture oracle supports up to six digits")
            require(expected["targetFractionDigits"] == digits and target_zone == name, test["id"])
            require(len(target.partition(".")[2]) == digits, test["id"])
            direction = 1 if expected["effectivePolicy"] == "previousValid" else -1
            toward_gap = datetime.fromisoformat(target) + direction * timedelta(microseconds=10 ** (6 - digits))
            target_candidates = candidates([{"instant": target + target_anchor, "offset": target_anchor}])
            require(local_candidates(datetime.fromisoformat(target), authority) == target_candidates, test["id"])
            require(not local_candidates(toward_gap, authority), test["id"])
            checked["gapBoundaries"] += 1
        else:
            mapping = expected.get("zoneMapping")
            intrinsic = expected.get("intrinsicInstant")
            if intrinsic:
                require(datetime.fromisoformat(stamp + anchor).astimezone(timezone.utc)
                        == datetime.fromisoformat(intrinsic), test["id"])
                checked["intrinsicInstants"] += 1
            if mapping is not None and mapping["cardinality"] != "unresolved":
                actual = local_candidates(local, zone(directories[input_data.get("authority", default)], name))
                require(actual == candidates(mapping["candidates"]), test["id"])
                cardinality = "zero" if not actual else "one" if len(actual) == 1 else "many"
                require(mapping["cardinality"] == cardinality, test["id"])
                checked["localMappings"] += 1
            projection = expected.get("projection")
            if projection is not None:
                actual = datetime.fromisoformat(intrinsic).astimezone(
                    zone(directories[input_data.get("authority", default)], name))
                require(actual.replace(tzinfo=None) == datetime.fromisoformat(projection["local"])
                        and offset_text(actual) == projection["offset"] and projection["zone"] == name,
                        test["id"])
                checked["projections"] += 1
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
        checked = compare_cases(tests, compiled, suite["defaults"]["authority"])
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
