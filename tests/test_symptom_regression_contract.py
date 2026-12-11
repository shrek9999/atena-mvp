"""Safety contract tests for symptom-triggered movement regression retests."""

import pytest

from training.movement_assessment import SYMPTOM_REGRESSION_VARIANTS
from training.movement_coaching import (
    MovementCoachingError,
    build_movement_decision,
    validate_symptom_regression_report,
)
from training.program import ProgramValidationError, generate_program


PROFILE = {
    "goal": "functional",
    "experience": "beginner",
    "equipment": ["bodyweight", "household_support"],
    "sessions_per_week": 2,
    "session_minutes": 45,
}


def _report(
    *, status="tolerated", variation="supported_squat", pain=1,
    worsened=False, acute_warning_signs=None, support_method=None,
):
    return {
        "status": "symptoms_reported",
        "regression_test": {
            "status": status,
            "variation_id": variation,
            "pain_during": pain,
            "worsened": worsened,
            "tempo": "slow_controlled",
            "load_adjustment": "bodyweight_or_assisted",
            "range_adjustment": "within_tolerance",
            "symptom_context": {
                "familiarity": "familiar_stable",
                "movement_quality_changed": False,
                "next_day_response": "same_or_better",
            },
            "acute_warning_signs": acute_warning_signs or [],
            "support_method": (
                support_method or "stable_support" if variation == "supported_squat"
                else support_method
            ),
        },
    }


@pytest.mark.parametrize("pain", [0, 1, 2, 3, 4])
def test_minor_discomfort_up_to_four_is_tolerated_when_modified_and_not_worsened(pain):
    validate_symptom_regression_report(
        _report(pain=pain), "REGRESS", "supported_squat",
        SYMPTOM_REGRESSION_VARIANTS["squat"],
    )


@pytest.mark.parametrize("context", [
    {"familiarity": "new_or_worsening", "movement_quality_changed": False, "next_day_response": "same_or_better"},
    {"familiarity": "familiar_stable", "movement_quality_changed": True, "next_day_response": "same_or_better"},
    {"familiarity": "familiar_stable", "movement_quality_changed": False, "next_day_response": "worse"},
])
def test_regression_requires_familiar_stable_symptoms_and_no_adverse_response(context):
    report = _report()
    report["regression_test"]["symptom_context"] = context
    with pytest.raises(MovementCoachingError):
        validate_symptom_regression_report(
            report, "REGRESS", "supported_squat",
            SYMPTOM_REGRESSION_VARIANTS["squat"],
        )


@pytest.mark.parametrize(
    "report,decision,exercise,allowed",
    [
        (_report(pain=5), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(worsened=True), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(variation="chair_sit_to_stand"), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        ({"status": "symptoms_reported"}, "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(variation="unknown_exercise"), "REGRESS", "unknown_exercise", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(variation="supported_squat"), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["lunge"]),
        (_report(pain=True), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(acute_warning_signs=["new_swelling"]), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(acute_warning_signs=["muscle_spasm"]), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
        (_report(worsened=True, pain=2), "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"]),
    ],
)
def test_invalid_or_mismatched_retest_is_rejected(report, decision, exercise, allowed):
    with pytest.raises(MovementCoachingError):
        validate_symptom_regression_report(report, decision, exercise, allowed)


def test_acute_warning_signs_on_user_report_keep_pattern_unassessable():
    validate_symptom_regression_report(
        {"status": "symptoms_reported", "acute_warning_signs": ["new_swelling"]},
        "UNASSESSABLE", None, SYMPTOM_REGRESSION_VARIANTS["squat"],
    )


def test_supported_squat_with_band_requires_a_confirmed_anchor():
    report = _report(support_method="band")
    report["regression_test"]["anchor_point_confirmed"] = True
    validate_symptom_regression_report(
        report, "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"],
    )
    report["regression_test"].pop("anchor_point_confirmed")
    with pytest.raises(MovementCoachingError):
        validate_symptom_regression_report(
            report, "REGRESS", "supported_squat", SYMPTOM_REGRESSION_VARIANTS["squat"],
        )


def test_symptom_without_successful_retest_remains_unassessable():
    validate_symptom_regression_report(
        {"status": "symptoms_reported"}, "UNASSESSABLE", None,
        SYMPTOM_REGRESSION_VARIANTS["squat"],
    )


def test_failed_retest_is_recorded_but_cannot_select_an_exercise():
    validate_symptom_regression_report(
        _report(status="not_tolerated", pain=5), "UNASSESSABLE", None,
        SYMPTOM_REGRESSION_VARIANTS["squat"],
    )


def test_user_can_stop_a_retest_even_when_pain_is_below_four():
    validate_symptom_regression_report(
        _report(status="not_tolerated", pain=3),
        "UNASSESSABLE", None, SYMPTOM_REGRESSION_VARIANTS["squat"],
    )


def test_acute_warning_signs_are_not_tolerated_even_with_low_pain():
    validate_symptom_regression_report(
        _report(status="not_tolerated", pain=1, acute_warning_signs=["new_swelling"]),
        "UNASSESSABLE", None, SYMPTOM_REGRESSION_VARIANTS["squat"],
    )


def test_unassessable_symptom_cannot_smuggle_in_a_selected_exercise():
    with pytest.raises(MovementCoachingError):
        validate_symptom_regression_report(
            {"status": "symptoms_reported"}, "UNASSESSABLE", "supported_squat",
            SYMPTOM_REGRESSION_VARIANTS["squat"],
        )


def test_regression_decision_without_exact_selected_exercise_is_rejected_by_generator():
    decision = build_movement_decision(
        "squat", "REGRESS",
        user_report=_report(),
        decision_reason="Synthetic safety contract test",
    )
    with pytest.raises(ProgramValidationError):
        generate_program(PROFILE, movement_decisions={"squat": decision})


def test_generator_uses_only_the_exact_retested_regression():
    decision = build_movement_decision(
        "squat", "REGRESS",
        user_report=_report(),
        selected_exercise_id="supported_squat",
        decision_reason="Synthetic safety contract test",
    )
    plan = generate_program(PROFILE, movement_decisions={"squat": decision})
    squats = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "squat"
    ]
    assert squats
    assert {exercise["exercise_id"] for exercise in squats} == {"supported_squat"}
    assert all(exercise["prescription"]["sets"] <= 2 for exercise in squats)
    assert all(exercise["prescription"]["tempo"] == "4–1–2–0" for exercise in squats)
    assert all(exercise["prescription"]["rir"] >= 4 for exercise in squats)
    assert all("manjšo obremenitvijo" in exercise["movement_adaptation_note"] for exercise in squats)


def test_support_method_must_match_confirmed_profile_equipment():
    decision = build_movement_decision(
        "squat", "REGRESS",
        user_report=_report(support_method="trx"),
        selected_exercise_id="supported_squat",
        decision_reason="Synthetic support equipment test",
    )
    with pytest.raises(ProgramValidationError):
        generate_program(PROFILE, movement_decisions={"squat": decision})


def test_symptomatic_pattern_is_omitted_after_failed_retest():
    decision = build_movement_decision(
        "squat", "UNASSESSABLE",
        user_report=_report(status="not_tolerated", pain=5),
        decision_reason="Synthetic failed retest",
    )
    lunge = build_movement_decision(
        "lunge", "LEARN",
        equipment=["household_support", "bodyweight"],
        selected_learning_method="supported_split_squat",
        selected_exercise_id="supported_split_squat",
        decision_reason="The lunge pattern is explicitly selected as the unaffected comparison.",
    )
    plan = generate_program(PROFILE, movement_decisions={"squat": decision, "lunge": lunge})
    squats = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "squat"
    ]
    assert not squats
    assert any(
        exercise["pattern"] == "lunge"
        for session in plan["sessions"]
        for exercise in session["exercises"]
    )


def test_overhead_arm_raise_symptoms_do_not_trigger_a_loaded_regression():
    from training.movement_assessment import SYMPTOM_REGRESSION_VARIANTS
    assert SYMPTOM_REGRESSION_VARIANTS["vertical_push"] == ()


@pytest.mark.parametrize("variation,support", [("band_row", "band"), ("trx_row", "trx")])
def test_band_and_trx_rows_are_not_symptom_regressions_of_bent_over_row(variation, support):
    assert SYMPTOM_REGRESSION_VARIANTS["horizontal_pull"] == ()
    with pytest.raises(MovementCoachingError):
        validate_symptom_regression_report(
            _report(variation=variation, support_method=support),
            "REGRESS", variation, SYMPTOM_REGRESSION_VARIANTS["horizontal_pull"],
        )
