"""Core validity and boundary observations derived from the pinned v2 inputs."""

from __future__ import annotations

from copy import deepcopy


# These names are the controls observed by the harness, including controls
# left at their defaults. They are independent of native diagnostic naming.
_LIMITS = {
    "INPUT_SIZE_EXCEEDED": "max_input_bytes",
    "EVENT_COUNT_EXCEEDED": "max_events",
    "MAX_PATH_DEPTH_EXCEEDED": "max_path_depth",
    "MAX_PATH_CHARACTERS_EXCEEDED": "max_path_characters",
    "MAX_KEY_SEGMENT_CODEPOINTS_EXCEEDED": "max_key_segment_codepoints",
    "MAX_LIST_ITEMS_EXCEEDED": "max_list_items",
    "MAX_TUPLE_ITEMS_EXCEEDED": "max_tuple_items",
    "NESTING_DEPTH_EXCEEDED": "max_value_nesting_depth",
    "ATTRIBUTE_DEPTH_EXCEEDED": "max_attribute_depth",
    "GENERIC_DEPTH_EXCEEDED": "max_generic_depth",
    "GENERIC_ARGUMENTS_EXCEEDED": "max_generic_arguments",
    "CLARIFIER_VALUES_EXCEEDED": "max_clarifier_values",
    "DATATYPE_COMPONENTS_EXCEEDED": "max_datatype_components",
    "MAX_STRING_CODEPOINTS_EXCEEDED": "max_string_codepoints",
    "MAX_NUMERIC_LITERAL_CHARACTERS_EXCEEDED": "max_numeric_literal_characters",
    "MAX_STRUCTURED_COMMENT_CHARACTERS_EXCEEDED": "max_structured_comment_characters",
}

# The downstream compile fixtures identify their limit but omit token locations.
# Pin the literal start in the original UTF-8 source, including the prose marker.
_COMPILE_START = {
    "hp-limits-proseliteral-1": 2,
    "hp-limits-stringliteral-1": 2,
    "rev-limits-core-limits-018-string-codepoints-one-over": 4,
}


def _observation(lane, case, operation, result):
    fixture = deepcopy(case["input"])
    if case["operation"] == "aeos-gate":
        # Independent mode verification ends before schema evaluation.
        fixture["check_claim"] = True
    return "core", {
        "id": f"{operation}-{lane}-{case['id']}",
        "operation": operation,
        "input": fixture,
        "expected": {"ok": True, "errors": [], "warnings": [], "result": result},
    }


def _decision(lane, case):
    expected = case["expected"]
    if case["operation"] == "inspect-frames":
        result = {"frames": [f["parse_ok"] for f in expected["result"]["frames"]]}
    else:
        # A completed negative decision is a successful observation. An
        # adapter error or incomplete operation can never satisfy it.
        result = {"valid": expected["ok"]}
    return _observation(lane, case, "validate-decision", result)


def _boundaries(inputs):
    for lane, case in inputs:
        errors = case["expected"]["errors"]
        if not errors:
            continue
        failure = errors[0]
        code = failure["code"]
        if lane == "limits" and code == "max_string_codepoints":
            limit = code
            at = _COMPILE_START[case["id"]]
        elif code.endswith("_EXCEEDED"):
            limit = _LIMITS[code]
            at = None if limit == "max_input_bytes" else failure["span"][0]
        else:
            continue
        yield _observation(lane, case, "validate-boundary",
                           {"valid": False, "limit": limit, "at": at})


def selections(rows):
    """Return the four scoped selections in source order within each lane."""
    aes = [("aes", case) for case in rows["aes"]]
    inputs = [("core", case) for case in rows["core"]]
    inputs.extend((lane, case) for lane, case in aes
                  if case["operation"] in ("project-document", "project-body"))
    inputs.extend(("limits", case) for case in rows["limits"])
    boundaries = list(_boundaries(inputs))
    return {
        "core/validation": [_decision(*item) for item in inputs] + boundaries,
        "core/complete": inputs + boundaries,
        "inspect/complete": [("inspect", case) for case in rows["inspect"]],
        "aes/complete": aes,
    }
