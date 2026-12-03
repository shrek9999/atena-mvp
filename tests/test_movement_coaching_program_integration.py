"""Programme integration for structured six-pattern movement decisions."""
from training.movement_coaching import build_movement_decision
from training.program import PATTERN_LABELS, ProgramValidationError, generate_program


BASE = {
    "goal": "hypertrophy",
    "experience": "intermediate",
    "equipment": [
        "barbell", "rack", "dumbbell", "bench", "pull_up_bar",
        "kettlebell", "cable", "resistance_band", "box",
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


def test_learn_decision_selects_air_squat_and_adds_learning_task():
    decision = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="air_squat_counterweight",
        decision_reason="Najprej utrdi osnovno koordinacijo in ravnotežje.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": decision})
    squats = _pattern_exercises(plan, "squat")
    assert squats
    assert all(item["exercise_id"] == "air_squat" for item in squats)
    assert all(item["prescription"]["sets"] <= 2 for item in squats)
    assert all(item["prescription"]["rir"] >= 3 for item in squats)
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    assert tasks
    assert all(task["method_id"] == "air_squat_counterweight" for task in tasks)


def test_unselected_core_patterns_remain_unassessed_and_are_omitted_from_the_programme():
    squat = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="bodyweight_squat",
        decision_reason="The user selected squat learning only.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": squat})

    assert _pattern_exercises(plan, "squat")
    for pattern in ("hinge", "horizontal_push", "horizontal_pull", "vertical_push", "lunge"):
        assert not _pattern_exercises(plan, pattern), pattern
        decision = plan["movement_adaptation"]["structured_decisions"][pattern]
        assert decision["decision"] == "UNASSESSABLE"
        assert decision["omission_reason"] == "not_selected_for_current_programme"


def test_standard_bodyweight_squat_is_primary_and_air_squat_remains_a_regression():
    decision = build_movement_decision(
        "squat", "LEARN",
        selected_learning_method="bodyweight_squat",
        decision_reason="Najprej učenje osnovnega počepa z lastno težo.",
    )
    plan = generate_program(BASE, movement_decisions={"squat": decision})
    squats = _pattern_exercises(plan, "squat")
    assert squats
    assert all(item["exercise_id"] == "air_squat" for item in squats)
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    assert any(task["method_id"] == "bodyweight_squat" for task in tasks)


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


def test_ready_kettlebell_profile_can_select_a_loadable_squat_and_hinge():
    squat_ready = build_movement_decision(
        "squat", "READY",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "balance": True, "knee_hip_foot_control": True,
                "lumbopelvic_control": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Ponovljiv nadzor počepa.",
    )
    hinge_ready = build_movement_decision(
        "hinge", "READY",
        user_report={"status": "movement_controlled", "movement_control": {
            "confirmed_by_user": True, "repeatable": True,
            "criteria": {
                "tempo": True, "hip_movement": True, "knee_control": True,
                "spine_control": True, "balance": True, "tolerated_rom": True,
            },
        }},
        decision_reason="Ponovljiv nadzor predklona.",
    )
    squat_ready["training_phase"] = "capacity_development"
    hinge_ready["training_phase"] = "capacity_development"
    plan = generate_program(BASE, movement_decisions={"squat": squat_ready, "hinge": hinge_ready})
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
    assert all(item["prescription"].get("rir", 0) >= 3 for item in selected)
    assert any(item.get("loading_potential") == "high" for item in selected)
    assert assessed["movement_adaptation"]["automatic_progression"] == "learning_checklist_alone_does_not_trigger_capacity_development"
    assert any(
        event["action"] == "ready_for_conservative_starting_variation"
        for event in assessed["movement_adaptation"]["events"]
    )


def test_horizontal_pull_and_light_overhead_press_learning_use_real_catalogue_exercises_when_equipment_exists():
    pull = build_movement_decision(
        "horizontal_pull", "LEARN",
        selected_learning_method="scapular_coordination",
        user_report={"status": "comfortable"},
        decision_reason="Najprej utrdi koordinacijo lopatic, nato uporabi ustrezno veslanje.",
    )
    overhead = build_movement_decision(
        "vertical_push", "LEARN",
        selected_learning_method="light_overhead_press",
        user_report={"status": "comfortable"},
        decision_reason="Uči se dejanskega potiska nad glavo z zelo lahkim bremenom in nadzorovano amplitudo.",
    )
    # Simulate the currently deployed Pages mapper's legacy method ID.
    overhead["selected_learning_method"] = "light_implement_press"
    plan = generate_program(BASE, movement_decisions={
        "horizontal_pull": pull, "vertical_push": overhead,
    })
    pulls = _pattern_exercises(plan, "horizontal_pull")
    presses = _pattern_exercises(plan, "vertical_push")
    assert pulls and all(item["exercise_id"] in {"band_row", "trx_row", "ring_row", "one_arm_row"} for item in pulls)
    assert presses and all(item["exercise_id"] in {"band_overhead_press", "plate_overhead_press", "overhead_press"} for item in presses)
    assert all(item["prescription"]["sets"] <= 2 for item in pulls + presses)
    assert all(item["prescription"]["rir"] >= 3 for item in pulls + presses)
    tasks = [task for session in plan["sessions"] for task in session["learning_tasks"]]
    method_ids = {task["method_id"] for task in tasks}
    assert "scapular_coordination" not in method_ids
    assert "light_overhead_press" in method_ids
    assert all(
        "učenje koordinacije lopatic" in (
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


def test_loaded_bent_over_row_learning_requires_hinge_ready():
    row = build_movement_decision(
        "horizontal_pull", "LEARN",
        equipment=["dumbbell"],
        selected_learning_method="light_one_arm_hinge_row",
        selected_exercise_id="one_arm_row",
        decision_reason="Najprej utrdi koordinacijo lopatice in komolca z lahkim bremenom.",
    )
    try:
        generate_program(BASE, movement_decisions={"horizontal_pull": row})
    except ProgramValidationError as exc:
        assert "predklon" in str(exc).lower()
        assert "ready" in str(exc).lower()
    else:
        raise AssertionError("Loaded bent-over row must require a READY hinge assessment.")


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
        "horizontal_pull", "LEARN",
        equipment=["dumbbell"],
        selected_learning_method="light_one_arm_hinge_row",
        selected_exercise_id="one_arm_row",
        decision_reason="Utrdi koordinacijo lopatice in komolca z lahkim bremenom.",
    )
    plan = generate_program(BASE, movement_decisions={"hinge": hinge, "horizontal_pull": row})
    assert _pattern_exercises(plan, "horizontal_pull")


def test_band_row_learning_does_not_require_bent_over_hinge_readiness():
    row = build_movement_decision(
        "horizontal_pull", "LEARN",
        equipment=["resistance_band"],
        selected_learning_method="band_row",
        selected_exercise_id="band_row",
        decision_reason="Uporabi stabilno pritrjeno elastiko za učenje horizontalnega potega.",
    )
    plan = generate_program(BASE, movement_decisions={"horizontal_pull": row})
    assert _pattern_exercises(plan, "horizontal_pull")


def test_saved_needs_support_self_report_resolves_to_wall_hinge_learning_task():
    profile = {
        **BASE,
        "experience": "beginner",
        "equipment": ["wall", "household_support"],
    }
    decision = build_movement_decision(
        "hinge", "LEARN",
        user_report={"status": "needs_support"},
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
    assert all(task["method_id"] == "wall_hip_hinge" for task in tasks)
    assert all(task["method"] == "Predklon ob steni" for task in tasks)
    assert all("pomik bokov nazaj" in task["description"] for task in tasks)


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
    assert _pattern_exercises(plan, "squat")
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


def test_kettlebell_only_hinge_row_uses_the_kettlebell_catalogue_variant():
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
    hinge["training_phase"] = "capacity_development"
    row = build_movement_decision(
        "horizontal_pull", "LEARN",
        equipment=["kettlebell"],
        selected_learning_method="light_one_arm_hinge_row",
        selected_exercise_id="kettlebell_one_arm_row",
        user_report={"status": "needs_support"},
        decision_reason="Za učenje je izbrana kettlebell različica, ki ustreza opremi.",
    )
    plan = generate_program(profile, movement_decisions={"hinge": hinge, "horizontal_pull": row})
    rows = _pattern_exercises(plan, "horizontal_pull")
    assert rows
    assert all(item["exercise_id"] == "kettlebell_one_arm_row" for item in rows)



def test_bodyweight_squat_learning_task_exposes_five_reps_tempo_and_six_binary_criteria():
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
    assert protocol["repetitions"] == 5
    assert protocol["tempo"] == "3–1–1"
    assert "roke naj se gibljejo naravno" in protocol["instruction"].lower()
    assert "roke sproščeno visijo ob trupu" in protocol["how_to_perform"][0].lower()
    assert "roke naravno pomaknejo v predročenje" in protocol["how_to_perform"][1].lower()
    assert "roke naravno vrnejo ob trup" in protocol["how_to_perform"][2].lower()
    assert "roke ves čas v predročenju" not in " ".join(protocol["how_to_perform"]).lower()
    assert protocol["tempo_seconds"] == {
        "lowering": 3, "bottom_pause": 1, "rising": 1,
    }
    assert len(protocol["how_to_perform"]) == 3
    assert "sočasno upogibaj kolena in kolke" in protocol["how_to_perform"][1].lower()
    assert "dorzalno fleksijo" in protocol["adaptations"]["heel_lift"]
    assert "ne dokazuje vzroka" in protocol["adaptations"]["heel_lift"]
    assert "ne podlagaj pet" in protocol["adaptations"]["forefoot_lift"]
    assert "ne diagnoza omejene gibljivosti gležnja" in protocol["adaptations"]["forefoot_lift"]
    assert "nevtralno hrbtenico" in protocol["adaptations"]["excessive_forward_lean"]
    assert "protiutež" in protocol["adaptations"]["balance"]
    assert "1–4 kg" in protocol["adaptations"]["balance"]
    assert "počep ob opori" in protocol["adaptations"]["balance"]
    assert "škatlo ali stol" in protocol["adaptations"]["range"]
    criteria = protocol["criteria"]
    assert [item["id"] for item in criteria] == [
        "tempo", "balance", "foot_stability", "knee_control",
        "trunk_control", "tolerated_rom",
    ]
    assert all(item["label"] and item["success"] and item["adjustment"] for item in criteria)
    foot = next(item for item in criteria if item["id"] == "foot_stability")
    assert "podpora pod petama" in foot["adjustment"]
    assert "klin" not in foot["adjustment"].lower()
    trunk = next(item for item in criteria if item["id"] == "trunk_control")
    assert "čim bolj pokončen" in trunk["success"]
