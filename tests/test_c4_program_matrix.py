"""C4 profile matrix: verify two distinct, catalogue-backed workouts per profile."""

from training.catalogue import get_exercise
from training.program import generate_program


FULL_GYM = [
    "barbell", "rack", "dumbbell", "bench", "pull_up_bar",
    "kettlebell", "cable", "resistance_band", "box", "anchor_point",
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


def _exercise_ids(session):
    return [item["exercise_id"] for item in session["exercises"]]


def test_c4_four_profiles_generate_two_distinct_catalogue_backed_workouts():
    for profile in PROFILES:
        plan = generate_program({key: value for key, value in profile.items() if key != "case"})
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
        for session in (first, second):
            for item in session["exercises"]:
                catalogue_item = get_exercise(item["exercise_id"])
                assert catalogue_item is not None, (profile["case"], item["exercise_id"])
                assert set(catalogue_item["equipment"]).issubset(available), (
                    profile["case"], item["exercise_id"], catalogue_item["equipment"]
                )
                optional = set(catalogue_item.get("equipment_any", []))
                assert not optional or optional.intersection(available), (
                    profile["case"], item["exercise_id"], catalogue_item["equipment_any"]
                )
                assert catalogue_item["training_role"] != "accessory", profile["case"]
                prescription = item["prescription"]
                assert isinstance(prescription.get("sets"), int), (profile["case"], item["exercise_id"])
                assert prescription.get("reps") or prescription.get("work_seconds"), (
                    profile["case"], item["exercise_id"]
                )
                if prescription.get("reps"):
                    assert prescription.get("tempo"), (profile["case"], item["exercise_id"])
                    assert isinstance(prescription.get("rir"), int), (profile["case"], item["exercise_id"])

                if profile["experience"] == "beginner":
                    assert catalogue_item["level"] != "advanced", (
                        profile["case"], item["exercise_id"], catalogue_item["level"]
                    )
                    assert item["exercise_id"] != "pike_push_up", profile["case"]


def test_c4_bodyweight_profile_does_not_invent_loaded_pull_or_press_equipment():
    profile = next(item for item in PROFILES if item["case"] == "bodyweight_beginner_30")
    plan = generate_program({key: value for key, value in profile.items() if key != "case"})
    available = set(profile["equipment"]) | {"bodyweight"}

    for session in plan["sessions"]:
        for item in session["exercises"]:
            catalogue_item = get_exercise(item["exercise_id"])
            assert set(catalogue_item["equipment"]).issubset(available)
            assert not ({"barbell", "dumbbell", "kettlebell", "cable", "resistance_band"} & set(catalogue_item["equipment"]))
