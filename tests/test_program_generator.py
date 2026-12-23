import pytest

from training.catalogue import get_exercise, get_exercises
from training.program import ProgramValidationError, _exercise_equipment_is_available, generate_program, validate_profile
from training.movement_coaching import build_movement_decision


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


BASE = {
    "goal": "hypertrophy",
    "experience": "intermediate",
    "equipment": ["barbell", "rack", "dumbbell", "bench", "pull_up_bar", "kettlebell", "cable", "resistance_band", "box"],
    "sessions_per_week": 2,
    "session_minutes": 60,
}


def test_catalogue_queries_apply_empty_pair_and_conditional_equipment_gates():
    bodyweight = {item["id"] for item in get_exercises(equipment=[])}
    assert "air_squat" in bodyweight
    assert "dumbbell_bench_press" not in bodyweight

    band_only = {item["id"] for item in get_exercises(equipment=["resistance_band"])}
    band_anchor = {item["id"] for item in get_exercises(equipment=["resistance_band", "anchor_point"])}
    assert "supported_squat" not in band_only
    assert "supported_squat" in band_anchor

    single_kettlebell = {item["id"] for item in get_exercises(equipment=["kettlebell"])}
    pair_kettlebell = {item["id"] for item in get_exercises(equipment=["kettlebell", "two_implements"])}
    assert "dumbbell_bent_over_row" not in single_kettlebell
    assert "dumbbell_bent_over_row" in pair_kettlebell


@pytest.mark.parametrize(
    "exercise_id",
    [
        "two_dumbbell_squat",
        "dumbbell_bench_press",
        "dumbbell_floor_press",
        "dumbbell_deadlift",
        "dumbbell_bent_over_row",
        "lateral_raise",
        "biceps_curl",
        "farmer_carry",
    ],
)
def test_bilateral_dumbbell_and_kettlebell_exercises_require_a_confirmed_pair(exercise_id):
    exercise = get_exercise(exercise_id)
    assert exercise is not None
    assert "two_implements" in exercise.get("required_setup", [])
    required = set(exercise.get("equipment", []))
    optional = set(exercise.get("equipment_any", []))
    implement_options = {"dumbbell", "kettlebell"} & (required | optional)
    assert implement_options
    for implement in implement_options:
        single_implement = (required - {"dumbbell", "kettlebell"}) | {implement}
        assert not _exercise_equipment_is_available(exercise, single_implement)
        assert _exercise_equipment_is_available(exercise, single_implement | {"two_implements"})


def test_single_implement_front_rack_squat_is_unilateral_and_has_singular_rom_guidance():
    exercise = get_exercise("dumbbell_squat_front_rack")
    assert exercise is not None
    assert exercise["unilateral"] is True
    guidance = exercise["range_of_motion_guidance_sl"]
    assert "eno ročko" in guidance["start_position"]
    assert "eno ročko" not in guidance["control_criteria"]
    assert "ročki" not in " ".join(guidance.values())


def test_single_implement_front_rack_carry_is_programmed_per_side():
    exercise = get_exercise("front_rack_carry")
    assert exercise is not None
    assert exercise["unilateral"] is True
    assert "two_implements" not in exercise.get("required_setup", [])


def test_cossack_squat_has_a_slovene_display_name():
    exercise = get_exercise("cossack_squat")
    assert exercise["name"] == "Kozaški počep"


def test_heel_elevated_squat_accepts_an_explicit_wedge_or_slant_board():
    exercise = get_exercise("heel_elevated_squat")
    assert exercise is not None
    assert _exercise_equipment_is_available(exercise, {"heel_wedge", "stable_heel_support"})
    assert _exercise_equipment_is_available(exercise, {"slant_board", "stable_heel_support"})
    assert not _exercise_equipment_is_available(exercise, {"weight_plate"})
    assert not _exercise_equipment_is_available(exercise, {"bodyweight"})
    assert _exercise_equipment_is_available(exercise, {"weight_plate", "stable_heel_support"})


def test_loaded_deep_squat_requires_an_explicit_stable_heel_support():
    exercise = get_exercise("loaded_deep_squat")
    assert exercise is not None
    assert not _exercise_equipment_is_available(
        exercise, {"dumbbell", "two_implements", "weight_plate"}
    )
    assert _exercise_equipment_is_available(
        exercise, {"dumbbell", "two_implements", "stable_heel_support"}
    )


def test_supported_squat_requires_an_anchor_when_using_a_band():
    exercise = get_exercise("supported_squat")
    assert exercise is not None
    assert "resistance_band" in exercise.get("equipment_any", [])
    assert not _exercise_equipment_is_available(exercise, {"resistance_band", "bodyweight"})
    assert _exercise_equipment_is_available(exercise, {"resistance_band", "anchor_point", "bodyweight"})


def test_generates_two_day_hypertrophy_program_from_catalogue_only():
    plan = generate_program(BASE)
    assert plan["program_version"] == "3.1.0"
    assert len(plan["sessions"]) == 2
    assert all(len(session["exercises"]) >= 3 for session in plan["sessions"])
    assert all(ex["joint_type"] == "multi_joint" for session in plan["sessions"] for ex in session["exercises"])
    assert all(session["estimated_minutes"] <= 60 for session in plan["sessions"])


def test_hypertrophy_excludes_single_joint_accessories_by_default():
    plan = generate_program(BASE)
    assert not any(ex["joint_type"] == "single_joint" for s in plan["sessions"] for ex in s["exercises"])


def test_advanced_user_can_opt_into_single_joint_accessories():
    profile = {**BASE, "experience": "advanced", "include_accessories": True}
    plan = generate_program(profile)
    assert plan["methodology"]["single_joint_accessories"] is True


def test_beginner_receives_lower_effort_and_volume():
    profile = {**BASE, "experience": "beginner", "equipment": ["dumbbell", "bench"]}
    plan = generate_program(profile)
    for session in plan["sessions"]:
        for exercise in session["exercises"]:
            if exercise["pattern"] in {"trunk_stability", "anti_rotation"}:
                assert "rir" not in exercise["prescription"]
                assert exercise["prescription"]["effort_target"]
            else:
                assert exercise["prescription"]["rir"] >= 3


def test_intermediate_strength_program_uses_a_more_demanding_main_lift_dose():
    profile = {**BASE, "goal": "strength", "experience": "intermediate"}
    plan = generate_program(profile)
    main = [ex for s in plan["sessions"] for ex in s["exercises"] if ex["pattern"] in {"squat", "hinge"} and ex.get("training_role") == "main" and not ex.get("unilateral") and ex.get("loading_mode") == "external_load"]
    assert main
    doses = [
        (ex["exercise_id"], ex["prescription"]["sets"], ex["prescription"]["reps"],
         ex["prescription"]["rir"], ex["prescription"]["rest_seconds"],
         ex.get("loading_mode"), ex.get("unilateral"))
        for ex in main
    ]
    assert all(ex["prescription"]["sets"] == 5 for ex in main), doses
    assert all(ex["prescription"]["reps"] == "5" for ex in main), doses
    assert all(ex["prescription"]["rir"] == 2 for ex in main), doses
    assert all(ex["prescription"]["rest_seconds"] == 240 for ex in main), doses
    assert all("80 %" in ex["prescription"]["load_guidance_sl"] for ex in main), doses
    assert all("does not calculate or guess kilograms" in ex["prescription"]["load_guidance_en"] for ex in main), doses


def test_beginner_strength_prioritizes_skill_and_8_to_12_reps():
    profile = {**BASE, "goal": "strength", "experience": "beginner", "equipment": ["dumbbell", "bench"], "session_minutes": 75}
    plan = generate_program(profile)
    squat = next(ex for s in plan["sessions"] for ex in s["exercises"] if ex["pattern"] == "squat")
    assert squat["prescription"]["reps"] == "8–12"
    assert squat["prescription"]["rir"] == 3
    assert squat["prescription"]["rir_range"] == "3"
    assert "učenje osnovnih gibalnih vzorcev" in plan["methodology"]["experience_adaptation"]


def test_tempo_and_full_controlled_range_are_explicit_for_every_exercise():
    plan = generate_program({**BASE, "session_minutes": 75})
    exercises = [ex for s in plan["sessions"] for ex in s["exercises"]]
    assert all(ex["prescription"]["tempo"] for ex in exercises)
    assert all(ex["prescription"]["tempo_description"] for ex in exercises)
    assert all(isinstance(ex["range_of_motion"], str) for ex in exercises)
    assert all(ex["prescription"]["tempo_seconds_per_rep"] > 0 for ex in exercises)



@pytest.mark.parametrize("goal", ["strength_hypertrophy", "functional", "fat_loss"])
@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
def test_dynamic_strength_exercises_use_controlled_learning_tempo_for_every_goal(goal, experience):
    plan = generate_program({**BASE, "goal": goal, "experience": experience})
    strength_patterns = {
        "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
        "vertical_push", "vertical_pull", "hip_extension",
    }
    exercises = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] in strength_patterns
        and exercise.get("program_component") != "metcon"
    ]
    assert exercises
    expected_tempo = "2–1–1–0"
    assert all(exercise["prescription"]["tempo"] == expected_tempo for exercise in exercises)


def test_tempo_methodology_does_not_assume_mastery_from_goal_or_experience():
    plan = generate_program({**BASE, "goal": "strength_hypertrophy", "experience": "advanced"})
    tempo_guidance = plan["methodology"]["tempo"]
    assert "Cilj treninga" in tempo_guidance
    assert "oznaka izkušenosti" in tempo_guidance
    assert "2–1–1–0" in tempo_guidance
    assert "izrecni strokovni potrditvi" in plan["methodology"]["progression"]


def test_horizontal_push_prefers_full_range_options_over_floor_press():
    with_bench = generate_program({**BASE, "equipment": ["dumbbell", "bench"], "session_minutes": 75})
    push_ids = {ex["exercise_id"] for s in with_bench["sessions"] for ex in s["exercises"] if ex["pattern"] == "horizontal_push"}
    assert "dumbbell_bench_press" in push_ids or "push_up" in push_ids
    assert "dumbbell_floor_press" not in push_ids
    without_bench = generate_program({**BASE, "equipment": ["dumbbell"], "session_minutes": 75})
    push_ids = {ex["exercise_id"] for s in without_bench["sessions"] for ex in s["exercises"] if ex["pattern"] == "horizontal_push"}
    assert "push_up" in push_ids
    assert "dumbbell_floor_press" not in push_ids


def test_equipment_filter_respected_for_every_exercise():
    profile = {**BASE, "equipment": ["dumbbell", "bench"]}
    plan = generate_program(profile)
    for session in plan["sessions"]:
        for exercise in session["exercises"]:
            assert set(exercise["equipment"]).issubset({"dumbbell", "bench", "bodyweight"})


def test_excluded_exercises_are_never_selected():
    profile = {**BASE, "excluded_exercise_ids": ["squat_goblet", "romanian_deadlift"]}
    plan = generate_program(profile)
    ids = {ex["exercise_id"] for s in plan["sessions"] for ex in s["exercises"]}
    assert "squat_goblet" not in ids
    assert "romanian_deadlift" not in ids


def test_excluded_pattern_is_respected():
    profile = {**BASE, "excluded_patterns": ["lunge"]}
    plan = generate_program(profile)
    assert all(ex["pattern"] != "lunge" for s in plan["sessions"] for ex in s["exercises"])


def test_duration_is_bounded_and_reported():
    plan = generate_program({**BASE, "session_minutes": 45})
    assert all(s["estimated_minutes"] <= 45 for s in plan["sessions"])


def test_invalid_goal_or_session_count_is_rejected():
    with pytest.raises(ProgramValidationError):
        generate_program({**BASE, "goal": "lose_pain"})
    with pytest.raises(ProgramValidationError):
        generate_program({**BASE, "sessions_per_week": 5})


def test_single_joint_accessories_are_restricted_to_advanced_level():
    with pytest.raises(ProgramValidationError, match="naprednim"):
        validate_profile({**BASE, "include_accessories": True})


def test_low_load_bodyweight_squat_uses_a_suitable_higher_rep_range():
    from training.catalogue import get_exercise
    from training.program import _prescription

    squat = get_exercise("air_squat")
    prescription = _prescription("hypertrophy", "beginner", "squat", squat, 60)
    assert prescription["reps"] == "8–12"
    assert prescription["rir"] >= 3


def test_kettlebell_profile_uses_loaded_squat_and_hinge_options():
    profile = {
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": ["bodyweight", "kettlebell"],
    }
    plan = generate_program(profile)
    exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    exercise_ids = {item["exercise_id"] for item in exercises}
    assert "squat_goblet" in exercise_ids
    assert exercise_ids & {"romanian_deadlift", "kettlebell_lateral_deadlift"}
    for item in exercises:
        assert set(item["equipment"]).issubset({"bodyweight", "kettlebell"})


def test_loaded_deep_squat_requires_confirmed_stable_heel_support():
    profile = {
        **BASE,
        "goal": "mobility",
        "experience": "intermediate",
        "equipment": ["dumbbell", "kettlebell"],
        "session_minutes": 60,
    }
    without_support = generate_program(profile)
    without_ids = {
        item["exercise_id"] for session in without_support["sessions"] for item in session["exercises"]
    }
    assert "loaded_deep_squat" not in without_ids

    with_support = generate_program({
        **profile,
        "equipment": ["dumbbell", "kettlebell", "stable_heel_support"],
    })
    with_ids = {
        item["exercise_id"] for session in with_support["sessions"] for item in session["exercises"]
    }
    assert "loaded_deep_squat" in with_ids


def test_no_equipment_profile_can_generate_a_bodyweight_strength_session():
    profile = {**BASE, "experience": "beginner", "equipment": ["bodyweight"]}
    plan = generate_program(profile)
    ids = {item["exercise_id"] for session in plan["sessions"] for item in session["exercises"]}
    assert "air_squat" in ids
    assert all(item["prescription"]["reps"] == "8–12"
               for session in plan["sessions"] for item in session["exercises"]
               if item["exercise_id"] == "air_squat")


def test_unloaded_hinge_learning_tasks_are_not_programme_work_exercises():
    from training.catalogue import get_exercises

    work_catalogue = get_exercises(include_accessories=True)
    work_ids = {item["id"] for item in work_catalogue}
    assert "bodyweight_hip_hinge" not in work_ids
    assert "wall_hip_hinge" not in work_ids

    learning_catalogue = get_exercises(include_accessories=True, include_learning=True)
    learning_ids = {item["id"] for item in learning_catalogue}
    assert "bodyweight_hip_hinge" in learning_ids
    assert "wall_hip_hinge" not in learning_ids

    plan = generate_program(BASE)
    selected_ids = {
        exercise["exercise_id"]
        for session in plan["sessions"]
        for exercise in session["exercises"]
    }
    assert "bodyweight_hip_hinge" not in selected_ids
    assert "wall_hip_hinge" not in selected_ids


def test_kettlebell_catalogue_keeps_scalable_goblet_squat_and_rdl_available():
    from training.catalogue import get_exercises

    available = get_exercises(
        goal="hypertrophy",
        equipment=["kettlebell"],
        patterns=["squat", "hinge"],
        include_accessories=True,
    )
    available_ids = {item["id"] for item in available}
    assert "squat_goblet" in available_ids
    assert "romanian_deadlift" in available_ids


def test_program_does_not_invent_exercises():
    from training.catalogue import load_catalogue
    known = {item["id"] for item in load_catalogue()}
    plan = generate_program(BASE)
    assert all(ex["exercise_id"] in known for s in plan["sessions"] for ex in s["exercises"])



def test_advanced_accessory_option_adds_single_joint_exercise():
    profile = {**BASE, "experience": "advanced", "include_accessories": True, "session_minutes": 75}
    plan = generate_program(profile)
    assert any(ex["joint_type"] == "single_joint" for s in plan["sessions"] for ex in s["exercises"])


def test_functional_program_has_a_distinct_user_facing_session_title():
    functional = generate_program({**BASE, "goal": "functional", "experience": "beginner"})
    strength = generate_program({**BASE, "goal": "strength", "experience": "beginner"})
    assert all("funkcionalna pripravljenost" in session["title"].lower()
               for session in functional["sessions"])
    assert all("funkcionalna pripravljenost" not in session["title"].lower()
               for session in strength["sessions"])


def test_functional_goal_uses_supported_general_fitness_catalogue_pool():
    plan = generate_program({**BASE, "goal": "functional"})
    assert len(plan["sessions"]) == 2
    assert all(len(s["exercises"]) >= 3 for s in plan["sessions"])


@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
def test_functional_program_includes_mobility_balance_and_controlled_coordination_prep(experience):
    plan = generate_program({**BASE, "goal": "functional", "experience": experience})
    blocks = [session["mobility_block"] for session in plan["sessions"] if session.get("mobility_block")]
    assert len(blocks) == 2
    components = {
        exercise["component"]
        for block in blocks
        for exercise in block["exercises"]
    }
    assert {"mobilnost", "ravnotežje", "koordinacija", "stabilnost"}.issubset(components)
    exercise_ids = {
        exercise["exercise_id"]
        for block in blocks
        for exercise in block["exercises"]
    }
    assert "single_leg_balance_reach" in exercise_ids
    assert "controlled_lateral_step" in exercise_ids
    assert "dead_bug" in exercise_ids
    assert "lateral_shuffle" not in exercise_ids
    coordination_drill = next(
        exercise
        for block in blocks
        for exercise in block["exercises"]
        if exercise["exercise_id"] == "controlled_lateral_step"
    )
    assert coordination_drill["tempo"] == "počasi in nadzorovano"
    assert all(block["estimated_minutes"] == 4 for block in blocks)
    assert all(session["estimated_minutes"] <= 60 for session in plan["sessions"])


def test_power_goal_uses_catalogue_power_exercises():
    plan = generate_program({**BASE, "goal": "power"})
    patterns = {ex["pattern"] for s in plan["sessions"] for ex in s["exercises"]}
    assert "jump" in patterns
    assert "hinge_power" in patterns


def test_three_and_four_day_splits_are_supported():
    for sessions in (3, 4):
        plan = generate_program({**BASE, "sessions_per_week": sessions})
        assert len(plan["sessions"]) == sessions


def test_two_day_hypertrophy_program_distributes_horizontal_and_vertical_pull_when_equipped():
    profile = {**BASE, "equipment": ["resistance_band", "anchor_point"], "session_minutes": 60}
    plan = generate_program(profile)
    first = {exercise["pattern"] for exercise in plan["sessions"][0]["exercises"]}
    second = {exercise["pattern"] for exercise in plan["sessions"][1]["exercises"]}
    assert "horizontal_pull" in first
    assert "vertical_pull" in second
    assert any(exercise["exercise_id"] == "band_row" for exercise in plan["sessions"][0]["exercises"])


def test_two_day_strength_sessions_have_distinct_exercise_selection():
    profile = {**BASE, "equipment": ["dumbbell", "resistance_band", "anchor_point"]}
    plan = generate_program(profile)
    first = {exercise["exercise_id"] for exercise in plan["sessions"][0]["exercises"]}
    second = {exercise["exercise_id"] for exercise in plan["sessions"][1]["exercises"]}
    first_patterns = {exercise["pattern"] for exercise in plan["sessions"][0]["exercises"]}
    second_patterns = {exercise["pattern"] for exercise in plan["sessions"][1]["exercises"]}
    assert len(first & second) <= 1
    assert first_patterns != second_patterns
    assert "squat" in first_patterns and "hinge" in first_patterns
    assert "lunge" in second_patterns and "vertical_push" in second_patterns


@pytest.mark.parametrize(
    "experience,equipment",
    [
        ("beginner", ["bodyweight"]),
        ("intermediate", ["bodyweight"]),
        ("beginner", ["bodyweight", "kettlebell"]),
        ("intermediate", ["bodyweight", "kettlebell"]),
    ],
    ids=[
        "beginner-no-equipment",
        "regular-no-equipment",
        "beginner-kettlebell",
        "regular-kettlebell",
    ],
)
def test_two_day_home_and_kettlebell_users_receive_distinct_sessions(experience, equipment):
    plan = generate_program({
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": equipment,
    })
    first = plan["sessions"][0]
    second = plan["sessions"][1]
    first_ids = {item["exercise_id"] for item in first["exercises"]}
    second_ids = {item["exercise_id"] for item in second["exercises"]}
    first_patterns = {item["pattern"] for item in first["exercises"]}
    second_patterns = {item["pattern"] for item in second["exercises"]}

    assert first_ids != second_ids
    # Bodyweight-only plans may repeat a small number of safe foundational
    # exercises; variation in the selected exercises is the important gate.
    assert len(first_ids & second_ids) <= 3
    allowed = set(equipment) | {"bodyweight"}
    assert all(set(item["equipment"]).issubset(allowed)
               for session in plan["sessions"] for item in session["exercises"])
    if "kettlebell" in equipment:
        all_ids = first_ids | second_ids
        assert "squat_goblet" in all_ids
        assert all_ids & {"romanian_deadlift", "kettlebell_lateral_deadlift", "single_leg_rdl"}


def test_weekly_summary_reports_actual_pattern_exposure():
    equipment = ["dumbbell", "two_implements", "resistance_band"]
    plan = generate_program(
        {**BASE, "equipment": equipment},
        movement_decisions=_ready_movement_decisions(equipment),
    )
    summary = plan["weekly_summary"]
    assert summary["pattern_session_frequency"]["horizontal_pull"] == 1
    assert summary["pattern_work_sets"]["horizontal_pull"] > 0


def test_catalogue_ids_in_regressions_and_alternatives_are_localized():
    plan = generate_program({**BASE, "equipment": ["dumbbell", "resistance_band"]})
    alternatives = [
        value
        for session in plan["sessions"]
        for exercise in session["exercises"]
        for value in exercise["alternatives"] + exercise["regressions"]
    ]
    assert "hip_thrust" not in alternatives
    assert "reverse_lunge" not in alternatives
    assert "Potisk bokov" not in alternatives


def test_glute_bridge_is_not_classified_as_a_hinge():
    from training.catalogue import get_exercise
    assert get_exercise("glute_bridge")["pattern"] == "hip_extension"


def test_unilateral_lunge_reps_are_explicitly_per_side():
    plan = generate_program({**BASE, "session_minutes": 75})
    lunges = [ex for s in plan["sessions"] for ex in s["exercises"] if ex["pattern"] == "lunge"]
    assert lunges
    assert all(ex["reps_per_side"] is True for ex in lunges)
    assert all(ex["prescription"]["rep_unit"] == "per_side" for ex in lunges)


def test_hypertrophy_core_patterns_are_available_in_the_catalogue():
    from training.catalogue import get_exercises
    ids = {ex["id"] for ex in get_exercises(goal="hypertrophy", equipment={"resistance_band"})}
    assert "dead_bug" in ids
    assert "pallof_press" in ids


def test_vertical_pull_band_option_requires_a_safe_anchor_point():
    from training.catalogue import get_exercises
    without_anchor = {ex["id"] for ex in get_exercises(goal="hypertrophy", equipment={"resistance_band"}, include_internal=True)}
    with_anchor = {ex["id"] for ex in get_exercises(goal="hypertrophy", equipment={"resistance_band", "anchor_point"}, include_internal=True)}
    assert "band_lat_pulldown" not in without_anchor
    assert "band_lat_pulldown" in with_anchor


def test_hypertrophy_defaults_to_compound_work_without_stability_exercises():
    plan = generate_program({**BASE, "session_minutes": 75})
    exercises = [ex for session in plan["sessions"] for ex in session["exercises"]]
    assert all(ex["pattern"] not in {"trunk_stability", "anti_rotation"} for ex in exercises)
    assert any(ex.get("training_role") == "main" and ex["joint_type"] == "multi_joint" for ex in exercises)
    assert any(ex["pattern"] == "squat" and ex.get("training_role") == "main"
               and ex["prescription"]["reps"] == "6–10"
               and ex["prescription"]["rir"] == 1 for ex in exercises)
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])



def test_targeted_trunk_stability_exercise_has_clear_rep_unit():
    plan = generate_program({**BASE, "session_minutes": 60}, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "movement_control": "both"})
    core = [
        ex for session in plan["sessions"] for ex in session["exercises"]
        if ex["exercise_id"] == "dead_bug"
    ]
    assert core
    assert all(ex["reps_per_side"] is False for ex in core)
    assert all(ex["prescription"]["rep_unit"] == "total" for ex in core)


def test_unilateral_time_estimate_accounts_for_both_sides():
    from training.program import _estimated_minutes
    item = {"prescription": {"reps": "8–10", "sets": 3, "rest_seconds": 90, "rep_unit": "per_side"}}
    both = _estimated_minutes([item])
    item["prescription"]["rep_unit"] = "total"
    one_side = _estimated_minutes([item])
    assert both > one_side


def test_alternatives_are_distinct_and_equipment_compatible():
    profile = {**BASE, "equipment": ["dumbbell", "resistance_band"]}
    plan = generate_program(profile)
    for session in plan["sessions"]:
        for exercise in session["exercises"]:
            assert exercise["name"] not in exercise["alternatives"]
            assert all(isinstance(value, str) and value for value in exercise["alternatives"])


def test_45_minute_two_day_hypertrophy_is_compact_without_forced_stability():
    plan = generate_program({**BASE, "session_minutes": 45})
    first = {ex["pattern"] for ex in plan["sessions"][0]["exercises"]}
    second = {ex["pattern"] for ex in plan["sessions"][1]["exercises"]}
    assert "trunk_stability" not in first | second
    assert "anti_rotation" not in first | second
    assert "vertical_push" in second
    assert "lunge" in first and "lunge" in second
    assert all(session["estimated_minutes"] <= 45 for session in plan["sessions"])
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])


def test_band_vertical_pull_is_selected_only_with_explicit_anchor_equipment():
    profile = {
        **BASE,
        "equipment": ["dumbbell", "bench", "resistance_band", "anchor_point"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    vertical_pulls = [
        ex for session in plan["sessions"] for ex in session["exercises"]
        if ex["pattern"] == "vertical_pull"
    ]
    assert any(ex["exercise_id"] == "band_lat_pulldown" for ex in vertical_pulls)
    assert all("anchor_point" in ex["equipment"] for ex in vertical_pulls if ex["exercise_id"] == "band_lat_pulldown")


def test_hip_thrust_and_glute_bridge_are_classified_as_hip_extension():
    from training.catalogue import get_exercise
    assert get_exercise("glute_bridge")["pattern"] == "hip_extension"
    assert get_exercise("hip_thrust")["pattern"] == "hip_extension"


def test_core_stability_exercises_are_not_labelled_as_compound_lifts():
    plan = generate_program({**BASE, "session_minutes": 60}, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "movement_control": "spinal_flexion"})
    core = [
        ex for session in plan["sessions"] for ex in session["exercises"]
        if ex["pattern"] in {"trunk_stability", "anti_rotation"}
    ]
    assert core
    assert all(ex["exercise_category"] == "stability" for ex in core)


def test_alternatives_preserve_movement_pattern_and_do_not_duplicate_regressions():
    plan = generate_program({**BASE, "equipment": ["dumbbell", "resistance_band"], "session_minutes": 60})
    for session in plan["sessions"]:
        for ex in session["exercises"]:
            assert not set(ex["alternatives"]).intersection(ex["regressions"])
    hinges = [ex for session in plan["sessions"] for ex in session["exercises"] if ex["pattern"] == "hinge"]
    assert hinges
    assert all(ex["loading_potential"] in {"moderate", "high"} for ex in hinges)
    assert all(ex["exercise_id"] != "bodyweight_hip_hinge" for ex in hinges)


def test_45_minute_hypertrophy_program_uses_flexible_time_and_no_default_stability():
    plan = generate_program({**BASE, "session_minutes": 45})
    assert all(session["estimated_minutes"] <= 45 for session in plan["sessions"])
    assert all(session["warm_up_minutes"] == 7 for session in plan["sessions"])
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    assert all(ex["pattern"] not in {"trunk_stability", "anti_rotation"} for s in plan["sessions"] for ex in s["exercises"])



def test_stability_exercises_use_quality_target_instead_of_rir():
    plan = generate_program(BASE, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "movement_control": "bracing"})
    core = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] in {"trunk_stability", "anti_rotation"}
    ]
    assert core
    assert all("rir" not in exercise["prescription"] for exercise in core)
    assert all("izgubiš stabilen položaj" in exercise["prescription"]["effort_target"] for exercise in core)


def test_hard_feedback_does_not_break_stability_prescriptions():
    plan = generate_program(
        BASE,
        feedback={"difficulty": "hard", "completed": False, "discomfort": "no", "movement_control": "both"},
    )
    core = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] in {"trunk_stability", "anti_rotation"}
    ]
    assert core
    assert all("rir" not in exercise["prescription"] for exercise in core)
    assert all(exercise["prescription"]["sets"] >= 2 for exercise in core)



def test_beginner_hypertrophy_uses_foundational_repetition_range():
    plan = generate_program({**BASE, "goal": "hypertrophy", "experience": "beginner", "equipment": ["dumbbell", "bench"], "session_minutes": 75})
    squat = next(ex for s in plan["sessions"] for ex in s["exercises"] if ex["pattern"] == "squat")
    assert squat["prescription"]["reps"] == "8–12"
    assert squat["prescription"]["rir_range"] == "3"



def test_strength_program_without_external_load_does_not_substitute_a_balance_hinge():
    plan = generate_program({
        **BASE, "goal": "strength", "experience": "beginner",
        "equipment": [], "session_minutes": 60,
    })
    hinge = [
        ex for session in plan["sessions"] for ex in session["exercises"]
        if ex["pattern"] == "hinge"
    ]
    assert hinge == []
    event = next(
        item for item in plan["movement_adaptation"]["events"]
        if item.get("pattern") == "hinge"
    )
    assert event["action"] == "omitted_no_loaded_hinge_available"
    assert "enonožnega predklona" in event["message"]


def test_beginner_with_dumbbells_uses_a_loaded_beginner_hinge():
    plan = generate_program({
        **BASE, "goal": "strength", "experience": "beginner",
        "equipment": ["dumbbell", "bench"], "session_minutes": 75,
    })
    hinge = [ex for session in plan["sessions"] for ex in session["exercises"] if ex["pattern"] == "hinge"]
    assert hinge
    assert all(ex["exercise_id"] == "romanian_deadlift" for ex in hinge)





@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
@pytest.mark.parametrize("equipment", [
    ["dumbbell", "bench"],
    ["kettlebell"],
    ["barbell", "rack"],
])
def test_strength_program_uses_loaded_bilateral_hinge_not_single_leg_balance_variants(experience, equipment):
    plan = generate_program({
        **BASE, "goal": "strength_hypertrophy", "experience": experience,
        "equipment": equipment, "session_minutes": 75,
    })
    hinge = [
        ex for session in plan["sessions"] for ex in session["exercises"]
        if ex["pattern"] == "hinge"
    ]
    assert hinge
    assert all(
        ex["exercise_id"] in {"romanian_deadlift", "deadlift", "dumbbell_deadlift"}
        and get_exercise(ex["exercise_id"])["loading_mode"] == "external_load"
        and get_exercise(ex["exercise_id"]).get("unilateral") is not True
        for ex in hinge
    )
    assert not any(
        ex["exercise_id"] in {"bodyweight_hip_hinge", "supported_single_leg_rdl", "single_leg_rdl"}
        for ex in hinge
    )


def test_hard_feedback_updates_beginner_rir_range_consistently():
    plan = generate_program(
        {**BASE, "goal": "strength", "experience": "beginner", "equipment": ["dumbbell", "bench"]},
        feedback={"difficulty": "hard", "completed": False, "discomfort": "no"},
    )
    loaded = [
        ex for session in plan["sessions"] for ex in session["exercises"]
        if ex["prescription"].get("rir_range")
    ]
    assert loaded
    assert all(ex["prescription"]["rir"] == 4 and ex["prescription"]["rir_range"] == "4" for ex in loaded)
    main_loaded = [ex for ex in loaded if ex.get("training_role") == "main"]
    assert main_loaded
    assert all(ex["prescription"]["rest_range_seconds"] == [90, 150] for ex in main_loaded)



def test_time_budget_preserves_key_patterns_before_reducing_main_lift_sets():
    plan = generate_program({**BASE, "session_minutes": 45})
    for session in plan["sessions"]:
        assert session["estimated_minutes"] <= 45
        assert isinstance(session["volume_adjustments"], list)
        assert all(
            ex["pattern"] in {"squat", "hinge", "horizontal_push", "horizontal_pull"}
            for ex in session["exercises"]
            if ex["name"] in session["volume_adjustments"]
        )


def test_stability_work_is_first_after_warmup_when_feedback_supports_it():
    plan = generate_program(BASE, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "movement_control": "bracing"})
    for session in plan["sessions"]:
        assert session["exercises"][0]["pattern"] == "trunk_stability"
        assert "po splošnem ogrevanju" in session["exercises"][0]["coaching_note"]


def test_hypertrophy_without_stability_feedback_has_four_or_five_exercises():
    plan = generate_program({**BASE, "session_minutes": 60})
    assert all(4 <= len(session["exercises"]) <= 5 for session in plan["sessions"])
    assert all(ex["pattern"] not in {"trunk_stability", "anti_rotation"} for s in plan["sessions"] for ex in s["exercises"])


def test_warmup_is_flexible_and_included_in_session_estimate():
    plans = [generate_program({**BASE, "session_minutes": n}) for n in (30, 45, 75)]
    assert [p["sessions"][0]["warm_up_minutes"] for p in plans] == [5, 7, 10]
    assert all(s["estimated_minutes"] <= s["available_minutes"] for p in plans for s in p["sessions"])


def test_hypertrophy_default_program_has_no_automatic_stability_exercises():
    plan = generate_program({**BASE, "goal": "hypertrophy"})
    assert all(
        exercise["pattern"] not in {"trunk_stability", "anti_rotation"}
        for session in plan["sessions"] for exercise in session["exercises"]
    )


def test_warmup_duration_is_flexible_and_included_in_total_estimate():
    plans = [generate_program({**BASE, "session_minutes": n}) for n in (30, 45, 75)]
    assert [p["sessions"][0]["warm_up_minutes"] for p in plans] == [5, 7, 10]
    assert all(s["estimated_minutes"] <= s["available_minutes"] for p in plans for s in p["sessions"])


def test_poor_recovery_reduces_only_main_compound_sets():
    profile = {**BASE, "experience": "advanced", "session_minutes": 75, "include_accessories": True}
    normal = generate_program(profile, feedback={"difficulty": "right", "completed": True, "discomfort": "no"})
    adjusted = generate_program(profile, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "recovery": "poor"})
    normal_by_id = {ex["exercise_id"]: ex for s in normal["sessions"] for ex in s["exercises"]}
    adjusted_by_id = {ex["exercise_id"]: ex for s in adjusted["sessions"] for ex in s["exercises"]}
    for exercise_id, exercise in normal_by_id.items():
        revised = adjusted_by_id[exercise_id]
        if exercise["exercise_category"] == "compound" and exercise["prescription"]["sets"] > 2:
            assert revised["prescription"]["sets"] == exercise["prescription"]["sets"] - 1
        else:
            assert revised["prescription"]["sets"] == exercise["prescription"]["sets"]


def test_movement_control_feedback_is_validated():
    from training.program import ProgramValidationError
    with pytest.raises(ProgramValidationError, match="movement_control"):
        generate_program(BASE, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "movement_control": "diagnosis"})


def test_recovery_feedback_is_validated():
    from training.program import ProgramValidationError
    with pytest.raises(ProgramValidationError, match="recovery"):
        generate_program(BASE, feedback={"difficulty": "right", "completed": True, "discomfort": "no", "recovery": "unknown"})



def test_hypertrophy_without_weights_uses_scalable_posterior_chain_options():
    profile = {
        **BASE,
        "goal": "hypertrophy",
        "experience": "intermediate",
        "equipment": ["bodyweight", "chair", "towel", "wall", "household_support", "household_load"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    posterior = [exercise for exercise in exercises if exercise["pattern"] in {"hip_extension", "knee_flexion"}]
    assert posterior
    assert all(exercise["exercise_id"] != "bodyweight_hip_hinge" for exercise in posterior)
    assert all(exercise["loading_potential"] in {"moderate", "high"} for exercise in posterior)
    assert not any(exercise["exercise_id"] == "inverted_row_table" for exercise in exercises)
    assert not any(exercise["exercise_id"] == "single_leg_box_squat" for exercise in exercises)


def test_endurance_goal_generates_timed_aerobic_and_interval_work():
    profile = {
        **BASE,
        "goal": "endurance",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "household_support", "household_load"],
        "session_minutes": 45,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    timed = [exercise for exercise in exercises if exercise["prescription"].get("work_seconds")]
    assert any(exercise["pattern"] == "locomotion" for exercise in timed)
    assert any(exercise["pattern"] == "conditioning" for exercise in timed)
    assert all(session["estimated_minutes"] <= 45 for session in plan["sessions"])
    assert all(exercise["prescription"]["rir"] is None for exercise in timed)
    assert plan["weekly_summary"]["endurance_type_work_seconds"]["aerobic"] > 0
    assert plan["weekly_summary"]["endurance_type_work_seconds"]["anaerobic"] > 0
    assert plan["weekly_summary"]["primary_muscle_set_exposure"] == {}


def test_mobility_goal_includes_active_mobility_and_loaded_range_options():
    profile = {
        **BASE,
        "goal": "mobility",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "wall", "household_support"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    mobility_drills = [exercise for exercise in exercises if exercise["pattern"] == "mobility"]
    assert len(mobility_drills) >= 4
    assert len({exercise["exercise_id"] for exercise in mobility_drills}) == len(mobility_drills)
    assert any(exercise["training_role"] == "mobility" for exercise in exercises)
    assert any(exercise["exercise_id"] in {"calf_raise_full_rom", "tibialis_raise"} for exercise in exercises)
    mobility_strength = [
        exercise for exercise in exercises
        if exercise.get("mobility_strength") is True
    ]
    assert mobility_strength
    assert all(exercise["prescription"]["sets"] == 2 for exercise in mobility_strength)
    assert all(exercise["prescription"]["reps"] == "8–12" for exercise in mobility_strength)
    assert all(exercise["prescription"]["rir"] == 3 for exercise in mobility_strength)
    assert all(exercise["prescription"]["tempo"] == "2–1–1–0" for exercise in mobility_strength)
    assert plan["weekly_summary"]["pattern_session_frequency"]["mobility"] == 2
    assert plan["weekly_summary"]["pattern_session_frequency"]["mobility_stretch"] == 2
    timed_stretches = [exercise for exercise in exercises if exercise["pattern"] == "mobility_stretch"]
    assert timed_stretches
    assert all(exercise["reps_per_side"] for exercise in timed_stretches)
    assert any(exercise["pattern"] in {"squat", "lunge", "hinge"} for exercise in exercises)
    assert all(session["estimated_minutes"] <= 60 for session in plan["sessions"])
    assert plan["weekly_summary"]["time_based_work_seconds"] > 0


def test_timed_work_is_included_in_session_duration_estimate():
    from training.program import _estimated_minutes
    items = [{
        "prescription": {
            "sets": 6, "reps": "30 s", "work_seconds": 30,
            "rest_seconds": 30, "rep_unit": "total",
        }
    }]
    assert _estimated_minutes(items, warm_up_minutes=0) == 6



def test_generated_exercises_include_catalogue_backed_regressions_and_progressions():
    profile = {
        **BASE,
        "goal": "mobility",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "wall", "household_support"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    reaching = next(
        exercise for session in plan["sessions"] for exercise in session["exercises"]
        if exercise["exercise_id"] == "reaching_squat"
    )
    assert "Počep z lastno težo (air squat)" in reaching["progressions"]



def test_bodyweight_squat_does_not_claim_an_unused_household_support():
    profile = {
        **BASE,
        "goal": "general_fitness",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "couch", "step", "towel", "wall", "household_support", "household_load"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    air_squat = next(exercise for exercise in exercises if exercise["exercise_id"] == "air_squat")
    assert air_squat["equipment"] == ["bodyweight"]



def test_strength_and_general_fitness_programmes_do_not_insert_carries_automatically():
    for goal in ("strength", "general_fitness"):
        profile = {
            **BASE,
            "goal": goal,
            "experience": "intermediate",
            "equipment": ["bodyweight", "household_load", "household_support"],
            "session_minutes": 75,
        }
        plan = generate_program(profile)
        exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
        assert not any(exercise["pattern"] == "carry" for exercise in exercises)


def test_advanced_box_jump_intervals_are_not_the_default_when_other_conditioning_is_available():
    profile = {
        **BASE,
        "goal": "endurance",
        "experience": "advanced",
        "equipment": ["bodyweight", "box", "rowing_machine", "ski_erg", "air_bike", "sled", "jump_rope"],
        "session_minutes": 75,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    conditioning = [exercise for exercise in exercises if exercise["pattern"] == "conditioning"]
    assert conditioning
    assert all(exercise["exercise_id"] != "box_jump_intervals" for exercise in conditioning)
    assert any(exercise["exercise_id"] in {"rower_intervals", "ski_erg_intervals", "air_bike_intervals", "sled_push"} for exercise in conditioning)


def test_endurance_conditioning_intervals_use_exercise_specific_work_rest_doses():
    profile = {
        **BASE,
        "goal": "endurance",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "household_support", "household_load"],
        "session_minutes": 45,
    }
    plan = generate_program(profile)
    intervals = [
        exercise for session in plan["sessions"] for exercise in session["exercises"]
        if exercise["pattern"] == "conditioning"
    ]
    assert intervals
    assert all(exercise["prescription"]["sets"] == 4 for exercise in intervals)
    assert all(exercise["prescription"]["rest_seconds"] >= 60 for exercise in intervals)



def test_push_up_program_displays_available_height_regressions_and_progressions():
    profile = {
        **BASE,
        "goal": "hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "wall", "household_support", "household_load"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    push_up = next(exercise for exercise in exercises if exercise["exercise_id"] == "push_up")
    assert "Skleca z rokami na povišani opori" in push_up["regressions"]
    assert "Skleca ob steni" not in push_up["regressions"]
    assert "wall_push_up" not in push_up["regressions"]
    assert any("Skleca z nogami na povišani opori" in item for item in push_up["progressions"])


def test_progression_text_hides_specific_equipment_that_is_not_available():
    profile = {
        **BASE,
        "goal": "strength",
        "experience": "intermediate",
        "equipment": ["bodyweight", "pull_up_bar", "household_support"],
        "session_minutes": 75,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    pull_up = next((exercise for exercise in exercises if exercise["exercise_id"] == "pull_up"), None)
    if pull_up:
        assert "Zgib z dodatno obremenitvijo" not in pull_up["progressions"]



def test_power_goal_with_bodyweight_has_explosive_jump_options_without_a_box():
    profile = {
        **BASE,
        "goal": "power",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "wall", "household_support"],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    jumps = [exercise for exercise in exercises if exercise["pattern"] == "jump"]
    assert jumps
    assert all(exercise["exercise_id"] in {"squat_jump", "standing_broad_jump"} for exercise in jumps)
    assert all(exercise["prescription"]["rir"] == 4 for exercise in jumps)


def test_carry_is_not_a_default_pattern_even_when_load_is_available():
    profile = {
        **BASE,
        "goal": "strength",
        "experience": "intermediate",
        "equipment": ["bodyweight", "chair", "wall", "household_support", "household_load", "backpack"],
        "session_minutes": 75,
    }
    plan = generate_program(profile)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    assert not any(exercise["pattern"] == "carry" for exercise in exercises)


def test_hinge_pattern_uses_clear_coaching_term_predklon_z_ravnim_hrbtom():
    plan = generate_program({**BASE, "session_minutes": 75})
    hinges = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "hinge"
    ]
    assert hinges
    assert all(exercise["pattern_label"] == "predklon z nevtralno hrbtenico" for exercise in hinges)




@pytest.mark.parametrize("conditioning_mode", ["intervals", "easy_metcon"])
def test_fat_loss_conditioning_choice_is_respected(conditioning_mode):
    plan = generate_program({
        **BASE,
        "goal": "fat_loss",
        "sessions_per_week": 2,
        "fat_loss_conditioning": conditioning_mode,
    })
    exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    blocks = [
        item for item in exercises
        if item.get("program_component") in {"metcon", "aerobic_intervals"}
    ]
    assert blocks
    if conditioning_mode == "easy_metcon":
        assert all(item["program_component"] == "metcon" for item in blocks)
        assert all(item["metcon_eligible"] for item in blocks)
        assert all(item["prescription"]["conditioning_format"] == "EMOM" for item in blocks)
    else:
        assert all(item["program_component"] == "aerobic_intervals" for item in blocks)
        assert all(item["endurance_type"] == "aerobic" for item in blocks)
        assert all(item["prescription"]["conditioning_format"] == "INTERVALS" for item in blocks)


def test_fat_loss_goal_keeps_resistance_training_as_the_foundation_without_metcon_by_default():
    two_day = generate_program({**BASE, "goal": "fat_loss", "sessions_per_week": 2})
    assert len(two_day["sessions"]) == 2
    weekly_patterns = set()
    for session in two_day["sessions"]:
        patterns = {exercise["pattern"] for exercise in session["exercises"]}
        assert "locomotion" in patterns
        assert not any(exercise.get("program_component") in {"metcon", "aerobic_intervals"} for exercise in session["exercises"])
        weekly_patterns.update(patterns)
        z2 = next(exercise for exercise in session["exercises"] if exercise["pattern"] == "locomotion")
        assert z2["prescription"]["intensity_zone"] == "Z2"
        assert z2["prescription"]["work_seconds"] == 1200
    assert {"horizontal_push", "horizontal_pull", "vertical_pull"}.issubset(weekly_patterns)
    assert "ohranitev mišične mase" in two_day["methodology"]["fat_loss_policy"]
    assert two_day["weekly_summary"]["primary_muscle_set_exposure"]


def test_fat_loss_defaults_to_z2_on_additional_days_without_automatic_metcon():
    plan = generate_program({**BASE, "goal": "fat_loss", "sessions_per_week": 3, "session_minutes": 45})
    assert len(plan["sessions"]) == 3
    strength_patterns = {exercise["pattern"] for exercise in plan["sessions"][0]["exercises"]}
    cardio_patterns = {exercise["pattern"] for exercise in plan["sessions"][2]["exercises"]}
    assert "squat" in strength_patterns and "hinge" in strength_patterns
    assert not any(
        exercise.get("program_component") == "metcon"
        for session in plan["sessions"] for exercise in session["exercises"]
    )
    assert cardio_patterns == {"locomotion"}
    assert plan["sessions"][2]["exercises"][0]["prescription"]["work_seconds"] >= 20 * 60
    assert plan["sessions"][2]["estimated_minutes"] <= 45
    assert all(ex["joint_type"] == "multi_joint" for session in plan["sessions"] for ex in session["exercises"])


def test_beginner_bodyweight_fat_loss_program_fits_short_sessions():
    profile = {
        **BASE,
        "goal": "fat_loss",
        "experience": "beginner",
        "equipment": ["bodyweight"],
        "sessions_per_week": 3,
        "session_minutes": 30,
    }
    plan = generate_program(profile)
    assert len(plan["sessions"]) == 3
    assert all(session["estimated_minutes"] <= 30 for session in plan["sessions"])
    assert all(ex["prescription"]["rir"] >= 3 for session in plan["sessions"] for ex in session["exercises"] if ex["pattern"] not in {"locomotion", "conditioning"})


def test_advanced_combined_goal_accepts_a_specific_training_emphasis():
    base = {
        "goal": "strength_hypertrophy", "experience": "advanced",
        "sessions_per_week": 2, "session_minutes": 60, "equipment": ["barbell", "rack"],
    }
    assert validate_profile({**base, "training_emphasis": "strength"})["training_emphasis"] == "strength"
    assert validate_profile({**base, "training_emphasis": "hypertrophy"})["training_emphasis"] == "hypertrophy"
    assert validate_profile({**base})["training_emphasis"] == "balanced"


def test_non_advanced_users_cannot_receive_advanced_specialisation():
    base = {
        "goal": "strength_hypertrophy", "experience": "beginner",
        "sessions_per_week": 2, "session_minutes": 60, "equipment": ["bodyweight"],
        "training_emphasis": "strength",
    }
    assert validate_profile(base)["training_emphasis"] == "balanced"


def test_advanced_strength_emphasis_uses_strength_specific_main_lift_dose():
    profile = {
        "goal": "strength_hypertrophy", "experience": "advanced",
        "training_emphasis": "strength", "sessions_per_week": 2,
        "session_minutes": 60, "equipment": ["barbell", "rack", "weight_plate", "dumbbell", "bench", "pull_up_bar"],
    }
    result = generate_program(profile)
    main = [item for session in result["sessions"] for item in session["exercises"]
            if item["pattern"] in {"squat", "hinge", "horizontal_push", "vertical_push"}
            and item["training_role"] == "main"]
    assert result["goal"] == "strength_hypertrophy"
    assert result["training_emphasis"] == "strength"
    assert main and all(
        item["prescription"]["sets"] == 5
        and item["prescription"]["reps"] == "5"
        and item["prescription"]["rest_seconds"] == (
            240 if item["pattern"] in {"squat", "hinge"} else 180
        )
        for item in main
    ), [(item["exercise_id"], item["pattern"], item["prescription"]["sets"], item["prescription"]["reps"], item["prescription"]["rest_seconds"]) for item in main]


def test_advanced_hypertrophy_emphasis_uses_hypertrophy_specific_main_lift_dose():
    profile = {
        "goal": "strength_hypertrophy", "experience": "advanced",
        "training_emphasis": "hypertrophy", "sessions_per_week": 2,
        "session_minutes": 90, "equipment": ["barbell", "rack", "weight_plate", "dumbbell", "bench", "pull_up_bar"],
    }
    result = generate_program(profile)
    main = [item for session in result["sessions"] for item in session["exercises"]
            if item["pattern"] in {"squat", "hinge"}]
    assert result["goal"] == "strength_hypertrophy"
    assert result["training_emphasis"] == "hypertrophy"
    assert main and all(item["prescription"]["reps"] == "6–10" for item in main)


def test_advanced_hypertrophy_keeps_targeted_accessories_at_sixty_minutes_and_uses_straight_sets():
    result = generate_program({
        "goal": "strength_hypertrophy",
        "experience": "advanced",
        "training_emphasis": "hypertrophy",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": ["barbell", "rack", "weight_plate", "dumbbell", "bench", "pull_up_bar"],
    })
    exercises = [item for session in result["sessions"] for item in session["exercises"]]
    assert any(item["training_role"] == "accessory" for item in exercises)
    assert all("superset_group" not in item for item in exercises)
    assert all(item["prescription"]["rest_seconds"] >= 90 for item in exercises if item["training_role"] == "main")


def test_beginner_foundational_exercises_use_learning_tempo_for_strength():
    plan = generate_program({
        **BASE,
        "goal": "strength",
        "experience": "beginner",
        "equipment": ["dumbbell", "bench"],
        "session_minutes": 75,
    })
    exercises = [ex for session in plan["sessions"] for ex in session["exercises"]]
    foundational = [
        ex for ex in exercises
        if ex["pattern"] not in {"trunk_stability", "anti_rotation", "mobility", "mobility_stretch", "jump", "hinge_power"}
    ]
    assert foundational
    assert all(ex["prescription"]["tempo"] == "2–1–1–0" for ex in foundational)
    assert all(ex["prescription"]["tempo_seconds_per_rep"] == 4 for ex in foundational)
    assert all("1 s nadzorovana vrnitev" in ex["prescription"]["tempo_description"] for ex in foundational)


def test_session_set_volume_uses_flexible_time_bands():
    for duration, minimum, maximum in ((30, 7, 11), (45, 8, 15)):
        plan = generate_program({**BASE, "experience": "beginner", "goal": "strength",
                                 "equipment": ["dumbbell", "bench"], "session_minutes": duration})
        for session in plan["sessions"]:
            assert minimum <= session["work_sets"] <= maximum
            assert session["work_sets"] == sum(ex["prescription"]["sets"] for ex in session["exercises"])
    longer = generate_program({**BASE, "experience": "beginner", "goal": "strength",
                               "equipment": ["barbell", "rack", "dumbbell", "bench", "pull_up_bar", "kettlebell", "cable", "resistance_band", "box"], "session_minutes": 60})
    # Do not backfill an unavailable horizontal-pull slot with a unilateral
    # internal-support row. The resulting 9–12 work sets remain within the
    # flexible volume band for a 60-minute beginner session.
    assert sorted(session["work_sets"] for session in longer["sessions"]) == [9, 11]
    assert not any(
        ex["exercise_id"] in {"one_arm_row", "kettlebell_one_arm_row"}
        for session in longer["sessions"]
        for ex in session["exercises"]
    )
    assert all(session["estimated_minutes"] <= 60 for session in longer["sessions"])


def test_romania_deadlift_has_correct_name_and_concise_cues():
    from training.catalogue import get_exercise
    exercise = get_exercise("romanian_deadlift")
    assert exercise["name"] == "Romunski mrtvi dvig (RDL)"
    assert len(exercise["cues"]) <= 3
    assert exercise["pattern"] == "hinge"



def test_programme_selection_respects_goal_specific_training_purposes():
    hypertrophy = generate_program({**BASE, "goal": "hypertrophy"})
    mobility = generate_program({**BASE, "goal": "mobility", "equipment": ["bodyweight", "chair", "wall", "household_support"]})
    hypertrophy_items = [ex for session in hypertrophy["sessions"] for ex in session["exercises"]]
    mobility_items = [ex for session in mobility["sessions"] for ex in session["exercises"]]

    assert all("hypertrophy" in ex["training_purposes"] for ex in hypertrophy_items)
    assert not any(ex["exercise_id"] == "reaching_squat" for ex in hypertrophy_items)
    assert any(ex["exercise_id"] == "reaching_squat" for ex in mobility_items)


def test_functional_programme_uses_functional_capacity_purpose_tags():
    plan = generate_program({**BASE, "goal": "functional", "experience": "beginner"})
    exercises = [ex for session in plan["sessions"] for ex in session["exercises"]]
    allowed = {
        "functional_fitness", "general_fitness", "strength",
        "cardiorespiratory_conditioning", "mobility", "balance",
        "coordination", "power",
    }
    assert exercises
    assert all(set(ex["training_purposes"]) & allowed for ex in exercises)
    assert any(ex["movement_pattern"] == "lunge" for ex in exercises)
    assert any(ex["movement_pattern"] == "conditioning" for ex in exercises)


def test_conditioning_programme_uses_cardiorespiratory_purpose_tags():
    plan = generate_program({**BASE, "goal": "endurance", "experience": "beginner"})
    exercises = [ex for session in plan["sessions"] for ex in session["exercises"]]
    timed = [ex for ex in exercises if ex["pattern"] in {"locomotion", "conditioning"}]
    assert timed
    assert all(
        "cardiorespiratory_conditioning" in ex["training_purposes"]
        or "muscular_endurance" in ex["training_purposes"]
        or "general_fitness" in ex["training_purposes"]
        for ex in timed
    )


def test_movement_control_feedback_adds_primary_stability_purpose_and_explains_it():
    plan = generate_program(
        BASE,
        feedback={
            "difficulty": "right", "completed": True, "discomfort": "no",
            "movement_control": "bracing",
        },
    )
    exercises = [ex for session in plan["sessions"] for ex in session["exercises"]]
    stability = [ex for ex in exercises if ex["stability_role"] == "primary"]
    assert stability
    assert all("stability" in ex["training_purposes"] for ex in stability)
    assert all(ex["stability_focus"] for ex in stability)


def test_every_programme_exercise_exposes_the_new_semantic_taxonomy():
    plan = generate_program(BASE)
    exercises = [ex for session in plan["sessions"] for ex in session["exercises"]]
    assert exercises
    assert all(ex["movement_pattern"] for ex in exercises)
    assert all(ex["training_purposes"] for ex in exercises)
    assert all(ex["stability_role"] in {"primary", "supporting", "incidental", "none"} for ex in exercises)
    assert all(isinstance(ex["stability_focus"], list) for ex in exercises)


@pytest.mark.parametrize("goal", ["strength_hypertrophy", "functional", "fat_loss"])
@pytest.mark.parametrize("experience", ["beginner", "intermediate", "advanced"])
@pytest.mark.parametrize("equipment", [
    ["bodyweight", "chair", "wall", "household_support", "towel"],
    ["bodyweight", "chair", "wall", "household_support", "towel", "resistance_band"],
    ["bodyweight", "chair", "wall", "household_support", "towel", "dumbbell"],
    ["bodyweight", "chair", "wall", "household_support", "towel", "barbell", "rack", "weight_plate", "dumbbell", "kettlebell", "bench", "cable", "pull_up_bar"],
])
def test_phase9_goal_experience_equipment_matrix(goal, experience, equipment):
    """Exercise all onboarding goal, experience and equipment combinations with hard compatibility checks."""
    profile = {
        "goal": goal,
        "experience": experience,
        "equipment": equipment,
        "sessions_per_week": 2,
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    assert len(plan["sessions"]) == 2
    assert all(session["exercises"] for session in plan["sessions"])
    assert all(len(session["exercises"]) >= 3 for session in plan["sessions"])
    assert all(session["estimated_minutes"] <= 60 for session in plan["sessions"])
    available = set(equipment) | {"bodyweight"}
    for session in plan["sessions"]:
        for exercise in session["exercises"]:
            assert set(exercise["equipment"]).issubset(available), (
                goal, experience, equipment, exercise["exercise_id"], exercise["equipment"]
            )
            assert exercise["prescription"]["tempo"]
            assert exercise["prescription"]["tempo_description"]
            assert isinstance(exercise["range_of_motion"], str)


@pytest.mark.parametrize("weight_type", ["dumbbell", "kettlebell"])
def test_free_weight_variants_work_without_assuming_the_other_type(weight_type):
    """A user who owns only one free-weight type must never receive the other."""
    plan = generate_program({
        "goal": "functional",
        "experience": "intermediate",
        "equipment": ["bodyweight", weight_type],
        "sessions_per_week": 2,
        "session_minutes": 60,
    })
    allowed = {"bodyweight", weight_type}
    assert all(
        set(exercise["equipment"]).issubset(allowed)
        for session in plan["sessions"]
        for exercise in session["exercises"]
    )


def test_functional_and_fat_loss_programmes_have_distinct_training_intent():
    profile = {
        "experience": "intermediate",
        "equipment": ["bodyweight", "dumbbell", "kettlebell", "bench", "resistance_band"],
        "sessions_per_week": 2,
        "session_minutes": 60,
    }
    functional = generate_program({**profile, "goal": "functional"})
    fat_loss = generate_program({**profile, "goal": "fat_loss"})
    functional_patterns = {
        exercise["pattern"]
        for session in functional["sessions"]
        for exercise in session["exercises"]
    }
    fat_loss_patterns = {
        exercise["pattern"]
        for session in fat_loss["sessions"]
        for exercise in session["exercises"]
    }
    assert "lunge" in functional_patterns  # Functional uses simple MetCon; aerobic Z2 is optional, not mandatory.
    assert "conditioning" in functional_patterns
    assert "locomotion" in fat_loss_patterns
    assert "conditioning" not in fat_loss_patterns
    assert any(exercise.get("program_component") == "metcon" for session in functional["sessions"] for exercise in session["exercises"])
    assert not any(exercise.get("program_component") in {"metcon", "aerobic_intervals"} for session in fat_loss["sessions"] for exercise in session["exercises"])
    assert functional_patterns != fat_loss_patterns


def test_lunge_needs_support_selects_a_catalogue_verified_supported_variant():
    profile = {
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "household_support"],
        "session_minutes": 60,
    }
    plan = generate_program(profile, movement_assessment={"lunge": "needs_support"})
    lunges = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "lunge"
    ]
    assert lunges
    assert all(exercise["exercise_id"] == "supported_split_squat" for exercise in lunges)
    assert all(exercise["prescription"]["sets"] <= 2 for exercise in lunges)
    assert all(exercise["prescription"]["rir"] >= 3 for exercise in lunges)
    assert all("household_support" in exercise["equipment"] for exercise in lunges)
    assert all(exercise["movement_adaptation_note"] for exercise in lunges)


def test_lunge_needs_support_without_confirmed_support_equipment_is_omitted():
    profile = {
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight"],
        "session_minutes": 60,
    }
    plan = generate_program(profile, movement_assessment={"lunge": "needs_support"})
    assert not any(
        exercise["pattern"] == "lunge"
        for session in plan["sessions"]
        for exercise in session["exercises"]
    )
    events = plan["movement_adaptation"]["events"]
    assert any(
        event["pattern"] == "lunge"
        and event["action"] == "omitted_no_verified_supported_variant"
        for event in events
    )


def test_lunge_symptoms_are_not_replaced_with_an_automatic_regression():
    profile = {
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "household_support"],
        "session_minutes": 60,
    }
    plan = generate_program(profile, movement_assessment={"lunge": "symptoms_reported"})
    assert not any(
        exercise["pattern"] == "lunge"
        for session in plan["sessions"]
        for exercise in session["exercises"]
    )
    assert any(
        event["pattern"] == "lunge"
        and event["action"] == "omitted_pending_symptom_review"
        for event in plan["movement_adaptation"]["events"]
    )


@pytest.mark.parametrize("goal", ["strength", "hypertrophy", "strength_hypertrophy"])
def test_sixty_minute_two_day_strength_plans_distribute_lunge_and_hip_extension(goal):
    profile = {
        **BASE,
        "goal": goal,
        "sessions_per_week": 2,
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    patterns_by_session = [
        {exercise["pattern"] for exercise in session["exercises"]}
        for session in plan["sessions"]
    ]

    assert len(patterns_by_session) == 2
    assert sum("hip_extension" in patterns for patterns in patterns_by_session) == 1
    assert any("lunge" in patterns for patterns in patterns_by_session)
    assert all(session["estimated_minutes"] <= 60 for session in plan["sessions"])


def test_short_two_day_strength_plan_places_hip_extension_only_in_session_b():
    profile = {
        **BASE,
        "goal": "strength",
        "sessions_per_week": 2,
        "session_minutes": 45,
    }
    plan = generate_program(profile)
    patterns_by_session = [
        {exercise["pattern"] for exercise in session["exercises"]}
        for session in plan["sessions"]
    ]

    assert "hip_extension" not in patterns_by_session[0]
    assert "hip_extension" in patterns_by_session[1]
    assert "lunge" in patterns_by_session[0]
    assert "lunge" in patterns_by_session[1]



def test_generated_exercises_include_reviewed_english_names():
    plan = generate_program(BASE)
    exercises = [exercise for session in plan["sessions"] for exercise in session["exercises"]]
    assert exercises
    assert all(exercise["name_en"].strip() for exercise in exercises)
    assert all(exercise["name_en"] != exercise["name"] or exercise["name"].isascii() for exercise in exercises)


STRENGTH_WORK_PATTERNS = {
    "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
    "vertical_push", "vertical_pull", "hip_extension",
}


@pytest.mark.parametrize("goal", ["strength", "strength_hypertrophy", "hypertrophy", "fat_loss"])
def test_equipped_strength_pathways_never_fill_main_work_with_learning_or_low_load_drills(goal):
    profile = {
        **BASE,
        "goal": goal,
        "experience": "intermediate",
        "equipment": [
            "bodyweight", "barbell", "rack", "dumbbell", "kettlebell",
            "bench", "pull_up_bar", "resistance_band", "anchor_point",
        ],
        "session_minutes": 60,
    }
    plan = generate_program(profile)
    work = [
        item
        for session in plan["sessions"]
        for item in session["exercises"]
        if item["pattern"] in STRENGTH_WORK_PATTERNS
        and item.get("program_component") != "metcon"
    ]
    assert work
    for item in work:
        assert item["training_role"] == "main", item["exercise_id"]
        assert {"strength", "hypertrophy"} & set(item["training_purposes"]), item["exercise_id"]
        assert item["loading_potential"] in {"moderate", "high"}, item["exercise_id"]


def test_strength_work_gate_rejects_skill_balance_mobility_and_low_potential_with_weights():
    from training.program import _is_strength_work_candidate

    for role in ("skill", "stability", "mobility", "conditioning", "power", "accessory"):
        assert not _is_strength_work_candidate({
            "training_role": role,
            "loading_potential": "high",
            "training_purposes": ["strength"],
            "loading_mode": "external_load",
        }, True)
    assert not _is_strength_work_candidate({
        "training_role": "main",
        "loading_potential": "low",
        "training_purposes": ["strength"],
        "loading_mode": "bodyweight_or_fixed_environment",
    }, True)
    assert _is_strength_work_candidate({
        "training_role": "main",
        "loading_potential": "moderate",
        "training_purposes": ["strength"],
        "loading_mode": "bodyweight_or_fixed_environment",
    }, True)
    assert _is_strength_work_candidate({
        "training_role": "main",
        "loading_potential": "low",
        "training_purposes": ["strength"],
        "loading_mode": "external_load",
    }, True)


def test_bodyweight_only_beginner_can_keep_a_foundational_squat_work_set():
    plan = generate_program({
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight"],
    })
    squats = [
        item
        for session in plan["sessions"]
        for item in session["exercises"]
        if item["pattern"] == "squat"
    ]
    assert squats
    assert all(item["training_role"] == "main" for item in squats)
    assert all("strength" in item["training_purposes"] or "hypertrophy" in item["training_purposes"] for item in squats)


def test_strength_without_external_hinge_equipment_never_substitutes_a_skill_or_balance_drill():
    plan = generate_program({
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight"],
    })
    hinge_work = [
        item
        for session in plan["sessions"]
        for item in session["exercises"]
        if item["pattern"] == "hinge"
    ]
    assert all(item["exercise_id"] not in {
        "bodyweight_hip_hinge", "single_leg_rdl", "supported_single_leg_rdl"
    } for item in hinge_work)


def test_equipped_horizontal_push_prefers_external_full_range_bench_press():
    plan = generate_program({
        **BASE,
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "equipment": ["bodyweight", "dumbbell", "two_implements", "bench"],
        "session_minutes": 60,
    })
    presses = [
        item
        for session in plan["sessions"]
        for item in session["exercises"]
        if item["pattern"] == "horizontal_push"
    ]
    assert presses
    assert any(item["exercise_id"] == "dumbbell_bench_press" for item in presses)
    assert all(item["exercise_id"] != "push_up" for item in presses)
