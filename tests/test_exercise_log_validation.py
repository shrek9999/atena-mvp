from coach_routes import _normalize_logged_exercise


def test_exercise_log_preserves_planned_target_and_execution_quality():
    entry, error = _normalize_logged_exercise({
        "exercise_id": "squat_goblet",
        "planned_sets": 3,
        "target_reps_min": 8,
        "target_reps_max": 12,
        "execution_quality": "controlled",
        "range_control": "maintained",
        "set_results": [
            {"reps": 10, "load_kg": 20, "rir": 4},
            {"reps": 10, "load_kg": 20, "rir": 3},
            {"reps": 9, "load_kg": 20, "rir": 3},
        ],
    })
    assert error is None
    assert entry["planned_sets"] == 3
    assert entry["target_reps_min"] == 8
    assert entry["target_reps_max"] == 12
    assert entry["execution_quality"] == "controlled"
    assert entry["range_control"] == "maintained"
    assert entry["rir"] == 3


def test_exercise_log_preserves_and_validates_target_rir():
    entry, error = _normalize_logged_exercise({
        "exercise_id": "barbell_bench_press",
        "planned_sets": 5,
        "target_reps_min": 5,
        "target_reps_max": 5,
        "target_rir": 2,
        "set_results": [
            {"reps": 5, "load_kg": 60, "rir": 2},
            {"reps": 5, "load_kg": 60, "rir": 2},
        ],
    })
    assert error is None
    assert entry["target_rir"] == 2

    invalid, invalid_error = _normalize_logged_exercise({
        "exercise_id": "barbell_bench_press",
        "sets_completed": 1,
        "reps_completed": 5,
        "target_rir": 0,
    })
    assert invalid is None
    assert "ciljni rir" in invalid_error.lower()


def test_exercise_log_rejects_unhashable_or_unknown_quality_value():
    entry, error = _normalize_logged_exercise({
        "exercise_id": "squat_goblet",
        "sets_completed": 3,
        "reps_completed": 10,
        "execution_quality": [],
    })
    assert entry is None
    assert "kakovosti izvedbe" in error.lower()


def test_exercise_log_rejects_invalid_target_range():
    entry, error = _normalize_logged_exercise({
        "exercise_id": "squat_goblet",
        "planned_sets": 3,
        "target_reps_min": 12,
        "target_reps_max": 8,
        "sets_completed": 3,
        "reps_completed": 10,
    })
    assert entry is None
    assert "območje ponovitev" in error.lower()


def test_exercise_log_rejects_unknown_range_control():
    entry, error = _normalize_logged_exercise({
        "exercise_id": "squat_goblet",
        "sets_completed": 3,
        "reps_completed": 10,
        "range_control": "full_medical_range",
    })
    assert entry is None
    assert "amplitude" in error.lower()


def test_exercise_log_rejects_not_applicable_range_for_a_squat():
    entry, error = _normalize_logged_exercise({
        "exercise_id": "squat_goblet",
        "sets_completed": 3,
        "reps_completed": 10,
        "range_control": "not_applicable",
    })
    assert entry is None
    assert "amplituda" in error.lower()
