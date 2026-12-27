import json
from pathlib import Path

import pytest

from training.movement_coaching import PATTERN_DEFINITIONS
from training.catalogue import (
    CatalogueValidationError,
    get_exercise,
    get_exercises,
    has_reviewed_guidance,
    load_catalogue,
    validate_catalogue,
)


PILOT_SLOVENIAN_EXERCISE_IDS = {
    "air_squat", "squat_goblet", "supported_squat",
    "supported_split_squat", "reverse_lunge",
    "bodyweight_hip_hinge", "romanian_deadlift",
    "push_up_incline", "push_up", "dumbbell_floor_press",
    "band_row", "dumbbell_bent_over_row", "trx_row", "barbell_bent_over_row",
    "band_overhead_press", "overhead_press", "plate_overhead_press", "pike_push_up",
    "glute_bridge", "pull_up",
}


def test_slovenian_catalogue_uses_agreed_predklon_terminology():
    catalogue = load_catalogue()
    assert all(
        "kolčni pregib" not in json.dumps(item, ensure_ascii=False).lower()
        for item in catalogue
    )
    pigeon = get_exercise("elevated_pigeon_hinge")
    assert "Predklon izvedi počasi" in pigeon["cues"][-1]


def test_catalogue_loads_and_has_unique_ids():
    records = load_catalogue()
    assert len(records) >= 20
    assert len({item["id"] for item in records}) == len(records)


def test_curated_metcon_catalogue_marks_core_and_additional_movements():
    records = {item["id"]: item for item in load_catalogue()}
    core = {
        "air_squat", "squat_goblet", "step_up_intervals", "box_jump", "burpee",
        "jump_rope", "barbell_thruster", "sled_push", "kettlebell_swing", "walking_lunge",
    }
    additional = {
        "farmer_carry", "mountain_climber", "shuttle_run", "squat_jump", "jumping_jacks",
    }
    assert core | additional <= records.keys()
    assert all(records[item]["metcon_eligible"] is True for item in core | additional)
    assert all(records[item]["metcon_priority"] == "core" for item in core)
    assert all(records[item]["metcon_priority"] == "additional" for item in additional)
    assert all("functional_fitness" in records[item]["training_purposes"] for item in core | additional)
    assert records["jumping_jacks"]["canonical_language"] == "en"
    assert records["jumping_jacks"]["review_status_en"] == "reviewed"
    assert records["jumping_jacks"]["review_status_sl"] == "needs_review"


def test_every_exercise_has_required_coaching_and_progression_metadata():
    for item in load_catalogue():
        assert item["cues"], item["id"]
        assert item["common_errors"], item["id"]
        assert item["regressions"], item["id"]
        assert item["progressions"], item["id"]
        assert item["warnings"], item["id"]


def test_approved_slovenian_guidance_always_includes_range_of_motion():
    for item in load_catalogue():
        if item["review_status_sl"] in {"reviewed", "approved"}:
            guidance = item.get("range_of_motion_guidance_sl")
            assert item.get("range_of_motion") or (
                isinstance(guidance, dict) and guidance.get("target_range")
            ), item["id"]
            assert has_reviewed_guidance(item, "sl"), item["id"]
    for exercise_id in ("farmer_carry", "dead_bug"):
        assert not has_reviewed_guidance(get_exercise(exercise_id), "sl")

def test_air_squat_has_distinct_range_guidance_and_a_real_safety_warning():
    item = get_exercise("air_squat")
    assert "too easy for hypertrophy" not in " ".join(item["warnings_en"]).lower()
    assert "stop if you feel pain or lose balance" in " ".join(item["warnings_en"]).lower()
    assert "stop before your heels lift" in item["range_of_motion_en"].lower()
    assert "keep the whole foot in contact" not in item["range_of_motion_en"].lower()


def test_unloaded_glute_bridge_safety_does_not_refer_to_external_load():
    item = get_exercise("glute_bridge")
    warning = " ".join(item["warnings_en"]).lower()
    assert "load securely" not in warning
    assert "non-slip surface" in warning
    assert item["warnings_en"] == item["safety_guidance_en"]


def test_duplicate_ids_are_rejected():
    item = load_catalogue()[0]
    with pytest.raises(CatalogueValidationError, match="Podvojen ID"):
        validate_catalogue([item, item])


def test_missing_fields_are_rejected():
    with pytest.raises(CatalogueValidationError, match="nima polj"):
        validate_catalogue([{"id": "incomplete"}])


def test_hypertrophy_defaults_to_multi_joint_exercises():
    records = get_exercises(goal="hypertrophy")
    assert records
    assert all(not item["single_joint"] for item in records)


def test_single_joint_accessories_are_opt_in():
    default = get_exercises(goal="hypertrophy")
    expanded = get_exercises(goal="hypertrophy", include_accessories=True)
    assert any(item["single_joint"] for item in expanded)
    assert not any(item["single_joint"] for item in default)


def test_equipment_filter_does_not_return_unavailable_gear():
    records = get_exercises(goal="hypertrophy", equipment={"dumbbell", "bench"})
    assert records
    assert all(set(item["equipment"]).issubset({"dumbbell", "bench", "bodyweight"}) for item in records)
    assert all(not item["equipment_any"] or set(item["equipment_any"]) & {"dumbbell", "bench", "bodyweight"} for item in records)


def test_pattern_filter_supports_lunge_variants():
    records = get_exercises(goal="hypertrophy", patterns={"lunge"})
    ids = {item["id"] for item in records}
    assert {"split_squat", "supported_split_squat", "reverse_lunge", "forward_lunge", "rear_foot_elevated_split_squat", "atg_split_squat", "walking_lunge"} <= ids
    assert "lateral_lunge" not in ids


def test_lookup_returns_none_for_unknown_id():
    assert get_exercise("not_a_real_exercise") is None


def test_explicit_progression_ids_resolve_to_valid_same_pattern_work_exercises():
    records = load_catalogue()
    by_id = {item["id"]: item for item in records}
    linked = [item for item in records if item.get("progression_ids")]
    assert linked
    for item in linked:
        for target_id in item["progression_ids"]:
            target = by_id[target_id]
            assert target["pattern"] == item["pattern"]
            allowed_roles = {item["training_role"]}
            if item["training_role"] == "mobility":
                allowed_roles.add("main")
            assert target["training_role"] in allowed_roles


def test_progression_ids_reject_unknown_and_cross_pattern_targets():
    records = load_catalogue()
    air_squat = next(item for item in records if item["id"] == "air_squat")
    air_squat["progression_ids"] = ["missing_exercise"]
    with pytest.raises(CatalogueValidationError, match="neznan ID"):
        validate_catalogue(records)

    records = load_catalogue()
    air_squat = next(item for item in records if item["id"] == "air_squat")
    air_squat["progression_ids"] = ["reverse_lunge"]
    with pytest.raises(CatalogueValidationError, match="združljiva z gibalnim vzorcem in vlogo"):
        validate_catalogue(records)


def test_progression_ids_reject_non_active_or_unreviewed_targets():
    records = load_catalogue()
    by_id = {item["id"]: item for item in records}
    source = by_id["air_squat"]
    target = by_id["squat_goblet"]
    source["progression_ids"] = ["squat_goblet"]
    target["catalogue_status"] = "internal_support"
    with pytest.raises(CatalogueValidationError, match="ni javno aktivna"):
        validate_catalogue(records)

    records = load_catalogue()
    by_id = {item["id"]: item for item in records}
    by_id["air_squat"]["progression_ids"] = ["squat_goblet"]
    by_id["squat_goblet"]["review_status"] = "needs_review"
    by_id["squat_goblet"]["review_status_en"] = "needs_review"
    by_id["squat_goblet"]["guidance_review"]["en"]["status"] = "needs_review"
    with pytest.raises(CatalogueValidationError, match="nima potrjenih angleških navodil"):
        validate_catalogue(records)


def test_progression_ids_reject_main_to_mobility_role_transition():
    records = load_catalogue()
    chair_sit = next(item for item in records if item["id"] == "chair_sit_to_stand")
    chair_sit["progression_ids"] = ["ankle_knee_to_wall"]
    with pytest.raises(CatalogueValidationError, match="združljiva z gibalnim vzorcem in vlogo"):
        validate_catalogue(records)


def test_catalogue_is_json_not_python_executable_content():
    raw = json.loads(Path("training/exercises.json").read_text(encoding="utf-8"))
    assert isinstance(raw, list)



def test_any_equipment_options_accept_either_dumbbell_or_kettlebell():
    dumbbell = {item["id"] for item in get_exercises(equipment={"dumbbell"})}
    kettlebell = {item["id"] for item in get_exercises(equipment={"kettlebell"})}
    assert "squat_goblet" in dumbbell
    assert "squat_goblet" in kettlebell


def test_required_equipment_still_requires_all_items():
    records = {item["id"] for item in get_exercises(equipment={"barbell"})}
    assert "back_squat" not in records
    records_with_rack = {item["id"] for item in get_exercises(equipment={"barbell", "rack"})}
    assert "back_squat" in records_with_rack



def test_equipment_any_must_be_a_list():
    item = load_catalogue()[0]
    item["equipment_any"] = "dumbbell"
    with pytest.raises(CatalogueValidationError, match="equipment_any"):
        validate_catalogue([item])


def test_unilateral_metadata_must_be_boolean():
    item = load_catalogue()[0]
    item["unilateral"] = "yes"
    with pytest.raises(CatalogueValidationError, match="unilateral"):
        validate_catalogue([item])



def test_every_catalogue_entry_has_scaling_and_role_metadata():
    for item in load_catalogue():
        assert item["loading_potential"] in {"low", "moderate", "high"}, item["id"]
        assert item["training_role"] in {"main", "accessory", "mobility", "conditioning", "stability", "power", "skill"}, item["id"]
        assert item["catalogue_status"] in {"active", "internal_support", "legacy_inactive"}, item["id"]
        assert isinstance(item.get("time_based", False), bool), item["id"]


def test_reaching_squat_is_a_functional_learning_drill_not_a_strength_work_set():
    item = get_exercise("reaching_squat")
    assert item["training_role"] == "main"
    assert "strength" not in item["goals"]
    assert "hypertrophy" not in item["goals"]
    assert "fat_loss" not in item["goals"]


def test_bent_over_row_supports_dumbbell_and_kettlebell_implements():
    row = get_exercise("dumbbell_bent_over_row")
    assert set(row["equipment_any"]) == {"dumbbell", "kettlebell"}
    assert row["execution_parameters"]["implement_mode"]["allowed"] == ["dumbbells", "kettlebells"]
    assert row["loading_mode"] == "external_load"


def test_loaded_deep_squat_declares_mandatory_heel_support():
    item = get_exercise("loaded_deep_squat")
    assert item["required_setup"] == ["stable_heel_support"]
    assert any("heel" in cue.lower() or "peti" in cue.lower() for cue in item["cues_en"])
    assert "loaded_deep_squat" not in {
        exercise["id"] for exercise in get_exercises(goal="strength", equipment={"dumbbell", "kettlebell"})
    }


def test_internal_support_and_legacy_exercises_are_separated_from_public_selection():
    internal_ids = {
        "one_arm_row", "band_lat_pulldown", "long_lever_glute_bridge",
        "single_leg_box_squat", "kettlebell_one_arm_row",
    }
    legacy_ids = {
        "dumbbell_squat_side", "lateral_lunge", "inverted_row_table",
        "push_up_decline", "kettlebell_lateral_deadlift",
    }
    by_id = {item["id"]: item for item in load_catalogue()}
    assert len(by_id) == 128
    assert all(by_id[exercise_id]["catalogue_status"] == "internal_support" for exercise_id in internal_ids)
    assert all(by_id[exercise_id]["catalogue_status"] == "legacy_inactive" for exercise_id in legacy_ids)
    public_ids = {item["id"] for item in get_exercises(include_accessories=True, include_learning=True)}
    assert not public_ids.intersection(internal_ids | legacy_ids)
    internal_available = {
        item["id"] for item in get_exercises(include_accessories=True, include_learning=True, include_internal=True)
    }
    assert internal_ids <= internal_available
    assert not internal_available.intersection(legacy_ids)
    assert all(get_exercise(exercise_id) is not None for exercise_id in internal_ids | legacy_ids)


def test_bodyweight_hip_hinge_is_marked_as_a_low_load_skill_drill():
    item = get_exercise("bodyweight_hip_hinge")
    assert item["loading_potential"] == "low"
    assert item["training_role"] == "skill"
    assert item["id"] not in {entry["id"] for entry in get_exercises(include_accessories=True)}


def test_household_supports_enable_safe_home_variants_in_catalogue():
    available = {"bodyweight", "chair", "towel", "wall", "household_support", "household_load"}
    ids = {item["id"] for item in get_exercises(equipment=available, include_accessories=True, include_internal=True)}
    assert {"slider_leg_curl", "elevated_heel_hip_lift", "farmer_carry_bodyweight", "single_leg_box_squat"} <= ids
    assert not ids.intersection({"inverted_row_table", "kettlebell_one_arm_row"})


def test_endurance_and_mobility_pools_are_distinct_and_present():
    endurance = {item["id"] for item in get_exercises(goal="endurance")}
    mobility = {item["id"] for item in get_exercises(goal="mobility")}
    assert {"running_easy", "brisk_walking", "burpee", "jump_rope", "box_jump_intervals"} <= endurance
    assert {"hip_90_90_switch", "ankle_knee_to_wall", "deep_squat_hold", "cossack_squat", "calf_raise_full_rom", "tibialis_raise", "couch_stretch", "supine_hamstring_stretch", "doorway_pec_stretch"} <= mobility



def test_cardiorespiratory_targets_are_not_mislabelled_as_muscles():
    cardio_ids = {"running_easy", "brisk_walking", "cycling", "burpee", "sled_push", "rower_intervals"}
    for item in load_catalogue():
        if item["id"] in cardio_ids:
            assert "cardiorespiratory" in item["target_systems"]
            assert "cardiorespiratory_system" not in item["primary_muscles"]



def test_mobility_holds_and_active_repetitions_have_different_dose_types():
    assert get_exercise("deep_squat_hold")["time_based"] is True
    assert get_exercise("couch_stretch")["time_based"] is True
    assert get_exercise("hip_90_90_switch")["time_based"] is False
    assert get_exercise("cossack_squat")["time_based"] is False



def test_push_up_has_a_catalogue_backed_height_progression_and_dumbbell_row_needs_no_bench():
    push_up = get_exercise("push_up")
    assert set(push_up["regressions"]) == {"push_up_incline"}
    assert get_exercise("wall_push_up") is None
    assert any("feet-elevated" in item.lower() for item in push_up["progressions_en"])
    available = {item["id"] for item in get_exercises(equipment={"bodyweight", "household_support"})}
    assert "push_up_incline" in available
    assert "push_up_decline" not in available
    assert "one_arm_row" not in {item["id"] for item in get_exercises(goal="hypertrophy", equipment={"dumbbell"})}



def test_joint_regions_and_cardiorespiratory_systems_are_not_mislabelled_as_muscles():
    non_muscle_tags = {
        "ankle_mobility", "hip_mobility", "shoulder_mobility", "thoracic_mobility",
        "shoulders", "upper_back", "grip", "cardiorespiratory_system",
    }
    for item in load_catalogue():
        assert not (set(item["primary_muscles"]) | set(item["secondary_muscles"])) & non_muscle_tags, item["id"]
    assert get_exercise("ankle_knee_to_wall")["target_regions"] == ["ankle"]
    assert get_exercise("hip_90_90_switch")["target_regions"] == ["hip"]


def test_added_strength_side_and_atg_variants_are_available():
    records = {item["id"] for item in load_catalogue()}
    assert {
        "dead_hang", "hip_90_90_ir_isometric", "crab_reach",
        "elevated_pigeon_hinge", "straight_leg_hip_hinge", "wall_butterfly",
        "patrick_step", "reverse_nordic_curl", "sled_backward_drag",
        "front_rack_carry", "overhead_carry",
    } <= records


def test_every_exercise_has_valid_taxonomy_and_stability_metadata():
    valid_patterns = {
        "squat", "lunge", "hinge", "hip_extension", "push", "pull", "carry", "trunk_control",
        "locomotion", "conditioning", "mobility", "balance", "coordination", "accessory",
    }
    valid_stability_roles = {"primary", "supporting", "incidental", "none"}
    valid_stability_focus = {"trunk_control", "trunk_bracing", "balance", "coordination", "joint_control"}
    for item in load_catalogue():
        assert item["movement_pattern"] in valid_patterns, item["id"]
        assert item["training_purposes"], item["id"]
        assert item["stability_role"] in valid_stability_roles, item["id"]
        assert set(item["stability_focus"]) <= valid_stability_focus, item["id"]
        assert (item["stability_role"] == "none") == (not item["stability_focus"]), item["id"]


def test_reaching_squat_is_an_accessible_squat_with_supporting_stability_role():
    item = get_exercise("reaching_squat")
    assert item["movement_pattern"] == "squat"
    assert item["stability_role"] == "supporting"
    assert {"trunk_bracing", "balance", "coordination"} <= set(item["stability_focus"])
    assert {"stability", "trunk_bracing", "balance", "coordination", "skill"} <= set(item["training_purposes"])
    assert "hypertrophy" not in item["training_purposes"]
    assert "weight_plate" in item["equipment_any"]
    assert any("5 kg" in cue for cue in item["cues"])


def test_unloaded_hinge_uses_neutral_back_forward_bend_user_facing_name():
    item = get_exercise("bodyweight_hip_hinge")
    assert item["name"] == "Predklon z nevtralno hrbtenico (lastna teža)"
    assert any("nevtralnega položaja hrbtenice" in cue for cue in item["cues"])



def test_hip_hinge_catalogue_names_use_neutral_spine_language_consistently():
    expected = {
        "bodyweight_hip_hinge": "Predklon z nevtralno hrbtenico (lastna teža)",
        "supported_single_leg_rdl": "Podprti enonožni predklon z nevtralno hrbtenico",
    }
    for exercise_id, name in expected.items():
        item = get_exercise(exercise_id)
        assert item["name"] == name
        assert "ravnim hrbtom" not in item["name"].lower()


def test_catalogue_avoids_flat_back_cues_and_uses_neutral_spine_language():
    for item in load_catalogue():
        for field in ("name", "cues", "common_errors", "regressions", "progressions", "warnings"):
            values = item[field] if isinstance(item[field], list) else [item[field]]
            assert all("ravnim hrbtom" not in value.lower() for value in values), (item["id"], field)


def test_compound_and_single_joint_exercise_roles_match_their_training_function():
    for exercise_id in (
        "dumbbell_deadlift", "two_dumbbell_squat",
        "dumbbell_squat_side", "loaded_deep_squat",
    ):
        item = get_exercise(exercise_id)
        assert item["joint_type"] == "multi_joint"
        assert item["training_role"] == "main", exercise_id
    for exercise_id in ("calf_raise_full_rom", "tibialis_raise"):
        item = get_exercise(exercise_id)
        assert item["joint_type"] == "single_joint"
        assert item["training_role"] == "accessory", exercise_id


def test_controlled_lateral_step_is_a_slow_coordination_skill_not_a_power_alternative():
    step = get_exercise("controlled_lateral_step")
    assert step["training_role"] == "accessory"
    assert "power" not in step["training_purposes"]
    assert "skill" in step["training_purposes"]
    assert step["alternatives"] == []
    assert any("nadzorovanim korakom" in cue for cue in step["cues"])
    assert any("bočni prenos teže ob stabilni opori" in item.lower() for item in step["regressions"])


def test_knee_flexion_accessories_are_not_misclassified_as_hip_hinge_patterns():
    assert get_exercise("slider_leg_curl")["movement_pattern"] == "accessory"
    assert get_exercise("nordic_hamstring_curl")["movement_pattern"] == "accessory"


def test_static_stretches_do_not_claim_balance_or_stability_training():
    for exercise_id in ("couch_stretch", "supine_hamstring_stretch", "doorway_pec_stretch", "calf_wall_stretch"):
        item = get_exercise(exercise_id)
        assert item["training_purposes"] == ["mobility"]
        assert item["stability_role"] == "none"
        assert item["stability_focus"] == []


def test_low_load_trunk_control_drills_are_not_tagged_as_hypertrophy_exercises():
    for exercise_id in ("pallof_press", "dead_bug", "seated_leg_lift"):
        assert "hypertrophy" not in get_exercise(exercise_id)["training_purposes"]



def test_hip_extension_variants_are_distinct_from_the_predklon_pattern():
    for exercise_id in ("hip_thrust", "glute_bridge", "long_lever_glute_bridge", "elevated_heel_hip_lift"):
        assert get_exercise(exercise_id)["movement_pattern"] == "hip_extension"
    assert get_exercise("bodyweight_hip_hinge")["movement_pattern"] == "hinge"



def test_programme_hinge_label_uses_neutral_back_predklon_wording():
    from training.program import PATTERN_LABELS

    assert PATTERN_LABELS["hinge"] == "predklon z nevtralno hrbtenico"



def test_single_leg_balance_reach_uses_balance_and_joint_control_stability_focus():
    item = get_exercise("single_leg_balance_reach")
    assert item["stability_role"] == "primary"
    assert set(item["stability_focus"]) == {"balance", "joint_control"}



def test_purpose_filter_returns_only_exercises_with_requested_training_purpose():
    records = get_exercises(purposes={"cardiorespiratory_conditioning"})
    assert records
    assert all("cardiorespiratory_conditioning" in item["training_purposes"] for item in records)


def test_primary_and_supporting_stability_roles_are_tagged_as_stability_purpose():
    for item in load_catalogue():
        if item["stability_role"] in {"primary", "supporting"}:
            assert "stability" in item["training_purposes"], item["id"]
        else:
            assert "stability" not in item["training_purposes"], item["id"]


def test_reaching_squat_is_not_eligible_as_a_hypertrophy_stimulus_by_purpose():
    mobility = {item["id"] for item in get_exercises(goal="mobility", purposes={"mobility"})}
    hypertrophy = {item["id"] for item in get_exercises(goal="hypertrophy", purposes={"hypertrophy"})}
    assert "reaching_squat" in mobility
    assert "reaching_squat" not in hypertrophy


def test_everyday_movement_regressions_are_catalogued_with_required_supports():
    chair = get_exercise("chair_sit_to_stand")
    hinge_methods = {item["id"] for item in PATTERN_DEFINITIONS["hinge"]["learning_methods"]}
    assert chair["pattern"] == "squat"
    assert chair["level"] == "beginner"
    assert "chair" in chair["equipment_any"] or "household_support" in chair["equipment_any"]
    assert get_exercise("wall_hip_hinge") is None
    assert hinge_methods == {"dowel_four_point"}
    assert PATTERN_DEFINITIONS["hinge"]["learning_methods"][0]["learning_only"] is True


def test_verified_progression_paths_are_machine_readable_and_same_pattern():
    catalogue = load_catalogue()
    by_id = {item["id"]: item for item in catalogue}
    expected = {
        "pull_up": ["chin_up"],
        "inverted_row_table": [],
        "single_leg_rdl": [],
        "band_assisted_parallel_bar_dip": ["parallel_bar_dip"],
        "dumbbell_bench_press": ["barbell_bench_press"],
        "dumbbell_deadlift": ["romanian_deadlift"],
        "trx_row": [],
        "loaded_deep_squat": [],
        "air_squat": ["squat_goblet"],
        "squat_goblet": ["front_squat", "dumbbell_squat_front_rack"],
    }
    for exercise_id, target_ids in expected.items():
        assert by_id[exercise_id]["progression_ids"] == target_ids
        assert all(by_id[target]["pattern"] == by_id[exercise_id]["pattern"] for target in target_ids)

    # A parallel-bar dip is a vertical push, including its assisted regression.
    assert by_id["band_assisted_parallel_bar_dip"]["pattern"] == "vertical_push"
    assert by_id["parallel_bar_dip"]["pattern"] == "vertical_push"


def test_knee_flexion_alternative_is_not_mislabeled_as_hip_extension_progression():
    exercise = get_exercise("elevated_heel_hip_lift")
    assert exercise["progressions"] == ["Enonožna izvedba"]
    assert exercise["alternatives"] == ["Drsni upogib kolen"]



def test_foundational_exercises_have_structured_slovenian_range_of_motion_guidance():
    required = {
        "air_squat", "squat_goblet", "supported_squat", "chair_sit_to_stand", "single_leg_box_squat", "loaded_deep_squat", "cossack_squat",
        "bodyweight_hip_hinge", "romanian_deadlift", "supported_single_leg_rdl", "single_leg_rdl",
        "kettlebell_lateral_deadlift", "push_up", "push_up_incline", "push_up_decline", "dumbbell_bench_press",
        "band_row", "one_arm_row", "trx_row", "inverted_row_table", "kettlebell_one_arm_row", "ring_row", "overhead_press", "pike_push_up",
        "split_squat", "supported_split_squat", "reverse_lunge", "forward_lunge", "rear_foot_elevated_split_squat", "atg_split_squat", "walking_lunge", "lateral_lunge",
    }
    records = {item["id"]: item for item in load_catalogue()}
    assert required <= records.keys()
    for exercise_id in required:
        guidance = records[exercise_id].get("range_of_motion_guidance_sl")
        assert isinstance(guidance, dict), exercise_id
        assert set(guidance) == {
            "start_position", "target_range", "control_criteria", "adjustment"
        }, exercise_id
        assert all(
            isinstance(value, str) and value.strip()
            for value in guidance.values()
        ), exercise_id



def test_every_main_exercise_has_specific_range_of_motion_guidance():
    for item in load_catalogue():
        if item.get("training_role") != "main":
            continue
        assert item.get("range_of_motion", "").strip(), item["id"]
        guidance = item.get("range_of_motion_guidance_sl")
        assert isinstance(guidance, dict), item["id"]
        assert all(
            isinstance(guidance.get(field), str) and guidance[field].strip()
            for field in ("start_position", "target_range", "control_criteria", "adjustment")
        ), item["id"]


def test_every_exercise_has_reviewed_english_and_only_the_explicit_slovenian_pilot_subset():
    records = load_catalogue()
    assert len(records) == 128
    assert {item["id"] for item in records if item["review_status_sl"] == "reviewed"} == PILOT_SLOVENIAN_EXERCISE_IDS
    for item in records:
        is_pilot = item["id"] in PILOT_SLOVENIAN_EXERCISE_IDS
        assert item["canonical_language"] == "en", item["id"]
        assert item["review_status"] == "reviewed", item["id"]
        assert item["review_status_en"] == "reviewed", item["id"]
        assert item["review_status_sl"] == ("reviewed" if is_pilot else "needs_review"), item["id"]
        assert item["localization_status"] == ("reviewed" if is_pilot else "needs_review"), item["id"]
        assert item["technique_review_status"] == "reviewed", item["id"]
        assert item["safety_review_status"] == "reviewed", item["id"]
        assert item["cues_en"], item["id"]
        assert item["common_errors_en"], item["id"]
        assert item["warnings_en"], item["id"]
        assert item["execution_steps_en"], item["id"]
        assert item["technique_guidance_en"]["instructions"], item["id"]
        assert item["safety_guidance_en"], item["id"]
        assert item["guidance_review"]["en"]["status"] == "reviewed", item["id"]
        assert item["guidance_review"]["sl"]["status"] == ("reviewed" if is_pilot else "needs_review"), item["id"]
        assert has_reviewed_guidance(item, "en"), item["id"]
        assert has_reviewed_guidance(item, "sl") is is_pilot, item["id"]
        if is_pilot:
            assert item["execution_steps_sl"] and item["cues"] and item["common_errors"] and item["warnings"], item["id"]


def test_language_specific_catalogue_filter_excludes_unreviewed_guidance(tmp_path):
    records = load_catalogue()
    blocked_id = "front_squat"
    blocked = next(item for item in records if item["id"] == blocked_id)
    assert blocked["review_status_sl"] == "needs_review"
    path = tmp_path / "exercises.json"
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")

    english_ids = {item["id"] for item in get_exercises(path=path, language="en", include_learning=True)}
    slovenian_ids = {item["id"] for item in get_exercises(path=path, language="sl", include_learning=True)}
    assert blocked_id in english_ids
    assert blocked_id not in slovenian_ids
    assert slovenian_ids == PILOT_SLOVENIAN_EXERCISE_IDS


def test_full_catalogue_mapping_covers_all_128_exercises_and_loading_metadata():
    records = load_catalogue()
    assert len(records) >= 128
    assert len({item["id"] for item in records}) == len(records)
    for item in records:
        assert item["pattern"], item["id"]
        assert item["movement_pattern"], item["id"]
        assert item["movement_family"], item["id"]
        assert item["training_role"] in {
            "main", "accessory", "mobility", "conditioning", "stability", "power", "skill"
        }, item["id"]
        assert item["loading_mode"] in {
            "external_load", "mixed", "bodyweight_or_fixed_environment"
        }, item["id"]
        assert item["loading_potential"] in {"low", "moderate", "high"}, item["id"]
        assert isinstance(item["unilateral"], bool), item["id"]
        assert item["training_purposes"], item["id"]
        assert item["equipment"] or item["equipment_any"], item["id"]


def test_catalogue_rejects_unknown_loading_mode():
    records = load_catalogue()
    records[0]["loading_mode"] = "unloaded_skill"
    with pytest.raises(CatalogueValidationError, match="loading_mode"):
        validate_catalogue(records)


def test_external_load_mode_must_declare_a_real_external_implement():
    records = load_catalogue()
    item = next(item for item in records if item["loading_mode"] == "external_load")
    item["equipment"] = ["bodyweight"]
    item["equipment_any"] = []
    with pytest.raises(CatalogueValidationError, match="zunanji upor"):
        validate_catalogue(records)


def test_catalogue_rejects_unknown_program_pattern_and_movement_family():
    records = load_catalogue()
    records[0]["pattern"] = "balance_skill"
    with pytest.raises(CatalogueValidationError, match="pattern"):
        validate_catalogue(records)

    records = load_catalogue()
    records[0]["movement_family"] = "miscellaneous"
    with pytest.raises(CatalogueValidationError, match="movement_family"):
        validate_catalogue(records)



def test_all_catalogue_rom_entries_have_an_explicit_completed_editorial_review():
    records = load_catalogue()
    assert len(records) == 128
    rom_texts = [item["range_of_motion_en"].strip() for item in records]
    assert all(rom_texts)
    assert len(set(rom_texts)) == len(rom_texts), "ROM guidance must be exercise-specific, not copied from a generic template"
    for item in records:
        assert item["range_of_motion_en_review_status"] == "reviewed", item["id"]
        assert "Internal content audit completed 2026-12-20" in item["range_of_motion_en_review_note"], item["id"]
        assert item["review_status_sl"] == ("reviewed" if item["id"] in PILOT_SLOVENIAN_EXERCISE_IDS else "needs_review"), item["id"]
