#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from .conformance import verify as verify_conformance
    from .declaration import load as load_declaration
    from .snapshot_v2 import validate as validate_snapshots
    from .downstream import check as check_downstream
    from .header_prose import OPERATIONS, load_target, verify_sources
else:
    from conformance import verify as verify_conformance
    from declaration import load as load_declaration
    from snapshot_v2 import validate as validate_snapshots
    from downstream import check as check_downstream
    from header_prose import OPERATIONS, load_target, verify_sources

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*-cts-v[0-9]+-snapshot-[0-9]+\.[0-9]+$")
SPEC_SNAPSHOT_ID_PATTERN = re.compile(
    r"^[a-z0-9]+(?:-[a-z0-9]+)*-specs-v[0-9]+-snapshot-[0-9]+\.[0-9]+$"
)


def load_json(path: Path, errors: list[str]) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - surfaced as CLI output
        errors.append(f"invalid json: {path}: {exc}")
        return None


def validate_suite_tests(
    lane_label: str,
    suite_label: str,
    tests: list[object],
    seen_test_ids: set[str],
    errors: list[str],
) -> None:
    for index, test in enumerate(tests, start=1):
        if not isinstance(test, dict):
            errors.append(f"{lane_label} {suite_label}: test {index} is not an object")
            continue
        test_id = test.get("id")
        if not isinstance(test_id, str) or not test_id:
            errors.append(f"{lane_label} {suite_label}: test {index} is missing a string id")
            continue
        if test_id in seen_test_ids:
            errors.append(f"{lane_label}: duplicate test id `{test_id}`")
            continue
        seen_test_ids.add(test_id)


def validate_external_suite_manifest(manifest_path: Path, data: dict[str, object], errors: list[str]) -> None:
    lane_label = str(manifest_path.relative_to(ROOT))
    seen_test_ids: set[str] = set()
    suites = data.get("suites")
    if not isinstance(suites, list):
        errors.append(f"{lane_label}: manifest suites must be a list")
        return

    for index, suite_ref in enumerate(suites, start=1):
        if not isinstance(suite_ref, dict):
            errors.append(f"{lane_label}: suite entry {index} is not an object")
            continue
        suite_id = suite_ref.get("id")
        suite_file = suite_ref.get("file")
        if not isinstance(suite_id, str) or not suite_id:
            errors.append(f"{lane_label}: suite entry {index} is missing a string id")
        if not isinstance(suite_file, str) or not suite_file:
            errors.append(f"{lane_label}: suite entry {index} is missing a string file")
            continue

        suite_path = (manifest_path.parent / suite_file).resolve()
        if not suite_path.exists():
            errors.append(f"{lane_label}: missing suite file {suite_file}")
            continue

        content_sha256 = suite_ref.get("content_sha256")
        if content_sha256 is not None:
            if not isinstance(content_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", content_sha256):
                errors.append(
                    f"{lane_label}: suite `{suite_id}` content_sha256 must be 64 lowercase hex characters"
                )
            else:
                actual_sha256 = hashlib.sha256(suite_path.read_bytes()).hexdigest()
                if actual_sha256 != content_sha256:
                    errors.append(
                        f"{lane_label}: suite `{suite_id}` content digest mismatch: "
                        f"expected {content_sha256}, got {actual_sha256}"
                    )

        suite_data = load_json(suite_path, errors)
        if not isinstance(suite_data, dict):
            continue

        file_suite_id = suite_data.get("id")
        if isinstance(suite_id, str) and file_suite_id != suite_id:
            errors.append(
                f"{lane_label}: suite id mismatch for {suite_file}: manifest `{suite_id}` vs file `{file_suite_id}`"
            )

        tests = suite_data.get("tests")
        if not isinstance(tests, list):
            errors.append(f"{suite_path.relative_to(ROOT)}: tests must be a list")
            continue

        exclude_tests = suite_ref.get("exclude_tests", [])
        if not isinstance(exclude_tests, list) or not all(
            isinstance(test_id, str) and test_id for test_id in exclude_tests
        ):
            errors.append(
                f"{lane_label}: suite `{suite_id}` exclude_tests must be a list of non-empty strings"
            )
            continue
        if len(exclude_tests) != len(set(exclude_tests)):
            errors.append(f"{lane_label}: suite `{suite_id}` exclude_tests contains duplicates")
            continue

        suite_test_ids = {
            test.get("id")
            for test in tests
            if isinstance(test, dict) and isinstance(test.get("id"), str)
        }
        missing_exclusions = sorted(set(exclude_tests).difference(suite_test_ids))
        for test_id in missing_exclusions:
            errors.append(
                f"{lane_label}: suite `{suite_id}` excludes unknown test id `{test_id}`"
            )

        excluded = set(exclude_tests)
        included_tests = [
            test
            for test in tests
            if not (isinstance(test, dict) and test.get("id") in excluded)
        ]
        validate_suite_tests(
            lane_label,
            str(suite_path.relative_to(ROOT)),
            included_tests,
            seen_test_ids,
            errors,
        )


def validate_inline_suite_manifest(manifest_path: Path, data: dict[str, object], errors: list[str]) -> None:
    lane_label = str(manifest_path.relative_to(ROOT))
    seen_test_ids: set[str] = set()
    suites = data.get("suites")
    if not isinstance(suites, list):
        errors.append(f"{lane_label}: manifest suites must be a list")
        return

    for index, suite in enumerate(suites, start=1):
        if not isinstance(suite, dict):
            errors.append(f"{lane_label}: inline suite {index} is not an object")
            continue
        suite_id = suite.get("id")
        if not isinstance(suite_id, str) or not suite_id:
            errors.append(f"{lane_label}: inline suite {index} is missing a string id")
            continue
        tests = suite.get("tests")
        if not isinstance(tests, list):
            errors.append(f"{lane_label}: inline suite `{suite_id}` is missing a tests list")
            continue
        validate_suite_tests(lane_label, f"inline suite `{suite_id}`", tests, seen_test_ids, errors)


def validate_manifest_metadata(
    manifest_path: Path,
    data: dict[str, object],
    seen_snapshot_ids: dict[str, Path],
    errors: list[str],
) -> None:
    lane_label = str(manifest_path.relative_to(ROOT))
    meta = data.get("meta")
    if not isinstance(meta, dict):
        errors.append(f"{lane_label}: manifest meta must be an object")
        return

    snapshot_id = meta.get("snapshot_id")
    if not isinstance(snapshot_id, str) or not snapshot_id:
        errors.append(f"{lane_label}: manifest meta.snapshot_id must be a non-empty string")
        return

    if not SNAPSHOT_ID_PATTERN.fullmatch(snapshot_id):
        errors.append(
            f"{lane_label}: manifest meta.snapshot_id `{snapshot_id}` must match "
            "`<surface>-cts-v<spec-version>-snapshot-<snapshot-version>`"
        )

    previous_path = seen_snapshot_ids.get(snapshot_id)
    if previous_path is not None:
        errors.append(
            f"{lane_label}: duplicate snapshot id `{snapshot_id}` also used by "
            f"{previous_path.relative_to(ROOT)}"
        )
        return
    seen_snapshot_ids[snapshot_id] = manifest_path

    specification_revision = meta.get("specification_revision")
    if specification_revision is not None and (
        not isinstance(specification_revision, str)
        or not re.fullmatch(r"[0-9a-f]{40}", specification_revision)
    ):
        errors.append(f"{lane_label}: manifest meta.specification_revision must be a full lowercase Git commit id")

    spec_snapshot_id = meta.get("spec_snapshot_id")
    if spec_snapshot_id is None:
        return
    if not isinstance(spec_snapshot_id, str) or not spec_snapshot_id:
        errors.append(f"{lane_label}: manifest meta.spec_snapshot_id must be a non-empty string when present")
        return
    if not SPEC_SNAPSHOT_ID_PATTERN.fullmatch(spec_snapshot_id):
        errors.append(
            f"{lane_label}: manifest meta.spec_snapshot_id `{spec_snapshot_id}` must match "
            "`<surface>-specs-v<spec-version>-snapshot-<snapshot-version>`"
        )


def main() -> int:
    errors: list[str] = []

    json_files = sorted(ROOT.rglob("*.json"))
    for path in json_files:
        load_json(path, errors)

    manifests = sorted(ROOT.glob("cts/*/v*/*.json"))
    manifest_count = 0
    proposed = set()
    seen_snapshot_ids: dict[str, Path] = {}
    for manifest_path in manifests:
        data = load_json(manifest_path, errors)
        if not isinstance(data, dict):
            continue
        suites = data.get("suites")
        if not isinstance(suites, list):
            continue
        manifest_count += 1
        validate_manifest_metadata(manifest_path, data, seen_snapshot_ids, errors)
        metadata = data.get("meta")
        if isinstance(metadata, dict) and isinstance(metadata.get("proposed_snapshot_id"), str):
            proposed.add(metadata["proposed_snapshot_id"])
        if all(isinstance(entry, dict) and "file" in entry for entry in suites):
            validate_external_suite_manifest(manifest_path, data, errors)
        elif all(isinstance(entry, dict) and "tests" in entry for entry in suites):
            validate_inline_suite_manifest(manifest_path, data, errors)
        else:
            errors.append(
                f"{manifest_path.relative_to(ROOT)}: unsupported mixed manifest shape in suites array"
            )

    try:
        load_declaration(ROOT)
    except (OSError, ValueError, RecursionError) as exc:
        errors.append(f"declaration exchange: {exc}")

    # Check known paths even when a file or its protocol marker is missing.
    try:
        check_downstream(ROOT)
        validate_snapshots(ROOT, seen_snapshot_ids, proposed)
        scopes, _ = verify_conformance(root=ROOT)
        occupied = set(seen_snapshot_ids) | proposed
        for lane, target in scopes["targets"].items():
            successor = target["snapshot_id"]
            if successor in occupied or not SNAPSHOT_ID_PATTERN.fullmatch(successor):
                errors.append(f"{lane}: duplicate or invalid successor {successor}")
            occupied.add(successor)
        for lane in OPERATIONS:
            load_target(lane, ROOT)
    except (OSError, ValueError, RecursionError) as exc:
        errors.append(f"header/prose target: {exc}")

    if errors:
        print(f"CTS repo validation failed: {len(errors)} issue(s)")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"CTS repo validation passed: json_files={len(json_files)} manifests={manifest_count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
