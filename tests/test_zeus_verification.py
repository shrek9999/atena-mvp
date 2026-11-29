import pytest

from zeus.verification import verify_acceptance_criteria


def test_exact_value_criterion_is_verified():
    result = verify_acceptance_criteria(
        ['result.status == "completed"', "result.score type number"],
        {"status": "completed", "score": 0.95},
    )
    assert result.status == "verified"
    assert result.checked == 2
    assert result.passed == 2


def test_missing_required_value_fails_verification():
    result = verify_acceptance_criteria(
        ["result.decision exists"],
        {"action": "maintain"},
    )
    assert result.status == "failed"
    assert result.failed == 1


def test_natural_language_criterion_is_not_guessed():
    result = verify_acceptance_criteria(
        ["The recommendation must be appropriate and safe."],
        {"recommendation": "maintain"},
    )
    assert result.status == "needs_review"
    assert result.needs_review == 1


def test_mixed_assertions_fail_if_any_assertion_fails():
    result = verify_acceptance_criteria(
        ['result.status == "completed"', "result.source_documents exists"],
        {"status": "completed"},
    )
    assert result.status == "failed"
    assert result.passed == 1
    assert result.failed == 1


def test_no_criteria_is_explicitly_not_requested():
    result = verify_acceptance_criteria([], {"ok": True})
    assert result.status == "not_requested"
    assert result.checked == 0


def test_invalid_expected_json_requires_review():
    result = verify_acceptance_criteria(
        ["result.status == completed"],
        {"status": "completed"},
    )
    assert result.status == "needs_review"
