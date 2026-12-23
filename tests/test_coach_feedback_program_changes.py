"""Regression tests for goal specificity and feedback-driven next-session changes."""
from training.program import generate_program
from training.movement_coaching import build_movement_decision


EQUIPMENT = [
    "barbell", "rack", "dumbbell", "bench", "pull_up_bar",
    "kettlebell", "two_implements", "cable", "resistance_band", "box",
]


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


def profile(goal="strength", experience="beginner", **overrides):
    return {
        "goal": goal,
        "experience": experience,
        "equipment": EQUIPMENT,
        "sessions_per_week": 2,
        "session_minutes": 75,
        **overrides,
    }


def exercises(plan):
    return [item for session in plan["sessions"] for item in session["exercises"]]


def test_less_experienced_strength_and_hypertrophy_share_reps_and_effort_reserve():
    strength = generate_program(profile("strength", "beginner"))
    hypertrophy = generate_program(profile("hypertrophy", "beginner"))
    strength_squat = next(x for x in exercises(strength) if x["pattern"] == "squat")
    hypertrophy_squat = next(x for x in exercises(hypertrophy) if x["pattern"] == "squat")

    assert strength_squat["prescription"]["sets"] == (2 if strength_squat["prescription"]["rep_unit"] == "per_side" else 3)
    assert hypertrophy_squat["prescription"]["sets"] == (2 if hypertrophy_squat["prescription"]["rep_unit"] == "per_side" else 3)
    assert strength_squat["prescription"]["reps"] == "8–12"
    assert hypertrophy_squat["prescription"]["reps"] == "8–12"
    assert strength_squat["prescription"]["rir"] == hypertrophy_squat["prescription"]["rir"] == 3
    assert strength_squat["prescription"]["tempo"] == "2–1–1–0"
    assert hypertrophy_squat["prescription"]["tempo"] == "2–1–1–0"


def test_endurance_is_a_distinct_conditioning_program_not_a_strength_template():
    strength = generate_program(profile("strength", "intermediate"))
    endurance = generate_program(profile("endurance", "intermediate"))
    strength_patterns = {x["pattern"] for x in exercises(strength)}
    endurance_patterns = {x["pattern"] for x in exercises(endurance)}

    assert "squat" in strength_patterns and "hinge" in strength_patterns
    assert "locomotion" in endurance_patterns
    assert "conditioning" in endurance_patterns
    assert endurance_patterns != strength_patterns


def test_single_easy_feedback_holds_until_two_comparable_exposures_are_logged():
    base = generate_program(profile("strength", "intermediate"))
    adapted = generate_program(
        profile("strength", "intermediate"),
        feedback={
            "difficulty": "easy",
            "completed": True,
            "discomfort": "no",
            "recovery": "normal",
        },
    )
    before = {x["exercise_id"]: x["prescription"] for x in exercises(base)}
    after = {x["exercise_id"]: x["prescription"] for x in exercises(adapted)}

    assert {
        exercise_id: (item.get("reps"), item.get("work_seconds"), item.get("sets"))
        for exercise_id, item in before.items()
    } == {
        exercise_id: (item.get("reps"), item.get("work_seconds"), item.get("sets"))
        for exercise_id, item in after.items()
    }
    assert adapted["feedback_applied"]["difficulty"] == "easy"
    assert adapted["methodology"]["last_session_adjustment"] == "hold_pending_two_comparable_exposures"


def test_hard_feedback_changes_next_prescription_and_explains_why():
    base = generate_program(profile("strength", "intermediate"))
    adapted = generate_program(
        profile("strength", "intermediate"),
        feedback={
            "difficulty": "hard",
            "completed": True,
            "discomfort": "no",
            "recovery": "normal",
        },
    )
    before = {x["exercise_id"]: x["prescription"] for x in exercises(base)}
    after = {x["exercise_id"]: x["prescription"] for x in exercises(adapted)}

    changed = [
        exercise_id for exercise_id in before
        if before[exercise_id].get("sets") != after[exercise_id].get("sets")
        or before[exercise_id].get("reps") != after[exercise_id].get("reps")
        or before[exercise_id].get("rir") != after[exercise_id].get("rir")
    ]
    assert changed
    assert all(after[item].get("adjustment_note") for item in changed)
    assert adapted["feedback_applied"]["difficulty"] == "hard"


def test_easy_and_hard_feedback_also_change_endurance_work():
    base = generate_program(profile("endurance", "intermediate"))
    easy = generate_program(
        profile("endurance", "intermediate"),
        feedback={"difficulty": "easy", "completed": True, "discomfort": "no", "recovery": "normal"},
    )
    hard = generate_program(
        profile("endurance", "intermediate"),
        feedback={"difficulty": "hard", "completed": True, "discomfort": "no", "recovery": "normal"},
    )

    def timed_work(plan):
        return {
            x["exercise_id"]: x["prescription"].get("work_seconds")
            for x in exercises(plan)
            if x["prescription"].get("work_seconds") is not None
        }

    baseline = timed_work(base)
    easier = timed_work(easy)
    harder = timed_work(hard)
    assert all(easier[key] == baseline[key] for key in baseline if key in easier)
    assert any(harder[key] < baseline[key] for key in baseline if key in harder)


def test_discomfort_still_blocks_automatic_adaptation():
    from training.program import ProgramSafetyBlock
    import pytest

    with pytest.raises(ProgramSafetyBlock):
        generate_program(
            profile("strength", "intermediate"),
            feedback={"difficulty": "hard", "completed": True, "discomfort": "yes"},
        )


def test_intermediate_bodyweight_strength_uses_cossack_squat_without_balance_hinge_substitution():
    plan = generate_program(
        profile("strength", "intermediate", equipment=["bodyweight"])
    )
    chosen = exercises(plan)
    squat = next(x for x in chosen if x["pattern"] == "squat")
    hinge = [x for x in chosen if x["pattern"] == "hinge"]

    assert squat["exercise_id"] == "cossack_squat"
    assert hinge == []
    event = next(
        item for item in plan["movement_adaptation"]["events"]
        if item.get("pattern") == "hinge"
    )
    assert event["action"] == "omitted_no_loaded_hinge_available"


def test_advanced_bodyweight_strength_uses_cossack_until_pistol_skill_is_confirmed():
    plan = generate_program(
        profile("strength", "advanced", equipment=["bodyweight"], session_minutes=90)
    )
    squat = next(x for x in exercises(plan) if x["pattern"] == "squat")
    assert squat["exercise_id"] == "cossack_squat"

    assessed = generate_program(
        profile(
            "strength", "advanced", equipment=["bodyweight"],
            session_minutes=90, pistol_squat_capable=True
        )
    )
    assessed_squat = next(x for x in exercises(assessed) if x["pattern"] == "squat")
    assert assessed_squat["exercise_id"] == "pistol_squat"
    assert assessed_squat["joint_type"] == "multi_joint"
    assert assessed_squat["reps_per_side"] is True


def test_strength_and_hypertrophy_select_different_primary_press_variants():
    strength = generate_program(profile("strength", "intermediate"))
    hypertrophy = generate_program(profile("hypertrophy", "intermediate"))
    strength_press = next(x for x in exercises(strength) if x["pattern"] == "horizontal_push")
    hypertrophy_press = next(x for x in exercises(hypertrophy) if x["pattern"] == "horizontal_push")

    assert strength_press["exercise_id"] == "barbell_bench_press"
    assert hypertrophy_press["exercise_id"] == "dumbbell_bench_press"


def test_strength_and_hypertrophy_select_different_hinge_variants():
    strength = generate_program(profile("strength", "intermediate"))
    hypertrophy = generate_program(profile("hypertrophy", "intermediate"))
    strength_hinge = next(x for x in exercises(strength) if x["pattern"] == "hinge")
    hypertrophy_hinge = next(x for x in exercises(hypertrophy) if x["pattern"] == "hinge")

    assert strength_hinge["exercise_id"] == "deadlift"
    assert hypertrophy_hinge["exercise_id"] == "romanian_deadlift"


def test_strength_and_hypertrophy_select_different_horizontal_pull_variants():
    strength_decisions = _ready_movement_decisions(EQUIPMENT, "barbell_bent_over_row")
    hypertrophy_decisions = _ready_movement_decisions(EQUIPMENT, "dumbbell_bent_over_row")
    strength = generate_program(
        profile("strength", "intermediate"),
        movement_decisions=strength_decisions,
    )
    hypertrophy = generate_program(
        profile("hypertrophy", "intermediate"),
        movement_decisions=hypertrophy_decisions,
    )
    strength_pull = next(x for x in exercises(strength) if x["pattern"] == "horizontal_pull")
    hypertrophy_pull = next(x for x in exercises(hypertrophy) if x["pattern"] == "horizontal_pull")

    assert strength_pull["exercise_id"] == "barbell_bent_over_row"
    assert hypertrophy_pull["exercise_id"] == "dumbbell_bent_over_row"


def test_beginner_bodyweight_strength_does_not_use_supported_single_leg_hinge_as_loaded_work():
    plan = generate_program(
        profile("strength", "beginner", equipment=["bodyweight"])
    )
    hinge = [x for x in exercises(plan) if x["pattern"] == "hinge"]

    assert hinge == []
    assert not any(
        item["exercise_id"] in {"bodyweight_hip_hinge", "supported_single_leg_rdl", "single_leg_rdl"}
        for item in exercises(plan)
    )
    assert any("obremenjene dvostranske vaje" in event.get("message", "")
               for event in plan["movement_adaptation"]["events"])


def test_dumbbell_only_program_prefers_romanian_deadlift_over_dumbbell_deadlift():
    plan = generate_program(
        profile("strength", "intermediate", equipment=["dumbbell"])
    )
    hinge = next(x for x in exercises(plan) if x["pattern"] == "hinge")
    assert hinge["exercise_id"] == "romanian_deadlift"


def test_main_squat_avoids_dumbbells_held_at_sides():
    plan = generate_program(
        profile("hypertrophy", "intermediate", equipment=["dumbbell"])
    )
    squat = next(x for x in exercises(plan) if x["pattern"] == "squat")
    assert squat["exercise_id"] in {"squat_goblet", "dumbbell_squat_front_rack"}


def test_heel_elevated_squat_requires_an_explicit_trunk_lean_or_balance_reason():
    from training.movement_coaching import build_movement_decision

    decision = build_movement_decision(
        "squat",
        "REGRESS",
        equipment=["weight_plate", "stable_heel_support"],
        selected_exercise_id="heel_elevated_squat",
        user_report={
            "status": "needs_support",
            "movement_control": {
                "heel_elevation_indicated": True,
                "heel_elevation_reason": "excessive_forward_lean",
            },
        },
        decision_reason="Začasna podpora pod petami zaradi prekomernega predklona trupa.",
    )
    plan = generate_program(
        profile("strength", "beginner", equipment=["weight_plate", "stable_heel_support"]),
        movement_decisions={"squat": decision},
    )
    squat = next(x for x in exercises(plan) if x["pattern"] == "squat")
    assert squat["exercise_id"] == "heel_elevated_squat"
    assert "5–10 cm" in " ".join(squat["cues"])


def test_carries_are_not_inserted_as_default_filler():
    plan = generate_program(profile("strength", "intermediate"))
    assert all(x["pattern"] != "carry" for x in exercises(plan))



def test_heel_elevated_squat_is_valid_for_limited_dorsiflexion():
    from training.movement_coaching import build_movement_decision

    decision = build_movement_decision(
        "squat", "REGRESS", equipment=["weight_plate", "stable_heel_support"],
        selected_exercise_id="heel_elevated_squat",
        user_report={
            "status": "needs_support",
            "movement_control": {
                "heel_elevation_indicated": True,
                "heel_elevation_reason": "limited_dorsiflexion",
            },
        },
        decision_reason="Začasna prilagoditev zaradi omejene dorzalne fleksije.",
    )
    plan = generate_program(
        profile("strength", "beginner", equipment=["weight_plate", "stable_heel_support"]),
        movement_decisions={"squat": decision},
    )
    squat = next(x for x in exercises(plan) if x["pattern"] == "squat")
    assert squat["exercise_id"] == "heel_elevated_squat"


def test_heel_elevated_squat_is_a_quad_bias_progression_for_strength_and_hypertrophy():
    from training.movement_coaching import build_movement_decision

    decision = build_movement_decision(
        "squat", "READY", equipment=["weight_plate", "stable_heel_support"],
        selected_exercise_id="heel_elevated_squat",
        user_report={
            "status": "movement_controlled",
            "movement_control": {
                "confirmed_by_user": True,
                "repeatable": True,
                "criteria": {
                    "tempo": True, "balance": True, "knee_hip_foot_control": True,
                    "lumbopelvic_control": True, "tolerated_rom": True,
                },
                "heel_elevation_indicated": True,
                "heel_elevation_reason": "quad_bias",
            },
        },
        decision_reason="Zavestna izbira različice za večji poudarek kvadricepsov.",
    )
    decision["training_phase"] = "capacity_development"
    plan = generate_program(
        profile("hypertrophy", "intermediate", equipment=["weight_plate", "stable_heel_support"]),
        movement_decisions={"squat": decision},
    )
    squat = next(x for x in exercises(plan) if x["pattern"] == "squat")
    assert squat["exercise_id"] == "heel_elevated_squat"
