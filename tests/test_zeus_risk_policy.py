import pytest

from zeus.coordinator import Coordinator, TaskRequest, TaskStatus
from zeus.risk_policy import (
    AUTONOMOUS_NONPROD_REVERSIBLE,
    AUTONOMOUS_READ_ONLY,
    HUMAN_APPROVAL_REQUIRED,
    PROHIBITED,
    classify_action,
)


def test_advisory_task_is_read_only_by_default():
    decision = classify_action({})
    assert decision.risk_class == AUTONOMOUS_READ_ONLY
    assert decision.allowed is True
    assert decision.requires_approval is False


def test_reversible_nonproduction_write_is_autonomous():
    decision = classify_action({
        "operation": "write",
        "environment": "staging",
        "reversible": True,
    })
    assert decision.risk_class == AUTONOMOUS_NONPROD_REVERSIBLE
    assert decision.allowed is True
    assert decision.requires_approval is False


def test_production_write_requires_approval_even_if_client_does_not_request_it():
    calls = []
    coordinator = Coordinator(
        adapters={"ATENA": lambda task: calls.append(task.task_id) or {"ok": True}}
    )
    task = coordinator.submit(TaskRequest(
        objective="Prepare a production change",
        domain="fitness",
        action={"operation": "write", "environment": "production", "reversible": True},
        requires_approval=False,
        task_id="production-write",
    ))
    assert task.status is TaskStatus.BLOCKED
    assert task.error_code == "approval_required"
    assert task.risk_class == HUMAN_APPROVAL_REQUIRED
    assert calls == []


def test_explicit_approval_allows_queued_production_action_to_dispatch():
    calls = []
    coordinator = Coordinator(
        adapters={"ATENA": lambda task: calls.append(task.task_id) or {"ok": True}}
    )
    queued = coordinator.enqueue(TaskRequest(
        objective="Prepare a production change",
        domain="fitness",
        action={"operation": "write", "environment": "production", "reversible": True},
        task_id="approved-production-write",
    ))
    approved = coordinator.approve(queued.task_id)
    assert approved.status is TaskStatus.QUEUED
    completed = coordinator.run(queued.task_id)
    assert completed.status is TaskStatus.COMPLETED
    assert calls == ["approved-production-write"]


@pytest.mark.parametrize("operation", ["delete", "credential", "billing", "permission"])
def test_sensitive_operations_are_prohibited_even_with_approval_flag(operation):
    with pytest.raises(ValueError, match="action is prohibited"):
        TaskRequest(
            objective="Attempt a restricted action",
            domain="markets",
            action={
                "operation": operation,
                "environment": "production",
                "reversible": False,
            },
            requires_approval=True,
        ).validate()


def test_unknown_action_fields_fail_closed():
    decision = classify_action({
        "operation": "write",
        "environment": "staging",
        "reversible": True,
        "skip_approval": True,
    })
    assert decision.risk_class == PROHIBITED
    assert decision.allowed is False


def test_read_only_operation_does_not_require_approval():
    decision = classify_action({
        "operation": "read",
        "environment": "production",
        "reversible": False,
    })
    assert decision.risk_class == AUTONOMOUS_READ_ONLY
    assert decision.allowed is True
    assert decision.requires_approval is False
