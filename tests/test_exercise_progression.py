from training.exercise_progression import (
    _next_progression_variant,
    apply_exercise_progression,
    recommend_exercise_progression,
)


def record(day, exercises, *, difficulty="moderate", recovery="good", completed=True,
           discomfort=False, difficulty_scope="unknown", affected_exercise_id=None):
    session = {
        "difficulty": difficulty,
        "recovery": recovery,
        "completed": completed,
        "exercises": exercises,
        "difficulty_scope": difficulty_scope,
    }
    if affected_exercise_id is not None:
        session["affected_exercise_id"] = affected_exercise_id
    if discomfort:
        session["discomfort_reported"] = True
    return {"session_date": day, "session": session}


def exercise(exercise_id, *, reps=(10, 10, 10), load=20, rir=(4, 4, 3),
             quality="controlled", tempo="followed", tempo_target="3–1–1–0",
             range_control="maintained", target=(8, 12), target_rir=3, sets=3):
    return {
        "exercise_id": exercise_id,
        "planned_sets": sets,
        "target_reps_min": target[0],
        "target_reps_max": target[1],
        "target_rir": target_rir,
        "execution_quality": quality,
        "tempo_control": tempo,
        "range_control": range_control,
        **({"tempo_target": tempo_target} if tempo_target is not None else {}),
        "set_results": [
            {"reps": rep, "load_kg": load, "rir": reserve}
            for rep, reserve in zip(reps, rir)
        ],
    }


def decision(items, exercise_id):
    return next(item for item in items if item["exercise_id"] == exercise_id)


def test_runtime_progression_selector_skips_main_to_mobility_role_mismatch(monkeypatch):
    from training import exercise_progression as engine

    source = {
        "id": "test_main",
        "pattern": "squat",
        "training_role": "main",
        "progression_ids": ["test_mobility"],
    }
    target = {
        "id": "test_mobility",
        "pattern": "squat",
        "training_role": "mobility",
        "goals": ["strength_hypertrophy"],
        "level": "beginner",
        "equipment": ["bodyweight"],
        "equipment_any": [],
        "unilateral": False,
        "catalogue_status": "active",
        "review_status_en": "reviewed",
        "technique_review_status": "reviewed",
        "safety_review_status": "reviewed",
        "guidance_review": {"en": {"status": "reviewed"}},
    }
    monkeypatch.setattr(engine, "get_exercise", lambda item_id: source if item_id == "test_main" else target)
    profile = {"goal": "strength_hypertrophy", "experience": "beginner", "equipment": ["bodyweight"]}
    assert engine._next_progression_variant("test_main", profile) is None


def test_main_exercise_does_not_progress_to_a_mobility_only_variant():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "chair", "household_support"],
    }
    target = _next_progression_variant("chair_sit_to_stand", profile)
    assert target is not None
    assert target["id"] == "air_squat"
    assert target["training_role"] == "main"


def test_mobility_reaching_squat_can_progress_to_a_main_work_squat():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight"],
    }
    target = _next_progression_variant("reaching_squat", profile)
    assert target is not None
    assert target["id"] == "air_squat"


def test_single_leg_box_squat_does_not_regress_to_goblet_squat():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "equipment": ["bodyweight", "chair", "kettlebell"],
    }
    assert _next_progression_variant("single_leg_box_squat", profile) is None


def test_advanced_single_leg_box_squat_can_progress_to_pistol_when_lunge_is_ready():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "advanced",
        "equipment": ["bodyweight", "chair"],
    }
    target = _next_progression_variant("single_leg_box_squat", profile, {"lunge"})
    assert target is not None
    assert target["id"] == "pistol_squat"


def test_bodyweight_glute_bridge_uses_a_single_leg_execution_parameter_not_a_new_default_exercise():
    from training.catalogue import get_exercise

    beginner = {"goal": "hypertrophy", "experience": "beginner", "equipment": ["bodyweight"]}
    bridge = get_exercise("glute_bridge")
    assert bridge["execution_parameters"]["leg_mode"]["default"] == "bilateral"
    assert bridge["execution_parameters"]["leg_mode"]["allowed"] == ["bilateral", "single_leg"]
    assert _next_progression_variant("glute_bridge", beginner) is None

    # The legacy long-lever variant remains available internally, not as the
    # default progression presented to every bodyweight user.
    assert get_exercise("long_lever_glute_bridge")["catalogue_status"] == "internal_support"

    program = {"sessions": [{"exercises": [{
        "exercise_id": "glute_bridge",
        "name": "Most za zadnjico",
        "pattern": "hip_extension",
        "reps_per_side": False,
        "prescription": {"sets": 3, "reps": "10–15", "tempo": "2–1–1–0", "rir": 3},
    }]}]}
    updated = apply_exercise_progression(
        program,
        [{
            "exercise_id": "glute_bridge",
            "decision": "progress_variation",
            "reason": "Two high-quality exposures.",
            "recent_execution_quality": "controlled",
            "recent_range_control": "maintained",
        }],
        profile=beginner,
        capacity_ready_patterns=set(),
    )
    exercise_result = updated["sessions"][0]["exercises"][0]
    prescription = exercise_result["prescription"]
    assert exercise_result["exercise_id"] == "glute_bridge"
    assert exercise_result["reps_per_side"] is False
    assert prescription["execution_parameter_progression"] == {
        "parameter": "leg_mode",
        "current": "bilateral",
        "suggested": "single_leg",
        "automatic": False,
        "requires_user_confirmation": "pelvic_and_trunk_control",
    }
    assert "medenico in trup" in prescription["variation_progression_guidance_sl"]
    assert "pelvis and trunk" in prescription["variation_progression_guidance_en"]


def test_heel_elevated_squat_keeps_its_support_until_user_confirms_it_is_no_longer_needed():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "equipment": ["bodyweight", "barbell", "rack", "weight_plate"],
    }
    assert _next_progression_variant("heel_elevated_squat", profile, {"squat"}) is None

    profile["heel_elevation_no_longer_needed"] = True
    target = _next_progression_variant("heel_elevated_squat", profile, {"squat"})
    assert target is not None
    assert target["id"] == "front_squat"


def test_kettlebell_only_user_has_a_squat_variant_after_goblet_squat():
    profile = {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "equipment": ["bodyweight", "kettlebell"],
    }
    target = _next_progression_variant("squat_goblet", profile)
    assert target is not None
    assert target["id"] == "dumbbell_squat_front_rack"


def test_bilateral_row_progression_requires_an_explicit_pair_of_implements(monkeypatch):
    from training import exercise_progression as engine

    original_get_exercise = engine.get_exercise
    source = {
        "id": "test_row_start",
        "pattern": "horizontal_pull",
        "training_role": "main",
        "progression_ids": ["dumbbell_bent_over_row"],
    }
    monkeypatch.setattr(
        engine,
        "get_exercise",
        lambda item_id: source if item_id == "test_row_start" else original_get_exercise(item_id),
    )
    single = {
        "goal": "strength_hypertrophy",
        "experience": "intermediate",
        "equipment": ["bodyweight", "kettlebell"],
    }
    pair = {
        **single,
        "equipment": ["bodyweight", "kettlebell", "two_implements"],
    }
    assert engine._next_progression_variant("test_row_start", single) is None
    target = engine._next_progression_variant("test_row_start", pair)
    assert target is not None
    assert target["id"] == "dumbbell_bent_over_row"


def test_progression_guidance_never_exposes_internal_catalogue_ids():
    program = {
        "sessions": [{
            "exercises": [{
                "exercise_id": "squat_goblet",
                "name": "Goblet počep",
                "prescription": {"sets": 3, "reps": "8–12", "tempo": "3–1–1–0", "rir": 3},
            }]
        }]
    }
    recommendation = [{
        "exercise_id": "squat_goblet",
        "decision": "progress_variation",
        "reason": "Dve primerljivi izvedbi.",
    }]
    updated = apply_exercise_progression(
        program,
        recommendation,
        profile={"goal": "strength_hypertrophy", "experience": "intermediate", "equipment": ["kettlebell"]},
        capacity_ready_patterns=[],
    )
    guidance = updated["sessions"][0]["exercises"][0]["prescription"]["variation_progression_guidance"]
    assert "loaded_deep_squat" not in guidance
    assert "Enoročni sprednji počep" in guidance


def test_two_positive_exposures_progress_only_the_exercise_that_responded_well():
    sessions = [
        record("2026-11-03", [
            exercise("squat_goblet", reps=(11, 11, 10), rir=(4, 4, 3)),
            exercise("push_up", reps=(8, 8, 7), rir=(1, 1, 2)),
        ]),
        record("2026-10-30", [
            exercise("squat_goblet", reps=(10, 10, 10), rir=(4, 4, 3)),
            exercise("push_up", reps=(8, 8, 8), rir=(2, 2, 2)),
        ]),
    ]
    result = recommend_exercise_progression(sessions)
    assert decision(result, "squat_goblet")["pattern"] == "squat"
    assert decision(result, "squat_goblet")["decision"] == "add_repetitions"
    assert decision(result, "push_up")["decision"] == "reduce_dose"


def test_upper_rep_limit_in_two_exposures_suggests_small_load_step_not_automatic_load_change():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", reps=(12, 12, 12), load=20, rir=(4, 4, 3))]),
        record("2026-10-30", [exercise("squat_goblet", reps=(12, 12, 12), load=20, rir=(4, 3, 3))]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "increase_load"
    assert result["recent_load_kg"] == 20
    assert "najmanjši razpoložljivi dvig" in result["reason"]


def test_one_top_of_range_exposure_is_not_enough_for_load_increase():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", reps=(12, 12, 12), load=20, rir=(4, 4, 3))]),
        record("2026-10-30", [exercise("squat_goblet", reps=(10, 10, 10), load=20, rir=(4, 4, 3))]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_load_change_between_exposures_must_be_consolidated_before_progression():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", reps=(12, 12, 12), load=22, rir=(4, 4, 3))]),
        record("2026-10-30", [exercise("squat_goblet", reps=(12, 12, 12), load=20, rir=(4, 4, 3))]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_load_change_blocks_repetition_progression_before_top_of_range():
    latest = exercise("squat_goblet", reps=(10, 10, 10), load=22, rir=(4, 4, 3))
    previous = exercise("squat_goblet", reps=(9, 9, 9), load=20, rir=(4, 4, 3))
    sessions = [
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "hold"
    assert "obremenitev" in result["reason"]


def test_per_set_loads_must_match_not_just_average_load():
    latest = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    previous = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    for item, load in zip(latest["set_results"], (15, 20, 25)):
        item["load_kg"] = load
    for item in previous["set_results"]:
        item["load_kg"] = 20
    sessions = [
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "hold"
    assert "posameznih serijah" in result["reason"]


def test_missing_load_for_one_set_cannot_trigger_load_progression():
    latest = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    latest["set_results"][1].pop("load_kg")
    previous = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    sessions = [
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "collect_data"
    assert "vsako serijo" in result["reason"]


def test_regressing_repetitions_do_not_trigger_an_increase():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", reps=(9, 9, 9), rir=(4, 4, 3))]),
        record("2026-10-30", [exercise("squat_goblet", reps=(10, 10, 10), rir=(4, 4, 3))]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_changed_planned_set_count_is_not_a_comparable_exposure():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", reps=(12, 12), rir=(4, 4), sets=2)]),
        record("2026-10-30", [exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3), sets=3)]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "hold"
    assert "število serij" in result["reason"]


def test_missing_planned_set_count_requests_more_data():
    missing = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    missing.pop("planned_sets")
    sessions = [
        record("2026-11-03", [missing]),
        record("2026-10-30", [missing]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "collect_data"
    assert "načrtovanem številu serij" in result["reason"]


def test_one_positive_exposure_is_not_enough():
    result = recommend_exercise_progression([
        record("2026-11-03", [exercise("squat_goblet")])
    ])
    assert decision(result, "squat_goblet")["decision"] == "collect_data"


def test_duplicate_exercise_entries_in_one_session_count_as_one_exposure():
    result = recommend_exercise_progression([
        record("2026-11-03", [
            exercise("squat_goblet", reps=(12, 12, 12)),
            exercise("squat_goblet", reps=(12, 12, 12)),
        ])
    ])
    assert decision(result, "squat_goblet")["decision"] == "collect_data"
    assert decision(result, "squat_goblet")["exposures_recorded"] == 1


def test_compensated_range_triggers_technique_review_for_that_exercise():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", range_control="compensated")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "technique_review"
    assert "kompenzacijo" in result["reason"].lower()


def test_reduced_range_holds_progression_until_planned_range_is_repeated():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", range_control="reduced")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "hold"
    assert "manjšo amplitudo" in result["reason"].lower()


def test_unknown_range_control_never_counts_as_progression_readiness():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", range_control="unknown")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "collect_data"
    assert "amplitude" in result["reason"].lower()


def test_progress_variation_selects_kettlebell_goblet_squat_when_available():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "air_squat",
        "name": "Počep z lastno težo (air squat)",
        "pattern": "squat",
        "equipment": ["bodyweight"],
        "prescription": {"sets": 3, "reps": "12–20", "tempo": "2–1–1–0", "rir": 3},
    }]}]}
    result = apply_exercise_progression(
        program,
        [{
            "exercise_id": "air_squat",
            "pattern": "squat",
            "decision": "progress_variation",
            "reason": "Dve kakovostni izpostavitvi.",
            "recent_load_kg": 0,
        }],
        profile={"goal": "hypertrophy", "experience": "beginner", "equipment": ["kettlebell"]},
        capacity_ready_patterns={"squat"},
    )
    exercise_result = result["sessions"][0]["exercises"][0]
    assert exercise_result["exercise_id"] == "squat_goblet"
    assert exercise_result["name"] == "Goblet počep"
    assert exercise_result["equipment"] == ["kettlebell"]
    assert exercise_result["prescription"]["reps"] == "8–12"
    assert exercise_result["prescription"]["exercise_progression"]["automatic_variant_change"] is True
    assert exercise_result["prescription"]["exercise_progression"]["automatic_load_change"] is False
    assert "lahkim razpoložljivim bremenom" in exercise_result["prescription"]["load_guidance"]
    assert exercise_result["prescription"]["load_guidance_sl"] == exercise_result["prescription"]["load_guidance"]
    assert "Start with a light available load" in exercise_result["prescription"]["load_guidance_en"]
    assert exercise_result["prescription"]["variation_progression_guidance_sl"] == exercise_result["prescription"]["variation_progression_guidance"]
    assert "After two comparable" in exercise_result["prescription"]["variation_progression_guidance_en"]


def test_reduced_or_compensated_range_changes_the_next_range_guidance():
    for control, decision_name, expected in [
        ("reduced", "hold", "manjšo amplitudo"),
        ("compensated", "technique_review", "zmanjšaj amplitudo"),
    ]:
        program = {"sessions": [{"exercises": [{
            "exercise_id": "squat_goblet",
            "name": "Goblet počep",
            "pattern": "squat",
            "prescription": {"sets": 3, "reps": "8–12", "tempo": "3–1–1–0", "rir": 3},
        }]}]}
        result = apply_exercise_progression(
            program,
            [{
                "exercise_id": "squat_goblet",
                "pattern": "squat",
                "decision": decision_name,
                "reason": "Odziv amplitude.",
                "recent_range_control": control,
            }],
        )
        guidance = result["sessions"][0]["exercises"][0]["prescription"]["range_of_motion_guidance"]
        assert expected in guidance.lower()
        prescription = result["sessions"][0]["exercises"][0]["prescription"]
        assert prescription["range_of_motion_guidance_sl"] == guidance
        assert prescription["range_of_motion_guidance_en"]


def test_unilateral_variant_requires_separate_lunge_capacity():
    def plan():
        return {"sessions": [{"exercises": [{
            "exercise_id": "air_squat",
            "name": "Počep z lastno težo (air squat)",
            "pattern": "squat",
            "equipment": ["bodyweight"],
            "prescription": {"sets": 3, "reps": "12–20", "tempo": "3–1–1–0", "rir": 3},
        }]}]}

    recommendation = [{
        "exercise_id": "air_squat", "pattern": "squat",
        "decision": "progress_variation", "reason": "Dve kakovostni izpostavitvi.",
    }]
    profile = {"goal": "hypertrophy", "experience": "intermediate", "equipment": ["chair"]}

    without_lunge = apply_exercise_progression(
        plan(), recommendation, profile=profile, capacity_ready_patterns={"squat"}
    )
    assert without_lunge["sessions"][0]["exercises"][0]["exercise_id"] == "air_squat"

    with_lunge = apply_exercise_progression(
        plan(), recommendation, profile=profile, capacity_ready_patterns={"squat", "lunge"}
    )
    # The single-leg box squat is an internal legacy support variant, not an
    # automatic progression in the owner-approved public exercise selection.
    assert with_lunge["sessions"][0]["exercises"][0]["exercise_id"] == "air_squat"


def test_progress_variation_without_equipment_uses_tempo_not_invented_load_or_gear():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "air_squat",
        "name": "Počep z lastno težo (air squat)",
        "pattern": "squat",
        "equipment": ["bodyweight"],
        "prescription": {"sets": 3, "reps": "12–20", "tempo": "2–1–1–0", "rir": 3},
    }]}]}
    result = apply_exercise_progression(
        program,
        [{
            "exercise_id": "air_squat",
            "pattern": "squat",
            "decision": "progress_variation",
            "reason": "Dve kakovostni izpostavitvi.",
            "recent_load_kg": None,
        }],
        profile={"goal": "hypertrophy", "experience": "beginner", "equipment": ["bodyweight"]},
        capacity_ready_patterns={"squat"},
    )
    exercise_result = result["sessions"][0]["exercises"][0]
    assert exercise_result["exercise_id"] == "air_squat"
    assert exercise_result["equipment"] == ["bodyweight"]
    assert exercise_result["prescription"]["tempo"] == "2–1–1–0"
    assert exercise_result["prescription"]["reps"] == "12–20"
    assert exercise_result["prescription"]["exercise_progression"]["automatic_tempo_change"] is False
    assert exercise_result["prescription"]["exercise_progression"]["automatic_variant_change"] is False
    assert exercise_result["prescription"]["tempo_description_sl"]
    assert exercise_result["prescription"]["tempo_description_en"]


def test_progress_variation_does_not_change_exercise_without_capacity_readiness():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "air_squat",
        "name": "Počep z lastno težo (air squat)",
        "pattern": "squat",
        "equipment": ["bodyweight"],
        "prescription": {"sets": 3, "reps": "12–20", "tempo": "3–1–1–0", "rir": 3},
    }]}]}
    result = apply_exercise_progression(
        program,
        [{"exercise_id": "air_squat", "pattern": "squat", "decision": "progress_variation", "reason": "Test."}],
        profile={"goal": "hypertrophy", "experience": "beginner", "equipment": ["kettlebell"]},
        capacity_ready_patterns=set(),
    )
    exercise_result = result["sessions"][0]["exercises"][0]
    assert exercise_result["exercise_id"] == "air_squat"
    assert exercise_result["prescription"]["tempo"] == "3–1–1–0"
    assert exercise_result["prescription"]["exercise_progression"]["automatic_variant_change"] is False


def test_missing_rir_never_counts_as_readiness_to_progress():
    missing = exercise("squat_goblet", rir=(None, None, None))
    sessions = [
        record("2026-11-03", [missing]),
        record("2026-10-30", [missing]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_rir_must_be_recorded_for_every_set():
    partial = exercise("squat_goblet", rir=(4, None, 3))
    sessions = [
        record("2026-11-03", [partial]),
        record("2026-10-30", [partial]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_reps_must_be_recorded_for_every_set():
    partial = {
        "exercise_id": "squat_goblet",
        "planned_sets": 3,
        "target_reps_min": 8,
        "target_reps_max": 12,
        "execution_quality": "controlled",
        "set_results": [
            {"reps": 12, "load_kg": 20, "rir": 4},
            {"reps": 12, "load_kg": 20, "rir": 4},
            {"load_kg": 20, "rir": 4},
        ],
    }
    sessions = [
        record("2026-11-03", [partial]),
        record("2026-10-30", [partial]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_legacy_aggregated_rir_does_not_substitute_for_set_by_set_data():
    legacy = {
        "exercise_id": "squat_goblet",
        "sets_completed": 3,
        "reps_completed": 12,
        "load_kg": 20,
        "rir": 4,
        "planned_sets": 3,
        "target_reps_min": 8,
        "target_reps_max": 12,
        "execution_quality": "controlled",
    }
    sessions = [
        record("2026-11-03", [legacy]),
        record("2026-10-30", [legacy]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_missing_planned_set_is_not_treated_as_full_success():
    partial = exercise("squat_goblet", reps=(12, 12), rir=(4, 4), sets=3)
    sessions = [
        record("2026-11-03", [partial]),
        record("2026-10-30", [partial]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_technique_flag_holds_progression_for_that_exercise():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", quality="needs_attention")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "technique_review"


def test_unknown_execution_quality_does_not_count_as_controlled():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", quality="unknown")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_hard_effort_or_low_rir_reduces_only_the_relevant_dose():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", rir=(1, 2, 2))]),
        record("2026-10-30", [exercise("squat_goblet", rir=(3, 3, 3))]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "reduce_dose"


def test_poor_recovery_holds_progression_even_when_rir_is_high():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet")], recovery="poor"),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_discomfort_stops_all_exercise_progression():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet")], discomfort=True),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "pause_and_review"


def test_aerobic_time_is_not_progressed_from_duration_and_rir_alone():
    aerobic = {
        "exercise_id": "running_easy",
        "range_control": "not_applicable",
        "planned_sets": 1,
        "target_work_seconds": 1200,
        "execution_quality": "controlled",
        "tempo_control": "not_applicable",
        "set_results": [{"work_seconds": 1200, "rir": 4}],
    }
    sessions = [
        record("2026-11-03", [aerobic]),
        record("2026-10-30", [aerobic]),
    ]
    result = decision(recommend_exercise_progression(sessions), "running_easy")
    assert result["decision"] == "collect_data"
    assert "intenzivnosti" in result["reason"]


def test_two_successful_timed_exposures_increase_work_by_a_meaningful_step():
    timed = {
        "exercise_id": "deep_squat_hold",
        "range_control": "maintained",
        "planned_sets": 3,
        "target_work_seconds": 30,
        "execution_quality": "controlled",
        "tempo_control": "not_applicable",
        "set_results": [
            {"work_seconds": 30, "rir": 4},
            {"work_seconds": 30, "rir": 4},
            {"work_seconds": 30, "rir": 3},
        ],
    }
    sessions = [
        record("2026-11-03", [timed]),
        record("2026-10-30", [timed]),
    ]
    result = decision(recommend_exercise_progression(sessions), "deep_squat_hold")
    assert result["decision"] == "increase_work_time"
    program = {"sessions": [{"exercises": [{
        "exercise_id": "deep_squat_hold",
        "prescription": {"work_seconds": 30},
    }]}]}
    apply_exercise_progression(program, [result])
    assert program["sessions"][0]["exercises"][0]["prescription"]["work_seconds"] == 35


def test_recommendations_are_applied_to_matching_exercises_only():
    program = {
        "sessions": [{
            "exercises": [
                {"exercise_id": "squat_goblet", "prescription": {"sets": 3, "reps": "8–12", "rir": 3, "rest_seconds": 90}},
                {"exercise_id": "push_up", "prescription": {"sets": 3, "reps": "8–12", "rir": 3, "rest_seconds": 90}},
            ]
        }]
    }
    recommendations = [
        {"exercise_id": "squat_goblet", "decision": "add_repetitions", "reason": "positive response"},
        {"exercise_id": "push_up", "decision": "reduce_dose", "reason": "low RIR"},
    ]
    result = apply_exercise_progression(program, recommendations)
    squat, push = result["sessions"][0]["exercises"]
    assert squat["prescription"]["reps"] == "9–12"
    assert push["prescription"]["reps"] == "7–11"
    assert "eno ponovitev na serijo" in squat["prescription"]["adjustment_note_sl"]
    assert "one rep per set" in squat["prescription"]["adjustment_note_en"]
    assert "zmanjšaš cilj" in push["prescription"]["adjustment_note_sl"]
    assert "Reduce the target" in push["prescription"]["adjustment_note_en"]
    assert squat["prescription"]["sets"] == 3
    assert push["prescription"]["sets"] == 3
    assert squat["prescription"]["exercise_progression"]["automatic_load_change"] is False


def test_rep_progression_preserves_valid_ranges_without_collapsing_them():
    cases = {
        "8–12": "9–12",
        "12–20": "13–20",
        "6–8": "7–8",
        "10–15": "11–15",
        "12–15": "13–15",
    }
    for original, expected in cases.items():
        program = {"sessions": [{"exercises": [{
            "exercise_id": "test_exercise",
            "prescription": {"sets": 3, "reps": original, "rir": 3},
        }]}]}
        apply_exercise_progression(
            program,
            [{"exercise_id": "test_exercise", "decision": "add_repetitions", "reason": "positive response"}],
        )
        assert program["sessions"][0]["exercises"][0]["prescription"]["reps"] == expected


def test_load_progression_does_not_restart_below_the_exercise_rep_range():
    cases = {
        "8–12": "10–12",
        "12–20": "12–20",
        "6–8": "6–8",
        "10–15": "10–15",
    }
    for original, expected in cases.items():
        program = {"sessions": [{"exercises": [{
            "exercise_id": "test_exercise",
            "prescription": {"sets": 3, "reps": original, "rir": 3},
        }]}]}
        apply_exercise_progression(
            program,
            [{"exercise_id": "test_exercise", "decision": "increase_load", "recent_load_kg": 20, "reason": "top range twice"}],
        )
        assert program["sessions"][0]["exercises"][0]["prescription"]["reps"] == expected


def test_load_increase_recommendation_is_applied_as_guidance_without_inventing_a_new_load():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "squat_goblet",
        "progressions": ["Front-rack squat"],
        "prescription": {"sets": 3, "reps": "8–12", "rir": 3},
    }]}]}
    recommendation = {
        "exercise_id": "squat_goblet",
        "decision": "increase_load",
        "recent_load_kg": 20,
        "reason": "Two high-quality exposures reached the top of the range.",
    }
    apply_exercise_progression(program, [recommendation])
    prescription = program["sessions"][0]["exercises"][0]["prescription"]
    assert "20 kg" in prescription["load_guidance"]
    assert "najmanjši razpoložljivi dvig" in prescription["load_guidance"]
    assert prescription["sets"] == 3
    assert prescription["reps"] == "10–12"
    assert prescription["exercise_progression"]["automatic_load_change"] is False


def test_no_load_progression_returns_a_small_variation_step_without_automatic_exercise_swap():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "push_up",
        "progressions": ["Skleca z nižjo oporo"],
        "prescription": {"sets": 3, "reps": "8–12", "rir": 3},
    }]}]}
    recommendation = {
        "exercise_id": "push_up",
        "decision": "progress_variation",
        "reason": "Two high-quality exposures reached the top of the range.",
    }
    apply_exercise_progression(program, [recommendation])
    exercise_item = program["sessions"][0]["exercises"][0]
    assert exercise_item["exercise_id"] == "push_up"
    assert "Naslednja različica še ni potrjena za tvojo opremo in pripravljenost." in exercise_item["prescription"]["variation_progression_guidance"]
    assert "Skleca z nižjo oporo" not in exercise_item["prescription"]["variation_progression_guidance"]
    assert "Ne dodajaj ponovitev v nedogled" in exercise_item["prescription"]["variation_progression_guidance"]
    assert exercise_item["prescription"]["variation_progression_guidance_sl"] == exercise_item["prescription"]["variation_progression_guidance"]
    assert exercise_item["prescription"]["variation_progression_guidance_en"]
    assert "ne spreminjaj sam/-a" in exercise_item["prescription"]["variation_progression_guidance_sl"]
    assert "Do not add repetitions indefinitely" in exercise_item["prescription"]["variation_progression_guidance_en"]
    assert "zunanji dodatek bremena" not in exercise_item["prescription"]["variation_progression_guidance_sl"]


def test_manual_catalogue_progression_is_suggested_but_never_applied_automatically():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "push_up",
        "name": "Skleca",
        "pattern": "horizontal_push",
        "manual_progression_notes": ["Skleca z nogami na povišani opori"],
        "prescription": {"sets": 3, "reps": "8–12", "tempo": "2–1–1–0", "rir": 3},
    }]}]}
    updated = apply_exercise_progression(
        program,
        [{
            "exercise_id": "push_up",
            "decision": "progress_variation",
            "reason": "Two high-quality exposures.",
        }],
        profile={"goal": "strength_hypertrophy", "experience": "intermediate", "equipment": ["bodyweight", "household_support"]},
        capacity_ready_patterns={"horizontal_push"},
    )
    exercise_result = updated["sessions"][0]["exercises"][0]
    assert exercise_result["exercise_id"] == "push_up"
    assert exercise_result["prescription"]["exercise_progression"]["automatic_variant_change"] is False
    assert "Skleca z nogami na povišani opori" in exercise_result["prescription"]["variation_progression_guidance_sl"]
    assert "ročno potrditev" in exercise_result["prescription"]["variation_progression_guidance_sl"]
    assert "manual confirmation" in exercise_result["prescription"]["variation_progression_guidance_en"]


def test_incomplete_sessions_are_not_used_as_progression_exposures():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet")], completed=False),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_progression_is_blocked_when_latest_tempo_was_not_followed():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", tempo="not_followed")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "technique_review"
    assert "predpisanega tempa" in result["reason"].lower()


def test_inconsistent_tempo_holds_progression_without_increasing_the_dose():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", tempo="inconsistent")]),
        record("2026-10-30", [exercise("squat_goblet")]),
    ]
    result = decision(recommend_exercise_progression(sessions), "squat_goblet")
    assert result["decision"] == "hold"
    assert "tempo" in result["reason"].lower()


def test_missing_tempo_assessment_never_triggers_progression():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", tempo="unknown")]),
        record("2026-10-30", [exercise("squat_goblet", tempo="unknown")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "collect_data"


def test_tempo_target_must_match_between_the_two_exposures():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", tempo_target="3–1–1–0")]),
        record("2026-10-30", [exercise("squat_goblet", tempo_target="2–0–X–0")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_previous_exposure_with_inconsistent_tempo_blocks_progression():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet")]),
        record("2026-10-30", [exercise("squat_goblet", tempo="inconsistent")]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "hold"


def test_exercises_without_a_tempo_target_can_use_not_applicable():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet", tempo="not_applicable", tempo_target=None)]),
        record("2026-10-30", [exercise("squat_goblet", tempo="not_applicable", tempo_target=None)]),
    ]
    assert decision(recommend_exercise_progression(sessions), "squat_goblet")["decision"] == "add_repetitions"


def test_hard_rating_from_one_exercise_does_not_block_progression_of_other_exercises():
    sessions = [
        record(
            "2026-11-03",
            [
                exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3)),
                exercise("push_up", reps=(12, 12, 12), rir=(4, 4, 3)),
            ],
            difficulty="hard",
            difficulty_scope="exercise",
            affected_exercise_id="push_up",
        ),
        record("2026-10-30", [
            exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3)),
            exercise("push_up", reps=(12, 12, 12), rir=(4, 4, 3)),
        ]),
    ]
    result = recommend_exercise_progression(sessions)
    assert decision(result, "squat_goblet")["decision"] == "increase_load"
    assert decision(result, "push_up")["decision"] == "hold"


def test_incomplete_session_holds_only_the_named_difficult_exercise():
    sessions = [
        record(
            "2026-11-04",
            [],
            difficulty="hard",
            completed=False,
            difficulty_scope="exercise",
            affected_exercise_id="push_up",
        ),
        record("2026-11-03", [
            exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3)),
            exercise("push_up", reps=(12, 12, 12), rir=(4, 4, 3)),
        ]),
        record("2026-10-30", [
            exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3)),
            exercise("push_up", reps=(12, 12, 12), rir=(4, 4, 3)),
        ]),
    ]
    result = recommend_exercise_progression(sessions)
    assert decision(result, "squat_goblet")["decision"] == "increase_load"
    assert decision(result, "push_up")["decision"] == "hold"
    assert "Ostale vaje se presojajo ločeno" in decision(result, "push_up")["reason"]


def test_mild_stable_symptom_holds_only_affected_exercise_and_allows_other_exercise_review():
    symptomatic = exercise("squat_goblet")
    unaffected = exercise("push_up")
    session = record("2026-11-03", [symptomatic, unaffected], difficulty="easy", discomfort=True)
    session["session"]["discomfort_details"] = {
        "exercise_id": "squat_goblet",
        "pain_during": 2,
        "worsened": False,
        "tolerated": True,
        "acute_warning_signs": [],
        "modifications_applied": ["reduced_load", "slow_tempo", "reduced_range"],
    }
    previous = record("2026-10-30", [exercise("squat_goblet"), exercise("push_up")], difficulty="easy")
    result = recommend_exercise_progression([session, previous])
    assert decision(result, "squat_goblet")["decision"] == "modify_symptomatic_exposure"
    assert decision(result, "push_up")["decision"] != "pause_and_review"


def test_legacy_or_incomplete_discomfort_report_remains_conservative_global_hold():
    sessions = [
        record("2026-11-03", [exercise("squat_goblet"), exercise("push_up")], discomfort=True),
        record("2026-10-30", [exercise("squat_goblet"), exercise("push_up")]),
    ]
    result = recommend_exercise_progression(sessions)
    assert decision(result, "squat_goblet")["decision"] == "pause_and_review"
    assert decision(result, "push_up")["decision"] == "pause_and_review"


def test_acute_complete_symptom_report_stops_only_the_affected_exercise():
    session = record(
        "2026-11-04",
        [exercise("squat_goblet"), exercise("push_up")],
        discomfort=True,
    )
    session["session"]["discomfort_details"] = {
        "exercise_id": "squat_goblet",
        "pain_during": 7,
        "worsened": True,
        "tolerated": False,
        "acute_warning_signs": ["acute_sharp_pain"],
        "modifications_applied": [],
    }
    previous = record(
        "2026-11-01",
        [exercise("squat_goblet"), exercise("push_up")],
    )
    result = recommend_exercise_progression([session, previous])
    assert decision(result, "squat_goblet")["decision"] == "stop_symptomatic_exposure"
    assert decision(result, "push_up")["decision"] != "pause_and_review"



def test_apply_progression_omits_acute_symptomatic_exercise_but_keeps_other_exercises():
    program = {
        "sessions": [{
            "title": "Trening A",
            "exercises": [
                {"exercise_id": "squat_goblet", "name": "Goblet počep", "prescription": {"sets": 3, "reps": "8–12"}},
                {"exercise_id": "push_up", "name": "Skleca", "prescription": {"sets": 3, "reps": "8–12"}},
            ],
        }]
    }
    result = apply_exercise_progression(program, [
        {"exercise_id": "squat_goblet", "decision": "stop_symptomatic_exposure", "reason": "Opozorilni znaki."},
    ])
    session = result["sessions"][0]
    assert [item["exercise_id"] for item in session["exercises"]] == ["push_up"]
    assert session["excluded_exercises"] == [{
        "exercise_id": "squat_goblet",
        "name": "Goblet počep",
        "reason": "Opozorilni znaki.",
    }]


def test_apply_progression_adds_explicit_load_guidance_for_mild_symptoms():
    program = {
        "sessions": [{
            "exercises": [{
                "exercise_id": "squat_goblet",
                "prescription": {"sets": 3, "reps": "8–12", "rir": 3},
            }],
        }]
    }
    result = apply_exercise_progression(program, [
        {"exercise_id": "squat_goblet", "decision": "modify_symptomatic_exposure", "reason": "Blago nelagodje."},
    ])
    prescription = result["sessions"][0]["exercises"][0]["prescription"]
    assert prescription["sets"] == 2
    assert prescription["rir"] == 4
    assert prescription["tempo"] == "4–1–2–0"
    assert "Zmanjšaj breme" in prescription["load_guidance"]
    assert prescription["load_guidance_sl"] == prescription["load_guidance"]
    assert "Reduce the load" in prescription["load_guidance_en"]
    assert prescription["symptom_range_guidance_sl"]
    assert prescription["symptom_range_guidance_en"]


def test_mild_stable_symptom_accepts_currently_tolerated_range_without_forcing_range_reduction():
    symptomatic = exercise("squat_goblet")
    session = record("2026-11-05", [symptomatic], difficulty="easy", discomfort=True)
    session["session"]["discomfort_details"] = {
        "exercise_id": "squat_goblet",
        "pain_during": 3,
        "worsened": False,
        "tolerated": True,
        "acute_warning_signs": [],
        "modifications_applied": ["reduced_load", "slow_tempo", "range_within_tolerance"],
    }
    result = recommend_exercise_progression([session])
    assert decision(result, "squat_goblet")["decision"] == "modify_symptomatic_exposure"



def test_progression_does_not_replace_strength_tempo_with_a_generic_slow_tempo():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "air_squat",
        "name": "Počep z lastno težo",
        "pattern": "squat",
        "equipment": ["bodyweight"],
        "prescription": {"sets": 3, "reps": "12–20", "tempo": "2–0–X–0", "rir": 3},
    }]}]}
    result = apply_exercise_progression(
        program,
        [{
            "exercise_id": "air_squat",
            "pattern": "squat",
            "decision": "progress_variation",
            "reason": "Dve kakovostni izpostavitvi.",
            "recent_load_kg": None,
        }],
        profile={"goal": "strength", "experience": "intermediate", "equipment": ["bodyweight"]},
        capacity_ready_patterns={"squat"},
    )
    exercise_result = result["sessions"][0]["exercises"][0]
    assert exercise_result["prescription"]["tempo"] == "2–0–X–0"
    assert exercise_result["prescription"]["exercise_progression"]["automatic_tempo_change"] is False
    assert "ostane nespremenjen" in exercise_result["prescription"]["variation_progression_guidance"]


def test_load_progression_restarts_within_the_exercises_actual_rep_range():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "squat_goblet",
        "prescription": {"sets": 3, "reps": "5–8", "rir": 3},
    }]}]}
    apply_exercise_progression(program, [{
        "exercise_id": "squat_goblet",
        "decision": "increase_load",
        "recent_load_kg": 40,
        "reason": "Two high-quality exposures reached the top of the range.",
    }])
    prescription = program["sessions"][0]["exercises"][0]["prescription"]
    assert prescription["reps"] == "6–8"
    assert "6 ponovitvah" in prescription["load_guidance_sl"]
    assert "do 8" in prescription["load_guidance_sl"]
    assert "6 reps per set" in prescription["load_guidance_en"]
    assert "toward 8" in prescription["load_guidance_en"]
    assert "15" not in prescription["load_guidance_sl"]
    assert "15" not in prescription["load_guidance_en"]


def test_tempo_failure_guides_a_load_adjustment_without_changing_the_tempo():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "squat_goblet",
        "prescription": {"sets": 3, "reps": "8–12", "tempo": "3–1–1–0", "rir": 3},
    }]}]}
    apply_exercise_progression(program, [{
        "exercise_id": "squat_goblet",
        "decision": "technique_review",
        "recent_tempo_control": "not_followed",
        "recent_tempo_target": "3–1–1–0",
        "reason": "Tempo was not maintained.",
    }])
    prescription = program["sessions"][0]["exercises"][0]["prescription"]
    assert prescription["tempo"] == "3–1–1–0"
    assert "zmanjšaj breme" in prescription["load_guidance_sl"].lower()
    assert "isti predpisani tempo" in prescription["load_guidance_sl"].lower()
    assert "reduce the load slightly" in prescription["load_guidance_en"].lower()
    assert "same tempo" in prescription["load_guidance_en"].lower()
    assert prescription["exercise_progression"]["automatic_load_change"] is False


def _mild_symptom_session(day):
    session = record(day, [exercise("squat_goblet")], difficulty="easy")
    session["session"]["discomfort_reported"] = True
    session["session"]["discomfort_details"] = {
        "exercise_id": "squat_goblet",
        "pain_during": 3,
        "worsened": False,
        "tolerated": True,
        "acute_warning_signs": [],
        "modifications_applied": ["reduced_load", "slow_tempo", "range_within_tolerance"],
    }
    return session


def test_mild_symptom_adaptation_stays_active_until_two_symptom_free_exposures():
    one_followup = [
        record("2026-11-05", [exercise("squat_goblet")]),
        _mild_symptom_session("2026-11-04"),
        record("2026-11-03", [exercise("squat_goblet")]),
    ]
    assert decision(recommend_exercise_progression(one_followup), "squat_goblet")["decision"] == "modify_symptomatic_exposure"

    two_followups = [
        record("2026-11-05", [exercise("squat_goblet")]),
        record("2026-11-04", [exercise("squat_goblet")]),
        _mild_symptom_session("2026-11-03"),
    ]
    assert decision(recommend_exercise_progression(two_followups), "squat_goblet")["decision"] == "restore_symptomatic_exposure"


def test_symptom_recovery_restores_tempo_but_keeps_volume_and_effort_conservative():
    program = {"sessions": [{"exercises": [{
        "exercise_id": "squat_goblet",
        "prescription": {"sets": 3, "reps": "8–12", "tempo": "3–1–1–0", "rir": 3},
    }]}]}
    apply_exercise_progression(program, [{
        "exercise_id": "squat_goblet",
        "decision": "restore_symptomatic_exposure",
        "reason": "Two symptom-free exposures.",
    }])
    prescription = program["sessions"][0]["exercises"][0]["prescription"]
    assert prescription["sets"] == 2
    assert prescription["rir"] == 4
    assert prescription["tempo"] == "3–1–1–0"
    assert "največ 2 seriji" in prescription["load_guidance_sl"]
    assert "current load" in prescription["load_guidance_en"]
    assert prescription["symptom_range_guidance_sl"]
    assert prescription["symptom_range_guidance_en"]
    assert prescription["exercise_progression"]["automatic_load_change"] is False


def test_specific_strength_progression_uses_two_rir_target_instead_of_global_three():
    latest = exercise("barbell_bench_press", reps=(5, 5, 5, 5, 5), rir=(2, 2, 2, 2, 2), target=(5, 5), target_rir=2, sets=5)
    previous = exercise("barbell_bench_press", reps=(5, 5, 5, 5, 5), rir=(2, 2, 2, 2, 2), target=(5, 5), target_rir=2, sets=5)
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "barbell_bench_press")
    assert result["decision"] == "increase_load"


def test_general_strength_progression_still_requires_its_three_rir_target():
    latest = exercise("squat_goblet", reps=(12, 12, 12), rir=(2, 2, 2), target=(8, 12), target_rir=3)
    previous = exercise("squat_goblet", reps=(12, 12, 12), rir=(2, 2, 2), target=(8, 12), target_rir=3)
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "squat_goblet")
    assert result["decision"] == "hold"
    assert "najmanj 3" in result["reason"]


def test_progression_does_not_reduce_when_actual_rir_matches_target_of_one():
    latest = exercise(
        "barbell_bench_press",
        reps=(5, 5, 5, 5, 5),
        rir=(1, 1, 1, 1, 1),
        target=(5, 5),
        target_rir=1,
        sets=5,
    )
    previous = exercise(
        "barbell_bench_press",
        reps=(5, 5, 5, 5, 5),
        rir=(1, 1, 1, 1, 1),
        target=(5, 5),
        target_rir=1,
        sets=5,
    )
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "barbell_bench_press")
    assert result["decision"] == "increase_load"


def test_external_load_exercise_rejects_zero_load_in_any_set():
    latest = exercise("squat_goblet", reps=(12, 12, 12), load=20, rir=(4, 4, 3))
    latest["set_results"][1]["load_kg"] = 0
    previous = exercise("squat_goblet", reps=(12, 12, 12), load=20, rir=(4, 4, 3))
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "squat_goblet")
    assert result["decision"] == "collect_data"
    assert "pozitivno" in result["reason"]


def test_external_load_exercise_requires_recorded_load_before_any_rep_progression():
    latest = exercise("squat_goblet", reps=(10, 10, 10), rir=(4, 4, 3))
    previous = exercise("squat_goblet", reps=(9, 9, 9), rir=(4, 4, 3))
    for exposure in (latest, previous):
        for set_result in exposure["set_results"]:
            set_result.pop("load_kg")
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "squat_goblet")
    assert result["decision"] == "collect_data"
    assert "uporabljeno breme" in result["reason"]


def test_external_load_exercise_cannot_progress_to_a_variant_without_recorded_load():
    latest = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    previous = exercise("squat_goblet", reps=(12, 12, 12), rir=(4, 4, 3))
    for exposure in (latest, previous):
        for set_result in exposure["set_results"]:
            set_result.pop("load_kg")
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "squat_goblet")
    assert result["decision"] == "collect_data"


def test_bodyweight_exercise_can_still_use_rep_first_progression_without_load_record():
    latest = exercise("air_squat", reps=(10, 10, 10), rir=(4, 4, 3))
    previous = exercise("air_squat", reps=(9, 9, 9), rir=(4, 4, 3))
    for exposure in (latest, previous):
        for set_result in exposure["set_results"]:
            set_result.pop("load_kg")
    result = decision(recommend_exercise_progression([
        record("2026-11-03", [latest]),
        record("2026-10-30", [previous]),
    ]), "air_squat")
    assert result["decision"] == "add_repetitions"



def test_one_arm_row_variants_are_never_suggested_as_progressions():
    profile = {
        "goal": "strength",
        "experience": "intermediate",
        "equipment": ["kettlebell", "two_implements"],
    }
    suggestion = _next_progression_variant(
        "one_arm_row",
        profile,
        ready_patterns={"hinge", "lunge"},
    )
    assert suggestion is None or suggestion["id"] not in {
        "one_arm_row", "kettlebell_one_arm_row",
    }
