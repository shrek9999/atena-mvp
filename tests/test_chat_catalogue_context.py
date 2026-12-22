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
        lambda _messages: {"bodyweight", "dumbbell", "kettlebell", "barbell"},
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
