from coach_routes import _normalize_decision_history


def _session(conditioning):
    return [{
        "session_date": "2026-12-18",
        "session": {
            "completed": True,
            "difficulty": "moderate",
            "recovery": "good",
            "exercises": [],
            "conditioning": conditioning,
        },
    }]


def test_stateless_snapshot_preserves_valid_conditioning_block():
    history = _normalize_decision_history(_session([{
        "modality": "aerobic_base",
        "protocol_id": "zone-2-cycle",
        "work_seconds": 1500,
        "duration_seconds": 1800,
        "intervals_completed": 1,
        "rpe": 4,
        "distance_m": 8000,
        "average_heart_rate": 132,
    }]))

    block = history[0]["session"]["conditioning"][0]
    assert block["modality"] == "aerobic_base"
    assert block["protocol_id"] == "zone-2-cycle"
    assert block["work_seconds"] == 1500
    assert block["duration_seconds"] == 1800
    assert block["intervals_completed"] == 1
    assert block["rpe"] == 4.0
    assert block["distance_m"] == 8000.0
    assert block["average_heart_rate"] == 132


def test_stateless_snapshot_rejects_invalid_conditioning_block():
    try:
        _normalize_decision_history(_session([{
            "modality": "aerobic_base",
            "protocol_id": "zone-2-cycle",
            "work_seconds": 1900,
            "duration_seconds": 1800,
            "intervals_completed": 1,
            "rpe": 4,
        }]))
    except ValueError as exc:
        assert "Skupno trajanje" in str(exc)
    else:
        raise AssertionError("Invalid conditioning duration must be rejected")


def test_stateless_snapshot_defaults_to_empty_conditioning():
    history = _normalize_decision_history([{
        "session_date": "2026-12-18",
        "session": {
            "completed": True,
            "difficulty": "moderate",
            "recovery": "good",
            "exercises": [],
        },
    }])

    assert history[0]["session"]["conditioning"] == []
