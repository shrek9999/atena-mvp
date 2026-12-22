"""Tests for the six-pattern coaching registry and assessment record contract."""
import pytest

from training.movement_coaching import (
    MovementCoachingError,
    build_movement_decision,
    get_exercise_options,
    get_pattern_coaching,
    validate_pattern_registry,
)


def test_all_six_patterns_and_catalogue_links_are_valid():
    result = validate_pattern_registry()
    assert result["valid"] is True
    assert result["patterns"] == 6
    assert result["exercise_links_checked"] >= 30


def test_squat_air_squat_is_a_learning_method_not_a_mandatory_first_step():
    squat = get_pattern_coaching("squat")
    method = next(item for item in squat["learning_methods"] if item["id"] == "air_squat_counterweight")
    assert method["exercise_id"] == "air_squat"
    assert "protiutež" in method["description"]
    options = {item["id"] for item in squat["exercise_options"]}
    assert {"air_squat", "squat_goblet", "loaded_deep_squat", "back_squat", "front_squat"} <= options


def test_squat_options_are_filtered_by_experience_and_available_equipment():
    beginner = get_exercise_options("squat", equipment=["bodyweight"], experience="beginner")
    assert beginner
    assert all(item["level"] == "beginner" for item in beginner)
    assert "back_squat" not in {item["id"] for item in beginner}

    advanced = get_exercise_options(
        "squat", equipment=["barbell", "rack", "dumbbell", "kettlebell"],
        experience="advanced", goal="strength",
    )
    ids = {item["id"] for item in advanced}
    assert {"squat_goblet", "back_squat", "front_squat"} <= ids


def test_loaded_full_range_squat_is_available_as_a_main_strength_option():
    options = get_exercise_options(
        "squat",
        equipment=["bodyweight", "dumbbell", "stable_heel_support"],
        experience="intermediate",
        goal="strength_hypertrophy",
    )
    selected = {item["id"]: item for item in options}
    assert "loaded_deep_squat" in selected
    assert selected["loaded_deep_squat"]["training_role"] == "main"
    assert selected["loaded_deep_squat"]["mobility_strength"] is True


def test_hinge_learning_method_uses_only_three_dowel_contacts_and_preserves_lumbar_curve():
    hinge = get_pattern_coaching("hinge")
    method = next(item for item in hinge["learning_methods"] if item["id"] == "dowel_four_point")
    assert method["exercise_id"] is None
    assert all(term in method["description"] for term in ("trtici", "prsnem delu hrbtenice", "zadnjem delu glave"))
    assert "naravno ledveno krivino" in method["description"].lower()
    assert "palica je ne sme izravnati" in method["description"].lower()
    assert "četrta kontrolna točka" not in method["description"].lower()


def test_squat_uses_three_repetitions_and_approved_heel_support_rule():
    squat = get_pattern_coaching("squat")
    protocol = squat["learning_protocol"]
    assert protocol["repetitions"] == 3
    assert "Izvedi 3 počepe" in protocol["instruction"]
    assert "Tri ponovitve" in next(
        item["description"] for item in squat["learning_methods"] if item["id"] == "bodyweight_squat"
    )
    assert "omejena dorzalna fleksija" in protocol["adaptations"]["heel_lift"]
    assert "zavestna progresija" in protocol["adaptations"]["heel_lift"]
    assert "ne dodajaj predklona" in protocol["adaptations"]["heel_lift"]
    assert "začasno podloži pete" in protocol["adaptations"]["balance"]


def test_vertical_push_learning_is_a_very_light_overhead_press():
    pattern = get_pattern_coaching("vertical_push")
    method = next(item for item in pattern["learning_methods"] if item["id"] == "light_overhead_press")
    assert "zelo lahko breme" in method["description"].lower()
    assert "tri potiske" in method["description"].lower()
    assert "rebra ohrani nad medenico" in method["description"].lower()
    assert "dvig rok nad glavo brez bremena" not in method["description"].lower()


def test_supported_lunge_method_links_to_real_catalogue_exercise():
    lunge = get_pattern_coaching("lunge")
    method = next(item for item in lunge["learning_methods"] if item["id"] == "supported_split_squat")
    assert method["exercise"]["id"] == "supported_split_squat"
    assert "opora" in method["description"].lower()

def test_reverse_lunge_is_the_canonical_lunge_learning_method():
    lunge = get_pattern_coaching("lunge")
    method = next(item for item in lunge["learning_methods"] if item["id"] == "reverse_lunge")
    assert method["exercise"]["id"] == "reverse_lunge"
    assert "stopi z eno nogo nazaj" in method["description"].lower()
    assert "3–1–1" in method["description"]


def test_bent_over_row_learning_starts_with_a_dowel_or_broomstick_for_every_profile():
    row = get_pattern_coaching("horizontal_pull")
    assert row["task_id"] == "bent_over_row"
    assert "predklon" in row["task"]
    assert "palico ali metlo" in row["task"]
    assert "brez dodatne obremenitve" in row["task"]
    methods = {item["id"]: item for item in row["learning_methods"]}
    stick_method = methods["dowel_bent_over_row"]
    assert stick_method["learning_only"] is True
    assert stick_method["exercise_id"] is None
    assert "trtico" in stick_method["description"]
    assert set(methods) == {"dowel_bent_over_row", "scapular_coordination"}
    assert "light_one_arm_hinge_row" not in methods
    assert "scapular_coordination" in methods
    assert "samo, če" in methods["scapular_coordination"]["description"]
    option_ids = {item["id"] for item in row["exercise_options"]}
    assert "dumbbell_bent_over_row" in option_ids
    assert "barbell_bent_over_row" in option_ids
    assert "one_arm_row" not in option_ids
    assert "kettlebell_one_arm_row" not in option_ids


def test_bilateral_dumbbell_or_kettlebell_row_requires_two_implements():
    single = {item["id"] for item in get_exercise_options(
        "horizontal_pull", equipment=["kettlebell"], experience="intermediate"
    )}
    pair = {item["id"] for item in get_exercise_options(
        "horizontal_pull", equipment=["kettlebell", "two_implements"], experience="intermediate"
    )}
    assert "dumbbell_bent_over_row" not in single
    assert "dumbbell_bent_over_row" in pair


def test_equipment_filter_does_not_offer_barbell_row_without_barbell():
    options = get_exercise_options(
        "horizontal_pull", equipment=["resistance_band", "anchor_point"], experience="beginner"
    )
    ids = {item["id"] for item in options}
    assert "band_row" in ids
    assert "barbell_bent_over_row" not in ids


def test_decision_record_keeps_observations_and_user_report_separate():
    record = build_movement_decision(
        "hinge",
        "LEARN",
        observations={"spine_position": "not_observed"},
        equipment=["bodyweight"],
        implement_variant="broomstick",
        load=0,
        load_unit="kg",
        camera_views=["side"],
        capture_quality="adequate",
        confidence="medium",
        user_report={"pain": "no", "region": None},
        selected_learning_method="dowel_four_point",
        decision_reason="Najprej utrdi ohranjanje nevtralne ledvene krivine.",
    )
    assert record["assessment_version"] == "six-pattern-coaching-v1"
    assert record["observations"] == {"spine_position": "not_observed"}
    assert record["user_report"]["pain"] == "no"
    assert record["decision"] == "LEARN"
    assert record["is_diagnosis"] is False


@pytest.mark.parametrize("pattern,decision", [
    ("unknown", "READY"),
    ("squat", "PASS"),
    ("lunge", "REGRESS"),
])
def test_invalid_pattern_or_decision_is_rejected(pattern, decision):
    if pattern == "lunge":
        with pytest.raises(MovementCoachingError):
            build_movement_decision(pattern, decision, selected_exercise_id="push_up")
    else:
        with pytest.raises(MovementCoachingError):
            build_movement_decision(pattern, decision)


def test_exercise_selection_rejects_exercise_from_another_pattern():
    with pytest.raises(MovementCoachingError):
        build_movement_decision("squat", "READY", selected_exercise_id="push_up")



def test_horizontal_push_options_exclude_wall_push_up():
    coaching = get_pattern_coaching("horizontal_push")
    method_ids = {item["id"] for item in coaching["learning_methods"]}
    option_ids = {item["id"] for item in coaching["exercise_options"]}
    assert "wall_push_up" not in method_ids
    assert "wall_push_up" not in option_ids
    assert "incline_push_up" in method_ids
    assert "push_up_incline" in option_ids



def test_band_row_is_not_offered_without_a_safe_anchor_point():
    options = get_exercise_options(
        "horizontal_pull", equipment=["resistance_band"], experience="beginner"
    )
    assert "band_row" not in {item["id"] for item in options}
