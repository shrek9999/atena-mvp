import coach_routes


def test_chat_catalogue_context_excludes_one_arm_rows_and_keeps_bilateral_rows(monkeypatch):
    monkeypatch.setattr(
        coach_routes,
        "_profile_from_messages",
        lambda _messages: {"goal": "strength_hypertrophy", "experience": "intermediate"},
    )
    monkeypatch.setattr(
        coach_routes,
        "_profile_available_equipment",
        lambda _messages: {"bodyweight", "dumbbell", "kettlebell", "barbell", "two_implements"},
    )

    context = coach_routes._verified_exercise_catalogue_context(
        [{"role": "user", "content": "I want strength and muscle mass."}]
    )

    assert "Veslanje z eno roko" not in context
    assert "Enoročno veslanje s kettlebellom" not in context
    assert "Predklonjeno veslanje z ročkami ali kettlebelli" in context


def test_c1_hinge_chat_guidance_uses_the_dowel_method_not_a_wall_hinge():
    assert "wall hip hinge" not in coach_routes.SYSTEM_PROMPT
    assert "dowel-based three-contact check" in coach_routes.SYSTEM_PROMPT
    assert "Do not use a wall hinge as the C1 learning test" in coach_routes.SYSTEM_PROMPT
    assert "Do not recommend, teach, progress to, or require a demonstration of a one-arm" in coach_routes.SYSTEM_PROMPT


def test_chat_equipment_parser_distinguishes_one_kettlebell_from_a_pair(monkeypatch):
    monkeypatch.setattr(coach_routes, "_profile_from_messages", lambda _messages: {})
    one = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have one kettlebell at home."}]
    )
    pair = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have two kettlebells at home."}]
    )
    assert "kettlebell" in one
    assert "two_implements" not in one
    assert "kettlebell" in pair
    assert "two_implements" in pair


def test_structured_equipment_can_be_explicitly_extended_by_chat_pair_confirmation(monkeypatch):
    monkeypatch.setattr(
        coach_routes,
        "_profile_from_messages",
        lambda _messages: {"equipment": ["kettlebell"], "equipment_confirmed": True},
    )
    pair = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have two kettlebells at home."}]
    )
    assert "kettlebell" in pair
    assert "two_implements" in pair


def test_chat_equipment_parser_accepts_numeric_pair_confirmation(monkeypatch):
    monkeypatch.setattr(coach_routes, "_profile_from_messages", lambda _messages: {})
    equipment = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have 2 kettlebells."}]
    )
    assert "kettlebell" in equipment
    assert "two_implements" in equipment


def test_full_gym_does_not_assume_a_heel_wedge_or_stable_heel_support(monkeypatch):
    monkeypatch.setattr(coach_routes, "_profile_from_messages", lambda _messages: {})
    equipment = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I train at a fully equipped gym."}]
    )
    assert "dumbbell" in equipment
    assert "two_implements" in equipment
    assert "heel_wedge" not in equipment
    assert "slant_board" not in equipment
    assert "stable_heel_support" not in equipment


def test_explicit_heel_wedge_confirms_stable_heel_support(monkeypatch):
    monkeypatch.setattr(coach_routes, "_profile_from_messages", lambda _messages: {})
    equipment = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have a stable heel wedge at home."}]
    )
    assert "heel_wedge" not in equipment
    assert "stable_heel_support" in equipment


def test_structured_heel_wedge_profile_unlocks_stable_heel_support(monkeypatch):
    monkeypatch.setattr(
        coach_routes,
        "_profile_from_messages",
        lambda _messages: {"equipment": ["stable_heel_support"], "equipment_confirmed": True},
    )
    equipment = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have a heel wedge."}]
    )
    assert "stable_heel_support" in equipment
    assert "heel_wedge" not in equipment




def test_structured_chat_profile_can_be_extended_by_explicit_heel_support_confirmation(monkeypatch):
    monkeypatch.setattr(
        coach_routes,
        "_profile_from_messages",
        lambda _messages: {"equipment": ["dumbbell"], "equipment_confirmed": True},
    )
    equipment = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I also have a stable heel wedge."}]
    )
    assert "dumbbell" in equipment
    assert "stable_heel_support" in equipment


def test_chat_requires_explicit_secure_anchor_for_band_rows(monkeypatch):
    monkeypatch.setattr(coach_routes, "_profile_from_messages", lambda _messages: {})
    without_anchor = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have a resistance band."}]
    )
    with_anchor = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I have a resistance band and a secure anchor point."}]
    )
    assert "resistance_band" in without_anchor
    assert "anchor_point" not in without_anchor
    assert "resistance_band" in with_anchor
    assert "anchor_point" in with_anchor


def test_structured_chat_profile_can_be_extended_by_explicit_secure_anchor(monkeypatch):
    monkeypatch.setattr(
        coach_routes,
        "_profile_from_messages",
        lambda _messages: {"equipment": ["resistance_band"], "equipment_confirmed": True},
    )
    equipment = coach_routes._profile_available_equipment(
        [{"role": "user", "content": "I also have a purpose-built secure anchor."}]
    )
    assert "resistance_band" in equipment
    assert "anchor_point" in equipment




def test_chat_catalogue_exposes_band_row_only_with_confirmed_secure_anchor(monkeypatch):
    monkeypatch.setattr(
        coach_routes,
        "_profile_from_messages",
        lambda _messages: {"goal": "strength_hypertrophy", "experience": "intermediate"},
    )
    monkeypatch.setattr(
        coach_routes,
        "_profile_available_equipment",
        lambda _messages: {"resistance_band"},
    )
    without_anchor = coach_routes._verified_exercise_catalogue_context(
        [{"role": "user", "content": "I want a horizontal pull."}]
    )
    assert "Veslanje z elastiko" not in without_anchor

    monkeypatch.setattr(
        coach_routes,
        "_profile_available_equipment",
        lambda _messages: {"resistance_band", "anchor_point"},
    )
    with_anchor = coach_routes._verified_exercise_catalogue_context(
        [{"role": "user", "content": "I want a horizontal pull."}]
    )
    assert "Veslanje z elastiko" in with_anchor


