"""Deterministic, separate acceptance-criteria evaluator for ZEUS.

Supported criteria are deliberately narrow and machine-checkable:
  result.path exists
  result.path non_empty
  result.path == <JSON literal>
  result.path type <string|number|boolean|object|array>

Free-form natural-language criteria are never guessed; they require review.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


_PATH = re.compile(r"^result\.([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*)\s+(exists|non_empty)$")
_EQUAL = re.compile(r"^result\.([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*)\s*==\s*(.+)$")
_TYPE = re.compile(r"^result\.([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*)\s+type\s+(string|number|boolean|object|array)$")


@dataclass(frozen=True)
class CriterionResult:
    criterion: str
    status: str
    reason: str


@dataclass(frozen=True)
class VerificationResult:
    status: str
    checked: int
    passed: int
    failed: int
    needs_review: int
    criteria: tuple[CriterionResult, ...]


def _lookup(result: dict[str, Any], path: str) -> tuple[bool, Any]:
    current: Any = result
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False, None
        current = current[part]
    return True, current


def verify_acceptance_criteria(
    criteria: tuple[str, ...] | list[str],
    result: dict[str, Any],
) -> VerificationResult:
    """Evaluate only explicit assertions; never infer success from prose."""
    if not criteria:
        return VerificationResult("not_requested", 0, 0, 0, 0, ())
    if not isinstance(result, dict):
        return VerificationResult("failed", 0, 0, 1, 0, ())

    outcomes: list[CriterionResult] = []
    for criterion in criteria:
        if not isinstance(criterion, str):
            outcomes.append(CriterionResult(str(criterion), "needs_review", "criterion must be text"))
            continue
        item = criterion.strip()
        match = _PATH.fullmatch(item)
        if match:
            path, operator = match.groups()
            found, value = _lookup(result, path)
            if operator == "exists":
                passed = found
            else:
                passed = found and value not in (None, "", [], {})
            outcomes.append(CriterionResult(item, "passed" if passed else "failed",
                                            "path exists/non-empty check"))
            continue

        match = _EQUAL.fullmatch(item)
        if match:
            path, expected_raw = match.groups()
            try:
                expected = json.loads(expected_raw)
            except json.JSONDecodeError:
                outcomes.append(CriterionResult(item, "needs_review", "expected value must be valid JSON"))
                continue
            found, actual = _lookup(result, path)
            passed = found and type(actual) is type(expected) and actual == expected
            outcomes.append(CriterionResult(item, "passed" if passed else "failed",
                                            "exact JSON value comparison"))
            continue

        match = _TYPE.fullmatch(item)
        if match:
            path, expected_type = match.groups()
            found, actual = _lookup(result, path)
            type_matches = {
                "string": lambda v: isinstance(v, str),
                "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
                "boolean": lambda v: isinstance(v, bool),
                "object": lambda v: isinstance(v, dict),
                "array": lambda v: isinstance(v, list),
            }[expected_type]
            passed = found and type_matches(actual)
            outcomes.append(CriterionResult(item, "passed" if passed else "failed",
                                            "JSON type check"))
            continue

        outcomes.append(CriterionResult(
            item, "needs_review",
            "unsupported or natural-language criterion; human review required",
        ))

    passed = sum(item.status == "passed" for item in outcomes)
    failed = sum(item.status == "failed" for item in outcomes)
    review = sum(item.status == "needs_review" for item in outcomes)
    if failed:
        status = "failed"
    elif review:
        status = "needs_review"
    else:
        status = "verified"
    return VerificationResult(status, len(outcomes), passed, failed, review, tuple(outcomes))
