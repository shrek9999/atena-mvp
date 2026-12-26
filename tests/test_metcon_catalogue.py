from training.catalogue import load_catalogue
from training.metcon_catalogue import (
    METCON_CATALOGUE_VERSION,
    METCON_EXERCISE_IDS,
    METCON_MODALITIES,
    METCON_EXERCISES,
    get_metcon_candidates,
)


def test_metcon_registry_is_separate_and_matches_canonical_exercise_records():
    catalogue = load_catalogue()
    candidates = get_metcon_candidates(catalogue, include_jumps=True)
    by_id = {item["id"]: item for item in candidates}

    assert METCON_CATALOGUE_VERSION == "1.0"
    assert set(by_id) == set(METCON_EXERCISE_IDS)
    for exercise_id, item in by_id.items():
        assert item["metcon_eligible"] is True
        assert item["metcon_modality"] in METCON_MODALITIES
        assert item["metcon_rpe_target_range"] == "7–8"
        assert item["metcon_formats"]
        assert item["metcon_scale_source"] == "canonical_exercise_regressions"
        assert set(item["metcon_requires_patterns"]) == set(
            METCON_EXERCISES[exercise_id]["required_patterns"]
        )


def test_landing_demanding_metcon_options_are_gated_by_default():
    catalogue = load_catalogue()
    default_candidates = get_metcon_candidates(catalogue)
    default_ids = {item["id"] for item in default_candidates}

    assert "box_jump" not in default_ids
    assert "squat_jump" not in default_ids
    assert "jump_rope" not in default_ids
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
    )
    assert {item["id"] for item in candidates} == {"air_squat", "burpee", "sled_push"}
