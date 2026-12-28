"""Broad scenario checks for catalogue-backed programme quality.

These tests intentionally use only the deterministic local generator; no API key,
network request, paid model, or production endpoint is involved.
"""
from itertools import product
import json

import pytest

from training.catalogue import get_exercise, get_exercises, has_reviewed_guidance, load_catalogue
from training.movement_assessment import MOVEMENT_TASKS
from training.movement_coaching import build_movement_decision
from training.program import (
    ProgramSafetyBlock, ProgramValidationError, _build_functional_skill_audit,
    _build_program_quality_gate, _exercise_equipment_is_available, _prescription,
    generate_program,
)


def _ready_movement_decisions(equipment, horizontal_pull_exercise_id=None):
    control_criteria = {
        "squat": {"tempo", "balance", "knee_hip_foot_control", "lumbopelvic_control", "tolerated_rom"},
        "hinge": {"tempo", "hip_hinge_coordination", "spine_control", "balance", "tolerated_rom"},
        "horizontal_push": {"tempo", "shoulder_elbow_wrist_control", "trunk_control", "stable_support", "tolerated_rom"},
        "horizontal_pull": {"tempo", "scapular_arm_control", "trunk_control", "stable_base", "tolerated_rom"},
        "vertical_push": {"tempo", "overhead_control", "trunk_control", "balance", "tolerated_rom"},
        "lunge": {"tempo", "balance", "pelvis_hip_knee_foot_control", "trunk_control", "tolerated_rom"},
    }
    decisions = {}
    for pattern, criteria in control_criteria.items():
        user_report = {
            "status": "movement_controlled",
            "movement_control": {
                "confirmed_by_user": True,
                "repeatable": True,
                "criteria": {criterion: True for criterion in criteria},
            },
        }
        decision = build_movement_decision(
            pattern,
            "READY",
            equipment=equipment,
            selected_exercise_id=(
                horizontal_pull_exercise_id if pattern == "horizontal_pull" else None
            ),
            user_report=user_report,
            decision_reason="The user confirms repeatable control of all pattern-specific criteria.",
        )
        decision["training_phase"] = "capacity_development"
        decisions[pattern] = decision
    return decisions


def _complete_equipment_set():
    equipment = {"bodyweight"}
    for exercise in load_catalogue():
        equipment.update(exercise["equipment"])
        equipment.update(exercise.get("equipment_any", []))
        equipment.update(exercise.get("required_setup", []))
    return sorted(equipment)


def test_mixed_glute_bridge_requires_a_matching_external_implement_when_available():
    bridge = get_exercise("glute_bridge")
    assert bridge is not None

    # A bodyweight-only profile may use the bilateral bridge.
    assert _exercise_equipment_is_available(bridge, set())
    # The dumbbell implementation is available when the user owns a dumbbell.
    assert _exercise_equipment_is_available(bridge, {"dumbbell"})
    # A band-only profile retains the existing bodyweight option; the catalogue
    # does not claim that a band is a supported external load for this exercise.
    assert _exercise_equipment_is_available(bridge, {"resistance_band"})
    # A kettlebell is not a dumbbell: do not silently select the unloaded option
    # as a hip-extension work set in a kettlebell-only strength programme.
    assert not _exercise_equipment_is_available(bridge, {"kettlebell"})
    assert _exercise_equipment_is_available(bridge, {"kettlebell", "dumbbell"})

    # Push-ups remain legitimate main work even when the profile owns a kettlebell.
    push_up = get_exercise("push_up")
    assert push_up is not None
    assert _exercise_equipment_is_available(push_up, {"kettlebell"})


@pytest.mark.parametrize(
    "goal,experience",
    list(product(
        ["hypertrophy", "strength", "general_fitness", "functional", "power", "endurance", "mobility"],
        ["beginner", "intermediate", "advanced"],
    )),
)
def test_program_quality_across_goal_and_experience_matrix(goal, experience):
    profile = {
        "goal": goal,
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 90,
        "equipment": _complete_equipment_set(),
    }
    if experience == "advanced":
        profile["include_accessories"] = True

    plan = generate_program(profile)
    assert len(plan["sessions"]) == 2
    assert plan["program_version"]
    assert plan["methodology"]["exercise_source"] == "verified_catalogue_only"

    for session in plan["sessions"]:
        assert 3 <= len(session["exercises"])
        assert session["estimated_minutes"] <= profile["session_minutes"]
        for exercise in session["exercises"]:
            source = get_exercise(exercise["exercise_id"])
            assert source is not None, exercise["exercise_id"]
            assert exercise["loading_mode"] == source["loading_mode"], exercise["exercise_id"]
            assert set(source["equipment"]).issubset(set(profile["equipment"]) | {"bodyweight"})
            assert set(exercise["equipment"]).issubset(set(profile["equipment"]) | {"bodyweight"})
            assert exercise["prescription"]["tempo"]
            assert exercise["prescription"]["tempo_description"]
            assert isinstance(exercise["range_of_motion"], str)
            if source["single_joint"] and goal == "hypertrophy":
                assert experience == "advanced"
                assert profile.get("include_accessories") is True
            if experience == "beginner" and goal in {"hypertrophy", "strength", "general_fitness", "functional"}:
                if (
                    exercise.get("program_component") not in {"metcon", "aerobic_intervals", "aerobic_base"}
                    and exercise["pattern"] not in {"trunk_stability", "anti_rotation", "balance", "coordination", "conditioning", "locomotion", "mobility", "mobility_stretch"}
                ):
                    assert exercise["prescription"]["rir"] >= 3
                    if exercise["pattern"] in {"jump", "hinge_power"}:
                        assert exercise["prescription"]["reps"] == "3–5"
                    else:
                        assert exercise["prescription"]["reps"] in {"8–10", "8–12", "10–15", "12–15"}


@pytest.mark.parametrize("session_minutes", [30, 45, 60, 90])
def test_hypertrophy_program_respects_flexible_session_time_envelope(session_minutes):
    profile = {
        "goal": "hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": session_minutes,
        "equipment": _complete_equipment_set(),
    }
    plan = generate_program(profile)
    assert len(plan["sessions"]) == 2
    for session in plan["sessions"]:
        assert session["estimated_minutes"] <= session_minutes
        assert len(session["exercises"]) >= 3
        if session_minutes < 60:
            assert session["volume_adjustments"] or session["estimated_minutes"] <= session_minutes


def test_trunk_stability_is_only_added_after_specific_control_feedback():
    profile = {
        "goal": "hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": _complete_equipment_set(),
    }
    baseline = generate_program(profile)
    targeted = generate_program(profile, feedback={"movement_control": "bracing"})
    baseline_patterns = {
        exercise["pattern"]
        for session in baseline["sessions"]
        for exercise in session["exercises"]
    }
    targeted_patterns = {
        exercise["pattern"]
        for session in targeted["sessions"]
        for exercise in session["exercises"]
    }
    assert not baseline_patterns.intersection({"trunk_stability", "anti_rotation"})
    assert "trunk_stability" in targeted_patterns
    assert targeted["sessions"][0]["exercises"][0]["pattern"] == "trunk_stability"


def test_discomfort_feedback_blocks_automatic_programme_adaptation():
    profile = {
        "goal": "hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": _complete_equipment_set(),
    }
    with pytest.raises(ProgramSafetyBlock):
        generate_program(profile, feedback={"discomfort": "yes", "difficulty": "hard"})



def test_vertical_pull_never_offers_horizontal_row_as_equivalent_alternative():
    catalogue = load_catalogue()
    vertical_pull = [item for item in catalogue if item["pattern"] == "vertical_pull"]

    assert vertical_pull
    for exercise in vertical_pull:
        alternatives = " ".join(exercise["alternatives"]).casefold()
        assert "veslanje" not in alternatives
        assert "row" not in alternatives

    pull_up = get_exercise("pull_up")
    assert pull_up is not None
    assert pull_up["pattern"] == "vertical_pull"
    assert pull_up["alternatives"] == []


@pytest.mark.parametrize("goal", ["strength", "hypertrophy", "fat_loss", "general_fitness", "functional"])
def test_generic_household_support_never_implies_a_safe_table_row_anchor(goal):
    profile = {
        "goal": goal,
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": ["bodyweight", "chair", "wall", "household_support", "towel"],
    }
    plan = generate_program(profile)

    for session in plan["sessions"]:
        for exercise in session["exercises"]:
            assert exercise["exercise_id"] != "inverted_row_table"
            references = exercise.get("regressions", []) + exercise.get("alternatives", [])
            assert "Veslanje pod stabilno mizo" not in references


def test_catalogue_does_not_recommend_table_rows_as_a_regression_for_other_rows():
    catalogue = {item["id"]: item for item in load_catalogue()}
    for exercise_id in ["trx_row", "ring_row", "barbell_bent_over_row"]:
        assert "inverted_row_table" not in catalogue[exercise_id]["regressions"]



def test_beginner_dynamic_strength_work_uses_confirmed_311_tempo():
    squat = get_exercise("air_squat")
    beginner = _prescription("strength_hypertrophy", "beginner", "squat", squat, 60)
    regular = _prescription("strength_hypertrophy", "intermediate", "squat", squat, 60)
    strength = _prescription("strength", "intermediate", "squat", squat, 60)
    advanced_hypertrophy = _prescription("hypertrophy", "advanced", "squat", squat, 60)

    assert beginner["tempo"] == "2–1–1–0"
    assert beginner["tempo_seconds_per_rep"] == 4
    assert regular["tempo"] == "2–1–1–0"
    assert regular["tempo_seconds_per_rep"] == 4
    assert strength["tempo"] == "2–1–1–0"
    assert strength["tempo_seconds_per_rep"] == 4
    assert advanced_hypertrophy["tempo"] == "2–1–1–0"


def test_heel_elevated_squat_is_not_selected_from_equipment_availability_alone():
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": ["bodyweight", "weight_plate", "heel_wedge"],
    })
    selected_ids = {
        item["exercise_id"]
        for session in plan["sessions"]
        for item in session["exercises"]
    }
    assert "heel_elevated_squat" not in selected_ids


def test_bodyweight_hinge_has_no_wall_based_regression():
    hinge = get_exercise("bodyweight_hip_hinge")
    assert hinge is not None
    assert hinge["regressions"]
    assert any("palico ali metlo" in item.lower() for item in hinge["regressions"])
    assert all("steni" not in item.lower() and "wall" not in item.lower() for item in hinge["regressions"])


def test_legacy_movement_assessment_labels_match_approved_tasks():
    assert MOVEMENT_TASKS["squat"] == "prosti počep z lastno težo"
    assert MOVEMENT_TASKS["hinge"] == "predklon s palico ali metlo"
    assert MOVEMENT_TASKS["push"] == "skleca na stabilni povišani opori"
    assert MOVEMENT_TASKS["pull"] == "veslanje v predklonu s palico ali metlo"


def test_weekly_volume_audit_reports_primary_secondary_and_pattern_balance():
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": _complete_equipment_set(),
    })
    audit = plan["weekly_summary"]["weekly_volume_audit"]

    assert audit["primary_muscle_sets"]
    assert audit["secondary_muscle_sets"]
    assert audit["estimated_muscle_exposure"]
    assert audit["secondary_set_weight"] == 0.5
    assert audit["push_pull"]["total_push_sets"] > 0
    assert audit["push_pull"]["total_pull_sets"] > 0
    assert audit["knee_hip_dominance"]["knee_dominant_sets"] > 0
    assert audit["knee_hip_dominance"]["hip_dominant_sets"] > 0
    assert all(
        "secondary_muscles" in item
        for session in plan["sessions"]
        for item in session["exercises"]
    )



@pytest.mark.parametrize("sessions_per_week", [2, 3, 4])
@pytest.mark.parametrize("goal", ["strength_hypertrophy", "functional", "fat_loss"])
def test_weekly_volume_audit_reconciles_session_and_weekly_totals(goal, sessions_per_week):
    from collections import Counter

    plan = generate_program({
        "goal": goal,
        "experience": "intermediate",
        "sessions_per_week": sessions_per_week,
        "session_minutes": 60,
        "equipment": _complete_equipment_set(),
    })
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    per_session = audit["per_session"]
    assert len(per_session) == sessions_per_week

    primary = Counter()
    secondary = Counter()
    resistance_primary = Counter()
    resistance_secondary = Counter()
    all_work_primary = Counter()
    all_work_secondary = Counter()
    patterns = Counter()
    resistance_sets = conditioning_sets = aerobic_blocks = power_sets = 0
    aerobic_seconds = conditioning_seconds = 0
    for session, session_audit in zip(plan["sessions"], per_session):
        assert session_audit["session"] == session["session"]
        assert session_audit["total_work_sets"] == session["work_sets"]
        assert session_audit["total_work_sets"] > 0
        primary.update(session_audit["primary_muscle_sets"])
        secondary.update(session_audit["secondary_muscle_sets"])
        resistance_primary.update(session_audit["resistance_primary_muscle_sets"])
        resistance_secondary.update(session_audit["resistance_secondary_muscle_sets"])
        all_work_primary.update(session_audit["all_work_primary_muscle_sets"])
        all_work_secondary.update(session_audit["all_work_secondary_muscle_sets"])
        patterns.update(session_audit["pattern_work_sets"])
        resistance_sets += session_audit["resistance_work_sets"]
        conditioning_sets += session_audit["conditioning_interval_sets"]
        aerobic_blocks += session_audit["aerobic_work_blocks"]
        aerobic_seconds += session_audit["aerobic_work_seconds"]
        conditioning_seconds += session_audit["conditioning_work_seconds"]
        power_sets += session_audit["power_work_sets"]
        assert session_audit["push_pull"]["total_push_sets"] >= 0
        assert session_audit["push_pull"]["total_pull_sets"] >= 0
        assert session_audit["knee_hip_dominance"]["knee_dominant_sets"] >= 0
        assert session_audit["knee_hip_dominance"]["hip_dominant_sets"] >= 0

    assert dict(primary) == audit["primary_muscle_sets"]
    assert dict(secondary) == audit["secondary_muscle_sets"]
    assert dict(patterns) == plan["weekly_summary"]["pattern_work_sets"]
    assert resistance_sets == audit["resistance_work_sets"]
    assert conditioning_sets == audit["conditioning_interval_sets"]
    assert aerobic_blocks == audit["aerobic_work_blocks"]
    assert aerobic_seconds == audit["aerobic_work_seconds"]
    assert conditioning_seconds == audit["conditioning_work_seconds"]
    assert power_sets == audit["power_work_sets"]
    assert dict(resistance_primary) == audit["resistance_primary_muscle_sets"]
    assert dict(resistance_secondary) == audit["resistance_secondary_muscle_sets"]
    assert dict(all_work_primary) == audit["all_work_primary_muscle_sets"]
    assert dict(all_work_secondary) == audit["all_work_secondary_muscle_sets"]


@pytest.mark.parametrize("sessions_per_week", [2, 3, 4])
def test_advanced_strength_specialist_keeps_weekly_push_pull_and_knee_hip_volume_balanced(sessions_per_week):
    plan = generate_program({
        "goal": "strength",
        "experience": "advanced",
        "sessions_per_week": sessions_per_week,
        "session_minutes": 90,
        "equipment": _complete_equipment_set(),
    })
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    push = audit["push_pull"]["total_push_sets"]
    pull = audit["push_pull"]["total_pull_sets"]
    assert 0.8 <= push / pull <= 1.25
    main_lifts = [
        item for session in plan["sessions"] for item in session["exercises"]
        if item["training_role"] == "main"
        and (item["pattern"] in {"squat", "hinge"} or item["exercise_id"] in {
            "barbell_bench_press", "overhead_press", "barbell_overhead_press"
        })
    ]
    assert main_lifts
    assert all(
        item["prescription"]["sets"] == 5
        and item["prescription"]["reps"] == "5"
        and item["prescription"]["rest_seconds"] == (
            240 if item["pattern"] in {"squat", "hinge"} else 180
        )
        for item in main_lifts
    )
    knee = audit["knee_hip_dominance"]["knee_dominant_sets"]
    hip = audit["knee_hip_dominance"]["hip_dominant_sets"]
    assert abs(knee - hip) <= 1


@pytest.mark.parametrize("goal", ["strength_hypertrophy", "functional", "endurance", "fat_loss"])
@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
@pytest.mark.parametrize("sessions_per_week", [2, 3, 4])
def test_phase3_volume_audit_covers_all_core_goals_levels_and_frequencies(
    goal, experience, sessions_per_week
):
    plan = generate_program({
        "goal": goal,
        "experience": experience,
        "sessions_per_week": sessions_per_week,
        "session_minutes": 90,
        "equipment": _complete_equipment_set(),
    })
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    assert len(plan["sessions"]) == sessions_per_week
    assert len(audit["per_session"]) == sessions_per_week
    assert audit["resistance_work_sets"] >= 0
    assert audit["conditioning_interval_sets"] >= 0
    assert audit["aerobic_work_blocks"] >= 0
    assert all(session["total_work_sets"] == plan_session["work_sets"]
               for session, plan_session in zip(audit["per_session"], plan["sessions"]))
    assert all(plan_session["estimated_minutes"] <= 90 for plan_session in plan["sessions"])


@pytest.mark.parametrize(
    "goal,expected_resistance,expected_conditioning,expected_aerobic",
    [
        ("strength_hypertrophy", [24, 36, 48], [0, 0, 0], [0, 0, 0]),
        ("functional", [24, 36, 48], [12, 18, 24], [0, 0, 0]),
        ("fat_loss", [24, 24, 24], [0, 0, 0], [2, 1, 2]),
    ],
)
def test_weekly_resistance_and_conditioning_volume_scales_by_training_frequency(
    goal, expected_resistance, expected_conditioning, expected_aerobic
):
    for index, sessions_per_week in enumerate((2, 3, 4)):
        plan = generate_program({
            "goal": goal,
            "experience": "intermediate",
            "sessions_per_week": sessions_per_week,
            "session_minutes": 90,
            "equipment": _complete_equipment_set(),
        })
        audit = plan["weekly_summary"]["weekly_volume_audit"]
        assert audit["resistance_work_sets"] == expected_resistance[index]
        assert audit["conditioning_interval_sets"] == expected_conditioning[index]
        assert audit["aerobic_work_blocks"] == expected_aerobic[index]
        expected_aerobic_seconds = (
            2400 if goal == "fat_loss" and sessions_per_week == 2
            else expected_aerobic[index] * (600 if goal == "functional" else 4500 if goal == "fat_loss" else 0)
        )
        assert audit["aerobic_work_seconds"] == expected_aerobic_seconds
        assert audit["push_pull"]["total_push_sets"] == audit["push_pull"]["total_pull_sets"]
        assert audit["knee_hip_dominance"]["knee_dominant_sets"] == audit["knee_hip_dominance"]["hip_dominant_sets"]
        if goal == "functional":
            aerobic_items = [
                item for session in plan["sessions"] for item in session["exercises"]
                if item["pattern"] == "locomotion"
            ]
            assert all(item["prescription"]["sets"] == 1 for item in aerobic_items)
            assert all(item["prescription"]["work_seconds"] == 600 for item in aerobic_items)
            assert all(item["prescription"]["tempo"] == "ritmično" for item in aerobic_items)


def test_automatic_progression_graph_only_moves_forward_and_has_no_cycles():
    catalogue = load_catalogue()
    by_id = {item["id"]: item for item in catalogue}
    rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
    for exercise in catalogue:
        for target_id in exercise.get("progression_ids", []):
            target = by_id[target_id]
            assert target["pattern"] == exercise["pattern"]
            assert rank[target["level"]] >= rank[exercise["level"]]

    state = {}
    def visit(exercise_id):
        assert state.get(exercise_id) != 1, f"Progression cycle at {exercise_id}"
        if state.get(exercise_id) == 2:
            return
        state[exercise_id] = 1
        for target_id in by_id[exercise_id].get("progression_ids", []):
            visit(target_id)
        state[exercise_id] = 2

    for exercise_id in by_id:
        visit(exercise_id)

    assert "heel_elevated_squat" not in by_id["air_squat"].get("progression_ids", [])
    assert by_id["single_leg_rdl"].get("progression_ids", []) == []


def test_available_heel_wedge_does_not_make_heel_elevated_squat_an_automatic_progression():
    from training.exercise_progression import apply_exercise_progression

    program = {"sessions": [{"exercises": [{
        "exercise_id": "air_squat",
        "name": "Počep z lastno težo",
        "pattern": "squat",
        "equipment": ["bodyweight"],
        "prescription": {"sets": 3, "reps": "12–20", "tempo": "3–1–1–0", "rir": 3},
    }]}]}
    result = apply_exercise_progression(
        program,
        [{
            "exercise_id": "air_squat",
            "pattern": "squat",
            "decision": "progress_variation",
            "reason": "Dve kakovostni izpostavitvi.",
            "recent_load_kg": None,
        }],
        profile={"goal": "hypertrophy", "experience": "beginner", "equipment": ["bodyweight", "heel_wedge"]},
        capacity_ready_patterns={"squat"},
    )
    exercise_result = result["sessions"][0]["exercises"][0]
    assert exercise_result["exercise_id"] != "heel_elevated_squat"



def test_heel_elevation_requires_the_explicit_reason_not_only_the_equipment():
    from training.movement_coaching import build_movement_decision

    decision = build_movement_decision(
        "squat",
        "REGRESS",
        equipment=["weight_plate", "stable_heel_support"],
        selected_exercise_id="heel_elevated_squat",
        user_report={"status": "needs_support"},
        decision_reason="Preverjanje brez navedbe razloga za podlaganje pet.",
    )
    with pytest.raises(ProgramValidationError, match="Podpora pod petami"):
        generate_program({
            "goal": "strength",
            "experience": "beginner",
            "sessions_per_week": 2,
            "session_minutes": 60,
            "equipment": ["bodyweight", "weight_plate", "stable_heel_support"],
        }, movement_decisions={"squat": decision})



def test_general_strength_and_hypertrophy_use_three_sets_and_rep_first_range():
    squat = get_exercise("air_squat")
    expected_ranges = {"strength": "8–12", "hypertrophy": "8–12", "strength_hypertrophy": "8–12"}
    for goal, expected_reps in expected_ranges.items():
        prescription = _prescription(goal, "beginner", "squat", squat)
        assert prescription["sets"] == 3
        assert prescription["reps"] == expected_reps
        assert prescription["tempo"] == "2–1–1–0"


def test_muscular_endurance_uses_simple_one_zero_one_tempo():
    lunge = get_exercise("split_squat")
    prescription = _prescription("endurance", "intermediate", "lunge", lunge)
    assert prescription["reps"] == "12–20"
    assert prescription["tempo"] == "1–0–1–0"


def test_explosive_movements_have_no_numeric_tempo():
    jump = get_exercise("box_jump")
    prescription = _prescription("power", "intermediate", "jump", jump)
    assert prescription["tempo"] == "kontrolirano"
    assert prescription["tempo_seconds_per_rep"] == 0


def test_advanced_strength_specialist_keeps_the_approved_five_by_five():
    squat = get_exercise("back_squat")
    prescription = _prescription("strength", "advanced", "squat", squat)
    assert prescription["sets"] == 5
    assert prescription["reps"] == "5"
    assert prescription["rest_seconds"] == 240
    assert prescription["tempo"] == "2–1–1–0"



@pytest.mark.parametrize("sessions_per_week", [2, 3, 4])
def test_strength_hypertrophy_weekly_distribution_balances_movement_families(sessions_per_week):
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": sessions_per_week,
        "session_minutes": 90,
        "equipment": _complete_equipment_set(),
    })
    exercises = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
    ]
    patterns = [exercise["pattern"] for exercise in exercises]
    knee_dominant = patterns.count("squat") + patterns.count("lunge")
    hip_dominant = patterns.count("hinge") + patterns.count("hip_extension")
    pushing = patterns.count("horizontal_push") + patterns.count("vertical_push")
    pulling = patterns.count("horizontal_pull") + patterns.count("vertical_pull")

    assert knee_dominant == hip_dominant
    assert pushing == pulling
    assert min(knee_dominant, pushing) >= sessions_per_week
    assert all(
        any(item["pattern"] in {"squat", "lunge", "hinge", "hip_extension"} for item in session["exercises"])
        and any(item["pattern"] in {"horizontal_push", "vertical_push"} for item in session["exercises"])
        and any(item["pattern"] in {"horizontal_pull", "vertical_pull"} for item in session["exercises"])
        for session in plan["sessions"]
    )


@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
def test_bilateral_kettlebell_row_requires_explicit_hinge_readiness_for_every_experience_level(experience):
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": ["bodyweight", "kettlebell", "two_implements"],
        "include_accessories": False,
    })
    patterns = {
        exercise["pattern"]
        for session in plan["sessions"]
        for exercise in session["exercises"]
    }
    assert "horizontal_pull" not in patterns
    assert not any(
        exercise["exercise_id"] in {"one_arm_row", "kettlebell_one_arm_row"}
        for session in plan["sessions"]
        for exercise in session["exercises"]
    )


@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
def test_explicit_bilateral_kettlebell_row_selection_is_rejected_without_hinge_ready(experience):
    equipment = ["bodyweight", "kettlebell", "two_implements"]
    row_decision = build_movement_decision(
        "horizontal_pull",
        "READY",
        equipment=equipment,
        selected_exercise_id="dumbbell_bent_over_row",
        user_report={"status": "comfortable"},
        decision_reason="Explicit row selection without a confirmed hinge READY decision.",
    )
    with pytest.raises(ProgramValidationError, match="predklona.*READY"):
        generate_program({
            "goal": "strength_hypertrophy",
            "experience": experience,
            "sessions_per_week": 2,
            "session_minutes": 45,
            "equipment": equipment,
            "include_accessories": False,
        }, movement_decisions={"horizontal_pull": row_decision})


def test_functional_training_includes_mobility_and_simple_metcon_every_session():
    plan = generate_program({
        "goal": "functional",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 90,
        "equipment": _complete_equipment_set(),
    })
    for session in plan["sessions"]:
        patterns = {item["pattern"] for item in session["exercises"]}
        assert session.get("mobility_block", {}).get("exercises")
        assert any(item.get("program_component") == "metcon" for item in session["exercises"])


def test_slovenian_functional_balance_and_coordination_options_stay_excluded_until_reviewed():
    candidates = get_exercises(
        goal="functional",
        patterns=["balance", "coordination"],
        include_learning=True,
        include_internal=True,
        language="sl",
    )
    assert candidates == []


def test_functional_skill_audit_discloses_missing_balance_coordination_and_power():
    audit = _build_functional_skill_audit([
        {
            "session": 1,
            "mobility_block": {
                "exercises": [
                    {"exercise_id": "single_leg_balance_reach", "pattern": "balance"}
                ]
            },
            "exercises": [],
        },
        {
            "session": 2,
            "mobility_block": {"exercises": []},
            "exercises": [
                {
                    "exercise_id": "kettlebell_swing",
                    "pattern": "hinge_power",
                    "training_role": "power",
                    "program_component": "power",
                }
            ],
        },
    ])

    assert audit["status"] == "limited"
    assert audit["balance"] == {"status": "included", "sessions": [1]}
    assert audit["coordination"] == {"status": "not_included", "sessions": []}
    assert audit["explosive_power"]["status"] == "not_prescribed"
    assert audit["explosive_power"]["reason"] == (
        "separate_power_and_landing_readiness_assessment_not_available"
    )
    assert audit["power_is_separate_from_metcon"] is True
    assert audit["unverified_power_exercise_ids"] == ["kettlebell_swing"]
    assert any("koordinacijo" in warning for warning in audit["warnings_sl"])
    assert any("brez ločene potrditve pripravljenosti" in warning for warning in audit["warnings_sl"])
    assert any("Eksplozivna moč" in warning for warning in audit["warnings_sl"])


def test_functional_skill_audit_counts_power_only_with_explicit_separate_readiness():
    audit = _build_functional_skill_audit([
        {
            "session": 1,
            "mobility_block": {
                "exercises": [{"exercise_id": "single_leg_balance_reach", "pattern": "balance"}]
            },
            "exercises": [],
        },
        {
            "session": 2,
            "mobility_block": {
                "exercises": [{"exercise_id": "controlled_lateral_step", "pattern": "coordination"}]
            },
            "exercises": [],
        },
        {
            "session": 3,
            "mobility_block": {"exercises": []},
            "exercises": [{
                "exercise_id": "approved_power_drill",
                "training_role": "power",
                "program_component": "power",
                "power_readiness": {
                    "status": "ready",
                    "source": "separate_power_and_landing_assessment",
                },
            }],
        },
    ])

    assert audit["status"] == "complete"
    assert audit["balance"]["sessions"] == [1]
    assert audit["coordination"]["sessions"] == [2]
    assert audit["explosive_power"] == {
        "status": "included",
        "sessions": [3],
        "reason": None,
    }
    assert audit["warnings_sl"] == []


def test_phase4_recovery_audit_exposes_session_profiles_and_adjacent_overlap():
    plan = generate_program({
        "goal": "strength",
        "experience": "intermediate",
        "equipment": ["bodyweight", "dumbbell", "bench", "resistance_band"],
        "sessions_per_week": 3,
        "session_minutes": 60,
    })
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    sessions = audit["per_session"]
    transitions = audit["between_session_recovery"]

    assert len(sessions) == 3
    assert len(transitions) == 2
    for session in sessions:
        profile = session["recovery_profile"]
        assert isinstance(profile["primary_muscles"], list)
        assert isinstance(profile["secondary_muscles"], list)
        assert isinstance(profile["high_fatigue_patterns"], list)
        assert profile["conditioning_interval_sets"] == session["conditioning_interval_sets"]
        assert profile["aerobic_work_blocks"] == session["aerobic_work_blocks"]
    for index, transition in enumerate(transitions, start=1):
        assert transition["previous_session"] == index
        assert transition["next_session"] == index + 1
        assert transition["overlap_level"] in {"low", "moderate", "high"}
        assert transition["shared_primary_muscles"] == sorted(set(
            sessions[index - 1]["recovery_profile"]["primary_muscles"]
        ) & set(sessions[index]["recovery_profile"]["primary_muscles"]))
        assert transition["calendar_gap_known"] is False
        assert transition["guidance"]


def _quality_gate_with_forced_recovery_overlap(overlap_level):
    profile = {
        "goal": "strength",
        "experience": "intermediate",
        "equipment": _complete_equipment_set(),
        "sessions_per_week": 2,
        "session_minutes": 60,
    }
    plan = generate_program(profile, language="sl")
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    assert audit["between_session_recovery"]
    for transition in audit["between_session_recovery"]:
        transition["overlap_level"] = overlap_level
    exercises = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
    ]
    return _build_program_quality_gate(
        profile,
        plan["sessions"],
        exercises,
        audit,
        set(),
        set(),
        [],
        "strength",
        "sl",
    )


@pytest.mark.parametrize(
    "overlap_level,expected_phrase",
    [
        ("moderate", "zmerno prekrivanje"),
        ("high", "veliko prekrivanje"),
    ],
)
def test_final_quality_gate_preserves_moderate_and_high_recovery_warnings(
    overlap_level, expected_phrase
):
    gate = _quality_gate_with_forced_recovery_overlap(overlap_level)
    recovery = next(item for item in gate["checks"] if item["id"] == "recovery")

    assert recovery["status"] == "warning"
    assert recovery["blocking"] is False
    assert expected_phrase in recovery["warning"].lower()
    assert recovery["warning"] in gate["issues_sl"]
    assert gate["can_display"] is True
    assert gate["complete"] is False


def test_final_quality_gate_does_not_warn_for_low_recovery_overlap():
    gate = _quality_gate_with_forced_recovery_overlap("low")
    recovery = next(item for item in gate["checks"] if item["id"] == "recovery")

    assert recovery["status"] == "pass"
    assert recovery.get("warning") is None
    assert "Regeneracija med treningi" not in gate["issues_sl"]


def test_final_quality_gate_blocks_an_invalid_recovery_overlap_level():
    gate = _quality_gate_with_forced_recovery_overlap("unknown")
    recovery = next(item for item in gate["checks"] if item["id"] == "recovery")

    assert recovery["status"] == "blocked"
    assert recovery["blocking"] is True
    assert "recovery" in gate["blocking_checks"]
    assert gate["can_display"] is False


def test_phase4_recovery_audit_does_not_invent_calendar_spacing():
    plan = generate_program({
        "goal": "functional",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "household_support"],
        "sessions_per_week": 4,
        "session_minutes": 45,
    })
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    assert len(audit["between_session_recovery"]) == 3
    assert all(
        item["calendar_gap_known"] is False
        for item in audit["between_session_recovery"]
    )
    assert all(
        item["previous_session"] + 1 == item["next_session"]
        for item in audit["between_session_recovery"]
    )


@pytest.mark.parametrize("language", ["en", "sl"])
@pytest.mark.parametrize(
    "profile_name,experience,equipment,expects_horizontal_pull",
    [
        ("bodyweight_beginner", "beginner", ["bodyweight"], False),
        ("bodyweight_regular_with_household_support", "intermediate",
         ["bodyweight", "chair", "household_support"], False),
        ("kettlebell_only_beginner", "beginner", ["bodyweight", "kettlebell"], False),
        ("kettlebell_only_regular", "intermediate", ["bodyweight", "kettlebell", "two_implements"], True),
    ],
)
def test_phase5_four_realistic_profiles_receive_two_distinct_equipment_safe_workouts(
    profile_name, experience, equipment, expects_horizontal_pull, language
):
    movement_decisions = None
    if expects_horizontal_pull:
        movement_decisions = _ready_movement_decisions(equipment)
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 30,
        "equipment": equipment,
        "include_accessories": False,
    }, movement_decisions=movement_decisions, language=language)

    assert plan["language"] == language
    assert len(plan["sessions"]) == 2, (profile_name, language)
    session_ids = []
    weekly_patterns = set()
    for session in plan["sessions"]:
        assert session["estimated_minutes"] <= 30, (profile_name, language, session["session"])
        assert len(session["exercises"]) >= 3, (profile_name, session["session"])
        ids = [item["exercise_id"] for item in session["exercises"]]
        assert len(ids) == len(set(ids)), (profile_name, session["session"], ids)
        session_ids.append(set(ids))
        for exercise in session["exercises"]:
            source = get_exercise(exercise["exercise_id"])
            assert source is not None, (profile_name, exercise["exercise_id"])
            available = set(equipment) | {"bodyweight"}
            assert set(source["equipment"]).issubset(available), (
                profile_name, exercise["exercise_id"], source["equipment"]
            )
            assert set(exercise["equipment"]).issubset(available), (
                profile_name, exercise["exercise_id"], exercise["equipment"]
            )
            assert exercise["review_status"] == "reviewed", (profile_name, language, exercise["exercise_id"])
            if language == "en":
                assert exercise["review_status_en"] == "reviewed"
                assert exercise["cues_en"] and exercise["warnings_en"], exercise["exercise_id"]
            else:
                assert exercise["review_status_sl"] == "reviewed"
                assert exercise["cues_sl"] and exercise["warnings_sl"], exercise["exercise_id"]
                assert exercise["exercise_id"] in PILOT_SLOVENIAN_EXERCISE_IDS
            prescription = exercise["prescription"]
            assert prescription.get("sets", 0) > 0
            assert prescription.get("reps") or prescription.get("work_seconds")
            assert prescription.get("tempo")
            assert prescription.get("tempo_description")
            assert prescription.get("rest_seconds", 0) >= 0
            weekly_patterns.add(exercise["pattern"])

    assert not any(
        exercise["exercise_id"] in {"one_arm_row", "kettlebell_one_arm_row"}
        for session in plan["sessions"]
        for exercise in session["exercises"]
    ), (profile_name, language, "one-arm row variants are never part of the ATENA pilot")

    if "kettlebell" in equipment:
        # The current catalogue has no verified kettlebell-specific hip-extension
        # implementation. Do not silently fill that strength slot with the
        # bodyweight glute bridge; omit the slot and add another confirmed,
        # externally loaded main pattern to keep the second session useful.
        assert "glute_bridge" not in set.union(*session_ids), (profile_name, session_ids)
        session_patterns = [
            {get_exercise(exercise_id)["pattern"] for exercise_id in ids}
            for ids in session_ids
        ]
        assert "squat" in session_patterns[1], (profile_name, session_patterns)

    # Two successive workouts must not be carbon copies. Some foundational
    # movements may repeat, but the exercise selection must meaningfully differ.
    assert session_ids[0] != session_ids[1], (profile_name, language, session_ids)
    assert session_ids[0] - session_ids[1] or session_ids[1] - session_ids[0]

    if expects_horizontal_pull:
        assert {"squat", "hinge", "horizontal_push", "horizontal_pull"}.issubset(
            weekly_patterns
        ), (profile_name, weekly_patterns)
    elif "kettlebell" in equipment:
        # Without an explicit hinge-readiness decision, do not infer that a
        # beginner can safely hold the bent-over position for loaded rowing.
        # Never backfill the horizontal-pull slot with a unilateral support row.
        assert {"squat", "hinge", "horizontal_push"}.issubset(
            weekly_patterns
        ), (profile_name, weekly_patterns)
        assert "horizontal_pull" not in weekly_patterns, (profile_name, weekly_patterns)
        assert not any(
            exercise["exercise_id"] in {"one_arm_row", "kettlebell_one_arm_row"}
            for session in plan["sessions"]
            for exercise in session["exercises"]
        ), (profile_name, "unilateral row must not fill main work")
    else:
        assert {"squat", "lunge", "horizontal_push", "hip_extension"}.issubset(
            weekly_patterns
        ), (profile_name, weekly_patterns)
        # No safe horizontal pulling implement is assumed from bodyweight,
        # a chair or generic household support alone.
        assert "horizontal_pull" not in weekly_patterns, (profile_name, weekly_patterns)



def test_short_beginner_dumbbell_trx_plan_uses_shared_inverted_row_in_both_sessions():
    equipment = [
        "bodyweight", "dumbbell", "two_implements",
        "suspension_trainer", "household_support",
    ]
    decisions = _ready_movement_decisions(
        equipment, horizontal_pull_exercise_id="trx_row"
    )
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 30,
        "equipment": equipment,
        "include_accessories": False,
    }, movement_decisions=decisions, language="sl")

    expected_patterns = [
        {"squat", "horizontal_push", "horizontal_pull"},
        {"hinge", "lunge", "horizontal_pull"},
    ]
    assert len(plan["sessions"]) == 2
    for session, expected in zip(plan["sessions"], expected_patterns):
        main_items = [
            item for item in session["exercises"]
            if item.get("program_component") == "resistance"
            and item.get("training_role") == "main"
        ]
        assert expected.issubset({item["pattern"] for item in main_items})
        assert any(item["exercise_id"] == "trx_row" for item in main_items)
        assert len({item["pattern"] for item in main_items}) >= 3
        assert sum(item["prescription"]["sets"] for item in main_items) >= 5
        assert 18 <= session["estimated_minutes"] <= 30
    assert plan["quality_gate"]["can_display"] is True
    assert get_exercise("trx_row")["demonstration_reference_id"] == "inverted_row"


PILOT_SLOVENIAN_EXERCISE_IDS = {
    "air_squat", "squat_goblet", "supported_squat",
    "supported_split_squat", "reverse_lunge",
    "bodyweight_hip_hinge", "romanian_deadlift",
    "push_up_incline", "push_up", "dumbbell_floor_press",
    "band_row", "dumbbell_bent_over_row", "trx_row", "barbell_bent_over_row",
    "band_overhead_press", "overhead_press", "plate_overhead_press", "pike_push_up",
    "glute_bridge", "pull_up",
}


def test_slovene_catalogue_exposes_only_explicitly_reviewed_pilot_exercises():
    available = get_exercises(
        include_accessories=True,
        include_learning=True,
        include_internal=True,
        language="sl",
    )
    available_ids = {item["id"] for item in available}
    assert available_ids == PILOT_SLOVENIAN_EXERCISE_IDS
    assert all(has_reviewed_guidance(item, "sl") for item in available)
    assert "front_squat" not in available_ids
    assert not ({"dead_bug", "farmer_carry"} & available_ids)
    assert "inverted_row_table" not in available_ids
    assert not ({"one_arm_row", "kettlebell_one_arm_row"} & available_ids)
