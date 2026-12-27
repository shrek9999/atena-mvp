from training.program import _learning_task_videos
from training.video_demonstrations import (
    FUNCTIONAL_SKILL_CATEGORIES,
    VIDEO_DEMONSTRATIONS,
    get_functional_skill_categories,
    get_video_demonstrations,
)


def test_all_ten_user_supplied_fzs_videos_are_registered():
    expected = {
        "mzD6t7Yo0Sw": ("hinge", "kettlebell_lateral_deadlift"),
        "SRGGZKWG5rI": ("lunge", "reverse_lunge"),
        "dxHdegoDGPM": ("squat", "squat_goblet"),
        "rHUOqAQE_WE": ("squat", "heel_elevated_squat"),
        "he_fE0HwGNw": ("hinge", None),
        "D5RhXg7ahfI": ("vertical_push", "barbell_overhead_press"),
        "GrcA2Xh06x8": ("vertical_push", "plate_overhead_press"),
        "f6LSIpaDdSA": ("squat", "reaching_squat"),
        "4SXniOAEU5U": ("horizontal_push", "push_up"),
        "2QuHyICgWPU": ("horizontal_pull", "barbell_bent_over_row"),
    }
    for video_id, (pattern, exercise_id) in expected.items():
        video = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == video_id)
        assert video["movement_pattern"] == pattern
        assert video["exercise_id"] == exercise_id
        assert video["review_status"] == "owner_approved"
        assert video["embed_allowed"] is True
        assert video["duration_seconds"] is None


def test_dowel_hinge_video_review_note_describes_the_correct_learning_method():
    record = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == "8KhEVCDOkRk")
    assert record["learning_method_id"] == "dowel_four_point"
    assert "predklona s palico" in record["review_notes"].lower()
    assert "potisk nad glavo" not in record["review_notes"].lower()


def test_exact_exercise_videos_are_returned_for_their_exercise():
    assert get_video_demonstrations(exercise_id="reverse_lunge")[0]["video_id"] == "MYg8xEdmTGk"
    assert get_video_demonstrations(exercise_id="squat_goblet")[0]["video_id"] == "iFEJIbE0oz8"
    assert get_video_demonstrations(exercise_id="barbell_bent_over_row")[0]["video_id"] == "2QuHyICgWPU"
    assert [v["video_id"] for v in get_video_demonstrations(learning_method_id="dowel_bent_over_row")] == ["MSV-lzGszlA"]
    assert get_video_demonstrations(exercise_id="plate_overhead_press")[0]["video_id"] == "TNiOG70LdxI"
    assert [v["video_id"] for v in get_video_demonstrations(learning_method_id="light_overhead_press")] == ["TNiOG70LdxI"]
    assert get_video_demonstrations(exercise_id="push_up")[0]["video_id"] == "fAMAAO21OC0"


def test_programme_exercise_demonstrations_preserve_fzs_and_atena_source_attribution():
    from training.program import _exercise_demonstrations

    fzs = _exercise_demonstrations("barbell_bent_over_row")
    assert len(fzs) == 1
    assert fzs[0]["video_id"] == "2QuHyICgWPU"
    assert fzs[0]["channel_name"] == "Fitnes zveza Slovenije (FZS)"

    atena = _exercise_demonstrations("push_up_incline")
    assert len(atena) == 1
    assert atena[0]["video_id"] == "86n5otUHfMQ"
    assert atena[0]["channel_name"] == "ATENA"


def test_generic_overhead_press_video_is_separate_from_the_light_press_learning_method():
    generic = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == "_J1G7--TRus")
    assert generic["movement_pattern"] == "vertical_push"
    assert generic["exercise_id"] is None
    assert generic["learning_method_id"] is None
    assert generic["content_scope"] == "general_vertical_push_demonstration"
    exact = get_video_demonstrations(learning_method_id="light_overhead_press")
    assert [v["video_id"] for v in exact] == ["TNiOG70LdxI"]


def test_reaching_squat_video_is_linked_to_exact_learning_method():
    videos = get_video_demonstrations(learning_method_id="air_squat_counterweight")
    assert any(v["video_id"] == "TsvR35GVG1Q" for v in videos)


def test_every_learning_method_video_maps_to_a_real_method_for_its_pattern():
    from training.movement_coaching import PATTERN_DEFINITIONS

    for record in VIDEO_DEMONSTRATIONS.values():
        method_id = record.get("learning_method_id")
        if method_id is None:
            continue
        pattern = record["movement_pattern"]
        methods = PATTERN_DEFINITIONS[pattern]["learning_methods"]
        assert any(method["id"] == method_id for method in methods), (pattern, method_id)


def test_lookup_filters_by_movement_pattern():
    assert sum(v["channel_name"] == "ATENA" for v in get_video_demonstrations(movement_pattern="squat")) == 7
    assert sum(v["channel_name"] == "ATENA" for v in get_video_demonstrations(movement_pattern="hinge")) == 5


def test_video_lookup_returns_copies():
    videos = get_video_demonstrations()
    videos[0]["title"] = "mutated"
    assert all(v["title"] != "mutated" for v in VIDEO_DEMONSTRATIONS.values())


def test_future_functional_skills_are_taxonomy_not_fake_video_records():
    skills = get_functional_skill_categories()
    assert {"burpee", "box_jump", "wall_ball"}.issubset(skills)
    assert all("video_id" not in item for item in skills.values())


def test_every_exact_exercise_demo_reference_exists_in_the_catalogue():
    from training.catalogue import get_exercise
    from training.video_demonstrations import VIDEO_DEMONSTRATIONS

    for record in VIDEO_DEMONSTRATIONS.values():
        exercise_id = record.get("exercise_id")
        if exercise_id is not None:
            assert get_exercise(exercise_id) is not None, exercise_id


def test_all_pending_catalogue_mapping_scopes_have_been_resolved():
    from training.video_demonstrations import VIDEO_DEMONSTRATIONS

    assert all(
        record.get("content_scope") != "exercise_demonstration_pending_catalogue_mapping"
        for record in VIDEO_DEMONSTRATIONS.values()
    )
    assert VIDEO_DEMONSTRATIONS["fzs_kettlebell_lateral_deadlift_mzd6t7yo0sw"]["exercise_id"] == "kettlebell_lateral_deadlift"
    assert VIDEO_DEMONSTRATIONS["fzs_plate_overhead_press_grcaxh06x8"]["exercise_id"] == "plate_overhead_press"


def test_confirmed_barbell_row_and_overhead_demos_map_to_exact_exercises():
    row = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == "2QuHyICgWPU")
    overhead = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == "D5RhXg7ahfI")
    assert row["exercise_id"] == "barbell_bent_over_row"
    assert row["content_scope"] == "exact_exercise_demonstration"
    assert overhead["exercise_id"] == "barbell_overhead_press"
    assert overhead["content_scope"] == "exact_exercise_demonstration"


def test_source_titles_are_recorded_separately_from_content_approval():
    confirmed_ids = ["CIwsqlgeNAs", "mzD6t7Yo0Sw", "SRGGZKWG5rI", "dxHdegoDGPM", "rHUOqAQE_WE", "he_fE0HwGNw", "D5RhXg7ahfI", "GrcA2Xh06x8", "f6LSIpaDdSA", "4SXniOAEU5U", "2QuHyICgWPU"]
    for video_id in ["CIwsqlgeNAs", *confirmed_ids]:
        record = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == video_id)
        assert record["source_title_verified"] is True
        assert record["review_status"] == "owner_approved"
        assert record["embed_allowed"] is (video_id in confirmed_ids)


def test_generic_hinge_demo_is_not_mapped_to_a_work_exercise():
    from training.video_demonstrations import VIDEO_DEMONSTRATIONS

    record = VIDEO_DEMONSTRATIONS["fzs_hip_hinge_he_fe0hwgnw"]
    assert record["exercise_id"] is None
    assert record["content_scope"] == "general_hinge_demonstration"


def test_c1_uses_only_exact_atena_demos_and_never_falls_back_to_fzs():
    expected = {
        ("squat", "bodyweight_squat", "air_squat"): "vGu9T3FFjmc",
        ("lunge", None, "reverse_lunge"): "MYg8xEdmTGk",
        ("horizontal_push", "incline_push_up", "push_up_incline"): "86n5otUHfMQ",
    }
    for (args, video_id) in expected.items():
        videos = _learning_task_videos(*args)
        assert any(video["video_id"] == video_id for video in videos)
        assert all(video["channel_name"] == "ATENA" for video in videos)

    # Coach confirmed the required stick/barbell and light learning loads.
    assert any(v["video_id"] == "8KhEVCDOkRk" for v in _learning_task_videos("hinge", "dowel_four_point", None))
    assert any(v["video_id"] == "MSV-lzGszlA" for v in _learning_task_videos("horizontal_pull", "dowel_bent_over_row", None))
    overhead = _learning_task_videos("vertical_push", "light_overhead_press", None)
    assert any(video["video_id"] == "TNiOG70LdxI" for video in overhead)
    assert all(video["channel_name"] == "ATENA" for video in overhead)


def test_c1_never_returns_fzs_or_third_party_video_fallbacks(monkeypatch):
    from training import program

    non_atena = {
        "video_id": "externaldemo123",
        "channel_name": "Fitnes zveza Slovenije (FZS)",
        "active": True,
        "review_status": "owner_approved",
        "rights_status": "owner_approved",
        "embed_allowed": True,
        "embed_url": "https://www.youtube-nocookie.com/embed/externaldemo123",
        "movement_pattern": "hinge",
        "exercise_id": None,
        "learning_method_id": None,
        "content_scope": "general_hinge_demonstration",
    }
    monkeypatch.setattr(program, "get_video_demonstrations", lambda **kwargs: [non_atena])
    assert program._learning_task_videos("hinge", None, None) == []


def test_exact_video_links_are_not_cross_applied_to_other_patterns():
    assert _learning_task_videos("lunge", None, "kettlebell_lateral_deadlift") == []
    assert _learning_task_videos("horizontal_push", None, "squat_goblet") == []


def test_new_video_variations_are_real_catalogue_exercises():
    from training.catalogue import get_exercise
    assert get_exercise("kettlebell_lateral_deadlift")["equipment"] == ["kettlebell"]
    assert get_exercise("plate_overhead_press")["equipment"] == ["weight_plate"]
    assert get_video_demonstrations(exercise_id="kettlebell_lateral_deadlift")[0]["video_id"] == "mzD6t7Yo0Sw"
    assert get_video_demonstrations(exercise_id="plate_overhead_press")[0]["video_id"] == "TNiOG70LdxI"


def test_vertical_pull_demonstrations_are_mapped_without_confusing_assisted_pull_up_and_row():
    for exercise_id, video_id in {
        "pull_up": "lkqw5Ysf3zA",
        "band_assisted_pull_up": "fzsc4e6rSZ0",
    }.items():
        videos = get_video_demonstrations(exercise_id=exercise_id)
        assert any(video["video_id"] == video_id for video in videos)
        assert all(video["movement_pattern"] == "vertical_pull" for video in videos)

    foot_videos = get_video_demonstrations(exercise_id="foot_assisted_pull_up")
    assert len(foot_videos) == 1
    assert foot_videos[0]["provider"] == "external_reference"
    assert foot_videos[0]["embed_url"] is None
    assert "supported-pull-up" in foot_videos[0]["source_url"]
    assert "inverted row" not in foot_videos[0]["title"].lower()


def test_approved_generic_pattern_demo_is_used_only_for_its_matching_learning_task(monkeypatch):
    from training import program

    record = {
        "video_id": "genericjump123",
        "active": True,
        "review_status": "owner_approved",
        "rights_status": "youtube_platform_embed_only",
        "embed_allowed": True,
        "embed_url": "https://www.youtube-nocookie.com/embed/genericjump123",
        "movement_pattern": "jump",
        "exercise_id": None,
        "learning_method_id": None,
        "content_scope": "general_jump_demonstration",
        "channel_name": "ATENA",
    }
    monkeypatch.setattr(program, "get_video_demonstrations", lambda **kwargs: [record])
    assert program._learning_task_videos("jump", None, None) == [record]
    assert program._learning_task_videos("squat", None, None) == []



def test_step_up_interval_conditioning_uses_the_approved_step_up_video():
    videos = get_video_demonstrations(exercise_id="step_up_intervals")
    assert len(videos) == 1
    assert videos[0]["video_id"] == "UdzT3ilGn5U"
    assert videos[0]["content_scope"] == "exact_exercise_demonstration"
    assert videos[0]["review_status"] == "owner_approved"
    assert videos[0]["embed_allowed"] is True


def test_core_metcon_demos_are_mapped_to_the_exact_exercises():
    expected = {
        "barbell_thruster": "4cQ3A5vP_uk",
        "box_jump": "Fmon15EtYjw",
        "burpee": "bSDVD3HkYj8",
        "walking_lunge": "UkH_dNa9wm0",
        "step_up_intervals": "UdzT3ilGn5U",
    }
    for exercise_id, video_id in expected.items():
        videos = get_video_demonstrations(exercise_id=exercise_id)
        assert any(
            video["video_id"] == video_id
            and video["content_scope"] == "exact_exercise_demonstration"
            and video["review_status"] == "owner_approved"
            and video["embed_allowed"] is True
            for video in videos
        ), exercise_id


def test_overhead_press_general_video_is_not_mapped_to_an_unverified_exact_exercise():
    matching = [
        item for item in get_video_demonstrations()
        if item["video_id"] == "_J1G7--TRus"
    ]
    assert len(matching) == 1
    video = matching[0]
    assert video["movement_pattern"] == "vertical_push"
    assert video["exercise_id"] is None
    assert video["content_scope"] == "general_vertical_push_demonstration"



def test_supported_split_squat_reuses_only_its_explicitly_declared_base_demo():
    from training.program import _exercise_demonstrations
    from training.catalogue import get_exercise

    exercise = get_exercise("supported_split_squat")
    assert exercise["demonstration_reference_id"] == "split_squat"

    videos = _exercise_demonstrations(
        "supported_split_squat",
        exercise["demonstration_reference_id"],
    )
    assert len(videos) == 1
    assert videos[0]["video_id"] == "YxSJB_5rozM"
    assert videos[0]["channel_name"] == "ATENA"
    assert videos[0]["reference_exercise_id"] == "split_squat"
    assert "base split squat" in videos[0]["reference_note_en"].lower()
    assert "hand support" in videos[0]["reference_note_en"].lower()


def test_kettlebell_row_never_inherits_a_dowel_learning_or_barbell_demo():
    from training.catalogue import get_exercise
    from training.program import _exercise_demonstrations

    single_kettlebell_row = get_exercise("kettlebell_one_arm_row")
    assert single_kettlebell_row["catalogue_status"] == "internal_support"
    assert single_kettlebell_row["loading_mode"] == "external_load"

    # No ATENA clip currently demonstrates this exact loaded kettlebell row.
    # The dowel-learning clip and FZS barbell-row clip must not be cross-applied.
    assert _exercise_demonstrations("kettlebell_one_arm_row") == []
    assert _exercise_demonstrations("dumbbell_bent_over_row") == []

    barbell_row = _exercise_demonstrations("barbell_bent_over_row")
    assert len(barbell_row) == 1
    assert barbell_row[0]["video_id"] == "2QuHyICgWPU"
    assert barbell_row[0]["channel_name"] == "Fitnes zveza Slovenije (FZS)"
