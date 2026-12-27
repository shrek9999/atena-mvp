"""Integration coverage for ATENA's three public training goals."""
from itertools import product

import pytest

from training.catalogue import get_exercise, load_catalogue
from training.program import ProgramValidationError, _prescription, generate_program


GOALS = ["strength_hypertrophy", "functional", "fat_loss"]
LEVELS = ["beginner", "intermediate", "advanced"]


def all_equipment():
    values = {"bodyweight"}
    for exercise in load_catalogue():
        values.update(exercise["equipment"])
        values.update(exercise.get("equipment_any", []))
    return sorted(values)


@pytest.mark.parametrize(("goal", "experience"), list(product(GOALS, LEVELS)))
def test_three_canonical_goals_generate_distinct_valid_programs(goal, experience):
    plan = generate_program({
        "goal": goal,
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    assert plan["goal"] == goal
    assert plan["goal_framework"]["id"] == goal
    assert len(plan["sessions"]) == 2
    for session in plan["sessions"]:
        assert session["estimated_minutes"] <= 60
        assert session["exercises"]


@pytest.mark.parametrize("experience", LEVELS)
def test_functional_goal_prioritizes_fundamental_patterns_without_generic_add_ons(experience):
    plan = generate_program({
        "goal": "functional",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    main_patterns = {
        item["pattern"] for item in exercises if item.get("program_component") != "metcon"
    }
    metcon = [item for item in exercises if item.get("program_component") == "metcon"]

    # Functional training keeps its foundational patterns and adds a distinct MetCon component.
    assert {"squat", "hinge", "horizontal_push", "horizontal_pull"}.issubset(main_patterns)
    assert {"lunge", "locomotion"} & main_patterns
    assert metcon
    assert all(item["exercise_category"] == "conditioning" for item in metcon)
    assert all(item["prescription"]["conditioning_format"] == "EMOM" for item in metcon)

    # Balance and coordination are short skill exposures in the preparation block,
    # not resistance work sets. Explosive power is not inferred from MetCon.
    assert not {"balance", "coordination"} & main_patterns
    skill_audit = plan["functional_skill_audit"]
    assert skill_audit["balance"]["status"] == "included"
    assert skill_audit["coordination"]["status"] == "included"
    assert skill_audit["explosive_power"]["status"] == "not_prescribed"
    assert skill_audit["metcon_power_exercise_ids"] == []
    assert skill_audit["power_is_separate_from_metcon"] is True
    assert skill_audit["complete"] is False
    assert plan["quality_gate"]["can_display"] is True
    assert plan["quality_gate"]["complete"] is False
    suitability = next(
        item for item in plan["quality_gate"]["checks"]
        if item["id"] == "movement_suitability"
    )
    assert suitability["status"] == "warning"
    assert "Explosive power is not prescribed" in suitability["warning"]
    assert all(
        item.get("training_role") != "power"
        for item in metcon
    )

    assert all(session.get("mobility_block", {}).get("exercises") for session in plan["sessions"])
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    # Both vertical push and pull are trained across the week; neither is inferred from camera assessment.
    assert {"vertical_push", "vertical_pull"}.issubset(main_patterns)


def test_three_day_functional_program_rotates_vertical_patterns_and_stays_within_six_exercises():
    plan = generate_program({
        "goal": "functional",
        "experience": "intermediate",
        "sessions_per_week": 3,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    patterns = {item["pattern"] for session in plan["sessions"] for item in session["exercises"]}
    # The three-day split rotates lower-body and upper-body emphases while
    # retaining a MetCon block in every functional session.
    assert {"vertical_push", "vertical_pull"}.issubset(patterns)
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    assert {"lunge", "hip_extension"}.issubset(patterns)
    assert all(
        any(item.get("program_component") == "metcon" for item in session["exercises"])
        for session in plan["sessions"]
    )


@pytest.mark.parametrize("experience", LEVELS)
@pytest.mark.parametrize(("session_minutes", "expected_z2_seconds"), [(30, 600), (45, 900), (60, 1200)])
def test_fat_loss_goal_preserves_strength_and_adds_z2_and_nutrition_framework(experience, session_minutes, expected_z2_seconds):
    plan = generate_program({
        "goal": "fat_loss",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": session_minutes,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    patterns = {item["pattern"] for session in plan["sessions"] for item in session["exercises"]}
    assert {"squat", "hinge", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull", "locomotion"}.issubset(patterns)
    assert not any(item.get("program_component") in {"metcon", "aerobic_intervals"} for session in plan["sessions"] for item in session["exercises"])
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    for session in plan["sessions"]:
        z2 = [item for item in session["exercises"] if item["pattern"] == "locomotion"]
        assert len(z2) == 1
        assert z2[0]["prescription"]["intensity_zone"] == "Z2"
        assert z2[0]["prescription"]["work_seconds"] == expected_z2_seconds
        assert session["estimated_minutes"] <= session_minutes
    audit = plan["weekly_summary"]["weekly_volume_audit"]
    assert audit["aerobic_work_blocks"] == 2
    assert audit["aerobic_work_seconds"] == expected_z2_seconds * 2
    assert audit["conditioning_interval_sets"] == 0
    assert "nutrition" in plan["goal_framework"]["pillars"]
    assert len(plan["nutrition_guidance"]) >= 4



@pytest.mark.parametrize("conditioning_mode", ["intervals", "easy_metcon"])
def test_fat_loss_conditioning_is_opt_in_and_respects_the_selected_mode(conditioning_mode):
    plan = generate_program({
        "goal": "fat_loss",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "fat_loss_conditioning": conditioning_mode,
    })
    exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    conditioning = [
        item for item in exercises
        if item.get("program_component") in {"metcon", "aerobic_intervals"}
    ]
    assert conditioning
    if conditioning_mode == "easy_metcon":
        assert all(item["program_component"] == "metcon" for item in conditioning)
        assert all(item["metcon_eligible"] is True for item in conditioning)
        assert all(item["prescription"]["conditioning_format"] == "EMOM" for item in conditioning)
        easy_metcon_ids = {"air_squat", "step_up_intervals", "walking_lunge", "farmer_carry", "mountain_climber", "jumping_jacks"}
        assert {item["exercise_id"] for item in conditioning} <= easy_metcon_ids
    else:
        assert all(item["program_component"] == "aerobic_intervals" for item in conditioning)
        assert all(item["endurance_type"] == "aerobic" for item in conditioning)
        assert all(item["prescription"]["conditioning_format"] == "INTERVALS" for item in conditioning)


def test_strength_and_muscle_mass_program_never_includes_metcon():
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
    })
    exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    assert not any(item.get("program_component") == "metcon" for item in exercises)


def test_strength_and_mass_goal_only_allows_specialization_for_advanced_users():
    for level in ["beginner", "intermediate"]:
        plan = generate_program({
            "goal": "strength_hypertrophy",
            "experience": level,
            "training_emphasis": "strength",
            "sessions_per_week": 2,
            "session_minutes": 60,
            "equipment": all_equipment(),
            "include_accessories": False,
        })
        assert plan["training_emphasis"] == "balanced"

    advanced = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "advanced",
        "training_emphasis": "strength",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    assert advanced["training_emphasis"] == "strength"



@pytest.mark.parametrize("exercise_id", [
    "back_squat", "front_squat", "deadlift", "romanian_deadlift",
    "barbell_bench_press", "overhead_press", "barbell_overhead_press",
])
def test_advanced_strength_main_lifts_use_five_by_five_and_fzs_rest(exercise_id):
    exercise = get_exercise(exercise_id)
    assert exercise is not None, exercise_id
    dose = _prescription("strength", "advanced", exercise["pattern"], exercise, 120)
    assert dose["sets"] == 5, exercise_id
    assert dose["reps"] == "5", exercise_id
    assert dose["rest_seconds"] == (240 if exercise["pattern"] in {"squat", "hinge"} else 180), exercise_id
    assert dose["rir"] == 2, exercise_id


def test_advanced_hypertrophy_uses_straight_set_dosing_without_strength_specialization():
    squat = get_exercise("back_squat")
    dose = _prescription("hypertrophy", "advanced", "squat", squat, 120)
    assert dose["sets"] == 3
    assert dose["reps"] == "6–10"
    assert dose["rest_seconds"] == 120



def test_non_advanced_strength_mass_uses_complementary_supersets_but_advanced_stays_straight_sets():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    }
    balanced = generate_program(profile)
    groups = []
    for session in balanced["sessions"]:
        by_group = {}
        for exercise in session["exercises"]:
            group = exercise.get("superset_group")
            if group:
                by_group.setdefault(group, []).append(exercise)
                assert exercise["superset_transition_seconds"] == 15
                assert exercise["superset_round_rest_seconds"] == 90
        for items in by_group.values():
            assert len(items) == 2
            assert [item["superset_order"] for item in items] == [1, 2]
            assert items[0]["prescription"]["sets"] == items[1]["prescription"]["sets"]
            patterns = {item["pattern"] for item in items}
            if patterns == {"hinge", "horizontal_push"}:
                assert any(
                    item["exercise_id"] in {"dumbbell_bench_press", "barbell_bench_press"}
                    for item in items
                )
            groups.append(patterns)
    assert groups
    assert any({"squat", "horizontal_pull"} == group for group in groups), groups
    assert any({"hinge", "horizontal_push"} == group for group in groups)

    advanced = generate_program({
        **profile,
        "experience": "advanced",
        "training_emphasis": "strength",
    })
    assert all(
        "superset_group" not in exercise
        for session in advanced["sessions"]
        for exercise in session["exercises"]
    )



@pytest.mark.parametrize("experience", LEVELS)
def test_functional_metcon_uses_curated_core_and_additional_exercises(experience):
    plan = generate_program({
        "goal": "functional",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    conditioning = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise.get("program_component") == "metcon"
    ]
    assert len(conditioning) == 4
    for session in plan["sessions"]:
        block = [
            item for item in session["exercises"]
            if item.get("program_component") == "metcon"
        ]
        assert len(block) == 2
        assert {item["metcon_priority"] for item in block} == {"core", "additional"}
        assert all(item["metcon_eligible"] is True for item in block)
        assert all(item["exercise_category"] == "conditioning" for item in block)
        assert all(item["prescription"]["conditioning_format"] == "EMOM" for item in block)
        assert session["conditioning_block"]["rotation"] == "alternate_exercises_each_minute"



def test_five_programming_directions_produce_two_distinct_consecutive_workouts():
    profiles = [
        {"goal": "strength_hypertrophy", "experience": "intermediate", "training_emphasis": "balanced"},
        {"goal": "strength_hypertrophy", "experience": "advanced", "training_emphasis": "strength"},
        {"goal": "strength_hypertrophy", "experience": "advanced", "training_emphasis": "hypertrophy"},
        {"goal": "functional", "experience": "intermediate"},
        {"goal": "fat_loss", "experience": "intermediate"},
    ]
    for item in profiles:
        plan = generate_program({
            **item,
            "sessions_per_week": 2,
            "session_minutes": 60,
            "equipment": all_equipment(),
        })
        assert len(plan["sessions"]) == 2, item
        first = [exercise["exercise_id"] for exercise in plan["sessions"][0]["exercises"]]
        second = [exercise["exercise_id"] for exercise in plan["sessions"][1]["exercises"]]
        assert first and second, item
        assert first != second, item



def test_advanced_hypertrophy_uses_three_straight_sets_for_every_main_lift_and_balanced_four_day_split():
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "advanced",
        "training_emphasis": "hypertrophy",
        "sessions_per_week": 4,
        "session_minutes": 75,
        "equipment": all_equipment(),
        "include_accessories": True,
    })
    assert len(plan["sessions"]) == 4
    for session in plan["sessions"]:
        for item in session["exercises"]:
            if item.get("training_role") == "main":
                assert item["prescription"]["sets"] == 3, item
                assert item["prescription"]["rest_seconds"] == 120, item
            assert "superset_group" not in item

    frequency = plan["weekly_summary"]["pattern_session_frequency"]
    # Upper-body movement patterns are each exposed twice. The lower-body
    # week alternates knee-dominant (squat + lunge) and hip-dominant
    # (hinge + hip extension) patterns, giving each chain two exposures.
    for pattern in ("horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull"):
        assert frequency.get(pattern, 0) == 2, (pattern, frequency)
    assert frequency.get("squat", 0) + frequency.get("lunge", 0) == 2
    assert frequency.get("hinge", 0) + frequency.get("hip_extension", 0) == 2

    balance = plan["weekly_summary"]["weekly_volume_audit"]["push_pull"]
    assert balance["total_push_sets"] == balance["total_pull_sets"]



@pytest.mark.parametrize("sessions_per_week", [3, 4])
def test_fat_loss_uses_two_strength_days_and_adds_aerobic_days(sessions_per_week):
    plan = generate_program({
        "goal": "fat_loss",
        "experience": "intermediate",
        "sessions_per_week": sessions_per_week,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    assert len(plan["sessions"]) == sessions_per_week
    for session in plan["sessions"][:2]:
        patterns = {item["pattern"] for item in session["exercises"]}
        assert {"squat", "hinge"}.issubset(patterns)
        assert not any(item.get("program_component") == "metcon" for item in session["exercises"])
    for session in plan["sessions"][2:]:
        patterns = {item["pattern"] for item in session["exercises"]}
        assert patterns == {"locomotion"}
        assert session["estimated_minutes"] <= 60


def test_general_strength_mass_weekly_split_balances_chains_and_push_pull_for_four_days():
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 4,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    frequency = plan["weekly_summary"]["pattern_session_frequency"]
    assert frequency.get("squat", 0) == 2
    assert frequency.get("hinge", 0) == 2
    assert frequency.get("lunge", 0) == 2
    assert frequency.get("hip_extension", 0) == 2
    for pattern in ("horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull"):
        assert frequency.get(pattern, 0) == 2
    balance = plan["weekly_summary"]["weekly_volume_audit"]["push_pull"]
    assert balance["total_push_sets"] == balance["total_pull_sets"]


def test_functional_four_day_split_limits_each_main_pattern_to_two_weekly_exposures():
    plan = generate_program({
        "goal": "functional",
        "experience": "intermediate",
        "sessions_per_week": 4,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    frequency = plan["weekly_summary"]["pattern_session_frequency"]
    for pattern in ("squat", "hinge", "lunge", "hip_extension", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull"):
        assert frequency.get(pattern, 0) == 2, (pattern, frequency)
    assert all(
        any(item.get("program_component") == "metcon" for item in session["exercises"])
        for session in plan["sessions"]
    )



def test_requested_metcon_additions_are_catalogued_as_additional_global_movements():
    from training.catalogue import load_catalogue

    catalogue = {item["id"]: item for item in load_catalogue()}
    requested_ids = {
        "farmer_carry",
        "mountain_climber",
        "shuttle_run",
        "squat_jump",
        "jumping_jacks",
    }
    assert requested_ids.issubset(catalogue)

    expected_roles = {
        "farmer_carry": "stability",
        "mountain_climber": "conditioning",
        "shuttle_run": "conditioning",
        "squat_jump": "power",
        "jumping_jacks": "conditioning",
    }
    for exercise_id, expected_role in expected_roles.items():
        exercise = catalogue[exercise_id]
        assert exercise["metcon_eligible"] is True
        assert exercise["metcon_priority"] == "additional"
        assert exercise["training_role"] == expected_role
        assert "functional_fitness" in exercise["training_purposes"]
        assert "cardiorespiratory_conditioning" in exercise["training_purposes"]

    # A loaded carry must never be treated as a no-equipment exercise.
    farmer_carry = catalogue["farmer_carry"]
    assert set(farmer_carry["equipment_any"]) == {"dumbbell", "kettlebell"}
    assert farmer_carry["equipment"] == []

    # Movement-readiness gates protect the more demanding variants.
    assert catalogue["mountain_climber"]["metcon_requires_patterns"] == ["horizontal_push"]
    assert catalogue["shuttle_run"]["metcon_requires_patterns"] == ["lunge"]
    assert catalogue["squat_jump"]["metcon_requires_patterns"] == ["squat"]
    assert catalogue["jumping_jacks"]["metcon_requires_patterns"] == ["squat"]
    assert any("step jacks" in item.lower() for item in catalogue["jumping_jacks"]["regressions_en"])
    assert catalogue["jumping_jacks"]["review_status_en"] == "reviewed"
    assert catalogue["jumping_jacks"]["review_status_sl"] == "needs_review"



@pytest.mark.parametrize("experience", LEVELS)
def test_functional_amrap_uses_a_shared_quality_first_time_cap(experience):
    from training.program import AMRAP_DOSES

    plan = generate_program({
        "goal": "functional",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": all_equipment(),
        "include_accessories": False,
        "metcon_format": "amrap",
    })

    assert plan["metcon_format"] == "amrap"
    for session in plan["sessions"]:
        block = session["conditioning_block"]
        assert block["format"] == "AMRAP"
        assert block["rounds"] is None
        assert block["time_cap_seconds"] in {300, 360, 480}
        assert block["rotation"] == "complete_quality_rounds"
        assert "quality" in block["note"].lower()
        assert block["time_cap_seconds"] <= 8 * 60

        metcon = [
            item for item in session["exercises"]
            if item.get("program_component") == "metcon"
        ]
        assert len(metcon) == 2
        for item in metcon:
            prescription = item["prescription"]
            assert item["exercise_id"] in AMRAP_DOSES
            assert prescription["conditioning_format"] == "AMRAP"
            assert prescription["sets"] == 1
            assert prescription["work_seconds"] is None
            assert prescription["rest_seconds"] is None
            assert prescription["amrap_time_cap_seconds"] == block["time_cap_seconds"]
            assert prescription["reps"]
            assert "quality" in prescription["effort_target"].lower()
            assert prescription["amrap_target_sl"]
        assert session["estimated_minutes"] <= 45


def test_fat_loss_amrap_is_opt_in_and_keeps_the_easy_metcon_allowlist():
    plan = generate_program({
        "goal": "fat_loss",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "fat_loss_conditioning": "easy_metcon",
        "metcon_format": "amrap",
    })
    exercises = [
        item for session in plan["sessions"] for item in session["exercises"]
        if item.get("program_component") == "metcon"
    ]
    assert exercises
    assert plan["metcon_format"] == "amrap"
    easy_metcon_ids = {
        "air_squat", "step_up_intervals", "walking_lunge",
        "farmer_carry", "mountain_climber", "jumping_jacks",
    }
    assert {item["exercise_id"] for item in exercises} <= easy_metcon_ids
    assert all(item["prescription"]["conditioning_format"] == "AMRAP" for item in exercises)
    assert all(item["prescription"]["sets"] == 1 for item in exercises)


def test_strength_and_mass_never_gets_metcon_even_if_amrap_was_requested():
    plan = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "metcon_format": "amrap",
    })
    exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    assert plan["metcon_format"] == "emom"
    assert not any(item.get("program_component") == "metcon" for item in exercises)


def test_amrap_format_rejects_unknown_values():
    with pytest.raises(ProgramValidationError):
        generate_program({
            "goal": "functional",
            "experience": "beginner",
            "sessions_per_week": 2,
            "session_minutes": 45,
            "equipment": all_equipment(),
            "metcon_format": "for_time",
        })


def test_every_metcon_catalogue_exercise_has_an_explicit_amrap_dose():
    from training.program import AMRAP_DOSES

    eligible_ids = {
        item["id"] for item in load_catalogue()
        if item.get("metcon_eligible") is True
    }
    assert set(AMRAP_DOSES) == eligible_ids
    assert all(set(levels) == set(LEVELS) for levels in AMRAP_DOSES.values())
