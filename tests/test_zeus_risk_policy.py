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
        "resource": "staging/fixture",
        "diff_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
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
        action={"operation": "write", "environment": "production", "reversible": True, "resource": "prod/service", "diff_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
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


def test_authenticated_api_enforces_server_side_production_approval():
    from zeus_service import create_app

    token = "z" * 48
    coordinator = Coordinator(adapters={"ATENA": lambda _task: {"ok": True}})
    client = create_app(coordinator=coordinator, api_token=token).test_client()
    headers = {"Authorization": "Bearer " + token}
    created = client.post("/v1/tasks", headers=headers, json={
        "task_id": "api-production-write",
        "objective": "Prepare a production write",
        "domain": "fitness",
        "action": {
            "operation": "write",
            "environment": "production",
            "reversible": True,
            "resource": "prod/service",
            "diff_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        },
        "requires_approval": False,
    })
    assert created.status_code == 201
    assert created.get_json()["task"]["risk_class"] == HUMAN_APPROVAL_REQUIRED

    blocked = client.post("/v1/tasks/api-production-write/run", headers=headers)
    assert blocked.status_code == 200
    assert blocked.get_json()["task"]["status"] == "blocked"
    assert blocked.get_json()["task"]["error_code"] == "approval_required"


def test_authenticated_api_rejects_prohibited_action_before_task_creation():
    from zeus_service import create_app

    token = "z" * 48
    client = create_app(coordinator=Coordinator(), api_token=token).test_client()
    response = client.post("/v1/tasks", headers={"Authorization": "Bearer " + token}, json={
        "objective": "Delete production data",
        "domain": "markets",
        "action": {
            "operation": "delete",
            "environment": "production",
            "reversible": False,
        },
    })
    assert response.status_code == 400
    assert response.get_json()["error"] == "invalid_task"


def test_malformed_action_values_fail_closed_without_server_error():
    decision = classify_action({
        "operation": ["write"],
        "environment": "production",
        "reversible": True,
    })
    assert decision.risk_class == PROHIBITED
    assert decision.allowed is False
