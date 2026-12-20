"""Programme quality acceptance matrix for ATENA's deterministic planner.

These tests validate structural coaching rules, not real-world effectiveness,
movement quality or live conversational usability.
"""
from training.catalogue import get_exercise
from training.program import generate_program
from training.movement_coaching import PATTERN_DEFINITIONS, build_movement_decision, get_exercise_options


PERSONAS = {
    "beginner": {
        "goal": "strength", "experience": "beginner", "sessions_per_week": 2,
        "session_minutes": 30, "equipment": ["bodyweight", "chair", "dumbbell"],
    },
    "occasional": {
        "goal": "strength_hypertrophy", "experience": "beginner", "sessions_per_week": 2,
        "session_minutes": 30, "equipment": ["bodyweight", "dumbbell", "chair"],
    },
    "regular_functional": {
        "goal": "functional", "experience": "intermediate", "sessions_per_week": 3,
        "session_minutes": 45,
        "equipment": ["bodyweight", "dumbbell", "kettlebell", "resistance_band",
                      "anchor_point", "pull_up_bar", "chair", "household_support"],
    },
    "mobility_limited": {
        "goal": "functional", "experience": "beginner", "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": ["bodyweight", "chair", "wall", "household_support",
                      "dumbbell", "resistance_band", "anchor_point"],
    },
    "muscle_mass": {
        "goal": "hypertrophy", "experience": "advanced", "sessions_per_week": 3,
        "session_minutes": 75,
        "equipment": ["bodyweight", "barbell", "rack", "dumbbell", "bench",
                      "pull_up_bar", "kettlebell", "cable"],
        "include_accessories": True,
    },
    "conditioning": {
        "goal": "endurance", "experience": "beginner", "sessions_per_week": 3,
        "session_minutes": 45, "equipment": ["bodyweight", "bicycle", "jump_rope", "step"],
    },
    "home_no_equipment": {
        "goal": "functional", "experience": "beginner", "sessions_per_week": 2,
        "session_minutes": 30, "equipment": ["bodyweight"],
    },
}


def _all_exercises(plan):
    return [exercise for session in plan["sessions"] for exercise in session["exercises"]]


def _by_id(plan):
    return {
        exercise["exercise_id"]: exercise
        for exercise in _all_exercises(plan)
    }


def test_all_seven_personas_receive_complete_and_equipment_compatible_programmes():
    for persona, profile in PERSONAS.items():
        plan = generate_program(profile)
        assert plan["goal"] == profile["goal"], persona
        assert plan["experience"] == profile["experience"], persona
        assert len(plan["sessions"]) == profile["sessions_per_week"], persona
        assert plan["sessions"], persona

        for session in plan["sessions"]:
            assert session["exercises"], (persona, session)
            assert session["estimated_minutes"] <= profile["session_minutes"], (persona, session)

        for exercise in _all_exercises(plan):
            catalogue_entry = get_exercise(exercise["exercise_id"])
            assert catalogue_entry is not None, (persona, exercise)
            assert set(exercise["equipment"]).issubset(
                set(profile["equipment"]) | {"bodyweight"}
            ), (persona, exercise)
            assert set(catalogue_entry["equipment"]).issubset(
                set(profile["equipment"]) | {"bodyweight"}
            ), (persona, exercise)


def test_every_programmed_exercise_has_specific_coaching_and_optional_range_guidance():
    for persona, profile in PERSONAS.items():
        plan = generate_program(profile)
        for exercise in _all_exercises(plan):
            prescription = exercise["prescription"]
            assert isinstance(prescription["sets"], int) and prescription["sets"] >= 1, (persona, exercise)
            assert isinstance(prescription["rest_seconds"], int) and prescription["rest_seconds"] >= 0
            assert prescription.get("tempo"), (persona, exercise)
            assert prescription.get("tempo_description"), (persona, exercise)
            assert isinstance(prescription.get("tempo_seconds_per_rep"), (int, float))
            assert isinstance(exercise.get("range_of_motion"), str), (persona, exercise)
            assert exercise.get("cues"), (persona, exercise)
            assert exercise.get("execution_instructions_sl") == exercise.get("cues"), (persona, exercise)
            assert exercise.get("common_errors"), (persona, exercise)
            assert isinstance(exercise.get("demonstrations"), list), (persona, exercise)
            assert exercise.get("warnings") is not None, (persona, exercise)


def test_exact_exercise_demonstrations_are_attached_only_to_the_matching_exercise():
    from training.program import _exercise_demonstrations

    burpee = _exercise_demonstrations("burpee")
    box_jump = _exercise_demonstrations("box_jump")
    thruster = _exercise_demonstrations("barbell_thruster")

    assert any(video["video_id"] == "bSDVD3HkYj8" for video in burpee)
    assert any(video["video_id"] == "Fmon15EtYjw" for video in box_jump)
    from training.catalogue import get_exercise
    for exercise_id in ("burpee", "box_jump"):
        exercise = get_exercise(exercise_id)
        assert len(exercise["execution_steps_sl"]) >= 4
        assert len(exercise["execution_steps_en"]) == len(exercise["execution_steps_sl"])
    assert all(video["video_id"] != "4cQ3A5vP_uk" for video in burpee)
    assert all(video["video_id"] != "4cQ3A5vP_uk" for video in box_jump)
    assert len(thruster) == 1
    assert thruster[0]["video_id"] == "4cQ3A5vP_uk"
    assert thruster[0]["content_scope"] == "exact_exercise_demonstration"


def test_strength_and_hypertrophy_resistance_work_keeps_a_reasonable_effort_reserve():
    for persona in ("beginner", "occasional", "muscle_mass"):
        plan = generate_program(PERSONAS[persona])
        resistance = [
            item for item in _all_exercises(plan)
            if item["exercise_category"] in {"compound", "accessory"}
        ]
        assert resistance, persona
        for exercise in resistance:
            prescription = exercise["prescription"]
            assert 1 <= prescription["sets"] <= 5, (persona, exercise)
            assert prescription.get("rir") is not None, (persona, exercise)
            assert 1 <= prescription["rir"] <= 5, (persona, exercise)


def test_unilateral_exercises_are_explicitly_prescribed_per_side():
    for persona, profile in PERSONAS.items():
        plan = generate_program(profile)
        for exercise in _all_exercises(plan):
            catalogue_entry = get_exercise(exercise["exercise_id"])
            if catalogue_entry.get("unilateral") or catalogue_entry.get("reps_per_side"):
                assert exercise["prescription"]["rep_unit"] == "per_side", (persona, exercise)


def test_programme_explains_progression_but_holds_after_one_easy_session():
    profile = PERSONAS["regular_functional"]
    baseline = generate_program(profile)
    easier = generate_program(
        profile,
        feedback={"difficulty": "easy", "completed": True, "recovery": "normal"},
    )
    base_by_id = _by_id(baseline)
    easy_by_id = _by_id(easier)
    common_ids = set(base_by_id) & set(easy_by_id)
    assert common_ids
    assert all(
        easy_by_id[key]["prescription"] == base_by_id[key]["prescription"]
        for key in common_ids
    )
    assert easier["methodology"]["last_session_adjustment"] == "hold_pending_two_comparable_exposures"
    for exercise in _all_exercises(baseline):
        logic = exercise["coaching_logic"]
        assert any("dveh izpostavitvah" in condition for condition in logic["progress_when"])
        assert len(logic["progression_order"]) >= 3
        assert "spreminjaj samo eno glavno spremenljivko naenkrat" in logic["progression_order"]
        capabilities = logic["progression_capabilities"]
        assert capabilities["repetition_step"] is True
        assert isinstance(capabilities["external_load_step"], bool)
        assert isinstance(capabilities["verified_catalogue_variant"], bool)
        assert isinstance(capabilities["parameterized_execution_step"], bool)
        assert isinstance(capabilities["manual_catalogue_step"], bool)
        if not capabilities["external_load_step"] and not capabilities["verified_catalogue_variant"] and not capabilities["parameterized_execution_step"] and not capabilities["manual_catalogue_step"]:
            assert any("ne izmišljaj" in step for step in logic["progression_order"])


def test_hard_feedback_reduces_actual_next_training_dose():
    profile = PERSONAS["regular_functional"]
    baseline = generate_program(profile)
    easier_next = generate_program(
        profile,
        feedback={"difficulty": "hard", "completed": True, "recovery": "normal"},
    )
    base_by_id = _by_id(baseline)
    hard_by_id = _by_id(easier_next)
    common_ids = set(base_by_id) & set(hard_by_id)
    assert common_ids
    assert any(
        hard_by_id[key]["prescription"] != base_by_id[key]["prescription"]
        for key in common_ids
    )
    assert any(
        "adjustment_note" in hard_by_id[key]["prescription"]
        for key in common_ids
    )


def test_poor_recovery_reduces_compound_volume_without_rewriting_the_whole_programme():
    profile = PERSONAS["regular_functional"]
    baseline = generate_program(profile)
    reduced = generate_program(
        profile,
        feedback={"difficulty": "right", "completed": True, "recovery": "poor"},
    )
    base_by_id = _by_id(baseline)
    reduced_by_id = _by_id(reduced)
    common_ids = set(base_by_id) & set(reduced_by_id)
    assert common_ids
    assert any(
        reduced_by_id[key]["prescription"]["sets"] < base_by_id[key]["prescription"]["sets"]
        for key in common_ids
    )


def _c4_movement_decisions(profile):
    equipment = set(profile["equipment"])
    has_kettlebell = "kettlebell" in equipment
    criteria_by_pattern = {
        "squat": {"tempo", "balance", "knee_hip_foot_control", "lumbopelvic_control", "tolerated_rom"},
        "hinge": {"tempo", "hip_hinge_coordination", "spine_control", "balance", "tolerated_rom"},
        "horizontal_push": {"tempo", "shoulder_elbow_wrist_control", "trunk_control", "stable_support", "tolerated_rom"},
        "horizontal_pull": {"tempo", "scapular_arm_control", "trunk_control", "stable_base", "tolerated_rom"},
        "vertical_push": {"tempo", "overhead_control", "trunk_control", "balance", "tolerated_rom"},
        "lunge": {"tempo", "balance", "pelvis_hip_knee_foot_control", "trunk_control", "tolerated_rom"},
    }
    decisions = {}
    ready_patterns = ["squat", "horizontal_push", "lunge"]
    if has_kettlebell:
        ready_patterns.extend(["hinge", "horizontal_pull", "vertical_push"])
    for pattern in ready_patterns:
        criteria = criteria_by_pattern[pattern]
        decision = build_movement_decision(
            pattern, "READY",
            user_report={
                "status": "movement_controlled",
                "movement_control": {
                    "confirmed_by_user": True,
                    "repeatable": True,
                    "criteria": {key: True for key in criteria},
                },
            },
            decision_reason=f"Ponovljiv nadzor vzorca {pattern} je potrjen.",
        )
        decision["training_phase"] = "capacity_development"
        decisions[pattern] = decision

    if not has_kettlebell:
        decisions["hinge"] = build_movement_decision(
            "hinge", "LEARN",
            user_report={"status": "needs_support"},
            selected_learning_method="dowel_four_point",
            decision_reason="Najprej utrdi koordinacijo predklona; brez zunanjega bremena ne predpisuj delovne serije predklona.",
        )
        decisions["horizontal_pull"] = build_movement_decision(
            "horizontal_pull", "UNASSESSABLE",
            user_report={"status": "not_assessed"},
            selected_learning_method="dowel_bent_over_row",
            decision_reason="Brez potrjene varne opore ali pripomočka ne izmišljaj možnosti za veslanje.",
        )
        decisions["vertical_push"] = build_movement_decision(
            "vertical_push", "UNASSESSABLE",
            user_report={"status": "not_assessed"},
            decision_reason="Za potisk nad glavo trenutno ni potrjenega zunanjega bremena.",
        )
    return decisions

C4_PROFILES = {
    "bodyweight_beginner": {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": ["bodyweight", "wall", "chair", "household_support"],
    },
    "bodyweight_regular_with_household_support": {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": ["bodyweight", "chair", "wall", "household_support"],
    },
    "kettlebell_only_beginner": {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "sessions_per_week": 2,
        "session_minutes": 45,
        "equipment": ["bodyweight", "kettlebell"],
    },
    "kettlebell_only_regular": {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": ["bodyweight", "kettlebell"],
    },
}


def test_c4_actual_programmes_cover_bodyweight_and_kettlebell_profiles(capsys):
    for persona, profile in C4_PROFILES.items():
        decisions = _c4_movement_decisions(profile)
        plan = generate_program(profile, movement_decisions=decisions)
        assert plan["goal"] == "strength_hypertrophy", persona
        assert plan["experience"] == profile["experience"], persona
        assert len(plan["sessions"]) == 2, persona

        session_ids = []
        all_exercises = []
        for session in plan["sessions"]:
            exercises = session["exercises"]
            assert session["session_focus"] in {"full_body", "targeted", "movement_learning"}, (persona, session)
            assert session["covered_patterns"], (persona, session)
            assert set(session["covered_patterns"]) == (
                {item["pattern"] for item in exercises}
                | {
                    task["movement_pattern"]
                    for task in session.get("learning_tasks", [])
                }
            ), (persona, session)
            assert 3 <= len(exercises) <= 6, (persona, session)
            ids = [item["exercise_id"] for item in exercises]
            assert len(ids) == len(set(ids)), (persona, ids)
            session_ids.append(set(ids))
            all_exercises.extend(exercises)

            for item in exercises:
                catalogue_item = get_exercise(item["exercise_id"])
                required = set(catalogue_item.get("equipment", []))
                alternatives = set(catalogue_item.get("equipment_any", []))
                available = set(profile["equipment"])
                assert required.issubset(available), (persona, item["exercise_id"], required, available)
                assert not alternatives or alternatives.intersection(available), (
                    persona, item["exercise_id"], alternatives, available
                )
                assert catalogue_item.get("training_role") != "skill", (persona, item["exercise_id"])
                assert item["prescription"].get("sets"), (persona, item)
                assert item["prescription"].get("reps") or item["prescription"].get("work_seconds"), (persona, item)

        assert session_ids[0] != session_ids[1], (persona, session_ids)
        ids = {item["exercise_id"] for item in all_exercises}
        assert "bodyweight_hip_hinge" not in ids, persona
        assert "wall_hip_hinge" not in ids, persona
        if "kettlebell" not in profile["equipment"]:
            assert decisions["hinge"]["selected_learning_method"] == "dowel_four_point", persona
            assert decisions["horizontal_pull"]["selected_learning_method"] == "dowel_bent_over_row", persona

        # These acceptance personas all use general Strength + Muscle Mass:
        # target RIR 3 is consistent across experience levels.
        assert all(item["prescription"].get("rir") == 3 for item in all_exercises), (persona, all_exercises)
        if "kettlebell" in profile["equipment"]:
            assert "overhead_press" in ids, (persona, ids)
            assert "squat_goblet" in ids, (persona, ids)
            # A loaded strength/hypertrophy hinge stays bilateral and externally
            # loaded; unilateral RDL is a balance/stability option, not its substitute.
            assert "romanian_deadlift" in ids, (persona, ids)
            assert "single_leg_rdl" not in ids, (persona, ids)
            assert "supported_single_leg_rdl" not in ids, (persona, ids)
            assert "loaded_deep_squat" not in ids, (persona, ids)
        else:
            assert not ids.intersection({
                "squat_goblet", "loaded_deep_squat", "romanian_deadlift", "single_leg_rdl", "single_leg_box_squat",
                "kettlebell_lateral_deadlift", "dumbbell_floor_press", "dumbbell_squat_front_rack",
            }), (persona, ids)
            assert ids.intersection({
                "glute_bridge", "long_lever_glute_bridge", "elevated_heel_hip_lift",
            }), (persona, ids)
            if profile["experience"] == "beginner":
                assert "air_squat" in ids, (persona, ids)
            # The single-leg box squat was intentionally removed from the
            # owner-approved active selection; retain its legacy ID only.
            assert "single_leg_box_squat" not in ids, (persona, ids)

        with capsys.disabled():
            print(f"\nC4 AUDIT — {persona}")
            for day, session in enumerate(plan["sessions"], start=1):
                summary = []
                for item in session["exercises"]:
                    rx = item["prescription"]
                    summary.append(
                        f"{item.get('name', item['exercise_id'])}: "
                        f"{rx.get('sets')}×{rx.get('reps', rx.get('work_seconds'))}, "
                        f"tempo {rx.get('tempo', '—')}, RIR {rx.get('rir', '—')}"
                    )
                print(f"  Vadba {day}: " + " | ".join(summary))


def test_no_equipment_profile_does_not_invent_a_horizontal_pull_exercise():
    plan = generate_program(PERSONAS["home_no_equipment"])
    assert "horizontal_pull" in plan["weekly_summary"]["unfilled_patterns"]
    assert all(
        set(exercise["equipment"]).issubset({"bodyweight"})
        for exercise in _all_exercises(plan)
    )
    assert any("horizontalnega potega" in item for item in plan["limitations"])


def test_reported_discomfort_blocks_programme_adaptation():
    from training.program import ProgramSafetyBlock

    try:
        generate_program(
            PERSONAS["beginner"],
            feedback={"discomfort": "yes"},
        )
    except ProgramSafetyBlock:
        return
    raise AssertionError("Reported discomfort must block automatic programme adaptation")



def test_mobility_limited_persona_adapts_only_the_assessed_squat_pattern():
    profile = PERSONAS["mobility_limited"]
    squat_decision = build_movement_decision(
        "squat",
        "REGRESS",
        user_report={"status": "needs_support"},
        selected_exercise_id="chair_sit_to_stand",
        decision_reason="Acceptance test: limited squat capacity requires a supported variation.",
    )
    adapted = generate_program(profile, movement_decisions={"squat": squat_decision})

    def exercise_ids_by_pattern(plan):
        result = {}
        for exercise in _all_exercises(plan):
            result.setdefault(exercise["pattern"], set()).add(exercise["exercise_id"])
        return result

    adapted_patterns = exercise_ids_by_pattern(adapted)

    assert adapted_patterns.get("squat") == {"chair_sit_to_stand"}
    foundational_patterns = {
        "squat", "hinge", "horizontal_push", "horizontal_pull", "vertical_push", "lunge"
    }
    assert {
        pattern for pattern in adapted_patterns if pattern in foundational_patterns
    } == {"squat"}
    # Supplementary work (e.g. vertical pull, locomotion or conditioning) may remain.
    assert any(pattern not in foundational_patterns for pattern in adapted_patterns)

    events = adapted["movement_adaptation"]["events"]
    assert any(
        event["pattern"] == "squat"
        and event["action"] == "learning_or_regression_variant_selected"
        for event in events
    )



def test_chair_sit_to_stand_is_registered_as_a_squat_learning_option():
    profile = PERSONAS["mobility_limited"]
    options = get_exercise_options(
        "squat",
        equipment=profile["equipment"],
        experience=profile["experience"],
        goal=None,
    )
    assert "chair_sit_to_stand" in {exercise["id"] for exercise in options}


def test_wall_based_push_and_hinge_tasks_are_not_valid_exercises_or_regressions():
    from training.catalogue import load_catalogue

    assert get_exercise("wall_push_up") is None
    assert get_exercise("wall_hip_hinge") is None
    hinge_methods = {item["id"] for item in PATTERN_DEFINITIONS["hinge"]["learning_methods"]}
    assert hinge_methods == {"dowel_four_point"}
    assert all(
        "wall_push_up" not in exercise.get("regressions", [])
        and "wall_push_up" not in exercise.get("progressions", [])
        and "wall_push_up" not in exercise.get("alternatives", [])
        for exercise in load_catalogue()
    )
