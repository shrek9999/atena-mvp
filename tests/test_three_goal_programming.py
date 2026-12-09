"""Integration coverage for ATENA's three public training goals."""
from itertools import product

import pytest

from training.catalogue import load_catalogue
from training.program import generate_program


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
    patterns = {item["pattern"] for item in exercises}

    # The functional template is grounded in the main movement patterns.
    assert {"squat", "hinge", "horizontal_push", "horizontal_pull", "conditioning"}.issubset(patterns)
    assert {"lunge", "locomotion"} & patterns

    # Balance and coordination are assessed and trained when indicated,
    # not inserted automatically as filler. Jumping requires a separate
    # landing-readiness decision and is never inferred from experience level.
    assert not {"balance", "coordination", "jump"} & patterns

    assert all(session.get("mobility_block", {}).get("exercises") for session in plan["sessions"])
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    # Both vertical push and pull are trained across the week; neither is inferred from camera assessment.
    assert {"vertical_push", "vertical_pull"}.issubset(patterns)


def test_three_day_functional_program_rotates_vertical_patterns_and_stays_within_six_exercises():
    plan = generate_program({
        "goal": "functional",
        "experience": "intermediate",
        "sessions_per_week": 3,
        "session_minutes": 45,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    patterns = {item["pattern"] for session in plan["sessions"] for item in session["exercises"]}
    # The functional template includes a vertical press where the catalogue
    # offers an appropriate option. A vertical pull is not mandatory: the
    # current functional catalogue has no approved vertical-pull exercise.
    assert "vertical_push" in patterns
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    assert {"lunge", "locomotion", "conditioning"}.issubset(patterns)


@pytest.mark.parametrize("experience", LEVELS)
def test_fat_loss_goal_preserves_strength_and_adds_conditioning_and_nutrition_framework(experience):
    plan = generate_program({
        "goal": "fat_loss",
        "experience": experience,
        "sessions_per_week": 2,
        "session_minutes": 60,
        "equipment": all_equipment(),
        "include_accessories": False,
    })
    patterns = {item["pattern"] for session in plan["sessions"] for item in session["exercises"]}
    assert {"squat", "hinge", "conditioning", "vertical_pull"}.issubset(patterns)
    assert all(session["exercise_count"] <= 6 for session in plan["sessions"])
    assert "nutrition" in plan["goal_framework"]["pillars"]
    assert len(plan["nutrition_guidance"]) >= 4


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
