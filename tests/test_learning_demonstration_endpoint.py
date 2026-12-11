from flask import Flask

import coach_routes
from coach_routes import coach_bp


def _client(monkeypatch):
    monkeypatch.setenv("AI_COACH_TEST_TOKEN", "test-only-secret")
    app = Flask(__name__)
    app.register_blueprint(coach_bp)
    return app.test_client()


def test_learning_demonstrations_endpoint_requires_pilot_authentication(monkeypatch):
    client = _client(monkeypatch)
    response = client.get("/coach/learning-demonstrations")
    assert response.status_code == 403


def test_learning_demonstrations_endpoint_returns_only_registry_publishable_records(monkeypatch):
    client = _client(monkeypatch)
    response = client.get(
        "/coach/learning-demonstrations",
        headers={"X-Pilot-Token": "test-only-secret"},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["source"] == "approved_video_registry"
    assert set(body["demonstrations"]) == {
        "squat", "hinge", "horizontal_push", "horizontal_pull", "vertical_push", "lunge"
    }
    expected = {
        "squat": "vGu9T3FFjmc",
        "hinge": "8KhEVCDOkRk",
        "horizontal_push": "86n5otUHfMQ",
        "lunge": "MYg8xEdmTGk",
    }
    for pattern, video_id in expected.items():
        assert any(
            video["video_id"] == video_id
            for video in body["demonstrations"][pattern]
        ), pattern

    # The trainer approved this video specifically for the dowel/broomstick
    # bent-over-row learning task. It is not an exercise-load prescription.
    assert [video["video_id"] for video in body["demonstrations"]["horizontal_pull"]] == ["MSV-lzGszlA"]
    for pattern in ("squat", "hinge", "horizontal_push", "lunge"):
        assert body["demonstrations"][pattern]
        assert all(video["channel_name"] == "ATENA" for video in body["demonstrations"][pattern])
    assert [video["video_id"] for video in body["demonstrations"]["vertical_push"]] == ["TNiOG70LdxI"]
    assert body["demonstrations"]["vertical_push"][0]["learning_method_id"] == "light_overhead_press"


def test_learning_demonstrations_endpoint_rejects_unknown_patterns(monkeypatch):
    client = _client(monkeypatch)
    response = client.get(
        "/coach/learning-demonstrations?pattern=jump",
        headers={"X-Pilot-Token": "test-only-secret"},
    )
    assert response.status_code == 400


def test_learning_demonstrations_endpoint_returns_public_fields_only(monkeypatch):
    client = _client(monkeypatch)
    approved_record = {
        "video_id": "approved12345",
        "provider": "youtube",
        "channel_name": "ATENA",
        "title": "Approved squat demonstration",
        "source_url": "https://www.youtube.com/watch?v=approved12345",
        "embed_url": "https://www.youtube-nocookie.com/embed/approved12345",
        "movement_pattern": "squat",
        "exercise_id": "air_squat",
        "learning_method_id": "bodyweight_squat",
        "content_scope": "exact_exercise_demonstration",
        "language": "en",
        "duration_seconds": 12,
        "review_status": "owner_approved",
        "embed_allowed": True,
        "review_notes": "Internal editorial note; never expose.",
    }
    monkeypatch.setattr(
        coach_routes,
        "_learning_task_videos",
        lambda pattern, method_id, exercise_id: [approved_record] if pattern == "squat" else [],
    )
    response = client.get(
        "/coach/learning-demonstrations?pattern=squat",
        headers={"X-Pilot-Token": "test-only-secret"},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["demonstrations"]["squat"][0]["video_id"] == "approved12345"
    assert body["demonstrations"]["squat"][0]["source_url"] == approved_record["source_url"]
    assert "review_status" not in body["demonstrations"]["squat"][0]
    assert "embed_allowed" not in body["demonstrations"]["squat"][0]
    assert "review_notes" not in body["demonstrations"]["squat"][0]
    assert set(body["demonstrations"]) == {"squat"}


def test_horizontal_pull_demo_does_not_substitute_the_loaded_barbell_row_for_stick_learning(monkeypatch):
    client = _client(monkeypatch)
    calls = []
    monkeypatch.setattr(
        coach_routes,
        "_learning_task_videos",
        lambda pattern, method_id, exercise_id: calls.append((pattern, method_id, exercise_id)) or [],
    )
    response = client.get(
        "/coach/learning-demonstrations?pattern=horizontal_pull",
        headers={"X-Pilot-Token": "test-only-secret"},
    )
    assert response.status_code == 200
    assert calls == [("horizontal_pull", "dowel_bent_over_row", None)]


def test_lunge_demo_uses_the_reverse_lunge_c1_module(monkeypatch):
    client = _client(monkeypatch)
    calls = []
    monkeypatch.setattr(
        coach_routes,
        "_learning_task_videos",
        lambda pattern, method_id, exercise_id: calls.append((pattern, method_id, exercise_id)) or [],
    )
    response = client.get(
        "/coach/learning-demonstrations?pattern=lunge",
        headers={"X-Pilot-Token": "test-only-secret"},
    )
    assert response.status_code == 200
    assert calls == [("lunge", None, "reverse_lunge")]
