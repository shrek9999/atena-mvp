"""Realistic equipment and duration stress matrix for ATENA's three public goals."""

from itertools import product

import pytest

from training.program import generate_program


VISIBLE_GOALS = [
    "strength_hypertrophy",
    "functional",
    "fat_loss",
]
EXPERIENCE_LEVELS = ["beginner", "intermediate", "advanced"]
SESSIONS_PER_WEEK = [2, 3, 4]

# These are the four equipment choices exposed by the current onboarding UI.
EQUIPMENT_PROFILES = {
    "bodyweight": ["bodyweight"],
    "free_weights": ["bodyweight", "dumbbell", "kettlebell"],
    "bands": ["bodyweight", "resistance_band"],
    "gym": [
        "bodyweight", "barbell", "dumbbell", "bench", "pull_up_bar",
        "cable", "kettlebell", "box", "resistance_band",
    ],
}


@pytest.mark.parametrize("legacy,canonical", [
    ("mobility", "functional"),
    ("endurance", "functional"),
    ("strength", "strength_hypertrophy"),
    ("hypertrophy", "strength_hypertrophy"),
])
def test_legacy_goal_values_remain_supported_as_canonical_aliases(legacy, canonical):
    from training.goals import normalize_goal

    assert normalize_goal(legacy) == canonical


@pytest.mark.parametrize(
    "goal,experience,equipment_name,equipment,sessions,duration",
    [
        (goal, experience, equipment_name, equipment, sessions, duration)
        for goal, experience, (equipment_name, equipment), sessions, duration in product(
            VISIBLE_GOALS,
            EXPERIENCE_LEVELS,
            EQUIPMENT_PROFILES.items(),
            SESSIONS_PER_WEEK,
            [30, 45, 60],
        )
    ],
)
def test_visible_profiles_work_with_realistic_equipment_and_time_choices(
    goal, experience, equipment_name, equipment, sessions, duration
):
    profile = {
        "goal": goal,
        "experience": experience,
        "sessions_per_week": sessions,
        "session_minutes": duration,
        "equipment": equipment,
        "include_accessories": False,
    }

    plan = generate_program(profile)

    assert plan["goal"] == goal, (goal, experience, equipment_name, duration)
    assert plan["experience"] == experience
    assert len(plan["sessions"]) == sessions

    available = set(equipment) | {"bodyweight"}
    for session in plan["sessions"]:
        context = (goal, experience, equipment_name, sessions, duration, session["session"])
        aerobic_extra_day = goal == "fat_loss" and session["session"] >= 3
        demo_limited = any(
            event.get("action") == "omitted_no_approved_exercise_demonstration"
            for event in (plan.get("movement_adaptation") or {}).get("events", [])
        )
        minimum_exercises = 1 if aerobic_extra_day else 2 if demo_limited else 3
        assert minimum_exercises <= len(session["exercises"]) <= 6, (context, [item["exercise_id"] for item in session["exercises"]])
        assert session["available_minutes"] == duration, context
        assert session["estimated_minutes"] <= duration, context
        for exercise in session["exercises"]:
            assert set(exercise["equipment"]).issubset(available), (
                context, exercise["exercise_id"], exercise["equipment"]
            )
            assert exercise["prescription"]["tempo"]
            assert isinstance(exercise["range_of_motion"], str)

    exercises = [
        exercise
        for session in plan["sessions"]
        for exercise in session["exercises"]
    ]
    if goal == "functional":
        # Jump movements are allowed only as curated MetCon entries, never as
        # unrequested standalone power slots.
        assert all(
            exercise["pattern"] != "jump" or exercise.get("program_component") == "metcon"
            for exercise in exercises
        )
        assert all(exercise["exercise_id"] != "lateral_shuffle" for exercise in exercises)
    if goal == "strength_hypertrophy" and experience != "advanced":
        assert all(exercise["joint_type"] == "multi_joint" for exercise in exercises)
        assert all(exercise["pattern"] not in {"trunk_stability", "anti_rotation"} for exercise in exercises)
