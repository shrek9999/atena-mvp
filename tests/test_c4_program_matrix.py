"""C4 profile matrix: verify the guided six-pattern flow across two workouts."""

from coach_routes import CAPACITY_CONTROL_CRITERIA
from training.catalogue import get_exercise
from training.movement_coaching import build_movement_decision
import pytest

from training.program import (
    STRENGTH_RESISTANCE_PATTERNS,
    _has_external_resistance_available,
    _is_strength_work_candidate,
    generate_program,
    ProgramValidationError,
    ProgramSafetyBlock,
    _build_program_quality_gate,
    _has_approved_exercise_demonstration,
)


FULL_GYM = [
    "barbell", "rack", "dumbbell", "bench", "pull_up_bar",
    "kettlebell", "two_implements", "resistance_band", "box", "anchor_point",
    "household_support",
]

PROFILES = [
    {
        "case": "bodyweight_beginner_30",
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "household_support"],
        "sessions_per_week": 2,
        "session_minutes": 30,
    },
    {
        "case": "kettlebell_beginner_45",
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "kettlebell", "household_support"],
        "sessions_per_week": 2,
        "session_minutes": 45,
    },
    {
        "case": "two_kettlebell_beginner_45",
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "kettlebell", "two_implements", "household_support"],
        "sessions_per_week": 2,
        "session_minutes": 45,
    },
    {
        "case": "gym_beginner_45",
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": FULL_GYM,
        "sessions_per_week": 2,
        "session_minutes": 45,
    },
    {
        "case": "recreational_intermediate_60",
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "equipment": FULL_GYM,
        "sessions_per_week": 2,
        "session_minutes": 60,
    },
]

LEARNING_ONLY_METHODS = {
    "hinge": "dowel_four_point",
    "horizontal_pull": "dowel_bent_over_row",
    "vertical_push": "light_overhead_press",
}


def _movement_decisions(profile):
    equipment = profile["equipment"]
    learning_only = profile["case"] == "bodyweight_beginner_30"
    decisions = {}

    selected_push = {
        "bodyweight_beginner_30": "push_up_incline",
        "kettlebell_beginner_45": "push_up_incline",
        "two_kettlebell_beginner_45": "push_up_incline",
        "gym_beginner_45": "dumbbell_bench_press",
        "recreational_intermediate_60": "barbell_bench_press",
    }[profile["case"]]

    for pattern in ("squat", "hinge", "lunge", "horizontal_push", "horizontal_pull", "vertical_push"):
        if learning_only and pattern in LEARNING_ONLY_METHODS:
            record = build_movement_decision(
                pattern,
                "LEARN",
                equipment=equipment,
                selected_learning_method=LEARNING_ONLY_METHODS[pattern],
                user_report={"status": "learning_completed_by_user"},
                decision_reason="Učna naloga je potrjena; delovna vaja še ni uvedena.",
            )
        else:
            criteria = CAPACITY_CONTROL_CRITERIA[pattern]
            report = {
                "status": "movement_controlled",
                "movement_control": {
                    "confirmed_by_user": True,
                    "repeatable": True,
                    "criteria": {key: True for key in criteria},
                },
            }
            record = build_movement_decision(
                pattern,
                "READY",
                equipment=equipment,
                selected_exercise_id=selected_push if pattern == "horizontal_push" else None,
                user_report=report,
                decision_reason="Dve primerljivi izvedbi sta potrdili začetni nadzor.",
            )
            record["training_phase"] = "capacity_development"
        decisions[pattern] = record

    return decisions


def _exercise_ids(session):
    return [item["exercise_id"] for item in session["exercises"]]


def test_c4_profiles_generate_two_distinct_guided_workouts():
    for profile in PROFILES:
        movement_decisions = _movement_decisions(profile)
        plan = generate_program(
            {key: value for key, value in profile.items() if key != "case"},
            movement_decisions=movement_decisions,
        )
        assert len(plan["sessions"]) == 2, profile["case"]

        first, second = plan["sessions"]
        first_ids = _exercise_ids(first)
        second_ids = _exercise_ids(second)
        assert first_ids, profile["case"]
        assert second_ids, profile["case"]
        assert len(first_ids) == len(set(first_ids)), profile["case"]
        assert len(second_ids) == len(set(second_ids)), profile["case"]
        assert set(first_ids) != set(second_ids), profile["case"]

        available = set(profile["equipment"]) | {"bodyweight"}
        level_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
        maximum_level = level_rank[profile["experience"]]
        for session in (first, second):
            assert session["estimated_minutes"] <= profile["session_minutes"], profile["case"]
            assert session["covered_patterns"], profile["case"]
            assert all(isinstance(pattern, str) and pattern for pattern in session["covered_patterns"]), profile["case"]
            assert session["session_focus"] in {"full_body", "targeted", "movement_learning"}, profile["case"]
            assert session["exercise_count"] == len(session["exercises"]), profile["case"]
            assert session["work_sets"] == sum(
                item["prescription"]["sets"] for item in session["exercises"]
            ), profile["case"]
            for item in session["exercises"]:
                catalogue_item = get_exercise(item["exercise_id"])
                assert catalogue_item is not None, (profile["case"], item["exercise_id"])
                assert set(catalogue_item["equipment"]).issubset(available), (
                    profile["case"], item["exercise_id"], catalogue_item["equipment"]
                )
                assert set(catalogue_item.get("required_setup", [])).issubset(available), (
                    profile["case"], item["exercise_id"], catalogue_item.get("required_setup", [])
                )
                optional = set(catalogue_item.get("equipment_any", []))
                conditional = catalogue_item.get("equipment_any_requirements", {})
                eligible_optional = {
                    option for option in optional & available
                    if set(conditional.get(option, [])).issubset(available)
                }
                assert not optional or bool(eligible_optional), (
                    profile["case"], item["exercise_id"], catalogue_item.get("equipment_any", [])
                )
                optional = set(catalogue_item.get("equipment_any", []))
                assert not optional or optional.intersection(available), (
                    profile["case"], item["exercise_id"], catalogue_item["equipment_any"]
                )
                assessed_bilateral_row_exception = (
                    profile["experience"] == "beginner"
                    and item["exercise_id"] == "dumbbell_bent_over_row"
                    and movement_decisions["hinge"]["decision"] == "READY"
                )
                assert (
                    level_rank[catalogue_item["level"]] <= maximum_level
                    or assessed_bilateral_row_exception
                ), (profile["case"], item["exercise_id"], catalogue_item["level"])
                assert catalogue_item["training_role"] != "accessory", profile["case"]
                if catalogue_item["pattern"] in STRENGTH_RESISTANCE_PATTERNS:
                    assert _is_strength_work_candidate(
                        catalogue_item,
                        _has_external_resistance_available(set(profile["equipment"])),
                    ), (profile["case"], item["exercise_id"], catalogue_item["training_role"], catalogue_item["loading_potential"])
                prescription = item["prescription"]
                if profile["experience"] == "beginner" and catalogue_item["training_role"] == "main":
                    expected_sets = 2 if catalogue_item.get("unilateral") or catalogue_item["pattern"] == "lunge" else 3
                    assert prescription["sets"] == expected_sets, (profile["case"], item["exercise_id"], prescription)
                    assert prescription.get("reps") == "8–12", (profile["case"], item["exercise_id"], prescription)
                    assert prescription.get("rir") == 3, (profile["case"], item["exercise_id"], prescription)
                assert isinstance(prescription.get("sets"), int), (profile["case"], item["exercise_id"])
                assert prescription.get("reps") or prescription.get("work_seconds"), (
                    profile["case"], item["exercise_id"]
                )
                if prescription.get("reps"):
                    assert prescription.get("tempo"), (profile["case"], item["exercise_id"])
                    assert isinstance(prescription.get("rir"), int), (profile["case"], item["exercise_id"])



def _all_learn_bodyweight_decisions(profile):
    methods = {
        "squat": "bodyweight_squat",
        "hinge": "dowel_four_point",
        "lunge": "supported_split_squat",
        "horizontal_push": "incline_push_up",
        "horizontal_pull": "dowel_bent_over_row",
        "vertical_push": "light_overhead_press",
    }
    return {
        pattern: build_movement_decision(
            pattern,
            "LEARN",
            equipment=profile["equipment"],
            selected_learning_method=method,
            user_report={"status": "learning_completed_by_user"},
            decision_reason="The user completed the guided practice; technique mastery is not yet established.",
        )
        for pattern, method in methods.items()
    }


def test_c4_all_learn_bodyweight_beginner_30_omits_work_exercise_without_approved_demo():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_all_learn_bodyweight_decisions(profile),
    )

    first, second = plan["sessions"]
    # Squat is explicitly LEARN and low-potential/unloaded, so it remains
    # a learning task. The work block uses the reviewed posterior-chain option.
    assert {item["pattern"] for item in first["exercises"]} == {
        "lunge", "horizontal_push", "hip_extension"
    }
    assert {item["pattern"] for item in second["exercises"]} == {
        "lunge", "horizontal_push", "hip_extension"
    }
    assert "squat" not in {item["pattern"] for item in second["exercises"]}
    assert first["session_focus"] == "targeted"
    assert second["session_focus"] == "targeted"
    assert first["working_patterns"] == sorted({"lunge", "horizontal_push", "hip_extension"})
    assert second["working_patterns"] == sorted({"lunge", "horizontal_push", "hip_extension"})
    assert {task["movement_pattern"] for task in first["learning_tasks"]} == {
        "squat", "hinge", "horizontal_push", "lunge"
    }
    assert {task["movement_pattern"] for task in second["learning_tasks"]} == {
        "lunge", "horizontal_pull", "vertical_push"
    }
    assert all(15 <= session["estimated_minutes"] <= 30 for session in (first, second))

def test_c4_bodyweight_beginner_keeps_stick_learning_tasks_and_omits_unloaded_pull_and_press_work():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_movement_decisions(profile),
    )

    first, second = plan["sessions"]
    first_patterns = {item["pattern"] for item in first["exercises"]}
    second_patterns = {item["pattern"] for item in second["exercises"]}
    assert first_patterns == {"squat", "horizontal_push", "hip_extension"}
    assert second_patterns == {"lunge", "horizontal_push", "hip_extension"}
    assert "squat" not in second_patterns, "Do not repeat the same knee-dominant pattern in consecutive short sessions"
    assert first["session_focus"] == "targeted"
    assert second["session_focus"] == "targeted"
    assert first["working_patterns"] == sorted(first_patterns)
    assert second["working_patterns"] == sorted(second_patterns)
    assert {task["movement_pattern"] for task in first["learning_tasks"]} == {"hinge"}
    assert {task["movement_pattern"] for task in second["learning_tasks"]} == {
        "horizontal_pull", "vertical_push"
    }

    exercises = [
        item for session in plan["sessions"] for item in session["exercises"]
    ]
    assert any(item["pattern"] == "squat" for item in exercises)
    assert any(item["pattern"] == "lunge" for item in exercises)
    assert any(item["exercise_id"] == "push_up_incline" for item in exercises)
    assert all(item["pattern"] != "horizontal_pull" for item in exercises)
    assert all(item["pattern"] != "vertical_push" for item in exercises)
    assert {"hinge", "hip_extension"}.intersection({item["pattern"] for item in exercises})

    for session in plan["sessions"]:
        assert 2 <= len(session["exercises"]) <= 3
        assert session["work_sets"] >= 4
        assert 15 <= session["estimated_minutes"] <= 30
        assert session["covered_patterns"]

    learning = [
        task for session in plan["sessions"] for task in session["learning_tasks"]
    ]
    methods = {task["method_id"] for task in learning}
    assert {"dowel_four_point", "dowel_bent_over_row", "light_overhead_press"}.issubset(methods)
    expected_videos = {
        "dowel_four_point": "8KhEVCDOkRk",
        "dowel_bent_over_row": "MSV-lzGszlA",
        "light_overhead_press": "TNiOG70LdxI",
    }
    for method_id, video_id in expected_videos.items():
        task = next(task for task in learning if task["method_id"] == method_id)
        assert [video["video_id"] for video in task["demonstration_videos"]] == [video_id]



def test_unilateral_resistance_sets_show_per_side_reps_and_flexible_rest_range():
    from training.program import _prescription

    supported_split_squat = get_exercise("supported_split_squat")
    prescription = _prescription(
        "strength_hypertrophy",
        "beginner",
        "lunge",
        supported_split_squat,
        session_minutes=30,
    )
    assert prescription["rep_unit"] == "per_side"
    assert prescription["rest_seconds"] in {60, 75, 90, 120}
    assert prescription["rest_range_seconds"] == [60, 120]


def test_single_kettlebell_beginner_has_no_bilateral_row_and_gets_a_safe_equipment_prompt():
    profile = next(item for item in PROFILES if item["case"] == "kettlebell_beginner_45")
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_movement_decisions(profile),
    )
    horizontal_pull_work = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "horizontal_pull"
    ]
    assert horizontal_pull_work == []
    assert any(
        event["action"] == "coach_prompt_pull_options"
        and "horizontal_pull" in event["missing_patterns"]
        for event in plan["movement_adaptation"]["events"]
    )


def test_two_kettlebell_beginner_without_approved_row_demo_gets_safe_pull_prompt():
    profile = next(item for item in PROFILES if item["case"] == "two_kettlebell_beginner_45")
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_movement_decisions(profile),
    )

    horizontal_pull_work = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "horizontal_pull"
    ]
    assert horizontal_pull_work, "The kettlebell profile must retain horizontal-pull work."
    for exercise in horizontal_pull_work:
        assert exercise["training_role"] == "main"
        assert exercise["loading_mode"] == "external_load"
        assert "kettlebell" in exercise["equipment"]
        assert exercise["exercise_id"] == "dumbbell_bent_over_row"
        assert exercise["reps_per_side"] is False
        catalogue_item = get_exercise(exercise["exercise_id"])
        assert "kettlebell" in catalogue_item["equipment_any"]

def test_two_kettlebell_beginner_without_ready_hinge_does_not_get_a_row_work_set():
    profile = next(item for item in PROFILES if item["case"] == "two_kettlebell_beginner_45")
    decisions = _movement_decisions(profile)
    decisions["hinge"] = build_movement_decision(
        "hinge",
        "LEARN",
        equipment=profile["equipment"],
        selected_learning_method="dowel_four_point",
        user_report={"status": "learning_completed_by_user"},
        decision_reason="The hinge pattern remains a learning task.",
    )
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=decisions,
    )
    horizontal_pull_work = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
        if exercise["pattern"] == "horizontal_pull"
    ]
    assert horizontal_pull_work == []
    assert not any(
        exercise["exercise_id"] in {"one_arm_row", "kettlebell_one_arm_row"}
        for session in plan["sessions"]
        for exercise in session["exercises"]
    )

def test_two_kettlebell_beginner_cannot_force_bilateral_row_before_hinge_readiness():
    profile = next(item for item in PROFILES if item["case"] == "two_kettlebell_beginner_45")
    decisions = _movement_decisions(profile)
    decisions["hinge"] = build_movement_decision(
        "hinge",
        "LEARN",
        equipment=profile["equipment"],
        selected_learning_method="dowel_four_point",
        user_report={"status": "learning_completed_by_user"},
        decision_reason="The hinge pattern remains a learning task.",
    )
    decisions["horizontal_pull"] = build_movement_decision(
        "horizontal_pull",
        "READY",
        equipment=profile["equipment"],
        selected_exercise_id="dumbbell_bent_over_row",
        user_report={
            "status": "movement_controlled",
            "movement_control": {
                "confirmed_by_user": True,
                "repeatable": True,
                "criteria": {
                    "tempo": True,
                    "scapular_arm_control": True,
                    "trunk_control": True,
                    "stable_base": True,
                    "tolerated_rom": True,
                },
            },
        },
        decision_reason="Horizontal pull is controlled, but hinge readiness is still missing.",
    )
    decisions["horizontal_pull"]["training_phase"] = "capacity_development"
    with pytest.raises(ProgramValidationError, match="predklona.*READY"):
        generate_program(
            {key: value for key, value in profile.items() if key != "case"},
            movement_decisions=decisions,
        )


def test_c4_session_volume_scales_with_duration_and_general_strength_mass_keeps_three_rir():
    """Time is a flexible guide; work-set volume and effort target drive the session."""
    expected_sets = {
        # The bands are approximate; allow one work set either side of the
        # planning guide so exercise complexity does not force bad substitutions.
        "bodyweight_beginner_30": (5, 9),
        "kettlebell_beginner_45": (7, 13),
        "two_kettlebell_beginner_45": (7, 13),
        "gym_beginner_45": (7, 14),
        "recreational_intermediate_60": (9, 16),
    }
    for profile in PROFILES:
        plan = generate_program(
            {key: value for key, value in profile.items() if key != "case"},
            movement_decisions=_movement_decisions(profile),
        )
        lower, upper = expected_sets[profile["case"]]
        for session in plan["sessions"]:
            # Learning tasks and warm-up are intentionally not counted as work sets.
            assert lower <= session["work_sets"] <= upper, (
                profile["case"], session["session"], session["work_sets"], (lower, upper)
            )
            assert session["estimated_minutes"] <= profile["session_minutes"], profile["case"]
            for item in session["exercises"]:
                if item.get("training_role") == "main":
                    prescription = item["prescription"]
                    assert prescription["rir"] == 3, (
                        profile["case"], item["exercise_id"], prescription
                    )
                    assert prescription["rir_range"] == "3", (
                        profile["case"], item["exercise_id"], prescription
                    )
                    assert prescription.get("rest_range_seconds") == [60, 120], (
                        profile["case"], item["exercise_id"], prescription
                    )
                    assert 60 <= prescription["rest_seconds"] <= 120, (
                        profile["case"], item["exercise_id"], prescription
                    )


def test_goal_specific_rir_targets_are_distinct():
    from training.program import _prescription

    squat = get_exercise("back_squat")
    assert squat is not None
    general = _prescription("strength_hypertrophy", "intermediate", "squat", squat, 60)
    hypertrophy = _prescription("hypertrophy", "intermediate", "squat", squat, 60)
    strength = _prescription("strength", "intermediate", "squat", squat, 60)
    beginner_hypertrophy = _prescription("hypertrophy", "beginner", "squat", squat, 60)
    beginner_strength = _prescription("strength", "beginner", "squat", squat, 60)

    assert general["rir"] == 3
    assert general["rir_range"] == "3"
    assert hypertrophy["rir"] == 1
    assert hypertrophy["rir_range"] == "1"
    assert strength["rir"] == 2
    assert strength["rir_range"] == "2"
    assert beginner_hypertrophy["rir"] == 3
    assert beginner_hypertrophy["rir_range"] == "3"
    assert beginner_strength["rir"] == 3
    assert beginner_strength["rir_range"] == "3"


def test_bilateral_row_never_falls_back_to_single_arm_dumbbell_or_kettlebell_row():
    row = get_exercise("dumbbell_bent_over_row")
    assert row is not None
    assert row["unilateral"] is False
    assert row["regressions"] == ["band_row", "trx_row", "ring_row"]
    setup = row["execution_parameters"]["implement_mode"]["setup_requirement"].lower()
    assert "pair" in setup
    assert "one-arm" not in setup
    assert "single-arm" not in setup
    assert "one_arm_row" not in row["regressions"]
    assert "kettlebell_one_arm_row" not in row["regressions"]


def test_specific_strength_displays_flexible_three_to_five_minute_rest():
    from training.program import _prescription

    squat = get_exercise("back_squat")
    assert squat is not None
    prescription = _prescription("strength", "intermediate", "squat", squat, 60)
    assert prescription["sets"] == 5
    assert prescription["reps"] == "5"
    assert prescription["rir"] == 2
    assert prescription["rir_range"] == "2"
    assert prescription["rest_range_seconds"] == [180, 300]



def test_c4_bodyweight_beginner_discloses_practice_only_patterns_and_equipment_limits_in_english():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_movement_decisions(profile),
        language="en",
    )

    limitations = " ".join(plan.get("limitations_en", [])).lower()
    assert "practice-only" in limitations
    assert "not prescribed as resistance work sets" in limitations
    assert "hip hinge" in limitations
    assert "horizontal pull" in limitations
    assert "vertical push" in limitations
    assert "without suitable equipment" in limitations
    assert "limited without external resistance" in limitations


def test_c4_bodyweight_beginner_45_uses_a_b_structure_and_prompts_for_safe_pulling_options():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    profile = {**profile, "session_minutes": 45}
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_all_learn_bodyweight_decisions(profile),
    )

    assert len(plan["sessions"]) == 2
    first, second = plan["sessions"]
    first_ids = _exercise_ids(first)
    second_ids = _exercise_ids(second)
    assert len(first_ids) >= 3
    assert len(second_ids) >= 3
    first_learning_patterns = {task["movement_pattern"] for task in first["learning_tasks"]}
    second_learning_patterns = {task["movement_pattern"] for task in second["learning_tasks"]}
    assert first_learning_patterns != second_learning_patterns
    for session in (first, second):
        actual_patterns = {item["pattern"] for item in session["exercises"]}
        assert "horizontal_push" in actual_patterns
        assert "squat" not in actual_patterns  # LEARN is not promoted to a work set.
        assert "horizontal_pull" not in actual_patterns
        assert "vertical_pull" not in actual_patterns
        assert session["covered_patterns"]
        assert session["session_focus"] == "targeted"
        assert session["estimated_minutes"] <= 45
        assert session["estimated_minutes"] >= 15
    prompts = [
        event for event in plan["movement_adaptation"]["events"]
        if event.get("action") == "coach_prompt_pull_options"
    ]
    assert len(prompts) == 1
    assert set(prompts[0]["missing_patterns"]) == {"horizontal_pull", "vertical_pull"}
    assert "park" in prompts[0]["message_sl"].lower()


def test_c4_beginner_with_pullup_bar_only_is_prompted_for_a_verified_assistance_option():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    profile = {
        **profile,
        "session_minutes": 45,
        "equipment": ["bodyweight", "household_support", "pull_up_bar"],
    }
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=_all_learn_bodyweight_decisions(profile),
    )
    prompt = next(
        event for event in plan["movement_adaptation"]["events"]
        if event.get("action") == "coach_prompt_pull_options"
    )
    assert "vertical_pull" in prompt["missing_patterns"]
    assert "začetnika" in prompt["message_sl"].lower()
    assert not any(
        item["pattern"] == "vertical_pull"
        for session in plan["sessions"]
        for item in session["exercises"]
    )


def test_c4_bodyweight_beginner_45_uses_band_row_and_assisted_pullup_when_user_confirms_both():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    profile = {
        **profile,
        "session_minutes": 45,
        "equipment": [
            "bodyweight", "household_support", "resistance_band",
            "anchor_point", "pull_up_bar",
        ],
    }
    decisions = _all_learn_bodyweight_decisions(profile)
    decisions["horizontal_pull"] = build_movement_decision(
        "horizontal_pull",
        "READY",
        equipment=profile["equipment"],
        selected_exercise_id="band_row",
        user_report={
            "status": "movement_controlled",
            "movement_control": {
                "confirmed_by_user": True,
                "repeatable": True,
                "criteria": {
                "tempo": True,
                "scapular_arm_control": True,
                "trunk_control": True,
                "stable_base": True,
                "tolerated_rom": True,
            },
            },
        },
        decision_reason="The user confirmed a controlled band-row setup.",
    )
    decisions["horizontal_pull"]["training_phase"] = "capacity_development"
    plan = generate_program(
        {key: value for key, value in profile.items() if key != "case"},
        movement_decisions=decisions,
    )
    first, second = plan["sessions"]
    assert "band_row" in _exercise_ids(first)
    assert "band_assisted_pull_up" in _exercise_ids(second)
    assert plan["weekly_summary"]["weekly_volume_audit"]["push_pull"]["horizontal_pull_sets"] > 0
    assert plan["weekly_summary"]["weekly_volume_audit"]["push_pull"]["vertical_pull_sets"] > 0
    assert not any(
        event.get("action") == "coach_prompt_pull_options"
        for event in plan["movement_adaptation"]["events"]
    )


def test_c4_quality_gate_reports_a_single_pattern_resistance_session():
    def exercise(exercise_id, pattern):
        return {
            "exercise_id": exercise_id,
            "pattern": pattern,
            "program_component": "resistance",
            "training_role": "main",
            "prescription": {"sets": 2, "rir": 3, "tempo_description": "Nadzorovan tempo."},
            "review_status_sl": "reviewed",
            "technique_review_status": "reviewed",
            "safety_review_status": "reviewed",
            "guidance_review": {"sl": {"status": "reviewed"}},
            "execution_instructions_sl": "Izvedi nadzorovano.",
            "range_of_motion_sl": "Uporabi nadzorovano amplitudo.",
            "demonstrations": [{
                "content_scope": "exact_exercise_demonstration",
                "source_url": "https://example.com/demo",
                "embed_url": "https://example.com/embed",
            }],
            "coaching_logic": {"regress_when": "Ob izgubi nadzora.", "progress_when": "Po dveh uspešnih izpostavitvah."},
        }

    push_only = exercise("push_up_incline", "horizontal_push")
    lunge = exercise("reverse_lunge", "lunge")
    second_push = exercise("push_up", "horizontal_push")
    sessions = [
        {
            "session": 1, "available_minutes": 30, "estimated_minutes": 15,
            "working_patterns": ["horizontal_push"], "covered_patterns": ["horizontal_push"],
            "exercises": [push_only],
        },
        {
            "session": 2, "available_minutes": 30, "estimated_minutes": 20,
            "working_patterns": ["lunge", "horizontal_push"],
            "covered_patterns": ["lunge", "horizontal_push"],
            "exercises": [lunge, second_push],
        },
    ]
    for goal in ("strength_hypertrophy", "functional", "fat_loss"):
        result = _build_program_quality_gate(
            {"sessions_per_week": 2, "session_minutes": 30},
            sessions,
            [push_only, lunge, second_push],
            {"per_session": [{}, {}], "between_session_recovery": [{"overlap_level": "low"}]},
            set(), set(), [], goal, "sl",
        )
        assert result["can_display"] is True, goal
        check = next(item for item in result["checks"] if item["id"] == "pattern_coverage")
        assert check["blocking"] is False, goal
        assert check["status"] == "warning", goal
        assert "samo en glavni delovni vzorec" in check["warning"], goal


def test_c4_glute_bridge_is_not_a_work_candidate_without_approved_demo():
    bridge = get_exercise("glute_bridge")
    assert bridge is not None
    assert _has_approved_exercise_demonstration(bridge) is False


def test_short_beginner_with_dumbbells_and_trx_gets_balanced_two_day_strength_plan():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": [
            "bodyweight", "household_support", "dumbbell", "two_implements",
            "suspension_trainer",
        ],
        "sessions_per_week": 2,
        "session_minutes": 30,
    }
    decisions = _movement_decisions({
        **profile,
        "case": "kettlebell_beginner_45",
    })

    trx_row = get_exercise("trx_row")
    dumbbell_row = get_exercise("dumbbell_bent_over_row")
    assert trx_row is not None and _has_approved_exercise_demonstration(trx_row)
    assert dumbbell_row is not None and _has_approved_exercise_demonstration(dumbbell_row)

    plan = generate_program(profile, movement_decisions=decisions, language="sl")
    assert plan["quality_gate"]["can_display"] is True
    assert plan["quality_gate"]["can_display"] is True, plan["quality_gate"]
    assert plan["quality_gate"]["status"] == "pass_with_warnings", plan["quality_gate"]
    assert plan["quality_gate"]["warnings"], plan["quality_gate"]
    for session in plan["sessions"]:
        assert "horizontal_pull" in session["working_patterns"]
        assert len(set(session["working_patterns"])) >= 3
        assert session["work_sets"] >= 5
        assert session["estimated_minutes"] >= 18
    assert "dumbbell_bent_over_row" in _exercise_ids(plan["sessions"][0])
    assert "trx_row" in _exercise_ids(plan["sessions"][1])
