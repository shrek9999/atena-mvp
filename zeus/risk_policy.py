"""Fail-closed policy for actions declared to ZEUS.

The current coordinator executes specialist analysis only. This policy is an
explicit guard for any task that declares an external action, before an
action-capable adapter is introduced.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import re


AUTONOMOUS_READ_ONLY = "autonomous_read_only"
AUTONOMOUS_NONPROD_REVERSIBLE = "autonomous_nonprod_reversible"
HUMAN_APPROVAL_REQUIRED = "human_approval_required"
PROHIBITED = "prohibited_without_separate_authorization"

_ALLOWED_OPERATIONS = {"read", "write", "deploy", "delete", "credential", "billing", "permission"}
_ALLOWED_ENVIRONMENTS = {"read_only", "development", "staging", "production"}
_PROHIBITED_OPERATIONS = {"delete", "credential", "billing", "permission"}


@dataclass(frozen=True)
class RiskDecision:
    risk_class: str
    requires_approval: bool
    allowed: bool
    reason: str


def classify_action(action: dict[str, Any] | None) -> RiskDecision:
    """Classify a structured action descriptor; malformed/unknown input denies.

    An omitted/empty action means a bounded advisory task with no external
    side effect. It does not authorize a specialist to perform external writes.
    """
    if action is None or action == {}:
        return RiskDecision(
            AUTONOMOUS_READ_ONLY, False, True,
            "advisory task; no external action declared",
        )
    if not isinstance(action, dict):
        return RiskDecision(PROHIBITED, True, False, "action descriptor must be an object")
    if set(action) - {"operation", "environment", "reversible", "resource", "diff_sha256"}:
        return RiskDecision(PROHIBITED, True, False, "unknown action descriptor field")

    operation = action.get("operation")
    environment = action.get("environment")
    reversible = action.get("reversible", False)
    if (
        not isinstance(operation, str)
        or not isinstance(environment, str)
        or operation not in _ALLOWED_OPERATIONS
        or environment not in _ALLOWED_ENVIRONMENTS
    ):
        return RiskDecision(PROHIBITED, True, False, "unknown operation or environment")
    if not isinstance(reversible, bool):
        return RiskDecision(PROHIBITED, True, False, "reversible must be boolean")

    if operation in {"write", "deploy"}:
        resource = action.get("resource")
        diff_sha256 = action.get("diff_sha256")
        if not isinstance(resource, str) or not resource.strip() or len(resource) > 300:
            return RiskDecision(PROHIBITED, True, False, "write/deploy requires a concrete resource")
        if not isinstance(diff_sha256, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", diff_sha256):
            return RiskDecision(PROHIBITED, True, False, "write/deploy requires a SHA-256 change fingerprint")

    if operation == "read":
        return RiskDecision(
            AUTONOMOUS_READ_ONLY, False, True,
            "read-only operation",
        )
    if operation in _PROHIBITED_OPERATIONS:
        return RiskDecision(
            PROHIBITED, True, False,
            "operation requires a separate authorization path not implemented by ZEUS",
        )
    if environment == "production":
        return RiskDecision(
            HUMAN_APPROVAL_REQUIRED, True, True,
            "production changes require explicit human approval",
        )
    if operation == "write" and environment in {"development", "staging"} and reversible:
        return RiskDecision(
            AUTONOMOUS_NONPROD_REVERSIBLE, False, True,
            "reversible non-production change",
        )
    return RiskDecision(
        HUMAN_APPROVAL_REQUIRED, True, True,
        "action is not covered by the autonomous allowlist",
    )
