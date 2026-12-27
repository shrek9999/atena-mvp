"""Acceptance matrix for the owner-approved ATENA Master Methodology v2.1.

F1-F5 are product acceptance profiles, not generic training prescriptions.
F5 remains a conservative test assumption until its exact exercise selection is
explicitly finalized by the owner.
"""
import pytest

from coach_routes import CAPACITY_CONTROL_CRITERIA
from training.movement_coaching import PATTERN_DEFINITIONS, build_movement_decision
from training.program import ProgramSafetyBlock, ProgramValidationError, generate_program


FULL_GYM = [
    "bodyweight", "barbell", "rack", "dumbbell", "bench", "pull_up_bar",
    "kettlebell", "two_implements", "resistance_band", "anchor_point",
    "box", "sled", "rower", "air_bike", "household_support",
]


PROFILES = {
    "F1": {
        "goal": "functional",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 30,
        "equipment": ["bodyweight", "dumbbell", "two_implements", "household_support"],
    },
    "F2": {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 3,
        "session_minutes": 45,
        "equipment": ["bodyweight", "dumbbell", "kettlebell", "two_implements", "bench", "household_support"],
    },
    "F3": {
        "goal": "functional",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 30,
        "equipment": ["bodyweight"],
    },
    "F4": {
        "goal": "strength_hypertrophy",
        "experience": "advanced",
        "sessions_per_week": 4,
        "session_minutes": 60,
        "equipment": FULL_GYM,
        "include_accessories": False,
    },
    "F5": {
        "goal": "functional",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 30,
        "equipment": [
            "bodyweight", "dumbbell", "resistance_band", "anchor_point",
            "step", "box", "household_support",
        ],
    },
}


def _ready_decisions(equipment):
    decisions = {}
    for pattern, criteria in CAPACITY_CONTROL_CRITERIA.items():
        record = build_movement_decision(
            pattern,
            "READY",
            equipment=equipment,
            user_report={
                "status": "movement_controlled",
                "movement_control": {
                    "confirmed_by_user": True,
                    "repeatable": True,
                    "criteria": {key: True for key in criteria},
                },
            },
            decision_reason="Synthetic acceptance fixture: repeatable control confirmed.",
        )
        record["training_phase"] = "capacity_development"
        decisions[pattern] = record
    return decisions


def _f5_regressed_decisions(equipment):
    decisions = _ready_decisions(equipment)
    for pattern, exercise_id in {
        "squat": "supported_squat",
        "lunge": "supported_split_squat",
    }.items():
        decisions[pattern] = build_movement_decision(
            pattern,
            "REGRESS",
            equipment=equipment,
            selected_exercise_id=exercise_id,
            user_report={"status": "needs_support"},
            decision_reason="The supported variation is controlled; full-range work is not yet ready.",
        )
    hinge_method = PATTERN_DEFINITIONS["hinge"]["learning_methods"][0]["id"]
    decisions["hinge"] = build_movement_decision(
        "hinge",
        "LEARN",
        equipment=equipment,
        selected_learning_method=hinge_method,
        user_report={"status": "needs_support"},
        decision_reason="Learn the hinge before loaded hinge work or swings.",
    )
    return decisions


def _all_exercises(plan):
    return [exercise for session in plan["sessions"] for exercise in session["exercises"]]


def _assert_session_contract(plan, profile):
    assert len(plan["sessions"]) == profile["sessions_per_week"]
    quality_gate = plan["quality_gate"]
    assert quality_gate["status"] == "pass_with_warnings"
    assert quality_gate["can_display"] is True
    assert quality_gate["complete"] is False
    assert quality_gate["summary_sl"]
    assert quality_gate["summary_en"]
    assert isinstance(quality_gate["issues_sl"], list)
    assert isinstance(quality_gate["issues_en"], list)
    assert quality_gate["blocking_checks"] == []
    assert any(
        item["id"] == "duplication_conflicts" and item["status"] != "blocked"
        for item in quality_gate["checks"]
    )
    assert next(
        item for item in quality_gate["checks"] if item["id"] == "volume_intensity"
    )["status"] in {"pass", "warning"}
    for session in plan["sessions"]:
        assert session["estimated_minutes"] <= profile["session_minutes"]
        assert len(session["warm_up"]["phases"]) == 3
        assert session["warm_up"]["duration_minutes"] == session["warm_up_minutes"]
        assert session["warm_up"]["maximum_new_patterns"] == 2
        assert session["warm_up"]["learning_and_preparation_sets_count_as_work_sets"] is False
        ids = [item["exercise_id"] for item in session["exercises"]]
        assert len(ids) == len(set(ids)), ids
        for item in session["exercises"]:
            prescription = item["prescription"]
            if item.get("training_role") == "main" and item.get("program_component") == "resistance":
                assert prescription.get("rpe_target") is not None or prescription.get("rpe_target_range"), item
            if item.get("program_component") == "metcon":
                assert prescription.get("rpe_target_range") == "7–8", item


def test_f1_beginner_dumbbells_two_short_functional_sessions_split_strength_and_metcon():
    profile = PROFILES["F1"]
    plan = generate_program(profile, movement_decisions=_ready_decisions(profile["equipment"]))
    _assert_session_contract(plan, profile)

    strength, metcon = plan["sessions"]
    assert any(item.get("program_component") == "resistance" for item in strength["exercises"])
    assert not any(item.get("program_component") == "metcon" for item in strength["exercises"])
    assert any(item.get("program_component") == "metcon" for item in metcon["exercises"])
    assert any(item["pattern"] == "horizontal_pull" for item in strength["exercises"])


def test_f2_intermediate_strength_mass_three_days_keeps_resistance_and_pull_volume():
    profile = PROFILES["F2"]
    plan = generate_program(profile, movement_decisions=_ready_decisions(profile["equipment"]))
    _assert_session_contract(plan, profile)

    pulls = [
        item for item in _all_exercises(plan)
        if item["pattern"] == "horizontal_pull" and item.get("program_component") == "resistance"
    ]
    assert len(pulls) >= 2
    assert all(item.get("training_role") == "main" for item in pulls)
    assert plan["weekly_summary"]["weekly_volume_audit"]["between_session_recovery"]


def test_f3_bodyweight_functional_keeps_strength_then_scaled_metcon_and_discloses_pull_limit():
    profile = PROFILES["F3"]
    plan = generate_program(profile, movement_decisions=_ready_decisions(profile["equipment"]))
    _assert_session_contract(plan, profile)

    strength, metcon = plan["sessions"]
    assert any(item.get("program_component") == "resistance" for item in strength["exercises"])
    assert not any(item.get("program_component") == "metcon" for item in strength["exercises"])
    assert any(item.get("program_component") == "metcon" for item in metcon["exercises"])
    assert "horizontal_pull" in plan["weekly_summary"]["unfilled_patterns"]
    assert any("horizontalnega potega" in note for note in plan["limitations"])


def test_f4_advanced_full_gym_four_day_program_has_volume_and_recovery_audit():
    profile = PROFILES["F4"]
    plan = generate_program(profile, movement_decisions=_ready_decisions(profile["equipment"]))
    _assert_session_contract(plan, profile)

    audit = plan["weekly_summary"]["weekly_volume_audit"]
    assert audit["resistance_work_sets"] > 0
    assert audit["push_pull"]["total_push_sets"] > 0
    assert audit["push_pull"]["total_pull_sets"] > 0
    assert len(audit["per_session"]) == 4
    assert len(audit["between_session_recovery"]) == 3


def test_f5_movement_limited_functional_metcon_never_uses_unready_dependencies():
    profile = PROFILES["F5"]
    plan = generate_program(
        profile,
        movement_decisions=_f5_regressed_decisions(profile["equipment"]),
    )
    _assert_session_contract(plan, profile)

    strength, metcon = plan["sessions"]
    assert any(item.get("program_component") == "resistance" for item in strength["exercises"])
    assert not any(item.get("program_component") == "metcon" for item in strength["exercises"])
    metcon_items = [item for item in metcon["exercises"] if item.get("program_component") == "metcon"]
    assert len(metcon_items) >= 2, "F5 must retain at least two safe scaled MetCon options."
    assert all(item.get("regressions") for item in metcon_items)
    assert "kettlebell_swing" not in {item["exercise_id"] for item in metcon_items}


def test_f3_slovenian_metcon_fails_closed_until_reviewed_bodyweight_options_expand():
    profile = PROFILES["F3"]
    try:
        plan = generate_program(
            profile,
            movement_decisions=_ready_decisions(profile["equipment"]),
            language="sl",
        )
    except (ProgramValidationError, ProgramSafetyBlock):
        return

    # The generator may return a limited draft, but it must not select unreviewed
    # Slovenian records or repeat a single option to fabricate a MetCon block.
    assert plan["quality_gate"]["status"] == "pass_with_warnings"
    assert plan["quality_gate"]["can_display"] is True
    metcon_items = [
        item for item in _all_exercises(plan)
        if item.get("program_component") == "metcon"
    ]
    metcon_ids = [item["exercise_id"] for item in metcon_items]
    assert not {"farmer_carry", "dead_bug"}.intersection(metcon_ids)
    assert len(metcon_ids) == len(set(metcon_ids))
    assert plan["quality_gate"]["warnings"]
