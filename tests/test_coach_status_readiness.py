from flask import Flask

import coach_routes


def _client():
    app = Flask(__name__)
    app.register_blueprint(coach_routes.coach_bp)
    return app.test_client()


def test_coach_status_fails_closed_when_gemini_key_is_missing(monkeypatch):
    monkeypatch.setenv("AI_COACH_TEST_TOKEN", "pilot-test-secret")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    response = _client().get(
        "/coach/status",
        headers={"X-Pilot-Token": "pilot-test-secret"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["chat_available"] is False
    assert payload["chat_provider"] is None
    assert payload["model"] is None
    assert payload["program_available"] is True
    assert payload["catalogue_count"] == 128
    assert "GEMINI_API_KEY" not in str(payload)


def test_coach_status_reports_gemini_configuration_without_exposing_key(monkeypatch):
    monkeypatch.setenv("AI_COACH_TEST_TOKEN", "pilot-test-secret")
    monkeypatch.setenv("GEMINI_API_KEY", "do-not-return-this-secret")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

    response = _client().get(
        "/coach/status",
        headers={"X-Pilot-Token": "pilot-test-secret"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["chat_available"] is True
    assert payload["chat_provider"] == "google_gemini"
    assert payload["model"] == "gemini-3.1-flash-lite"
    assert payload["program_available"] is True
    assert "do-not-return-this-secret" not in str(payload)


def test_coach_status_requires_valid_pilot_token(monkeypatch):
    monkeypatch.setenv("AI_COACH_TEST_TOKEN", "pilot-test-secret")
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")

    response = _client().get(
        "/coach/status",
        headers={"X-Pilot-Token": "wrong-token"},
    )

    assert response.status_code == 403
    assert "test-api-key" not in response.get_data(as_text=True)
