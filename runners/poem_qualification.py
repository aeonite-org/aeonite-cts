"""Run the public POEM qualification gate against the stable 0.1 snapshot."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from poem_adapter import Invocation
from poem_http import run_http_vectors


PLAN = "qualification/0.1.json"
PLAN_SHA256 = "4d9e74c8c01299c27c7c7b7494a8a5837ecb697385b34c359ceaaa8d811ecf04"
SCOPES = ("full", "http-only")
CASE_STATUSES = ("pass", "mismatch", "adapter-error")
RUNNER_SOURCES = (
    "run_poem.py", "poem_qualification.py", "poem_adapter.py", "poem_http.py",
    "poem_http_staged.py", "poem_websocket.py", "poem_websocket_staged.py",
    "poem_websocket_session.py", "requirements-poem-websocket.txt",
)


class MissingWebSocketDependency(ValueError):
    """The optional transport dependency is unavailable."""


def load_plan(lane: Path) -> dict:
    with (lane / PLAN).open("rb") as source:
        data = source.read(8193)
    if len(data) > 8192 or hashlib.sha256(data).hexdigest() != PLAN_SHA256:
        raise ValueError("POEM qualification plan SHA-256 mismatch")
    return json.loads(data)


def runner_sources_sha256() -> str:
    digest = hashlib.sha256()
    for name in RUNNER_SOURCES:
        with Path(__file__).with_name(name).open("rb") as source:
            digest.update(name.encode("ascii") + b"\0" + hashlib.file_digest(source, "sha256").digest())
    return digest.hexdigest()


def run_public_profile(coverage: str, assets: dict[str, bytes], invocation: Invocation) -> list[dict]:
    try:
        match coverage:
            case "http-vectors-v1":
                runner = run_http_vectors
            case "http-staged-v1":
                from poem_http_staged import run_staged_http as runner
            case "websocket-vectors-v1":
                from poem_websocket import run_websocket_vectors as runner
            case "websocket-staged-v1":
                from poem_websocket_staged import run_staged_websocket as runner
            case "websocket-session-v1":
                from poem_websocket_session import run_websocket_session as runner
            case _:
                raise ValueError(f"unknown POEM public profile: {coverage}")
    except ModuleNotFoundError as exc:
        if not coverage.startswith("websocket-") or exc.name != "websockets":
            raise
        raise MissingWebSocketDependency(
            "Install runners/requirements-poem-websocket.txt to run the WebSocket CTS.",
        ) from exc
    return runner(assets, invocation)


def account_profile(coverage: str, expected: list[str], observations: list[dict]) -> tuple[list[dict], list[str]]:
    """Use the pinned plan as the denominator, even when case results are missing."""
    allowed = set(expected)
    indexed = {}
    errors = []
    for row in observations:
        case_id = row.get("caseId") if isinstance(row, dict) else None
        if not isinstance(case_id, str) or case_id not in allowed:
            errors.append("unexpected case result")
        elif case_id in indexed:
            indexed[case_id] = None
            errors.append(f"duplicate result for {case_id}")
        elif row.get("status") not in CASE_STATUSES:
            indexed[case_id] = None
            errors.append(f"invalid status for {case_id}")
        else:
            indexed[case_id] = row
    missing = allowed - indexed.keys()
    if missing:
        errors.append("missing results: " + ", ".join(sorted(missing)))
    rows = []
    for case_id in expected:
        observation = indexed.get(case_id)
        if observation is None:
            observation = {"status": "not-run", "reason": "missing-or-invalid-result"}
        rows.append({**observation, "caseId": case_id, "coverage": coverage, "required": True})
    return rows, errors


def run_qualification(plan: dict, scope: str, assets: dict[str, bytes], invocation: Invocation) -> dict:
    selected = set(plan["scopes"][scope])
    cases = []
    errors = []
    for coverage, case_ids in plan["profiles"].items():
        if coverage not in selected:
            cases.extend(
                {"caseId": case_id, "coverage": coverage, "required": False,
                 "status": "skipped", "reason": "outside-scope"}
                for case_id in case_ids
            )
            continue
        try:
            observations = run_public_profile(coverage, assets, invocation)
        except MissingWebSocketDependency as exc:
            errors.append({"coverage": coverage, "detail": str(exc)})
            cases.extend(
                {"caseId": case_id, "coverage": coverage, "required": True,
                 "status": "not-run", "reason": "missing-websocket-dependency"}
                for case_id in case_ids
            )
        else:
            rows, problems = account_profile(coverage, case_ids, observations)
            cases.extend(rows)
            errors.extend({"coverage": coverage, "detail": problem} for problem in problems)

    summary = {
        "required": sum(row["required"] for row in cases),
        "passed": sum(row["status"] == "pass" for row in cases),
        "failed": sum(row["status"] in ("mismatch", "adapter-error") for row in cases),
        "notRun": sum(row["status"] == "not-run" for row in cases),
        "skipped": sum(row["status"] == "skipped" for row in cases),
    }
    passed = summary["passed"] == summary["required"] and not errors
    return {
        "status": "qualification-passed" if passed else "qualification-failed",
        "coverage": plan["id"],
        "qualificationScope": scope,
        "qualificationPlanSha256": PLAN_SHA256,
        "acceptanceQualification": passed and scope == "full",
        "summary": summary,
        "profileErrors": errors,
        "cases": cases,
    }
