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
        "D5RhXg7ahfI": ("vertical_push", None),
        "GrcA2Xh06x8": ("vertical_push", "plate_overhead_press"),
        "f6LSIpaDdSA": ("squat", "reaching_squat"),
        "4SXniOAEU5U": ("horizontal_push", "push_up"),
        "2QuHyICgWPU": ("horizontal_pull", None),
    }
    for video_id, (pattern, exercise_id) in expected.items():
        video = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == video_id)
        assert video["movement_pattern"] == pattern
        assert video["exercise_id"] == exercise_id
        assert video["review_status"] == "owner_approved"
        assert video["embed_allowed"] is True
        assert video["duration_seconds"] is None


def test_exact_exercise_videos_are_returned_for_their_exercise():
    assert get_video_demonstrations(exercise_id="reverse_lunge")[0]["video_id"] == "SRGGZKWG5rI"
    assert get_video_demonstrations(exercise_id="squat_goblet")[0]["video_id"] == "dxHdegoDGPM"
    assert get_video_demonstrations(exercise_id="barbell_bent_over_row") == []
    assert get_video_demonstrations(exercise_id="plate_overhead_press")[0]["video_id"] == "GrcA2Xh06x8"
    assert get_video_demonstrations(exercise_id="push_up")[0]["video_id"] == "4SXniOAEU5U"


def test_reaching_squat_video_is_linked_to_exact_learning_method():
    videos = get_video_demonstrations(learning_method_id="air_squat_counterweight")
    assert any(v["video_id"] == "f6LSIpaDdSA" for v in videos)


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
    assert len(get_video_demonstrations(movement_pattern="squat")) == 5
    assert len(get_video_demonstrations(movement_pattern="hinge")) == 2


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


def test_generic_row_and_overhead_demos_are_not_mapped_to_equipment_specific_exercises():
    row = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == "2QuHyICgWPU")
    overhead = next(v for v in VIDEO_DEMONSTRATIONS.values() if v["video_id"] == "D5RhXg7ahfI")
    assert row["exercise_id"] is None
    assert row["content_scope"] == "general_horizontal_pull_demonstration"
    assert overhead["exercise_id"] is None
    assert overhead["content_scope"] == "general_vertical_push_demonstration"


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


def test_user_confirmed_demonstrations_are_attached_to_the_matching_c1_patterns():
    expected = {
        ("hinge", "kettlebell_lateral_deadlift"): "mzD6t7Yo0Sw",
        ("lunge", "reverse_lunge"): "SRGGZKWG5rI",
        ("squat", "squat_goblet"): "dxHdegoDGPM",
        ("horizontal_push", "push_up"): "4SXniOAEU5U",
        ("horizontal_pull", "barbell_bent_over_row"): "2QuHyICgWPU",
        ("vertical_push", "plate_overhead_press"): "GrcA2Xh06x8",
    }
    for (pattern, exercise_id), video_id in expected.items():
        videos = _learning_task_videos(pattern, None, exercise_id)
        assert any(video["video_id"] == video_id for video in videos), (pattern, exercise_id)

    assert _learning_task_videos("horizontal_push", None, "reverse_lunge") == []
    assert _learning_task_videos("horizontal_push", None, "squat_goblet") == []


def test_exact_video_links_are_not_cross_applied_to_other_patterns():
    assert _learning_task_videos("lunge", None, "kettlebell_lateral_deadlift") == []
    assert _learning_task_videos("horizontal_push", None, "squat_goblet") == []


def test_new_video_variations_are_real_catalogue_exercises():
    from training.catalogue import get_exercise
    assert get_exercise("kettlebell_lateral_deadlift")["equipment"] == ["kettlebell"]
    assert get_exercise("plate_overhead_press")["equipment"] == ["weight_plate"]
    assert get_video_demonstrations(exercise_id="kettlebell_lateral_deadlift")[0]["video_id"] == "mzD6t7Yo0Sw"
    assert get_video_demonstrations(exercise_id="plate_overhead_press")[0]["video_id"] == "GrcA2Xh06x8"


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
        "video_id": "genericvertical123",
        "active": True,
        "review_status": "owner_approved",
        "rights_status": "youtube_platform_embed_only",
        "embed_allowed": True,
        "embed_url": "https://www.youtube-nocookie.com/embed/genericvertical123",
        "movement_pattern": "vertical_push",
        "exercise_id": None,
        "learning_method_id": None,
        "content_scope": "general_vertical_push_demonstration",
    }
    monkeypatch.setattr(program, "get_video_demonstrations", lambda **kwargs: [record])
    assert program._learning_task_videos("vertical_push", "light_overhead_press", None) == [record]
    assert program._learning_task_videos("squat", None, None) == []
