from training.catalogue import get_exercises, load_catalogue
from training.metcon_catalogue import (
    METCON_CATALOGUE_VERSION,
    METCON_EXERCISE_IDS,
    METCON_MODALITIES,
    METCON_EXERCISES,
    get_metcon_candidates,
)


def test_metcon_registry_is_separate_and_matches_canonical_exercise_records():
    catalogue = load_catalogue()
    candidates = get_metcon_candidates(
        catalogue, include_jumps=True, include_power=True, strict=True
    )
    by_id = {item["id"]: item for item in candidates}

    assert METCON_CATALOGUE_VERSION == "1.1"
    assert set(by_id) == set(METCON_EXERCISE_IDS)
    for exercise_id, item in by_id.items():
        assert item["metcon_eligible"] is True
        assert item["metcon_modality"] in METCON_MODALITIES
        assert item["metcon_rpe_target_range"] == "7–8"
        assert item["metcon_formats"]
        assert item["metcon_rx_source"] == "canonical_exercise_execution_guidance"
        assert item["metcon_scale_source"] == "canonical_exercise_regressions"
        assert item["metcon_progression_source"] == "canonical_exercise_progressions"
        assert item["metcon_scale"]
        assert item["metcon_progression"]
        for pattern, variants in item["metcon_allowed_regression_variants"].items():
            assert pattern in item["metcon_requires_patterns"]
            assert variants
        assert set(item["metcon_requires_patterns"]) == set(
            METCON_EXERCISES[exercise_id]["required_patterns"]
        )


def test_modality_registry_has_no_ghost_or_unimplemented_selectable_entries():
    implemented = {
        exercise_id
        for modality in METCON_MODALITIES.values()
        for exercise_id in modality["implemented_ids"]
    }
    planned = {
        exercise_id
        for modality in METCON_MODALITIES.values()
        for exercise_id in modality["planned"]
    }
    gated = {
        exercise_id
        for modality in METCON_MODALITIES.values()
        for exercise_id in modality.get("gated_ids", [])
    }
    assert implemented.issubset(METCON_EXERCISE_IDS)
    assert planned.isdisjoint(METCON_EXERCISE_IDS)
    assert gated.issubset(METCON_EXERCISE_IDS)
    assert {"kettlebell_swing", "barbell_thruster"}.issubset(gated)


def test_power_role_exercises_are_separate_from_metcon_by_default():
    catalogue = load_catalogue()
    default_candidates = get_metcon_candidates(
        catalogue, include_jumps=True, strict=True
    )
    default_ids = {item["id"] for item in default_candidates}

    assert "kettlebell_swing" not in default_ids
    assert "barbell_thruster" not in default_ids
    assert "box_jump" not in default_ids
    assert "squat_jump" not in default_ids

    # The explicit override exists for future callers that implement a separate
    # power-readiness assessment; it is not used by the current programme engine.
    assessed_candidates = get_metcon_candidates(
        catalogue, include_jumps=False, include_power=True, strict=True
    )
    assessed_ids = {item["id"] for item in assessed_candidates}
    assert {"kettlebell_swing", "barbell_thruster"}.issubset(assessed_ids)
    assert "box_jump" not in assessed_ids
    assert "squat_jump" not in assessed_ids


def test_landing_demanding_metcon_options_are_gated_by_default():
    catalogue = load_catalogue()
    default_candidates = get_metcon_candidates(catalogue, strict=True)
    default_ids = {item["id"] for item in default_candidates}

    assert "box_jump" not in default_ids
    assert "squat_jump" not in default_ids
    assert "jump_rope" not in default_ids
    assert "kettlebell_swing" not in default_ids
    assert "barbell_thruster" not in default_ids
    assert {"burpee", "step_up_intervals", "mountain_climber"}.issubset(default_ids)


def test_metcon_registry_marks_unimplemented_basic_modalities_as_planned_not_selectable():
    assert METCON_MODALITIES["cyclic_cardio"]["status"] == "partial"
    assert METCON_MODALITIES["cyclic_cardio"]["implemented_ids"] == []
    assert {"rower", "air_bike", "running", "incline_walking"}.issubset(
        set(METCON_MODALITIES["cyclic_cardio"]["planned"])
    )
    assert "sled_pull" in METCON_MODALITIES["sled"]["planned"]
    assert {"push_press", "wall_ball"}.issubset(
        set(METCON_MODALITIES["loaded_dynamic"]["planned"])
    )


def test_metcon_candidate_filter_respects_allowed_ids():
    catalogue = load_catalogue()
    candidates = get_metcon_candidates(
        catalogue,
        allowed_ids={"air_squat", "burpee", "sled_push"},
        strict=True,
    )
    assert {item["id"] for item in candidates} == {"air_squat", "burpee", "sled_push"}


def test_language_filtered_metcon_registry_skips_unreviewed_records_without_fallback():
    sl_catalogue = get_exercises(
        include_accessories=True,
        include_learning=True,
        include_internal=True,
        language="sl",
    )
    candidates = get_metcon_candidates(sl_catalogue)
    candidate_ids = {item["id"] for item in candidates}

    assert candidate_ids == {"squat_goblet", "air_squat"}
    assert "farmer_carry" not in candidate_ids
    assert "dead_bug" not in candidate_ids
    assert all(item.get("review_status_sl") == "reviewed" for item in candidates)
