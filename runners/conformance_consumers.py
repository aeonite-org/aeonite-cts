"""Successor selections for the AEOS validator and payload Finalize Map."""

from copy import deepcopy

if __package__:
    from .header_prose import require
else:
    from header_prose import require


# Reuse the frozen split between the shared predicate and its alternatives.
# Only the validator's schema operation is required of an implementation.
_PREPARED = {
    "rev-aeos-vocabulary-compose-numberliteral": "numberliteral",
    "rev-aeos-vocabulary-compose-proseliteral": "proseliteral",
}
_SAMPLES = (
    ("typed-string", None),
    ("alternative", None),
    ("missing", "missing_required_field"),
    ("untyped-string", "kind_mismatch"),
)


def _validator(cases):
    pending = dict(_PREPARED)
    for case in cases:
        if case["operation"] != "compose":
            yield case
            continue
        kind = pending.pop(case["id"], None)
        require(kind is not None, f"unmapped composer case {case['id']}")
        result = case["expected"]["result"]
        samples = case["input"]["samples"]
        require(len(samples) == len(_SAMPLES)
                and result["accepted"] == [code is None for _, code in _SAMPLES],
                f"unexpected samples for {case['id']}")
        for stream, (label, code) in zip(samples, _SAMPLES):
            yield {
                "id": f"aeos-prepared-{kind}-{label}",
                "operation": "schema",
                "input": {"stream": deepcopy(stream), "rules": [deepcopy(result["rule"])]},
                "expected": {
                    "ok": code is None,
                    "errors": [{"code": code}] if code else [],
                    "warnings": [],
                    "result": {"events": deepcopy(stream["events"])},
                },
            }
    require(not pending, "missing AEOS composition origins")


# Each row names a fixed AES source and an explicit selection. Where only part
# of a document is selected, list the expected paths independently in source
# order. This avoids implementing selection logic in the fixture generator.
_RECORDS = (
    ("attributes", "rev-aes-identity-projection-002-attribute-entry",
     ("$.a.@.x",), ("$.a.@.x",)),
    ("nodes", "rev-aes-identity-projection-003-node-head", ("$",), None),
    ("descriptors", "rev-aes-profile-generics-mixed-symbol", ("$",), None),
    ("references", "rev-node-aes-path-parity",
     ("$.copy", "$.second", "$.first"), ("$.first", "$.second", "$.copy")),
    ("scalars", "rev-aes-portable-values-001-scalar-matrix", ("$",), None),
    ("header", "hp-aes-same-name-body", ("$",), None),
    ("text", "hp-aes-backticks", ("$",), None),
    ("indexed", "snapshot-aes-repeated-index", ("$",), None),
    ("containers", "rev-aes-emission-004a-parameterized-reserved-claims",
     ("$.scores", "$.title"), ("$.title", "$.title[0]", "$.scores", "$.scores.alice")),
)


def _records(aes):
    origins = {case["id"]: case for case in aes}
    for name, origin, selectors, paths in _RECORDS:
        case = origins[origin]
        require(case["operation"] in ("project-body", "project-document")
                and case["expected"]["ok"], f"invalid map record origin {origin}")
        events = case["expected"]["result"]["events"]
        entries = [e for e in events if paths is None or e["path"] in paths]
        require(entries and all("path" in e and "kind" in e for e in entries)
                and (paths is None or tuple(e["path"] for e in entries) == paths),
                f"unexpected map observation for {origin}")
        yield {
            "id": f"finalize-map-records-{name}",
            "operation": "records",
            "input": {
                "source": case["input"]["source"],
                "mode": case["input"].get("mode", "transport"),
                "options": {"scope": "payload", "materialization": "projected",
                            "include_paths": list(selectors)},
            },
            "expected": {"ok": True, "errors": [], "warnings": [],
                         "result": {"entries": deepcopy(entries)}},
        }


def selections(rows):
    """Preserve all original validator and map checks in their manifest order."""
    return {
        "aeos/complete": [("aeos", case) for case in _validator(rows["aeos"])],
        "finalize-map/complete": [("finalize-map", case) for case in rows["finalize-map"]]
        + [("finalize-map", case) for case in _records(rows["aes"])],
    }
