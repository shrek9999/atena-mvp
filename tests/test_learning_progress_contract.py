"""Contract tests for the current six-pattern guided-learning progress API.

These tests exercise the current validator directly. They intentionally do not
reuse the retired route contract that lived on the decision-engine main branch.
"""
from coach_routes import LEARNING_CONTROL_CRITERIA, _validate_learning_progress_patterns


def _complete_patterns():
    return {
        pattern: {
            "status": "completed",
            "criteria": {criterion: True for criterion in criteria},
        }
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }


def test_all_six_patterns_and_every_internal_criterion_are_required():
    normalized, invalid = _validate_learning_progress_patterns(
        _complete_patterns(), allow_partial=False
    )
    assert invalid == []
    assert set(normalized) == set(LEARNING_CONTROL_CRITERIA)
    assert all(item["status"] == "completed" for item in normalized.values())
    assert all(all(item["criteria"].values()) for item in normalized.values())


def test_in_progress_pattern_can_be_saved_without_unlocking_a_full_programme():
    patterns = {
        "squat": {
            "status": "in_progress",
            "criteria": {
                key: (index != 0)
                for index, key in enumerate(sorted(LEARNING_CONTROL_CRITERIA["squat"]))
            },
        }
    }
    normalized, invalid = _validate_learning_progress_patterns(
        patterns, allow_in_progress=True, allow_partial=True
    )
    assert invalid == []
    assert set(normalized) == {"squat"}
    assert normalized["squat"]["status"] == "in_progress"
    assert not all(normalized["squat"]["criteria"].values())


def test_missing_patterns_are_rejected_when_a_complete_programme_is_requested():
    normalized, invalid = _validate_learning_progress_patterns(
        {"squat": {"criteria": {key: True for key in LEARNING_CONTROL_CRITERIA["squat"]}}},
        allow_partial=False,
    )
    assert normalized is None
    assert set(invalid) == set(LEARNING_CONTROL_CRITERIA) - {"squat"}


def test_unknown_pattern_is_rejected():
    normalized, invalid = _validate_learning_progress_patterns(
        {"jumping": {"status": "in_progress", "criteria": {}}},
        allow_in_progress=True,
        allow_partial=True,
    )
    assert normalized is None
    assert invalid == ["jumping"]


def test_completed_pattern_with_one_unchecked_criterion_is_rejected():
    patterns = _complete_patterns()
    patterns["hinge"]["criteria"][next(iter(LEARNING_CONTROL_CRITERIA["hinge"]))] = False
    normalized, invalid = _validate_learning_progress_patterns(
        patterns, allow_partial=False
    )
    assert normalized is None
    assert "hinge" in invalid


def test_temporary_exclusion_is_valid_progress_but_never_completion():
    patterns = _complete_patterns()
    patterns["lunge"] = {"status": "excluded", "exclusion_reason": "deferred"}
    normalized, invalid = _validate_learning_progress_patterns(
        patterns, allow_partial=False
    )
    assert invalid == []
    assert normalized["lunge"] == {
        "status": "excluded",
        "exclusion_reason": "deferred",
    }
    assert normalized["lunge"]["status"] != "completed"


def test_invalid_or_incomplete_criterion_sets_are_rejected():
    patterns = _complete_patterns()
    first_criterion = next(iter(LEARNING_CONTROL_CRITERIA["horizontal_pull"]))
    del patterns["horizontal_pull"]["criteria"][first_criterion]
    normalized, invalid = _validate_learning_progress_patterns(
        patterns, allow_partial=False
    )
    assert normalized is None
    assert "horizontal_pull" in invalid


def test_vertical_press_learning_progress_uses_the_shared_tolerated_rom_criterion():
    expected = {
        "tempo",
        "press_path",
        "scapular_control",
        "trunk_control",
        "bilateral_control",
        "tolerated_rom",
    }
    assert LEARNING_CONTROL_CRITERIA["vertical_push"] == expected

    valid = {
        "vertical_push": {
            "status": "completed",
            "criteria": {criterion: True for criterion in expected},
        }
    }
    normalized, invalid = _validate_learning_progress_patterns(
        valid, allow_in_progress=True, allow_partial=True
    )
    assert invalid == []
    assert set(normalized["vertical_push"]["criteria"]) == expected

    legacy = {
        "vertical_push": {
            "status": "completed",
            "criteria": {
                **{criterion: True for criterion in expected if criterion != "tolerated_rom"},
                "tolerated_load_rom": True,
            },
        }
    }
    normalized, invalid = _validate_learning_progress_patterns(
        legacy, allow_in_progress=True, allow_partial=True
    )
    assert normalized is None
    assert invalid == ["vertical_push"]
