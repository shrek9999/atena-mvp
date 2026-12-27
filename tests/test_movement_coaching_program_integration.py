"""Programme integration for structured six-pattern movement decisions."""
from training.movement_coaching import build_movement_decision
from training.program import PATTERN_LABELS, ProgramValidationError, generate_program


BASE = {
    "goal": "hypertrophy",
    "experience": "intermediate",
    "equipment": [
        "barbell", "rack", "dumbbell", "bench", "pull_up_bar",
        "kettlebell", "two_implements", "cable", "resistance_band", "box",
        "household_support", "wall", "anchor_point",
    ],
    "sessions_per_week": 2,
    "session_minutes": 60,
}


def _pattern_exercises(plan, pattern):
    return [
        item
        for session in plan["sessions"]
        for item in session["exercises"]
        if item["pattern"] == pattern
    ]


def test_learn_decision_keeps_low_potential_air_squat_in_learning_block_not_work_set():
    decision = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="air_squat_counterweight",
        decision_reason="Najprej utrdi osnovno koordinacijo in ravnotežje.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": decision})
    assert not _pattern_exercises(plan, "squat")
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    assert tasks
    assert all(task["method_id"] == "air_squat_counterweight" for task in tasks)
    assert all(task["exercise_id"] == "air_squat" for task in tasks)


def test_unselected_core_patterns_remain_unassessed_and_are_omitted_from_the_programme():
    squat = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="bodyweight_squat",
        decision_reason="The user selected squat learning only.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": squat})

    assert not _pattern_exercises(plan, "squat")
    assert any(
        task["movement_pattern"] == "squat" and task["method_id"] == "bodyweight_squat"
        for session in plan["sessions"] for task in session["learning_tasks"]
    )
    for pattern in ("hinge", "horizontal_push", "horizontal_pull", "vertical_push", "lunge"):
        assert not _pattern_exercises(plan, pattern), pattern
        decision = plan["movement_adaptation"]["structured_decisions"][pattern]
        assert decision["decision"] == "UNASSESSABLE"
        assert decision["omission_reason"] == "not_selected_for_current_programme"


def test_bodyweight_squat_learn_decision_is_separate_from_resistance_work():
    decision = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="bodyweight_squat",
        decision_reason="Najprej učenje osnovnega počepa z lastno težo.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": decision})
    assert not _pattern_exercises(plan, "squat")
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    squat_task = next(task for task in tasks if task["movement_pattern"] == "squat")
    assert squat_task["method_id"] == "bodyweight_squat"
    assert squat_task["exercise_id"] == "air_squat"


def test_dowel_hinge_learning_task_uses_a_catalogue_supported_low_skill_variant():
    decision = build_movement_decision(
        "hinge", "LEARN",
        equipment=["wall", "bodyweight"],
        implement_variant="broomstick",
        selected_learning_method="dowel_four_point",
        decision_reason="Utrdi tri stične točke in četrto kontrolo ledvene krivine.",
    )
    plan = generate_program(BASE, movement_decisions={"hinge": decision})
    hinges = _pattern_exercises(plan, "hinge")
    assert not hinges
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    assert any(task["method_id"] == "dowel_four_point" for task in tasks)


def test_kettlebell_profile_can_select_a_loadable_squat_and_hinge():
    plan = generate_program(BASE)
    squat_ids = {item["exercise_id"] for item in _pattern_exercises(plan, "squat")}
    hinge_ids = {item["exercise_id"] for item in _pattern_exercises(plan, "hinge")}
    assert squat_ids & {"squat_goblet", "dumbbell_squat_front_rack"}
    assert hinge_ids & {"romanian_deadlift", "kettlebell_lateral_deadlift", "deadlift"}


def test_regress_decision_uses_verified_supported_split_squat():
    decision = build_movement_decision(
        "lunge", "REGRESS",
        equipment=["household_support", "bodyweight"],
        selected_learning_method="supported_split_squat",
        selected_exercise_id="supported_split_squat",
        decision_reason="Začasno uporabi oporo za ravnotežje.",
    )
    plan = generate_program(BASE, movement_decisions={"lunge": decision})
    lunges = _pattern_exercises(plan, "lunge")
    assert lunges
    assert all(item["exercise_id"] == "supported_split_squat" for item in lunges)
    assert all(item["prescription"]["sets"] <= 2 for item in lunges)


def test_ready_decision_starts_conservatively_without_automatic_progression():
    baseline = generate_program(BASE)
    ready = build_movement_decision(
        "squat", "READY",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "balance": True, "knee_hip_foot_control": True,
                "lumbopelvic_control": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Po učenju je počep ponovljivo nadzorovan.",
    )
    ready["training_phase"] = "capacity_development"
    assessed = generate_program(BASE, movement_decisions={"squat": ready})
    selected = _pattern_exercises(assessed, "squat")
    assert selected
    assert all(item["prescription"].get("rir", 0) == 1 for item in selected)
    assert all(item["exercise_id"] != "loaded_deep_squat" for item in selected)
    assert any(item["exercise_id"] in {"squat_goblet", "dumbbell_squat_front_rack"} for item in selected)
    assert any(item.get("loading_potential") == "high" for item in selected)
    assert assessed["movement_adaptation"]["automatic_progression"] == "learning_checklist_alone_does_not_trigger_capacity_development"
    assert any(
        event["action"] == "ready_for_conservative_starting_variation"
        for event in assessed["movement_adaptation"]["events"]
    )


def test_horizontal_pull_and_overhead_press_learning_use_real_catalogue_exercises_when_equipment_exists():
    pull = build_movement_decision(
        "horizontal_pull", "LEARN",
        equipment=["dumbbell", "two_implements"],
        selected_learning_method="dowel_bent_over_row",
        decision_reason="Najprej preveri dogovorjeni vzorec veslanja s palico; obremenjena vaja počaka na READY.",
    )
    overhead = build_movement_decision(
        "vertical_push", "LEARN",
        selected_learning_method="light_overhead_press",
        user_report={"status": "comfortable"},
        decision_reason="Uči se potiska nad glavo z zelo lahkim bremenom.",
    )
    # Simulate the currently deployed Pages mapper's legacy method ID.
    overhead["selected_learning_method"] = "light_implement_press"
    plan = generate_program(BASE, movement_decisions={
        "horizontal_pull": pull, "vertical_push": overhead,
    })
    pulls = _pattern_exercises(plan, "horizontal_pull")
    presses = _pattern_exercises(plan, "vertical_push")
    assert pulls == []
    assert presses == []
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    assert any(task["movement_pattern"] == "horizontal_pull" and task["method_id"] == "dowel_bent_over_row" for task in tasks)
    assert any(task["movement_pattern"] == "vertical_push" and task["method_id"] == "light_overhead_press" for task in tasks)
    assert all(item["prescription"]["sets"] <= 2 for item in pulls + presses)
    assert all(item["prescription"]["rir"] >= 3 for item in pulls + presses)
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    method_ids = {task["method_id"] for task in tasks}
    assert "dowel_bent_over_row" in method_ids
    assert "scapular_coordination" not in method_ids
    assert "light_overhead_press" in method_ids
    assert all(
        "veslanje v predklonu z zelo lahkim bremenom" in (
            item.get("movement_adaptation_note", "")
            + " " + item["prescription"].get("adjustment_note", "")
        ).lower()
        for item in pulls
    )
    assert all(
        "učni korak za vzorec potisk nad glavo" in (
            item.get("movement_adaptation_note", "")
            + " " + item["prescription"].get("adjustment_note", "")
        ).lower()
        for item in presses
    )
    assert all(
        {task["movement_pattern"] for task in session["learning_tasks"]}.issubset(
            {pattern for pattern in ["squat", "hinge", "horizontal_push", "horizontal_pull", "vertical_push", "lunge"]}
        )
        for session in plan["sessions"]
    )


def test_programme_generation_applies_each_of_six_pattern_phases_independently():
    ready_criteria = {
        "squat": {"tempo", "balance", "knee_hip_foot_control", "lumbopelvic_control", "tolerated_rom"},
        "hinge": {"tempo", "hip_hinge_coordination", "spine_control", "balance", "tolerated_rom"},
    }
    methods = {
        "horizontal_push": "incline_push_up",
        "horizontal_pull": "dowel_bent_over_row",
        "vertical_push": "light_overhead_press",
        "lunge": "reverse_lunge",
    }
    decisions = {}
    for pattern, criteria in ready_criteria.items():
        decisions[pattern] = build_movement_decision(
            pattern, "READY",
            user_report={"status": "movement_controlled", "movement_control": {
                "confirmed_by_user": True,
                "repeatable": True,
                "criteria": {key: True for key in criteria},
            }},
            decision_reason="Synthetic integration evidence: this pattern alone has passed the capacity gate.",
        )
        decisions[pattern]["training_phase"] = "capacity_development"
    for pattern, method in methods.items():
        decisions[pattern] = build_movement_decision(
            pattern, "LEARN",
            selected_learning_method=method,
            user_report={"status": "learning_completed_by_user"},
            decision_reason="The checklist is complete, but this pattern has not yet earned capacity-development status.",
        )
        decisions[pattern]["training_phase"] = "movement_learning"

    plan = generate_program(BASE, movement_decisions=decisions)
    structured = plan["movement_adaptation"]["structured_decisions"]
    assert set(structured) == {"squat", "hinge", "horizontal_push", "horizontal_pull", "vertical_push", "lunge"}
    assert {pattern for pattern, record in structured.items() if record["decision"] == "READY"} == {"squat", "hinge"}
    assert {pattern for pattern, record in structured.items() if record["decision"] == "LEARN"} == set(methods)
    assert all(structured[pattern]["training_phase"] == "capacity_development" for pattern in ready_criteria)
    assert all(structured[pattern]["training_phase"] == "movement_learning" for pattern in methods)
    assert _pattern_exercises(plan, "squat")
    assert _pattern_exercises(plan, "hinge")
    learning_patterns = {
        task["movement_pattern"]
        for session in plan["sessions"] for task in session["learning_tasks"]
    }
    assert set(methods).issubset(learning_patterns)


def test_unassessable_omits_pattern_until_assessment_is_available():
    unassessable = build_movement_decision(
        "squat", "UNASSESSABLE",
        capture_quality="insufficient",
        limitations=["Stopala niso bila vidna v celotnem posnetku."],
        decision_reason="Ni dovolj dokazov za sklep.",
    )
    hinge = build_movement_decision(
        "hinge", "LEARN",
        selected_learning_method="dowel_four_point",
        user_report={"status": "comfortable"},
        decision_reason="The hinge pattern was explicitly selected for this programme.",
    )
    assessed = generate_program(BASE, movement_decisions={"squat": unassessable, "hinge": hinge})
    assert not _pattern_exercises(assessed, "squat")
    assert any(
        event["action"] == "omitted_unassessable_pending_reassessment"
        for event in assessed["movement_adaptation"]["events"]
    )


def test_new_decision_contract_rejects_conflicting_legacy_assessment():
    decision = build_movement_decision("squat", "READY")
    try:
        generate_program(
            BASE,
            movement_assessment={"squat": "comfortable"},
            movement_decisions={"squat": decision},
        )
    except ValueError as exc:
        assert "ne kombiniraj" in str(exc)
    else:
        raise AssertionError("Conflicting assessment sources should be rejected.")


def test_structured_symptom_report_omits_only_affected_pattern_pending_review():
    decision = build_movement_decision(
        "squat", "UNASSESSABLE",
        user_report={"status": "symptoms_reported", "region": "knee"},
        decision_reason="Uporabnik je navedel nelagodje; potrebna je dodatna razjasnitev.",
    )
    hinge = build_movement_decision(
        "hinge", "LEARN",
        selected_learning_method="dowel_four_point",
        user_report={"status": "comfortable"},
        decision_reason="The hinge pattern was explicitly selected for this programme.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": decision, "hinge": hinge})
    assert not _pattern_exercises(plan, "squat")
    assert not _pattern_exercises(plan, "hinge")
    assert any(task["movement_pattern"] == "hinge" for session in plan["sessions"] for task in session["learning_tasks"])
    event = next(event for event in plan["movement_adaptation"]["events"] if event["pattern"] == "squat")
    assert event["action"] == "omitted_pending_symptom_review"



def test_horizontal_push_never_selects_wall_push_up_even_when_wall_is_available():
    decision = build_movement_decision(
        "horizontal_push", "LEARN",
        equipment=["wall", "household_support", "bodyweight"],
        selected_learning_method="incline_push_up",
        selected_exercise_id="push_up_incline",
        decision_reason="Uporabi stabilno povišano oporo, brez sklece ob steni.",
    )
    plan = generate_program(BASE, movement_decisions={"horizontal_push": decision})
    pushes = _pattern_exercises(plan, "horizontal_push")
    assert pushes
    assert all(item["exercise_id"] != "wall_push_up" for item in pushes)
    assert all(item["exercise_id"] == "push_up_incline" for item in pushes)


def test_hinge_user_facing_label_uses_neutral_spine_not_flat_back_language():
    assert PATTERN_LABELS["hinge"] == "predklon z nevtralno hrbtenico"


def test_dowel_row_learning_does_not_require_hinge_ready_in_advance():
    row = build_movement_decision(
        "horizontal_pull", "LEARN",
        equipment=["dumbbell"],
        selected_learning_method="dowel_bent_over_row",
        decision_reason="Začetni preizkus ostane pri dogovorjenem veslanju s palico; predklon se preverja ločeno.",
    )
    plan = generate_program(BASE, movement_decisions={"horizontal_pull": row})
    assert _pattern_exercises(plan, "horizontal_pull") == []
    assert any(
        task["movement_pattern"] == "horizontal_pull" and task["method_id"] == "dowel_bent_over_row"
        for session in plan["sessions"] for task in session["learning_tasks"]
    )


def test_loaded_bent_over_row_is_allowed_after_hinge_is_marked_ready():
    hinge = build_movement_decision(
        "hinge", "READY",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "balance": True, "hip_hinge_coordination": True,
                "spine_control": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Predklon je po učenju ponovljivo obvladan.",
    )
    hinge["training_phase"] = "capacity_development"
    row = build_movement_decision(
        "horizontal_pull", "READY",
        equipment=["dumbbell", "two_implements"],
        selected_exercise_id="dumbbell_bent_over_row",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "scapular_arm_control": True, "trunk_control": True,
                "stable_base": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Po uspešno opravljenem učenju je bilateralno veslanje potrjeno kot READY.",
    )
    row["training_phase"] = "capacity_development"
    plan = generate_program(BASE, movement_decisions={"hinge": hinge, "horizontal_pull": row})
    assert _pattern_exercises(plan, "horizontal_pull")
    row["training_phase"] = "capacity_development"


def test_band_row_work_does_not_require_bent_over_hinge_readiness():
    row = build_movement_decision(
        "horizontal_pull", "READY",
        equipment=["resistance_band", "anchor_point"],
        selected_exercise_id="band_row",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "scapular_arm_control": True, "trunk_control": True,
                "stable_base": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Ustrezno sidrišče je potrjeno, zato je veslanje z elastiko varna delovna različica.",
    )
    row["training_phase"] = "capacity_development"
    plan = generate_program(BASE, movement_decisions={"horizontal_pull": row})
    assert _pattern_exercises(plan, "horizontal_pull")


def test_saved_needs_support_self_report_resolves_to_dowel_hinge_learning_task():
    profile = {
        **BASE,
        "experience": "beginner",
        "equipment": ["wall", "household_support"],
    }
    decision = build_movement_decision(
        "hinge", "LEARN",
        user_report={"status": "needs_support"},
        selected_learning_method="dowel_four_point",
        decision_reason="Uporabnik potrebuje lažjo učno različico predklona.",
    )
    plan = generate_program(profile, movement_decisions={"hinge": decision})
    hinges = _pattern_exercises(plan, "hinge")
    assert not hinges
    tasks = [
        task for session in plan["sessions"] for task in session["learning_tasks"]
        if task["movement_pattern"] == "hinge"
    ]
    assert tasks
    assert all(task["method_id"] == "dowel_four_point" for task in tasks)
    assert all(task["method"] == "Predklon s palico – tri stične točke" for task in tasks)
    assert all("Boke pomikaj nazaj" in task["description"] for task in tasks)


def test_needs_support_without_compatible_equipment_omits_only_that_pattern():
    profile = {
        **BASE,
        "experience": "beginner",
        "equipment": ["wall", "household_support"],
    }
    row = build_movement_decision(
        "horizontal_pull", "LEARN",
        user_report={"status": "needs_support"},
        decision_reason="Uporabnik potrebuje lažjo različico horizontalnega potega.",
    )
    vertical_push = build_movement_decision(
        "vertical_push", "LEARN",
        user_report={"status": "needs_support"},
        decision_reason="Uporabnik potrebuje lažjo različico vertikalnega potiska.",
    )
    squat = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="bodyweight_squat",
        decision_reason="A compatible foundational pattern is explicitly selected.",
    )
    plan = generate_program(
        profile,
        movement_decisions={
            "squat": squat,
            "horizontal_pull": row,
            "vertical_push": vertical_push,
        },
    )
    assert not _pattern_exercises(plan, "squat")
    assert any(
        task["movement_pattern"] == "squat" and task["method_id"] == "bodyweight_squat"
        for session in plan["sessions"] for task in session["learning_tasks"]
    )
    assert not _pattern_exercises(plan, "horizontal_pull")
    assert not _pattern_exercises(plan, "vertical_push")
    assert row["decision"] == "LEARN"
    assert vertical_push["decision"] == "LEARN"
    assert {"horizontal_pull", "vertical_push"} <= set(plan["weekly_summary"]["unfilled_patterns"])
    omissions = {
        event["pattern"]: event
        for event in plan["movement_adaptation"]["events"]
        if event["action"] == "omitted_no_equipment_compatible_learning_variant"
    }
    assert set(omissions) == {"horizontal_pull", "vertical_push"}
    assert all("oprema" in event["message"].lower() for event in omissions.values())


def test_single_kettlebell_does_not_unlock_bilateral_row_and_prompts_for_safe_pull_options():
    profile = {
        **BASE,
        "experience": "beginner",
        "equipment": ["kettlebell", "bodyweight", "chair", "wall", "household_support"],
    }
    hinge = build_movement_decision(
        "hinge", "READY",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "balance": True, "hip_hinge_coordination": True,
                "spine_control": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Predklon je po učenju ponovljivo obvladan.",
    )
    row = build_movement_decision(
        "horizontal_pull", "LEARN",
        equipment=["kettlebell"],
        selected_learning_method="dowel_bent_over_row",
        decision_reason="En kettlebell ne zadošča za bilateralno predklonjeno veslanje.",
    )
    hinge["training_phase"] = "capacity_development"
    plan = generate_program(profile, movement_decisions={"hinge": hinge, "horizontal_pull": row})
    assert _pattern_exercises(plan, "horizontal_pull") == []
    assert any(
        event["action"] == "coach_prompt_pull_options"
        and "horizontal_pull" in event["missing_patterns"]
        for event in plan["movement_adaptation"]["events"]
    )


def test_two_kettlebells_unlock_bilateral_row_after_hinge_and_row_are_ready():
    profile = {
        **BASE,
        "experience": "beginner",
        "equipment": ["kettlebell", "two_implements", "bodyweight", "chair", "wall", "household_support"],
    }
    hinge = build_movement_decision(
        "hinge", "READY",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "balance": True, "hip_hinge_coordination": True,
                "spine_control": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Predklon je po učenju ponovljivo obvladan.",
    )
    row = build_movement_decision(
        "horizontal_pull", "READY",
        equipment=["kettlebell", "two_implements"],
        selected_exercise_id="dumbbell_bent_over_row",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "scapular_arm_control": True, "trunk_control": True,
                "stable_base": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Na voljo sta dva kettlebella in bilateralna izvedba je potrjena.",
    )
    hinge["training_phase"] = "capacity_development"
    row["training_phase"] = "capacity_development"
    plan = generate_program(profile, movement_decisions={"hinge": hinge, "horizontal_pull": row})
    rows = _pattern_exercises(plan, "horizontal_pull")
    assert rows
    assert all(item["exercise_id"] == "dumbbell_bent_over_row" for item in rows)



def test_bodyweight_squat_learning_task_exposes_three_reps_and_six_internal_criteria():
    decision = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="bodyweight_squat",
        decision_reason="Učenje počepa z lastno težo po potrjenem protokolu.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": decision})
    tasks = [
        task for session in plan["sessions"] for task in session["learning_tasks"]
        if task["movement_pattern"] == "squat"
    ]
    assert tasks
    protocol = tasks[0]["learning_protocol"]
    assert protocol["repetitions"] == 3
    assert protocol["tempo"] == "3–1–1"
    assert "Izvedi 3 počepe" in protocol["instruction"]
    assert len(protocol["how_to_perform"]) == 4
    assert "treh opornih točk" in protocol["how_to_perform"][0]
    assert "roke med spuščanjem naravno pomakni naprej" in protocol["how_to_perform"][1].lower()
    assert "3 sekunde dol" in protocol["how_to_perform"][2]
    assert "zgornja površina stegna" in protocol["how_to_perform"][3]
    assert protocol["tempo_seconds"] == {
        "lowering": 3, "bottom_pause": 1, "rising": 1,
    }
    assert len(protocol["criteria"]) == 6
    assert {item["id"] for item in protocol["criteria"]} == {
        "tempo", "balance", "foot_stability", "knee_control", "trunk_control", "tolerated_rom",
    }
    assert "omejena dorzalna fleksija" in protocol["adaptations"]["heel_lift"]
    assert "zavestna progresija" in protocol["adaptations"]["heel_lift"]
    assert "zavestna progresija" in protocol["adaptations"]["heel_lift"]
    assert "ne podlagaj pet" in protocol["adaptations"]["forefoot_lift"]
    assert "začasno podloži pete" in protocol["adaptations"]["excessive_forward_lean"]
    assert "začasno podloži pete" in protocol["adaptations"]["balance"]



def test_band_row_requires_a_confirmed_anchor_point():
    from training.movement_coaching import get_exercise_options

    without_anchor = get_exercise_options(
        "horizontal_pull",
        equipment=["resistance_band"],
        experience="beginner",
        goal="functional",
    )
    with_anchor = get_exercise_options(
        "horizontal_pull",
        equipment=["resistance_band", "anchor_point"],
        experience="beginner",
        goal="functional",
    )
    assert "band_row" not in {item["id"] for item in without_anchor}
    assert "band_row" in {item["id"] for item in with_anchor}


def test_explicit_ready_selection_cannot_force_low_potential_unloaded_squat_into_loaded_work():
    from training.program import ProgramValidationError
    import pytest

    ready = build_movement_decision(
        "squat", "READY",
        selected_exercise_id="air_squat",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "balance": True, "knee_hip_foot_control": True,
                "lumbopelvic_control": True, "tolerated_rom": True,
            },
        }},
        decision_reason="The explicit selection is deliberately tested against the equipped work-set gate.",
    )
    ready["training_phase"] = "capacity_development"
    with pytest.raises(ProgramValidationError, match="glavni obremenjeni sklop"):
        generate_program(BASE, movement_decisions={"squat": ready})
