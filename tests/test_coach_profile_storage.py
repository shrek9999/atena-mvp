import hashlib
import sqlite3

from flask import Flask

from coach_routes import coach_bp, LEARNING_CONTROL_CRITERIA
from training.catalogue import load_catalogue
from training.movement_coaching import PATTERN_DEFINITIONS


def _client(monkeypatch, tmp_path, *, health_consent=False):
    monkeypatch.setenv("AI_COACH_TEST_TOKEN", "pilot-test-secret")
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "true")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "true")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_VERSION", "test-v1")
    monkeypatch.setenv("ATENA_ALLOW_SQLITE_STORAGE", "true")
    monkeypatch.setenv("ATENA_DATABASE_URL", f"sqlite:///{tmp_path / 'atena-test.sqlite3'}")
    app = Flask(__name__)
    app.register_blueprint(coach_bp)
    return app.test_client()


def _create(client, *, health_consent=False):
    response = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "test-v1",
            "health_data_consent": health_consent,
            "profile": {
                "goal": "hypertrophy",
                "experience": "intermediate",
                "equipment": ["barbell", "rack", "dumbbell", "bench"],
                "sessions_per_week": 2,
                "session_minutes": 60,
                "available_days": ["monday", "thursday"],
            },
        },
    )
    assert response.status_code == 201
    return response.get_json()


def _save_six_pattern_learning_progress(client, profile_id, token):
    response = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
        json={"patterns": {
            pattern: {"criteria": {key: True for key in criteria}}
            for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
        }},
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()

def test_profile_creation_requires_pilot_authorization(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = client.post("/coach/profile", json={
        "privacy_notice_acknowledged": True,
        "privacy_notice_version": "test-v1",
        "profile": {
            "goal": "hypertrophy", "experience": "beginner", "equipment": [],
            "sessions_per_week": 2, "session_minutes": 45,
        },
    })
    assert response.status_code == 403


def test_profile_creation_requires_privacy_notice_acknowledgement(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = client.post("/coach/profile", headers={"X-Pilot-Token": "pilot-test-secret"}, json={
        "privacy_notice_version": "test-v1",
        "profile": {
            "goal": "hypertrophy", "experience": "beginner", "equipment": [],
            "sessions_per_week": 2, "session_minutes": 45,
        },
    })
    assert response.status_code == 400


def test_profile_access_token_is_returned_once_and_only_hash_is_stored(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    assert len(token) >= 40

    conn = sqlite3.connect(tmp_path / "atena-test.sqlite3")
    stored_hash = conn.execute(
        "SELECT token_hash FROM atena_profiles WHERE profile_id = ?", (profile_id,)
    ).fetchone()[0]
    conn.close()
    assert stored_hash == hashlib.sha256(token.encode()).hexdigest()
    assert stored_hash != token


def test_profile_isolated_from_other_tokens_and_can_be_updated(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]

    denied = client.get(f"/coach/profile/{profile_id}", headers={"X-Profile-Token": "wrong-token"})
    assert denied.status_code == 404

    loaded = client.get(f"/coach/profile/{profile_id}", headers={"X-Profile-Token": token})
    assert loaded.status_code == 200
    assert loaded.get_json()["profile"]["profile"]["goal"] == "hypertrophy"

    updated = client.put(
        f"/coach/profile/{profile_id}",
        headers={"X-Profile-Token": token},
        json={"profile": {
            "goal": "strength", "experience": "intermediate",
            "equipment": ["barbell", "rack"], "sessions_per_week": 3,
            "session_minutes": 75, "available_days": ["tuesday", "friday"],
        }},
    )
    assert updated.status_code == 200
    assert updated.get_json()["profile"]["profile"]["goal"] == "strength"


def test_profile_rejects_unapproved_or_unnecessary_personal_fields(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "test-v1",
            "profile": {
                "goal": "hypertrophy", "experience": "beginner", "equipment": [],
                "sessions_per_week": 2, "session_minutes": 45,
                "full_name": "Not stored",
            },
        },
    )
    assert response.status_code == 400


def test_training_history_accepts_catalogue_exercises_and_lists_them(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]
    headers = {"X-Profile-Token": token}
    response = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers=headers,
        json={
            "session_date": "2026-11-01",
            "duration_minutes": 55,
            "difficulty": "moderate",
            "completed": True,
            "exercises": [{
                "exercise_id": exercise_id, "sets_completed": 3,
                "reps_completed": 10, "load_kg": 40, "rir": 2,
            }],
        },
    )
    assert response.status_code == 201
    sessions = client.get(f"/coach/profile/{profile_id}/sessions", headers=headers)
    assert sessions.status_code == 200
    assert len(sessions.get_json()["sessions"]) == 1
    assert sessions.get_json()["sessions"][0]["session"]["exercises"][0]["exercise_id"] == exercise_id


def test_health_related_feedback_requires_separate_explicit_consent(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=False)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]
    response = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01", "duration_minutes": 40,
            "difficulty": "easy", "completed": True,
            "exercises": [{"exercise_id": exercise_id, "sets_completed": 2, "reps_completed": 12}],
            "discomfort_reported": False,
        },
    )
    assert response.status_code == 403


def test_health_related_feedback_is_stored_only_after_separate_consent(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]
    response = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01", "duration_minutes": 40,
            "difficulty": "moderate", "completed": True,
            "exercises": [{"exercise_id": exercise_id, "sets_completed": 2, "reps_completed": 12}],
            "discomfort_reported": False,
        },
    )
    assert response.status_code == 201
    saved = client.get(f"/coach/profile/{profile_id}/sessions", headers={"X-Profile-Token": token})
    assert saved.get_json()["sessions"][0]["session"]["discomfort_reported"] is False


def test_training_history_rejects_free_text_and_non_catalogue_exercises(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    base = {
        "session_date": "2026-11-01", "duration_minutes": 40,
        "difficulty": "moderate", "completed": True, "exercises": [],
    }
    with_free_text = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={**base, "notes": "Free text medical history"},
    )
    assert with_free_text.status_code == 400
    unknown_exercise = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={**base, "exercises": [{
            "exercise_id": "invented-exercise", "sets_completed": 3, "reps_completed": 10,
        }]},
    )
    assert unknown_exercise.status_code == 400


def test_profile_deletion_removes_profile_and_training_history(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]
    client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01", "duration_minutes": 40,
            "difficulty": "moderate", "completed": True,
            "exercises": [{"exercise_id": exercise_id, "sets_completed": 2, "reps_completed": 12}],
        },
    )
    deleted = client.delete(f"/coach/profile/{profile_id}", headers={"X-Profile-Token": token})
    assert deleted.status_code == 200
    assert client.get(f"/coach/profile/{profile_id}", headers={"X-Profile-Token": token}).status_code == 404


def test_profile_storage_is_disabled_without_operator_flags(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "false")
    response = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "test-v1",
            "profile": {
                "goal": "hypertrophy", "experience": "beginner", "equipment": [],
                "sessions_per_week": 2, "session_minutes": 45,
            },
        },
    )
    assert response.status_code == 503


def test_withdrawing_health_consent_erases_previously_stored_discomfort_flags(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    assert created["profile"]["health_data_consent_at"]
    headers = {"X-Profile-Token": token}
    exercise_id = load_catalogue()[0]["id"]
    logged = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers=headers,
        json={
            "session_date": "2026-11-01", "duration_minutes": 40,
            "difficulty": "moderate", "completed": True,
            "exercises": [{"exercise_id": exercise_id, "sets_completed": 2, "reps_completed": 12}],
            "discomfort_reported": True,
        },
    )
    assert logged.status_code == 201

    withdrawn = client.post(
        f"/coach/profile/{profile_id}/consent",
        headers=headers,
        json={"health_data_consent": False},
    )
    assert withdrawn.status_code == 200
    assert withdrawn.get_json()["profile"]["health_data_consent"] is False
    assert withdrawn.get_json()["profile"]["health_data_consent_at"] is None
    history = client.get(f"/coach/profile/{profile_id}/sessions", headers=headers).get_json()["sessions"]
    assert "discomfort_reported" not in history[0]["session"]


def test_profile_preflight_allows_profile_token_and_rest_methods(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = client.options(
        "/coach/profile/example",
        headers={
            "Origin": "https://gregajenko.si",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type,x-profile-token",
        },
    )
    assert response.status_code == 204
    assert "PUT" in response.headers["Access-Control-Allow-Methods"]
    assert "X-Profile-Token" in response.headers["Access-Control-Allow-Headers"]


def test_profile_rejects_equipment_not_supported_by_curated_catalogue(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "test-v1",
            "profile": {
                "goal": "hypertrophy", "experience": "beginner",
                "equipment": ["imaginary_machine"], "sessions_per_week": 2,
                "session_minutes": 45,
            },
        },
    )
    assert response.status_code == 400


def test_profile_storage_stays_disabled_without_privacy_approval(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "false")
    response = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "test-v1",
            "profile": {
                "goal": "hypertrophy", "experience": "beginner", "equipment": [],
                "sessions_per_week": 2, "session_minutes": 45,
            },
        },
    )
    assert response.status_code == 503



def test_database_connectivity_endpoint_is_protected_and_read_only(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    denied = client.get("/coach/storage/check")
    assert denied.status_code == 403

    import coach_routes
    monkeypatch.setattr(coach_routes, "store_check_database_connection", lambda: True)
    checked = client.get("/coach/storage/check", headers={"X-Pilot-Token": "pilot-test-secret"})
    assert checked.status_code == 200
    assert checked.get_json() == {
        "database": "reachable",
        "user_data_storage": "still_disabled",
    }


def test_database_connectivity_endpoint_reports_unavailable_without_leaking_details(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    import coach_routes
    from coach_store import StorageUnavailable

    def fail():
        raise StorageUnavailable("private connection detail")

    monkeypatch.setattr(coach_routes, "store_check_database_connection", fail)
    checked = client.get("/coach/storage/check", headers={"X-Pilot-Token": "pilot-test-secret"})
    assert checked.status_code == 503
    assert checked.get_json() == {
        "database": "unavailable",
        "reason": "storage_unavailable",
        "user_data_storage": "still_disabled",
    }



def test_jsonb_decoder_accepts_psycopg_decoded_objects():
    from coach_store import _decode_json

    profile = {"goal": "strength", "equipment": ["barbell", "rack"]}
    session = {"completed": True, "exercises": [{"exercise_id": "squat"}]}
    assert _decode_json(profile) == profile
    assert _decode_json(session) == session
    assert _decode_json('{"goal":"strength"}') == {"goal": "strength"}


def test_saved_profile_limits_match_program_generator():
    from coach_routes import _validate_profile
    import pytest

    base = {
        "goal": "hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight"],
        "sessions_per_week": 2,
        "session_minutes": 45,
        "available_days": ["monday", "thursday"],
    }
    assert _validate_profile(base)["sessions_per_week"] == 2
    for invalid in (
        {**base, "sessions_per_week": 1},
        {**base, "sessions_per_week": 5},
        {**base, "session_minutes": 20},
        {**base, "session_minutes": 121},
    ):
        with pytest.raises(ValueError):
            _validate_profile(invalid)


def test_postgres_request_initialization_never_executes_schema_ddl(monkeypatch):
    import coach_store

    statements = []
    monkeypatch.setattr(
        coach_store,
        "_execute",
        lambda conn, dialect, sql, params=(): statements.append(sql),
    )
    coach_store._init(object(), "postgres")

    assert statements == []



def test_coach_status_is_protected_and_reports_only_safe_readiness(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    denied = client.get("/coach/status")
    assert denied.status_code == 403

    monkeypatch.setenv("GEMINI_API_KEY", "test-provider-key-not-real")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    response = client.get(
        "/coach/status",
        headers={"X-Pilot-Token": "pilot-test-secret"},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["chat_available"] is True
    assert data["program_available"] is True
    assert data["catalogue_count"] == len(load_catalogue())
    assert "GEMINI_API_KEY" not in str(data)
    assert "test-provider-key-not-real" not in str(data)


def test_profile_program_rejects_legacy_safety_confirmation_field(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"no_current_pain_or_restrictions": True},
    )
    assert response.status_code == 400


def test_profile_program_requires_current_safety_confirmation(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]

    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": False},
    )
    assert response.status_code == 409
    assert response.get_json()["blocked"] is True




def test_profile_program_is_blocked_until_all_six_learning_tasks_are_complete(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]

    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 409
    data = response.get_json()
    assert data["blocked"] is True
    assert data["learning_required"] is True
    assert set(data["missing_patterns"]) == set(PATTERN_DEFINITIONS)


def test_profile_program_rejects_one_completed_pattern_when_five_are_untouched(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    response = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
        json={"patterns": {
            "squat": {"criteria": {key: True for key in LEARNING_CONTROL_CRITERIA["squat"]}}
        }},
    )
    assert response.status_code == 200
    blocked = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert blocked.status_code == 409
    data = blocked.get_json()
    assert data["blocked"] is True
    assert set(data["missing_patterns"]) == set(LEARNING_CONTROL_CRITERIA) - {"squat"}


def test_profile_program_rejects_five_completed_patterns_and_one_excluded(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    patterns = {
        pattern: {"criteria": {key: True for key in criteria}}
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }
    patterns["lunge"] = {"status": "excluded", "exclusion_reason": "deferred"}
    saved = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
        json={"patterns": patterns},
    )
    assert saved.status_code == 200
    blocked = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert blocked.status_code == 409
    data = blocked.get_json()
    assert data["blocked"] is True
    assert data["missing_patterns"] == ["lunge"]

def test_guided_learning_progress_is_saved_and_restored_without_health_consent(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    payload = {"patterns": {
        pattern: {"criteria": {key: True for key in criteria}}
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }}
    saved = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token}, json=payload,
    )
    assert saved.status_code == 200
    assert saved.get_json()["stored"] is True
    restored = client.get(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
    )
    data = restored.get_json()["learning_progress"]
    assert data["version"] == "guided-six-pattern-learning-v3"
    assert all(item["learning_completed_by_user"] for item in data["patterns"].values())


def test_learning_progress_redacts_symptom_exclusion_without_health_consent(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    patterns = {
        pattern: {"criteria": {key: True for key in criteria}}
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }
    patterns["squat"] = {
        "status": "excluded",
        "exclusion_reason": "pain",
        "criteria": {key: False for key in LEARNING_CONTROL_CRITERIA["squat"]},
    }
    patterns["lunge"] = {
        "status": "excluded",
        "exclusion_reason": "limitation",
        "criteria": {key: False for key in LEARNING_CONTROL_CRITERIA["lunge"]},
    }
    saved = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
        json={"patterns": patterns},
    )
    assert saved.status_code == 200
    saved_patterns = saved.get_json()["learning_progress"]["patterns"]
    assert saved_patterns["squat"]["exclusion_reason"] == "deferred"
    assert saved_patterns["lunge"]["exclusion_reason"] == "deferred"


def test_guided_learning_progress_rejects_symptom_or_extra_data(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    response = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
        json={"patterns": {}, "symptoms": "knee pain"},
    )
    assert response.status_code == 400


def test_guided_learning_progress_isolated_by_profile_token(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    response = client.get(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": "wrong-token"},
    )
    assert response.status_code == 404


def test_learning_progress_survives_profile_update_without_leaking_into_public_profile(monkeypatch, tmp_path):
    import coach_store

    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    _save_six_pattern_learning_progress(client, profile_id, token)

    profile = coach_store.get_profile(profile_id, token)
    assert "_atena_learning_progress" not in profile["profile"]
    updated_profile = dict(profile["profile"])
    updated_profile["session_minutes"] = 45
    coach_store.update_profile(profile_id, token, updated_profile)

    restored = coach_store.get_learning_progress(profile_id, token)
    assert restored is not None
    assert restored["learning_progress"]["patterns"]
    after_update = coach_store.get_profile(profile_id, token)
    assert after_update["profile"]["session_minutes"] == 45
    assert "_atena_learning_progress" not in after_update["profile"]

def test_legacy_six_pattern_self_assessment_endpoint_is_retired(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    response = client.put(
        f"/coach/profile/{profile_id}/movement-assessment",
        headers={"X-Profile-Token": token},
        json={"movement_assessment_consent": True, "movement_patterns": {
            pattern: {"status": "comfortable"} for pattern in PATTERN_DEFINITIONS
        }},
    )
    assert response.status_code == 410
    assert response.get_json()["guided_learning_required"] is True


def test_withdrawing_health_data_consent_keeps_learning_progress_but_redacts_symptom_reason(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    patterns = {
        pattern: {"criteria": {key: True for key in criteria}}
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }
    patterns["squat"] = {
        "status": "excluded",
        "exclusion_reason": "pain",
        "criteria": {key: False for key in LEARNING_CONTROL_CRITERIA["squat"]},
    }
    patterns["lunge"] = {
        "status": "excluded",
        "exclusion_reason": "limitation",
        "criteria": {key: False for key in LEARNING_CONTROL_CRITERIA["lunge"]},
    }
    saved = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
        json={"patterns": patterns},
    )
    assert saved.status_code == 200
    assert saved.get_json()["learning_progress"]["patterns"]["squat"]["exclusion_reason"] == "pain"
    assert saved.get_json()["learning_progress"]["patterns"]["lunge"]["exclusion_reason"] == "limitation"

    withdrawn = client.post(
        f"/coach/profile/{profile_id}/consent",
        headers={"X-Profile-Token": token},
        json={"health_data_consent": False},
    )
    assert withdrawn.status_code == 200
    restored = client.get(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
    )
    assert restored.status_code == 200
    saved_patterns = restored.get_json()["learning_progress"]["patterns"]
    assert saved_patterns["squat"]["status"] == "excluded"
    assert saved_patterns["squat"]["exclusion_reason"] == "deferred"
    assert saved_patterns["lunge"]["exclusion_reason"] == "deferred"
    assert all(
        item["learning_completed_by_user"]
        for pattern, item in saved_patterns.items()
        if pattern not in {"squat", "lunge"}
    )

def test_profile_program_rejects_one_completed_pattern_when_others_wait(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    patterns = {
        "squat": {"criteria": {key: True for key in LEARNING_CONTROL_CRITERIA["squat"]}},
        "hinge": {"criteria": {
            key: key != "spine_control" for key in LEARNING_CONTROL_CRITERIA["hinge"]
        }},
    }
    saved = client.put(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token}, json={"patterns": patterns},
    )
    assert saved.status_code == 200
    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 409
    data = response.get_json()
    assert data["blocked"] is True
    assert set(data["missing_patterns"]) == set(LEARNING_CONTROL_CRITERIA) - {"squat"}
    assert "vseh šest" in data["message"].lower()
    restored = client.get(
        f"/coach/profile/{profile_id}/learning-progress",
        headers={"X-Profile-Token": token},
    ).get_json()["learning_progress"]["patterns"]
    assert restored["squat"]["status"] == "completed"
    assert restored["hinge"]["status"] == "in_progress"
    assert "horizontal_push" not in restored

def test_profile_program_keeps_global_feedback_out_of_generator_and_exposes_adaptive_decision(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    _save_six_pattern_learning_progress(client, profile_id, token)
    exercise_id = load_catalogue()[0]["id"]
    logged = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01",
            "duration_minutes": 55,
            "difficulty": "hard",
            "recovery": "poor",
            "completed": False,
            "exercises": [{
                "exercise_id": exercise_id, "sets_completed": 2,
                "reps_completed": 8,
            }],
        },
    )
    assert logged.status_code == 201

    import coach_routes
    captured = {}
    def fake_generate(profile, feedback=None, movement_assessment=None, movement_decisions=None):
        captured["profile"] = profile
        captured["feedback"] = feedback
        captured["movement_assessment"] = movement_assessment
        captured["movement_decisions"] = movement_decisions
        return {"goal": profile["goal"], "feedback_applied": feedback, "sessions": []}
    monkeypatch.setattr(coach_routes, "generate_program", fake_generate)

    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 200
    assert captured["profile"]["goal"] == "hypertrophy"
    # Session feedback is consumed by the explainable decision layer, not
    # applied globally to every exercise by the programme generator.
    assert captured["feedback"] is None
    assert captured["movement_assessment"] is None
    assert set(captured["movement_decisions"]) == set(PATTERN_DEFINITIONS)
    data = response.get_json()
    # Poor recovery is a higher-priority signal than an unspecified
    # incomplete-session reason, so the engine requests a recovery review.
    assert data["adaptive_decision"]["decision"] == "recovery_review"
    assert data["adaptive_decision"]["clarifying_question"]


def test_profile_program_holds_progression_after_logged_discomfort_and_fresh_safety_recheck(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    _save_six_pattern_learning_progress(client, profile_id, token)
    exercise_id = load_catalogue()[0]["id"]
    logged = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01",
            "duration_minutes": 40,
            "difficulty": "moderate",
            "completed": True,
            "exercises": [{
                "exercise_id": exercise_id, "sets_completed": 2,
                "reps_completed": 8,
            }],
            "discomfort_reported": True,
        },
    )
    assert logged.status_code == 201
    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["adaptation_guidance"]["decision"] == "pause_and_review"
    assert data["adaptive_decision"]["decision"] == "pause_and_review"
    assert data["adaptive_decision"]["automatic_program_changes"] is False
    assert data["program"]["feedback_applied"] is None



def test_time_based_exercise_history_stores_seconds_without_faking_repetitions(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]
    response = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01",
            "duration_minutes": 45,
            "difficulty": "moderate",
            "recovery": "good",
            "completed": True,
            "exercises": [{
                "exercise_id": exercise_id,
                "sets_completed": 2,
                "work_seconds_completed": 30,
            }],
        },
    )
    assert response.status_code == 201
    saved = client.get(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
    ).get_json()["sessions"][0]["session"]["exercises"][0]
    assert saved["work_seconds_completed"] == 30
    assert "reps_completed" not in saved


def test_time_based_progress_uses_work_duration_trend():
    from training.progress import summarize_progress

    profile = {"profile": {"goal": "mobility"}}
    sessions = [
        {
            "session_date": "2026-10-27",
            "session": {
                "completed": True,
                "exercises": [{"exercise_id": "timed-exercise", "sets_completed": 2, "work_seconds_completed": 20}],
            },
        },
        {
            "session_date": "2026-10-30",
            "session": {
                "completed": True,
                "exercises": [{"exercise_id": "timed-exercise", "sets_completed": 2, "work_seconds_completed": 30}],
            },
        },
    ]
    result = summarize_progress(profile, sessions)
    assert result["exercise_trends"][0]["status"] == "work_duration_increased"



def test_existing_profile_remains_readable_exportable_and_deletable_when_storage_is_disabled(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "false")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "false")

    headers = {"X-Profile-Token": token}
    profile_response = client.get(f"/coach/profile/{profile_id}", headers=headers)
    sessions_response = client.get(f"/coach/profile/{profile_id}/sessions", headers=headers)
    export_response = client.get(f"/coach/profile/{profile_id}/export", headers=headers)
    assert profile_response.status_code == 200
    assert sessions_response.status_code == 200
    assert export_response.status_code == 200

    delete_response = client.delete(f"/coach/profile/{profile_id}", headers=headers)
    assert delete_response.status_code == 200
    missing = client.get(f"/coach/profile/{profile_id}", headers=headers)
    assert missing.status_code == 404


def test_health_consent_can_be_withdrawn_and_erased_when_storage_is_disabled(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=True)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]
    saved = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-01",
            "duration_minutes": 45,
            "difficulty": "moderate",
            "completed": True,
            "exercises": [{"exercise_id": exercise_id, "sets_completed": 2, "reps_completed": 8}],
            "discomfort_reported": True,
        },
    )
    assert saved.status_code == 201
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "false")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "false")

    withdrawn = client.post(
        f"/coach/profile/{profile_id}/consent",
        headers={"X-Profile-Token": token},
        json={"health_data_consent": False},
    )
    assert withdrawn.status_code == 200
    sessions = client.get(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
    ).get_json()["sessions"]
    assert "discomfort_reported" not in sessions[0]["session"]


def test_new_profile_writes_remain_blocked_when_storage_is_disabled(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "false")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "false")
    response = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "profile": {
                "goal": "hypertrophy", "experience": "beginner",
                "equipment": ["bodyweight"], "sessions_per_week": 2,
                "session_minutes": 45, "available_days": [],
            },
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "test-v1",
            "health_data_consent": False,
        },
    )
    assert response.status_code == 503



def test_profile_next_program_is_blocked_when_storage_is_paused(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "false")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "false")
    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 503


def test_profile_program_uses_learning_phase_after_all_six_checklists_without_health_consent(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=False)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    _save_six_pattern_learning_progress(client, profile_id, token)

    import coach_routes
    captured = {}

    def fake_generate(profile, feedback=None, movement_assessment=None, movement_decisions=None):
        captured["movement_decisions"] = movement_decisions
        return {"goal": profile["goal"], "sessions": []}

    monkeypatch.setattr(coach_routes, "generate_program", fake_generate)
    response = client.post(
        f"/coach/profile/{profile_id}/program",
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )

    assert response.status_code == 200, response.get_json()
    decisions = captured["movement_decisions"]
    assert set(decisions) == set(PATTERN_DEFINITIONS)
    assert all(item["decision"] == "LEARN" for item in decisions.values())
    assert all(item["training_phase"] == "movement_learning" for item in decisions.values())
    assert all(item["user_report"]["status"] == "learning_completed_by_user" for item in decisions.values())


def test_stateless_program_rejects_checklist_as_proof_of_movement_mastery(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=False)
    created = _create(client, health_consent=False)
    profile = created["profile"]["profile"]
    decisions = {}
    for pattern in PATTERN_DEFINITIONS:
        if pattern == "squat":
            criteria = {
                "tempo": True, "balance": True, "knee_hip_foot_control": True,
                "lumbopelvic_control": True, "tolerated_rom": True,
            }
            decisions[pattern] = {
                "decision": "READY",
                "training_phase": "capacity_development",
                "user_report": {
                    "status": "movement_controlled",
                    "movement_control": {
                        "confirmed_by_user": True, "repeatable": True, "criteria": criteria,
                    },
                },
            }
        else:
            decisions[pattern] = {
                "decision": "LEARN",
                "training_phase": "movement_learning",
                "user_report": {"status": "selected_for_learning"},
            }
    learning_progress = {
        "version": "guided-six-pattern-learning-v2",
        "patterns": {
            pattern: {"criteria": {key: True for key in criteria}}
            for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
        },
    }
    response = client.post(
        "/coach/program",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={
            "profile": profile,
            "movement_assessment_consent": True,
            "learning_progress": learning_progress,
            "movement_decisions": decisions,
        },
    )

    assert response.status_code == 409
    assert "squat" in response.get_json()["invalid_report_patterns"]


def test_withdrawing_health_consent_erases_symptom_details_and_heart_rate(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    created = _create(client, health_consent=True)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]
    exercise_id = load_catalogue()[0]["id"]

    from coach_store import add_session as store_add_session
    store_add_session(
        profile_id, token, "health-withdrawal-regression", "2026-11-02",
        {
            "duration_minutes": 40,
            "completed": True,
            "exercises": [{"exercise_id": exercise_id, "sets_completed": 2, "reps_completed": 10}],
            "discomfort_reported": True,
            "discomfort_details": {
                "exercise_id": exercise_id,
                "pain_during": 5,
                "worsened": False,
                "tolerated": False,
                "acute_warning_signs": ["new_swelling"],
                "modifications_applied": ["reduced_load"],
            },
            "conditioning": [{"duration_minutes": 10, "average_heart_rate": 142}],
        },
    )

    withdrawn = client.post(
        f"/coach/profile/{profile_id}/consent",
        headers={"X-Profile-Token": token},
        json={"health_data_consent": False},
    )
    assert withdrawn.status_code == 200
    history = client.get(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
    ).get_json()["sessions"]
    session = next(item["session"] for item in history if item["session_id"] == "health-withdrawal-regression")

    assert "discomfort_reported" not in session
    assert "discomfort_details" not in session
    assert "average_heart_rate" not in session["conditioning"][0]
    assert session["exercises"][0]["exercise_id"] == exercise_id
    assert session["completed"] is True


def test_c2_set_by_set_logging_is_preserved_and_drives_stateless_progression(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path, health_consent=False)
    created = _create(client, health_consent=False)
    profile_id = created["profile"]["profile_id"]
    token = created["profile_access_token"]

    def logged_exercise():
        return {
            "exercise_id": "squat_goblet",
            "planned_sets": 3,
            "target_reps_min": 8,
            "target_reps_max": 12,
            "target_rir": 3,
            "execution_quality": "controlled",
            "tempo_control": "followed",
            "tempo_target": "2–1–1–0",
            "range_control": "maintained",
            "set_results": [
                {"reps": 12, "load_kg": 20, "rir": 4},
                {"reps": 12, "load_kg": 20, "rir": 3},
                {"reps": 12, "load_kg": 20, "rir": 3},
            ],
        }

    history = []
    for session_date in ("2026-12-01", "2026-12-04"):
        exercise_record = logged_exercise()
        session_payload = {
            "session_date": session_date,
            "duration_minutes": 45,
            "difficulty": "moderate",
            "recovery": "good",
            "completed": True,
            "exercises": [exercise_record],
        }
        saved = client.post(
            f"/coach/profile/{profile_id}/sessions",
            headers={"X-Profile-Token": token},
            json=session_payload,
        )
        assert saved.status_code == 201, saved.get_json()
        stored = saved.get_json()["session"]["session"]["exercises"][0]
        assert stored["set_results"] == exercise_record["set_results"]
        assert stored["execution_quality"] == "controlled"
        assert stored["tempo_control"] == "followed"
        assert stored["range_control"] == "maintained"
        history.append({"session_date": session_date, "session": {
            "completed": True,
            "difficulty": "moderate",
            "recovery": "good",
            "exercises": [exercise_record],
        }})

    analysis = client.post(
        "/coach/adaptive-decision",
        headers={"X-Pilot-Token": "pilot-test-secret"},
        json={"sessions": history},
    )
    assert analysis.status_code == 200, analysis.get_json()
    result = next(
        item for item in analysis.get_json()["exercise_progressions"]
        if item["exercise_id"] == "squat_goblet"
    )
    assert result["decision"] == "increase_load"
    assert result["exposures_recorded"] == 2
    assert result["recent_load_kg"] == 20
    assert analysis.get_json()["automatic_program_changes"] is False
