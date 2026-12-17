#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

from poem_adapter import Invocation
from poem_qualification import (
    SCOPES, MissingWebSocketDependency, load_plan, run_public_profile,
    run_qualification, runner_sources_sha256,
)


LANE = Path(__file__).resolve().parents[1] / "cts" / "poem" / "v1"
MANIFEST = "poem-cts.v1.snapshot-0.1.json"
SNAPSHOT = "poem-cts-v1-snapshot-0.1"
MANIFEST_SHA256 = "faf696d04e9f8c881b1a0a70e688cd36b2cbe491f5a65469de2e16076b15a2f2"
NEXT_MANIFEST = "poem-cts.v1.next.json"
NEXT_SNAPSHOT = "poem-next-cts-v1-snapshot-0.1"
SPEC_SOURCE = "sources/poem/v1/poem-wire-v1.aeon"
REFERENCE_RUNNER = "tests/run-conformance-v1.sh"
SNAPSHOT_REFERENCE = "623587ab19daa4c7188f56ae1d53ee79098c3938"
PUBLIC_REFERENCE = "a8077c3487584eda509e35e635ed8918f9e0c05f"
PUBLIC_REFERENCE_TREE = "861cd3c6f30ce691c5ff12f781969b6a905626a2"
ASSET_PATH = re.compile(r"LICENSE|vectors/(?:http|websocket)/[a-z0-9][a-z0-9-]*\.(?:bin|json|telex|txt)")
MAX_FIXTURE_BYTES = 16_384
MAX_MANIFEST_BYTES = 32_768
NODE_TAP_TOTAL = re.compile(r"# (tests|pass|fail|cancelled|skipped|todo) ([0-9]+)")
RUST_TEST_TOTAL = re.compile(
    r"test result: ok\. ([0-9]+) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; .*"
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_bytes(data: bytes, size: int, digest: str, label: str) -> None:
    require(len(data) == size, f"{label}: expected {size} bytes, received {len(data)}")
    require(hashlib.sha256(data).hexdigest() == digest, f"{label}: SHA-256 mismatch")


def load_snapshot(lane: Path, snapshot: str) -> tuple[dict, Path]:
    require(snapshot in (SNAPSHOT, NEXT_SNAPSHOT), f"unknown POEM snapshot: {snapshot}")
    stable = snapshot == SNAPSHOT
    manifest_name = MANIFEST if stable else NEXT_MANIFEST
    with (lane / manifest_name).open("rb") as stream:
        contents = stream.read(MAX_MANIFEST_BYTES + 1)
    require(len(contents) <= MAX_MANIFEST_BYTES, "POEM CTS manifest exceeds its byte limit")
    if stable:
        require(hashlib.sha256(contents).hexdigest() == MANIFEST_SHA256, "stable POEM manifest SHA-256 mismatch")

    manifest = json.loads(contents)
    meta = manifest["meta"]
    require(meta["snapshot_id"] == snapshot, "unexpected POEM snapshot ID")
    conformance = {"surface": "stable"} if stable else {"surface": "experimental", "experimental_default": "exclude"}
    require(meta["conformance"] == conformance, "unexpected POEM snapshot selection")
    corpus = lane / (manifest["corpus"] if stable else "corpus")
    return manifest, corpus


def verify_corpus(corpus: Path, assets: list[dict]) -> dict[str, bytes]:
    require(len(assets) == 19, "expected exactly 19 corpus asset pins")
    root = corpus.resolve()
    pins = {}
    for asset in assets:
        name, size, digest = asset["file"], asset["bytes"], asset["content_sha256"]
        require(bool(ASSET_PATH.fullmatch(name)) and name not in pins, f"invalid or duplicate asset path: {name}")
        require(type(size) is int and 0 < size <= MAX_FIXTURE_BYTES, f"{name}: invalid byte limit")
        require(bool(re.fullmatch(r"[0-9a-f]{64}", digest)), f"{name}: invalid SHA-256 pin")
        pins[name] = (size, digest)

    verified = {}
    for name, (size, digest) in pins.items():
        file = root / name
        require(file.resolve() == file and file.is_file(), f"{name}: expected a regular corpus file")
        with file.open("rb") as stream:
            data = stream.read(size + 1)
        verify_bytes(data, size, digest, name)
        verified[name] = data

    selected = {"LICENSE"}
    for carrier, prefix, count in (("http", "vectors/http/", 12), ("websocket", "vectors/", 10)):
        manifest_name = f"vectors/{carrier}/manifest.json"
        files = json.loads(verified[manifest_name])["files"]
        require(isinstance(files, dict) and len(files) == count, f"{carrier}: expected {count} fixture entries")
        selected.add(manifest_name)
        for name, details in files.items():
            path = prefix + name
            require(path in pins and path.endswith((".telex", ".bin", ".txt")), f"{carrier}: unpinned fixture {name}")
            require(pins[path] == (details["bytes"], details["sha256"]), f"{path}: conflicting fixture pin")
            selected.add(path)
    require(selected == set(verified), "corpus asset list differs from the two fixture manifests and license")
    return verified


def git(repo: Path, args: list[str]) -> bytes:
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(["git", "-C", str(repo), *args], env=env)


def require_revision(revision: str) -> None:
    require(bool(re.fullmatch(r"[0-9a-f]{40}", revision)), "expected a full Git commit ID")


def require_commit(repo: Path, revision: str) -> None:
    require_revision(revision)
    actual = git(repo, ["rev-parse", "--verify", f"{revision}^{{commit}}"]).decode("ascii").strip()
    require(actual == revision, f"expected commit {revision}, received {actual}")


def reference_replay_revision(repo: Path, revision: str) -> str:
    if revision != SNAPSHOT_REFERENCE:
        return revision
    # The public copy changed commit metadata while preserving the frozen source tree.
    try:
        actual = git(repo, ["rev-parse", "--verify", "--quiet", f"{PUBLIC_REFERENCE}^{{commit}}"])
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 1:
            return revision
        raise
    require(actual.decode("ascii").strip() == PUBLIC_REFERENCE, "unexpected public POEM reference commit")
    tree = git(repo, ["rev-parse", "--verify", f"{PUBLIC_REFERENCE}^{{tree}}"]).decode("ascii").strip()
    require(tree == PUBLIC_REFERENCE_TREE, "public POEM reference tree differs from the snapshot source")
    return PUBLIC_REFERENCE


def verify_specification(repo: Path, revision: str, pin: dict) -> None:
    require(pin["source"] == SPEC_SOURCE, "unexpected specification source path")
    size = pin["bytes"]
    require(type(size) is int and 0 < size <= 65_536, "invalid specification byte limit")
    require_commit(repo, revision)
    blob = f"{revision}:{SPEC_SOURCE}"
    require(int(git(repo, ["cat-file", "-s", blob])) == size, "specification byte limit mismatch")
    verify_bytes(git(repo, ["cat-file", "blob", blob]), size, pin["source_sha256"], SPEC_SOURCE)


def stage_reference(repo: Path, revision: str, source: Path) -> None:
    # Read the committed blobs directly so local archive attributes, filters,
    # and end-of-line settings cannot alter the executable replay.
    entries = git(repo, ["ls-tree", "-r", "-z", "--full-tree", revision, "--", "implementations", "tests"])
    for entry in entries.split(b"\0")[:-1]:
        metadata, name = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        path = source / name.decode("utf-8")
        require(kind == "blob" and mode in ("100644", "100755"), f"unsupported reference entry: {name!r}")
        require(path.resolve() == path and path.is_relative_to(source), f"invalid reference path: {name!r}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git(repo, ["cat-file", "blob", oid]))
        if mode == "100755":
            path.chmod(0o755)


def verify_reference_totals(lines: Iterable[str]) -> None:
    node_totals: dict[str, list[int]] = {}
    rust_totals: list[int] = []
    for line in lines:
        line = line.rstrip()
        node = NODE_TAP_TOTAL.fullmatch(line)
        if node:
            node_totals.setdefault(node[1], []).append(int(node[2]))
        rust = RUST_TEST_TOTAL.fullmatch(line)
        if rust:
            rust_totals.append(int(rust[1]))

    require(node_totals == {
        "tests": [120, 72], "pass": [120, 72], "fail": [0, 0],
        "cancelled": [0, 0], "skipped": [0, 0], "todo": [0, 0],
    }, f"incomplete Node reference results: {node_totals}")
    require(rust_totals == [4, 2, 14, 9, 13, 0], f"incomplete Rust reference results: {rust_totals}")


def reference_output(source: Path, env: dict[str, str]) -> Iterable[str]:
    command = ["sh", REFERENCE_RUNNER]
    with subprocess.Popen(command, cwd=source, env=env, stdout=subprocess.PIPE, text=True) as process:
        assert process.stdout is not None
        for line in process.stdout:
            sys.stderr.write(line)
            yield line
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, command)


def replay_reference(repo: Path, revision: str, assets: dict[str, bytes], offline: bool) -> None:
    require_commit(repo, revision)
    with tempfile.TemporaryDirectory(prefix="poem-cts-") as scratch:
        root = Path(scratch).resolve()
        source = root / "reference"
        source.mkdir()
        stage_reference(repo, revision, source)
        for name, data in assets.items():
            file = source / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)

        env = {
            key: value for key, value in os.environ.items()
            if key.lower() not in {"node_options", "npm_config_node_options", "npm_config_script_shell"}
        }
        # Test selectors from the caller or npm config must not turn a
        # skipped suite into a successful reference receipt.
        env.update(
            NODE_OPTIONS="--test-reporter=tap",
            npm_config_node_options="--test-reporter=tap",
            npm_config_script_shell="/bin/sh",
            CARGO_TARGET_DIR=str(root / "rust-target"),
        )
        install = ["npm", "--prefix", "implementations/typescript", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]
        if offline:
            install.append("--offline")
            env["CARGO_NET_OFFLINE"] = "true"
        subprocess.run(install, cwd=source, env=env, stdout=sys.stderr, check=True)
        verify_reference_totals(reference_output(source, env))


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify or replay a POEM v1 CTS snapshot.")
    parser.add_argument("--specs-root", type=Path, required=True, help="local Git repository containing the pinned specification")
    parser.add_argument("--snapshot", choices=(SNAPSHOT, NEXT_SNAPSHOT), default=SNAPSHOT,
                        help="snapshot ID (default: %(default)s)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="verify the snapshot assets and specification bytes only")
    mode.add_argument("--reference-root", type=Path, help="local Git repository containing the pinned public POEM reference")
    mode.add_argument("--sut", help="POEM adapter command and arguments (POSIX quoting, no shell)")
    parser.add_argument("--offline", action="store_true", help="use populated npm and Cargo caches for reference replay")
    parser.add_argument("--transport", choices=("http", "websocket"), help="public adapter transport (default: http)")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--staged", action="store_true", help="run the staged lifecycle cases for the selected transport")
    profiles.add_argument("--session", action="store_true", help="run the public WebSocket session and FIFO cases")
    profiles.add_argument("--qualify", choices=SCOPES, help="run the public 0.1 qualification gate for this scope")
    parser.add_argument("--implementation-revision", help="qualification implementation Git SHA or SHA-256")
    parser.add_argument("--adapter-revision", help="qualification adapter Git SHA or SHA-256")
    parser.add_argument("--cwd", help="working directory for the adapter")
    parser.add_argument("--env", action="append", default=[], metavar="KEY=VALUE", help="adapter environment override")
    parser.add_argument("--timeout", type=float, metavar="SECONDS", help="per-case adapter deadline (default: 10)")
    args = parser.parse_args()
    if args.offline and args.reference_root is None:
        parser.error("--offline applies to --reference-root")
    if args.sut is None and (args.transport is not None or args.cwd is not None or args.env or args.timeout is not None):
        parser.error("--transport, --cwd, --env and --timeout apply to --sut")
    if args.staged and (args.sut is None or args.transport is None):
        parser.error("--staged requires --sut and an explicit --transport")
    if args.session and (args.sut is None or args.transport != "websocket"):
        parser.error("--session requires --sut and --transport websocket")
    revisions = (
        ("--implementation-revision", args.implementation_revision),
        ("--adapter-revision", args.adapter_revision),
    )
    if args.qualify:
        if args.sut is None or args.transport is not None:
            parser.error("--qualify requires --sut and selects its own transports")
        for option, revision in revisions:
            if revision is None or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
                parser.error(f"--qualify requires {option} as a full lowercase Git SHA or SHA-256")
    elif any(revision is not None for _, revision in revisions):
        parser.error("--implementation-revision and --adapter-revision apply to --qualify")
    invocation = None
    if args.sut is not None:
        if args.snapshot != SNAPSHOT:
            parser.error(f"--sut requires {SNAPSHOT}")
        try:
            command = shlex.split(args.sut)
        except ValueError as exc:
            parser.error(f"invalid --sut: {exc}")
        if not command or not command[0]:
            parser.error("--sut requires an executable")
        timeout = 10.0 if args.timeout is None else args.timeout
        if not 0 < timeout <= 60:
            parser.error("--timeout must be greater than zero and at most 60 seconds")
        env = os.environ.copy()
        for setting in args.env:
            key, separator, value = setting.partition("=")
            if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
                parser.error("--env requires KEY=VALUE")
            env[key] = value
        invocation = Invocation(command, args.cwd, env, timeout)

    try:
        manifest, corpus = load_snapshot(LANE, args.snapshot)
        meta = manifest["meta"]
        reference_revision = manifest["reference"]["revision"]
        require_revision(reference_revision)
        require(manifest["suites"] == [{"id": "poem-reference-qualification", "tests": [{"id": "poem-reference-v1"}]}],
                "unexpected POEM reference suite selection")
        verify_specification(args.specs_root, meta["specification_revision"], manifest["specification"])
        assets = verify_corpus(corpus, manifest["assets"])
        if args.qualify:
            plan = load_plan(LANE)
            require(plan["snapshotId"] == args.snapshot, "qualification plan requires a different snapshot")
            runner_digest = runner_sources_sha256()
        if args.reference_root is not None:
            replay_revision = reference_replay_revision(args.reference_root, reference_revision)
            replay_reference(args.reference_root, replay_revision, assets, args.offline)
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"POEM CTS verification failed: {exc}", file=sys.stderr)
        return 1

    receipt = {
        "snapshotId": args.snapshot,
        "specificationRevision": meta["specification_revision"],
        "assetsVerified": len(assets),
        "fixtureEntriesVerified": 22,
        "referenceRevision": reference_revision,
        "status": "reference-replay-passed" if args.reference_root is not None else "assets-verified",
        "referenceExecuted": args.reference_root is not None,
        "defaultSelection": "include" if args.snapshot == SNAPSHOT else "exclude",
        "acceptanceQualification": False,
    }
    if args.reference_root is not None and replay_revision != reference_revision:
        receipt["referenceReplayRevision"] = replay_revision
    if invocation is not None:
        if args.qualify:
            qualification = run_qualification(plan, args.qualify, assets, invocation)
            receipt.update(
                qualification,
                implementationRevision=args.implementation_revision,
                adapterRevision=args.adapter_revision,
                runnerSourcesSha256=runner_digest,
                snapshotManifestSha256=MANIFEST_SHA256,
            )
            passed = qualification["status"] == "qualification-passed"
        else:
            profile = "session" if args.session else "staged" if args.staged else "vectors"
            coverage = f"{args.transport or 'http'}-{profile}-v1"
            try:
                results = run_public_profile(coverage, assets, invocation)
            except MissingWebSocketDependency as exc:
                print(str(exc), file=sys.stderr)
                return 1
            passed = all(case["status"] == "pass" for case in results)
            receipt.update(status="sut-passed" if passed else "sut-failed", coverage=coverage, cases=results)
        print(json.dumps(receipt))
        return 0 if passed else 1
    print(json.dumps(receipt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
