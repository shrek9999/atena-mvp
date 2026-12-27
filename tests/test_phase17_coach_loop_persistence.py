import json
import sqlite3

from flask import Flask

from coach_routes import coach_bp, LEARNING_CONTROL_CRITERIA
from training.catalogue import load_catalogue
from training.movement_coaching import PATTERN_DEFINITIONS


def _client(monkeypatch, tmp_path, *, health_consent=True, profile=None, database_name="phase17.sqlite3"):
    monkeypatch.setenv("AI_COACH_TEST_TOKEN", "phase17-pilot-secret")
    monkeypatch.setenv("ATENA_DATA_STORAGE_ENABLED", "true")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_APPROVED", "true")
    monkeypatch.setenv("ATENA_PRIVACY_NOTICE_VERSION", "phase17-test-v1")
    monkeypatch.setenv("ATENA_ALLOW_SQLITE_STORAGE", "true")
    database = tmp_path / database_name
    monkeypatch.setenv("ATENA_DATABASE_URL", f"sqlite:///{database}")
    app = Flask(__name__)
    app.register_blueprint(coach_bp)
    client = app.test_client()
    created = client.post(
        "/coach/profile",
        headers={"X-Pilot-Token": "phase17-pilot-secret"},
        json={
            "privacy_notice_acknowledged": True,
            "privacy_notice_version": "phase17-test-v1",
            "health_data_consent": health_consent,
            "profile": profile or {
                "goal": "functional",
                "experience": "beginner",
                "equipment": ["bodyweight", "resistance_band"],
                "sessions_per_week": 2,
                "session_minutes": 45,
            },
        },
    )
    assert created.status_code == 201
    payload = created.get_json()
    return client, payload["profile"]["profile_id"], payload["profile_access_token"], database



def test_guided_learning_progress_is_persisted_without_health_data_consent(monkeypatch, tmp_path):
    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    payload = {"patterns": {
        pattern: {"criteria": {key: True for key in criteria}}
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }}
    saved = client.put(
        "/coach/profile/{}/learning-progress".format(profile_id),
        headers={"X-Profile-Token": token},
        json=payload,
    )
    assert saved.status_code == 200
    assert saved.get_json()["stored"] is True
    assert all(item["learning_completed_by_user"]
               for item in saved.get_json()["learning_progress"]["patterns"].values())
    restored = client.get(
        "/coach/profile/{}/learning-progress".format(profile_id),
        headers={"X-Profile-Token": token},
    )
    assert restored.status_code == 200
    assert restored.get_json()["learning_progress"] == saved.get_json()["learning_progress"]


def _save_six_pattern_learning_progress(client, profile_id, token, *, completed=True, incomplete_pattern=None, **_ignored):
    patterns = {}
    for pattern, criteria in LEARNING_CONTROL_CRITERIA.items():
        checks = {key: bool(completed) for key in criteria}
        if pattern == incomplete_pattern and checks:
            checks[next(iter(checks))] = False
        patterns[pattern] = {"criteria": checks}
    response = client.put(
        "/coach/profile/{}/learning-progress".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"patterns": patterns},
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def test_saved_guided_learning_progress_is_used_when_generating_next_programme(monkeypatch, tmp_path):
    import coach_routes

    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    _save_six_pattern_learning_progress(client, profile_id, token)
    called = {}

    def fake_generate_program(profile, feedback=None, movement_assessment=None, movement_decisions=None):
        called["movement_assessment"] = movement_assessment
        called["movement_decisions"] = movement_decisions
        return {"goal": profile["goal"], "sessions": [{"session": 1, "exercises": []}]}

    monkeypatch.setattr(coach_routes, "generate_program", fake_generate_program)
    response = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 200, response.get_json()
    assert called["movement_assessment"] is None
    assert set(called["movement_decisions"]) == set(PATTERN_DEFINITIONS)
    assert response.get_json()["guided_learning_applied"] is True
    assert response.get_json()["program_stored"] is True


def test_saved_profile_programme_advances_only_patterns_with_two_quality_exposures(monkeypatch, tmp_path):
    import coach_routes

    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    _save_six_pattern_learning_progress(client, profile_id, token)
    monkeypatch.setattr(
        coach_routes,
        "recommend_exercise_progression",
        lambda _sessions: [
            {
                "exercise_id": "squat_goblet",
                "pattern": "squat",
                "decision": "add_repetitions",
                "exposures_recorded": 2,
                "reason": "Two controlled squat exposures.",
            },
            {
                "exercise_id": "romanian_deadlift",
                "pattern": "hinge",
                "decision": "increase_load",
                "exposures_recorded": 2,
                "reason": "Two controlled hinge exposures.",
            },
        ],
    )
    called = {}

    def fake_generate_program(profile, feedback=None, movement_assessment=None, movement_decisions=None):
        called["movement_decisions"] = movement_decisions
        return {"goal": profile["goal"], "sessions": [{"session": 1, "exercises": []}]}

    monkeypatch.setattr(coach_routes, "generate_program", fake_generate_program)
    response = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 200, response.get_json()
    decisions = called["movement_decisions"]
    assert set(decisions) == set(PATTERN_DEFINITIONS)
    ready_patterns = {
        pattern for pattern, record in decisions.items()
        if record["decision"] == "READY"
    }
    assert ready_patterns == {"squat", "hinge"}
    assert all(
        decisions[pattern]["training_phase"] == "capacity_development"
        and decisions[pattern]["user_report"]["status"] == "movement_controlled"
        and decisions[pattern]["user_report"]["movement_control"]["repeatable"] is True
        for pattern in ready_patterns
    )
    assert set(response.get_json()["capacity_development_patterns"]) == ready_patterns
    assert all(
        record["decision"] == "LEARN" and record["training_phase"] == "movement_learning"
        for pattern, record in decisions.items() if pattern not in ready_patterns
    )


def test_one_positive_exposure_does_not_advance_a_pattern_to_capacity(monkeypatch, tmp_path):
    import coach_routes

    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    _save_six_pattern_learning_progress(client, profile_id, token)
    monkeypatch.setattr(
        coach_routes,
        "recommend_exercise_progression",
        lambda _sessions: [{
            "exercise_id": "squat_goblet",
            "pattern": "squat",
            "decision": "add_repetitions",
            "exposures_recorded": 1,
            "reason": "Only one recorded exposure.",
        }],
    )
    called = {}

    def fake_generate_program(profile, feedback=None, movement_assessment=None, movement_decisions=None):
        called["movement_decisions"] = movement_decisions
        return {"goal": profile["goal"], "sessions": [{"session": 1, "exercises": []}]}

    monkeypatch.setattr(coach_routes, "generate_program", fake_generate_program)
    response = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 200, response.get_json()
    assert called["movement_decisions"]["squat"]["decision"] == "LEARN"
    assert called["movement_decisions"]["squat"]["training_phase"] == "movement_learning"
    assert response.get_json()["capacity_development_patterns"] == []


def test_saved_profile_programme_rejects_one_excluded_pattern(monkeypatch, tmp_path):
    import coach_routes
    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    patterns = {
        pattern: {"status": "completed", "criteria": {key: True for key in criteria}}
        for pattern, criteria in LEARNING_CONTROL_CRITERIA.items()
    }
    patterns["hinge"] = {"status": "excluded", "exclusion_reason": "pain"}
    saved = client.put(
        "/coach/profile/{}/learning-progress".format(profile_id),
        headers={"X-Profile-Token": token}, json={"patterns": patterns},
    )
    assert saved.status_code == 200, saved.get_json()
    called = {}
    def fake_generate_program(profile, feedback=None, movement_assessment=None, movement_decisions=None):
        called["movement_decisions"] = movement_decisions
        return {"goal": profile["goal"], "sessions": [{"session": 1, "exercises": []}]}
    monkeypatch.setattr(coach_routes, "generate_program", fake_generate_program)
    response = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 409
    data = response.get_json()
    assert data["blocked"] is True
    assert data["missing_patterns"] == ["hinge"]
    assert called == {}

def test_saved_profile_programme_blocks_when_all_patterns_are_excluded(monkeypatch, tmp_path):
    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    patterns = {
        pattern: {"status": "excluded", "exclusion_reason": "deferred"}
        for pattern in LEARNING_CONTROL_CRITERIA
    }
    saved = client.put(
        "/coach/profile/{}/learning-progress".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"patterns": patterns},
    )
    assert saved.status_code == 200, saved.get_json()
    response = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 409
    data = response.get_json()
    assert data["blocked"] is True
    assert set(data["missing_patterns"]) == set(LEARNING_CONTROL_CRITERIA)
    assert "vseh šest" in data["message"].lower()

def test_saved_profile_programme_blocks_when_one_learning_module_is_incomplete(monkeypatch, tmp_path):
    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    _save_six_pattern_learning_progress(
        client, profile_id, token, completed=True, incomplete_pattern="hinge"
    )
    response = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert response.status_code == 409
    data = response.get_json()
    assert data["blocked"] is True
    assert data["missing_patterns"] == ["hinge"]
    restored = client.get(
        "/coach/profile/{}/learning-progress".format(profile_id),
        headers={"X-Profile-Token": token},
    )
    assert restored.status_code == 200
    assert restored.get_json()["learning_progress"]["patterns"]["hinge"]["status"] == "in_progress"

def test_programme_versions_and_guided_learning_are_included_in_export(monkeypatch, tmp_path):
    import coach_routes

    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    _save_six_pattern_learning_progress(client, profile_id, token)
    monkeypatch.setattr(
        coach_routes, "generate_program",
        lambda profile, feedback=None, movement_assessment=None, movement_decisions=None: {
            "goal": profile["goal"], "sessions": [{"session": 1, "exercises": []}]
        },
    )
    generated = client.post(
        "/coach/profile/{}/program".format(profile_id),
        headers={"X-Profile-Token": token},
        json={"current_safety_confirmation": True},
    )
    assert generated.status_code == 200, generated.get_json()
    version_id = generated.get_json()["program_version_id"]
    history = client.get(
        "/coach/profile/{}/programs".format(profile_id),
        headers={"X-Profile-Token": token},
    )
    assert history.status_code == 200
    versions = history.get_json()["program_versions"]
    assert len(versions) == 1
    assert versions[0]["program_version_id"] == version_id
    exported = client.get(
        "/coach/profile/{}/export".format(profile_id),
        headers={"X-Profile-Token": token},
    )
    assert exported.status_code == 200
    assert exported.get_json()["export_version"] == "1.2"
    assert len(exported.get_json()["program_versions"]) == 1
    assert exported.get_json()["learning_progress"] is not None


def test_health_data_consent_withdrawal_keeps_learning_and_erases_heart_rate(monkeypatch, tmp_path):
    client, profile_id, token, database = _client(monkeypatch, tmp_path, health_consent=True)
    headers = {"X-Profile-Token": token}
    _save_six_pattern_learning_progress(client, profile_id, token)
    exercise_id = next(item["id"] for item in load_catalogue() if item["id"] == "push_up")
    logged = client.post(
        "/coach/profile/{}/sessions".format(profile_id),
        headers=headers,
        json={
            "session_date": "2026-11-08",
            "duration_minutes": 30,
            "difficulty": "moderate",
            "recovery": "good",
            "completed": True,
            "exercises": [{
                "exercise_id": exercise_id, "planned_sets": 1,
                "target_reps_min": 8, "target_reps_max": 12,
                "execution_quality": "controlled",
                "set_results": [{"reps": 8, "load_kg": 0, "rir": 3}],
            }],
            "conditioning": [{
                "modality": "aerobic_base", "protocol_id": "walk-20",
                "work_seconds": 1200, "duration_seconds": 1200,
                "intervals_completed": 1, "rpe": 3, "average_heart_rate": 110,
            }],
            "discomfort_reported": False,
        },
    )
    assert logged.status_code == 201
    withdrawn = client.post(
        "/coach/profile/{}/consent".format(profile_id),
        headers=headers,
        json={"health_data_consent": False},
    )
    assert withdrawn.status_code == 200
    conn = sqlite3.connect(database)
    profile_json = conn.execute(
        "SELECT profile_json FROM atena_profiles WHERE profile_id = ?",
        (profile_id,),
    ).fetchone()[0]
    learning_progress = json.loads(profile_json).get("_atena_learning_progress")
    session_json = conn.execute(
        "SELECT session_json FROM atena_training_sessions WHERE profile_id = ?",
        (profile_id,),
    ).fetchone()[0]
    conn.close()
    assert learning_progress is not None
    assert "average_heart_rate" not in session_json
    restored = client.get(
        "/coach/profile/{}/learning-progress".format(profile_id), headers=headers
    )
    assert restored.status_code == 200
    assert restored.get_json()["learning_progress"] is not None

def test_average_heart_rate_requires_separate_health_data_consent(monkeypatch, tmp_path):
    client, profile_id, token, _ = _client(monkeypatch, tmp_path, health_consent=False)
    response = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers={"X-Profile-Token": token},
        json={
            "session_date": "2026-11-08",
            "duration_minutes": 20,
            "difficulty": "moderate",
            "recovery": "good",
            "completed": True,
            "exercises": [],
            "conditioning": [{
                "modality": "aerobic_base",
                "protocol_id": "walk-20",
                "work_seconds": 1200,
                "duration_seconds": 1200,
                "intervals_completed": 1,
                "rpe": 3,
                "average_heart_rate": 110,
            }],
        },
    )
    assert response.status_code == 403

def test_five_persona_saved_profile_training_feedback_cycle(monkeypatch, tmp_path):
    """Exercise the persisted profile -> assessment -> programme -> session -> next programme loop.

    This is a deterministic backend integration test. It deliberately avoids
    Gemini/paid calls and uses a temporary SQLite database for each persona.
    """
    personas = {
        "beginner_no_equipment": {
            "profile": {
                "goal": "strength", "experience": "beginner",
                "equipment": ["bodyweight", "chair", "wall", "household_support"],
                "sessions_per_week": 2, "session_minutes": 30,
            },
            "statuses": {
                "squat": "needs_support", "hinge": "needs_support",
                "horizontal_push": "needs_support", "horizontal_pull": "not_assessed",
                "vertical_push": "not_assessed", "lunge": "needs_support",
            },
        },
        "regular_functional_bands": {
            "profile": {
                "goal": "functional", "experience": "intermediate",
                "equipment": ["bodyweight", "resistance_band", "anchor_point",
                              "pull_up_bar", "chair", "household_support"],
                "sessions_per_week": 3, "session_minutes": 45,
            },
            "statuses": {},
        },
        "mobility_limited": {
            "profile": {
                "goal": "functional", "experience": "beginner",
                "equipment": ["bodyweight", "chair", "wall", "household_support",
                              "resistance_band", "anchor_point"],
                "sessions_per_week": 2, "session_minutes": 45,
            },
            "statuses": {
                "squat": "needs_support", "hinge": "needs_support",
                "lunge": "needs_support",
            },
        },
        "muscle_mass_full_gym": {
            "profile": {
                "goal": "hypertrophy", "experience": "advanced",
                "equipment": ["bodyweight", "barbell", "rack", "dumbbell", "bench",
                              "pull_up_bar", "kettlebell", "cable", "resistance_band",
                              "anchor_point", "weight_plate"],
                "sessions_per_week": 3, "session_minutes": 75,
            },
            "statuses": {},
        },
        "conditioning_focused": {
            "profile": {
                "goal": "endurance", "experience": "beginner",
                "equipment": ["bodyweight", "resistance_band", "anchor_point",
                              "bicycle", "jump_rope", "step", "chair", "wall",
                              "household_support"],
                "sessions_per_week": 3, "session_minutes": 45,
            },
            "statuses": {},
        },
    }

    for persona_name, scenario in personas.items():
        client, profile_id, token, _database = _client(
            monkeypatch,
            tmp_path,
            health_consent=True,
            profile=scenario["profile"],
            database_name=f"{persona_name}.sqlite3",
        )
        headers = {"X-Profile-Token": token}

        saved_assessment = _save_six_pattern_learning_progress(
            client, profile_id, token, statuses=scenario["statuses"]
        )
        assert saved_assessment["stored"] is True, persona_name
        assert set(saved_assessment["learning_progress"]["patterns"]) == set(PATTERN_DEFINITIONS), persona_name

        first_response = client.post(
            f"/coach/profile/{profile_id}/program",
            headers=headers,
            json={"current_safety_confirmation": True},
        )
        assert first_response.status_code == 200, (persona_name, first_response.get_json())
        first = first_response.get_json()
        first_version = first["program_version_id"]
        assert first["program_stored"] is True, persona_name
        assert first["guided_learning_applied"] is True, persona_name
        sessions = first["program"]["sessions"]
        assert len(sessions) == scenario["profile"]["sessions_per_week"], persona_name
        assert all(len(item["exercises"]) <= 6 for item in sessions), persona_name
        assert all(
            item["estimated_minutes"] <= scenario["profile"]["session_minutes"]
            for item in sessions
        ), persona_name

        first_exercise = sessions[0]["exercises"][0]
        logged = client.post(
            f"/coach/profile/{profile_id}/sessions",
            headers=headers,
            json={
                "session_date": "2026-11-10",
                "duration_minutes": min(30, scenario["profile"]["session_minutes"]),
                "difficulty": "moderate",
                "recovery": "good",
                "completed": True,
                "program_version_id": first_version,
                "exercises": [{
                    "exercise_id": first_exercise["exercise_id"],
                    "planned_sets": 1,
                    "target_reps_min": 1,
                    "target_reps_max": 30,
                    "execution_quality": "controlled",
                    "set_results": [{"reps": 8, "load_kg": 0, "rir": 3}],
                }],
                "discomfort_reported": False,
            },
        )
        assert logged.status_code == 201, (persona_name, logged.get_json())
        assert logged.get_json()["session"]["program_version_id"] == first_version

        history = client.get(
            f"/coach/profile/{profile_id}/sessions", headers=headers
        )
        assert history.status_code == 200, persona_name
        assert history.get_json()["sessions"][0]["program_version_id"] == first_version

        progress = client.get(
            f"/coach/profile/{profile_id}/progress", headers=headers
        )
        assert progress.status_code == 200, persona_name
        assert progress.get_json()["source"] == "recorded_training_history", persona_name
        assert progress.get_json()["automatic_load_changes"] is False, persona_name

        next_response = client.post(
            f"/coach/profile/{profile_id}/program",
            headers=headers,
            json={"current_safety_confirmation": True},
        )
        assert next_response.status_code == 200, (persona_name, next_response.get_json())
        second = next_response.get_json()
        assert second["program_stored"] is True, persona_name
        assert second["program_version_id"] != first_version, persona_name
        assert second["adaptation_guidance"] is not None, persona_name

        versions = client.get(
            f"/coach/profile/{profile_id}/programs", headers=headers
        )
        assert versions.status_code == 200, persona_name
        version_ids = {
            item["program_version_id"]
            for item in versions.get_json()["program_versions"]
        }
        assert {first_version, second["program_version_id"]}.issubset(version_ids), persona_name



def test_two_saved_high_quality_exposures_adapt_the_next_program_without_changing_kg_automatically(monkeypatch, tmp_path):
    import copy
    import coach_routes
    from training.catalogue import get_exercise

    profile = {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "kettlebell", "household_support"],
        "sessions_per_week": 2,
        "session_minutes": 30,
    }
    client, profile_id, token, _database = _client(
        monkeypatch, tmp_path, health_consent=False, profile=profile,
        database_name="two_exposure_progression.sqlite3",
    )
    headers = {"X-Profile-Token": token}
    _save_six_pattern_learning_progress(client, profile_id, token)

    catalogue_item = get_exercise("squat_goblet")
    planned_exercise = copy.deepcopy(catalogue_item)
    planned_exercise["exercise_id"] = catalogue_item["id"]
    planned_exercise["name_sl"] = catalogue_item["name"]
    planned_exercise["name_en"] = catalogue_item["name_en"]
    planned_exercise["prescription"] = {
        "sets": 3,
        "reps": "8–12",
        "tempo": "2–1–1–0",
        "rir": 3,
        "rest_seconds": 90,
    }
    plan_template = {
        "goal": "strength_hypertrophy",
        "sessions": [{
            "session": 1,
            "session_focus": "targeted",
            "covered_patterns": ["squat"],
            "warm_up_minutes": 5,
            "estimated_minutes": 20,
            "available_minutes": 30,
            "exercises": [planned_exercise],
            "learning_tasks": [],
        }],
    }
    monkeypatch.setattr(
        coach_routes,
        "generate_program",
        lambda _profile, **_kwargs: copy.deepcopy(plan_template),
    )

    first = client.post(
        f"/coach/profile/{profile_id}/program",
        headers=headers,
        json={"current_safety_confirmation": True},
    )
    assert first.status_code == 200, first.get_json()
    first_version = first.get_json()["program_version_id"]

    for session_date in ("2026-12-01", "2026-12-03"):
        logged = client.post(
            f"/coach/profile/{profile_id}/sessions",
            headers=headers,
            json={
                "session_date": session_date,
                "duration_minutes": 25,
                "difficulty": "easy",
                "recovery": "good",
                "completed": True,
                "program_version_id": first_version,
                "exercises": [{
                    "exercise_id": "squat_goblet",
                    "planned_sets": 3,
                    "target_reps_min": 8,
                    "target_reps_max": 12,
                    "execution_quality": "controlled",
                    "tempo_control": "followed",
                    "tempo_target": "2–1–1–0",
                    "range_control": "maintained",
                    "set_results": [
                        {"reps": 12, "load_kg": 20, "rir": 4},
                        {"reps": 12, "load_kg": 20, "rir": 4},
                        {"reps": 12, "load_kg": 20, "rir": 4},
                    ],
                }],
            },
        )
        assert logged.status_code == 201, logged.get_json()
        assert logged.get_json()["session"]["program_version_id"] == first_version

    second = client.post(
        f"/coach/profile/{profile_id}/program",
        headers=headers,
        json={"current_safety_confirmation": True},
    )
    assert second.status_code == 200, second.get_json()
    result = second.get_json()
    progression = next(
        item for item in result["exercise_progressions"]
        if item["exercise_id"] == "squat_goblet"
    )
    assert progression["decision"] == "increase_load"
    assert progression["exposures_recorded"] == 2
    assert result["capacity_development_patterns"] == ["squat"]

    next_exercise = next(
        item for item in result["program"]["sessions"][0]["exercises"]
        if item["exercise_id"] == "squat_goblet"
    )
    prescription = next_exercise["prescription"]
    assert prescription["reps"] == "10–12"
    assert "smallest available load increase" in prescription["load_guidance_en"]
    assert prescription["exercise_progression"]["automatic_load_change"] is False
    assert result["program_version_id"] != first_version


def test_mild_tolerated_symptom_feedback_adapts_next_tempo_load_and_range(monkeypatch, tmp_path):
    import copy
    import coach_routes
    from training.catalogue import get_exercise

    profile = {
        "goal": "strength_hypertrophy",
        "experience": "beginner",
        "equipment": ["bodyweight", "kettlebell", "household_support"],
        "sessions_per_week": 2,
        "session_minutes": 30,
    }
    client, profile_id, token, _database = _client(
        monkeypatch, tmp_path, health_consent=True, profile=profile,
        database_name="symptom_dose_adaptation.sqlite3",
    )
    headers = {"X-Profile-Token": token}
    _save_six_pattern_learning_progress(client, profile_id, token)

    catalogue_item = get_exercise("squat_goblet")
    planned_exercise = copy.deepcopy(catalogue_item)
    planned_exercise["exercise_id"] = catalogue_item["id"]
    planned_exercise["name_sl"] = catalogue_item["name"]
    planned_exercise["name_en"] = catalogue_item["name_en"]
    planned_exercise["prescription"] = {
        "sets": 3,
        "reps": "8–12",
        "tempo": "2–1–1–0",
        "rir": 3,
        "rest_seconds": 90,
    }
    plan_template = {
        "goal": "strength_hypertrophy",
        "sessions": [{
            "session": 1,
            "session_focus": "targeted",
            "covered_patterns": ["squat"],
            "warm_up_minutes": 5,
            "estimated_minutes": 20,
            "available_minutes": 30,
            "exercises": [planned_exercise],
            "learning_tasks": [],
        }],
    }
    monkeypatch.setattr(
        coach_routes,
        "generate_program",
        lambda _profile, **_kwargs: copy.deepcopy(plan_template),
    )

    first = client.post(
        f"/coach/profile/{profile_id}/program",
        headers=headers,
        json={"current_safety_confirmation": True},
    )
    assert first.status_code == 200, first.get_json()
    first_version = first.get_json()["program_version_id"]

    logged = client.post(
        f"/coach/profile/{profile_id}/sessions",
        headers=headers,
        json={
            "session_date": "2026-12-05",
            "duration_minutes": 25,
            "difficulty": "moderate",
            "recovery": "normal",
            "completed": True,
            "program_version_id": first_version,
            "discomfort_reported": True,
            "discomfort_details": {
                "exercise_id": "squat_goblet",
                "pain_during": 3,
                "worsened": False,
                "tolerated": True,
                "acute_warning_signs": [],
                "modifications_applied": ["reduced_load", "slow_tempo", "reduced_range"],
            },
            "exercises": [{
                "exercise_id": "squat_goblet",
                "planned_sets": 3,
                "target_reps_min": 8,
                "target_reps_max": 12,
                "execution_quality": "controlled",
                "tempo_control": "followed",
                "tempo_target": "4–1–2–0",
                "range_control": "reduced",
                "set_results": [
                    {"reps": 8, "load_kg": 15, "rir": 4},
                    {"reps": 8, "load_kg": 15, "rir": 4},
                    {"reps": 8, "load_kg": 15, "rir": 4},
                ],
            }],
        },
    )
    assert logged.status_code == 201, logged.get_json()

    second = client.post(
        f"/coach/profile/{profile_id}/program",
        headers=headers,
        json={"current_safety_confirmation": True},
    )
    assert second.status_code == 200, second.get_json()
    result = second.get_json()
    progression = next(
        item for item in result["exercise_progressions"]
        if item["exercise_id"] == "squat_goblet"
    )
    assert progression["decision"] == "modify_symptomatic_exposure"

    next_exercise = next(
        item for item in result["program"]["sessions"][0]["exercises"]
        if item["exercise_id"] == "squat_goblet"
    )
    prescription = next_exercise["prescription"]
    assert prescription["sets"] == 2
    assert prescription["rir"] >= 4
    assert prescription["tempo"] == "4–1–2–0"
    assert "Reduce the load" in prescription["load_guidance_en"]
    assert "currently tolerated range" in prescription["symptom_range_guidance_en"]
    assert "smaller range" in prescription["range_of_motion_guidance_en"]
    assert prescription["exercise_progression"]["automatic_load_change"] is False
