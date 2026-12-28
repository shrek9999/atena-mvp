"""ATENA v2.1 profile acceptance: generated outputs, not only unit contracts.

These are deterministic offline checks against the canonical catalogue-backed
generator. They do not call a model, external service, database, or paid API.
"""
import pytest

from training.catalogue import get_exercise, get_exercises, load_catalogue
from training.movement_coaching import build_movement_decision
from training.program import _has_approved_exercise_demonstration, generate_program


def _ready_decisions(equipment, horizontal_pull_exercise_id):
    criteria_by_pattern = {
        "squat": {"tempo", "balance", "knee_hip_foot_control", "lumbopelvic_control", "tolerated_rom"},
        "hinge": {"tempo", "hip_hinge_coordination", "spine_control", "balance", "tolerated_rom"},
        "horizontal_push": {"tempo", "shoulder_elbow_wrist_control", "trunk_control", "stable_support", "tolerated_rom"},
        "horizontal_pull": {"tempo", "scapular_arm_control", "trunk_control", "stable_base", "tolerated_rom"},
        "vertical_push": {"tempo", "overhead_control", "trunk_control", "balance", "tolerated_rom"},
        "lunge": {"tempo", "balance", "pelvis_hip_knee_foot_control", "trunk_control", "tolerated_rom"},
    }
    decisions = {}
    for pattern, criteria in criteria_by_pattern.items():
        report = {
            "status": "movement_controlled",
            "movement_control": {
                "confirmed_by_user": True,
                "repeatable": True,
                "criteria": {name: True for name in criteria},
            },
        }
        decision = build_movement_decision(
            pattern,
            "READY",
            equipment=equipment,
            selected_exercise_id=horizontal_pull_exercise_id if pattern == "horizontal_pull" else None,
            user_report=report,
            decision_reason="Synthetic test fixture: repeatable control confirmed for this pattern.",
        )
        decision["training_phase"] = "capacity_development"
        decisions[pattern] = decision
    return decisions


PROFILES = [
    pytest.param(
        {
            "goal": "functional", "experience": "beginner", "sessions_per_week": 2,
            "session_minutes": 30, "equipment": ["bodyweight", "dumbbell", "two_implements"],
        },
        "dumbbell_bent_over_row", True, id="F1-beginner-functional-pair-dumbbells",
    ),
    pytest.param(
        {
            "goal": "strength_hypertrophy", "experience": "intermediate", "sessions_per_week": 3,
            "session_minutes": 45, "equipment": ["bodyweight", "dumbbell", "kettlebell", "two_implements"],
        },
        "dumbbell_bent_over_row", True, id="F2-regular-strength-mass-dumbbell-kettlebell",
    ),
    pytest.param(
        {
            "goal": "functional", "experience": "beginner", "sessions_per_week": 2,
            "session_minutes": 30, "equipment": ["bodyweight"],
        },
        None, False, id="F3-beginner-functional-no-equipment",
    ),
    pytest.param(
        {
            "goal": "strength_hypertrophy", "experience": "intermediate", "sessions_per_week": 4,
            "session_minutes": 60,
            "equipment": [
                "bodyweight", "barbell", "rack", "bench", "pull_up_bar",
                "resistance_band", "anchor_point", "dumbbell", "kettlebell", "two_implements",
            ],
        },
        "barbell_bent_over_row", True, id="F4-regular-strength-mass-full-gym",
    ),
    pytest.param(
        {
            "goal": "functional", "experience": "beginner", "sessions_per_week": 2,
            "session_minutes": 30, "equipment": ["bodyweight", "dumbbell", "resistance_band"],
        },
        None, False, id="F5-beginner-functional-limited-equipment-no-anchor",
    ),
]


@pytest.mark.parametrize("profile,horizontal_pull_id,has_ready_screen", PROFILES)
def test_v21_f1_f5_generated_programs_pass_core_safety_and_structure(
    profile, horizontal_pull_id, has_ready_screen
):
    movement_decisions = (
        _ready_decisions(profile["equipment"], horizontal_pull_id)
        if has_ready_screen else None
    )
    if horizontal_pull_id == "dumbbell_bent_over_row":
        row = get_exercise("dumbbell_bent_over_row")
        assert row is not None
        assert row.get("demonstration_reference_id") == "barbell_bent_over_row"
        assert _has_approved_exercise_demonstration(row) is True
    plan = generate_program(profile, movement_decisions=movement_decisions, language="sl")

    assert len(plan["sessions"]) == profile["sessions_per_week"]
    assert plan["program_version"]
    assert plan["weekly_summary"]["weekly_volume_audit"]["per_session"]
    assert len(plan["weekly_summary"]["weekly_volume_audit"]["per_session"]) == profile["sessions_per_week"]
    gate = plan["quality_gate"]
    assert gate["version"] == "ATENA_PROGRAM_QUALITY_GATE_V2_1"
    assert gate["can_display"] is True
    assert len(gate["checks"]) == 8
    assert all(not item["blocking"] for item in gate["checks"])

    for session in plan["sessions"]:
        warm_up = session["warm_up"]
        assert warm_up["duration_minutes"] == session["warm_up_minutes"]
        assert [phase["id"] for phase in warm_up["phases"]] == [
            "general", "dynamic_mobility_activation", "specific_preparation"
        ]
        assert sum(phase["minutes"] for phase in warm_up["phases"]) == warm_up["duration_minutes"]
        assert warm_up["learning_and_preparation_sets_count_as_work_sets"] is False
        assert warm_up["maximum_new_patterns"] == 2

    volume_reference = plan["weekly_summary"]["weekly_volume_audit"]["methodology_v2_1_reference"]
    assert volume_reference["reference_version"] == "ATENA_MASTER_METHODOLOGY_V2_1"
    assert all(item["is_hard_quota"] is False for item in volume_reference["groups"].values())

    approved_sl_ids = {
        item["id"] for item in get_exercises(
            include_accessories=True, include_learning=True, include_internal=True, language="sl"
        )
    }
    all_exercises = [item for session in plan["sessions"] for item in session["exercises"]]
    assert all_exercises
    assert all(item["exercise_id"] in approved_sl_ids for item in all_exercises)
    assert all("one_arm_row" not in item["exercise_id"] for item in all_exercises)
    assert all(item["prescription"]["sets"] >= 1 for item in all_exercises)
    assert all(item["prescription"].get("tempo") for item in all_exercises)
    missing_rom = [item["exercise_id"] for item in all_exercises if not item.get("range_of_motion")]
    assert not missing_rom, f"Missing range-of-motion guidance: {missing_rom}"

    available = set(profile["equipment"]) | {"bodyweight"}
    for session in plan["sessions"]:
        assert session["estimated_minutes"] <= profile["session_minutes"]
        assert session["warm_up_minutes"] >= 5
        assert session["work_sets"] > 0
        for item in session["exercises"]:
            source = next(ex for ex in load_catalogue() if ex["id"] == item["exercise_id"])
            assert set(source.get("equipment", [])).issubset(available)
            assert set(item.get("equipment", [])).issubset(available)
            assert item.get("primary_muscles")
            assert "secondary_muscles" in item

    if horizontal_pull_id:
        assert any(item["exercise_id"] == horizontal_pull_id for item in all_exercises)
    else:
        assert all(item["pattern"] != "horizontal_pull" for item in all_exercises)
        events = (plan.get("movement_adaptation") or {}).get("events", [])
        assert any(
            event.get("action") in {
                "coach_prompt_pull_options",
                "omitted_no_approved_exercise_demonstration",
                "omitted_no_equipment_compatible_exercise",
            }
            and event.get("pattern", "horizontal_pull") == "horizontal_pull"
            for event in events
        )

    if profile["goal"] == "functional":
        assert any(
            item.get("program_component") == "metcon"
            for item in all_exercises
        ), "Functional training must retain its conditioning component without replacing strength work."
        assert any(
            item.get("program_component") not in {"metcon", "aerobic_intervals", "aerobic_base"}
            for item in all_exercises
        ), "MetCon must not replace resistance work."
