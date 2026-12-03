from flask import Flask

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
    # Current registry has no record with both explicit content approval and
    # confirmed embed permission. Pending and owner-approved-but-unconfirmed
    # videos must remain hidden from the learner.
    assert all(videos == [] for videos in body["demonstrations"].values())


def test_learning_demonstrations_endpoint_rejects_unknown_patterns(monkeypatch):
    client = _client(monkeypatch)
    response = client.get(
        "/coach/learning-demonstrations?pattern=jump",
        headers={"X-Pilot-Token": "test-only-secret"},
    )
    assert response.status_code == 400
