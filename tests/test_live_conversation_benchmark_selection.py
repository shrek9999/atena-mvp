from tests.run_live_conversation_quality_benchmark import select_scenarios


def test_empty_selection_runs_the_full_benchmark_suite():
    scenarios = [{"id": "G01"}, {"id": "G02"}, {"id": "G03"}]
    assert select_scenarios(scenarios, "") == scenarios


def test_targeted_selection_preserves_requested_order_and_excludes_other_cases():
    scenarios = [{"id": "G01"}, {"id": "G12"}, {"id": "G20"}, {"id": "G22"}, {"id": "G23"}]
    selected = select_scenarios(scenarios, "G22,G12,G23")
    assert [item["id"] for item in selected] == ["G22", "G12", "G23"]


def test_unknown_scenario_id_is_rejected_instead_of_silently_skipped():
    try:
        select_scenarios([{"id": "G01"}], "G01,G99")
    except ValueError as exc:
        assert "G99" in str(exc)
    else:
        raise AssertionError("Unknown benchmark scenario IDs must be rejected.")


def test_all_keyword_selects_the_full_benchmark_suite():
    scenarios = [{"id": "G01"}, {"id": "G02"}, {"id": "G03"}]
    assert select_scenarios(scenarios, "ALL") == scenarios


def test_full_keyword_is_case_insensitive():
    scenarios = [{"id": "G01"}, {"id": "G02"}]
    assert select_scenarios(scenarios, "full") == scenarios


def test_post_review_targeted_regression_set_selects_five_known_ids():
    scenarios = [
        {"id": "G04"},
        {"id": "G10"},
        {"id": "G12"},
        {"id": "G17"},
        {"id": "G19"},
        {"id": "G24"},
    ]
    selected = select_scenarios(scenarios, "G04,G10,G12,G17,G19")
    assert [item["id"] for item in selected] == ["G04", "G10", "G12", "G17", "G19"]

def test_duplicate_scenario_ids_are_rejected_to_prevent_unintended_model_calls():
    scenarios = [{"id": "G04"}, {"id": "G10"}]
    try:
        select_scenarios(scenarios, "G04,G10,G04")
    except ValueError as exc:
        assert "Duplicate scenario ID" in str(exc)
        assert "G04" in str(exc)
    else:
        raise AssertionError("Duplicate scenario IDs must be rejected.")



def test_p4_selection_contains_twenty_scenarios_including_nutrition_and_safety():
    from tests.run_live_conversation_quality_benchmark import P4_SCENARIO_IDS

    scenarios = [{"id": f"G{i:02d}"} for i in range(1, 25)]
    selected = select_scenarios(scenarios, "P4")
    assert len(P4_SCENARIO_IDS) == 20
    assert [item["id"] for item in selected] == list(P4_SCENARIO_IDS)
    assert {"G07", "G08", "G16", "G24"}.issubset(P4_SCENARIO_IDS)
    assert "G21" in P4_SCENARIO_IDS
    nutrition_case = next(item for item in scenarios if item["id"] == "G21")
    assert len(nutrition_case["turns"]) == 1  # synthetic selection fixture only
