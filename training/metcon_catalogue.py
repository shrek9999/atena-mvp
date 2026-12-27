"""Separate MetCon modality/selection registry.

Exercise cues, safety notes and exact video references remain in the canonical
exercise catalogue. This registry owns MetCon eligibility, modality, format and
Scale source so the conditioning engine is not inferred from strength patterns.
"""
from copy import deepcopy


METCON_CATALOGUE_VERSION = "1.1"

METCON_MODALITIES = {
    "cyclic_cardio": {
        "label_sl": "Ciklično aerobno delo",
        "status": "partial",
        "implemented_ids": [],
        "planned": ["rower", "air_bike", "running", "incline_walking"],
    },
    "locomotion": {
        "label_sl": "Lokomocija",
        "status": "implemented",
        "implemented_ids": ["walking_lunge", "shuttle_run", "step_up_intervals"],
        "planned": [],
    },
    "sled": {
        "label_sl": "Sani",
        "status": "partial",
        "implemented_ids": ["sled_push"],
        "planned": ["sled_pull"],
    },
    "bodyweight": {
        "label_sl": "Lastna teža",
        "status": "implemented",
        "implemented_ids": [
            "air_squat", "burpee", "mountain_climber", "jumping_jacks",
        ],
        "planned": [],
    },
    "jumps": {
        "label_sl": "Skoki",
        "status": "gated",
        "implemented_ids": ["box_jump", "squat_jump", "jump_rope"],
        "planned": [],
    },
    "loaded_dynamic": {
        "label_sl": "Dinamično z bremeni",
        "status": "partial",
        "implemented_ids": ["squat_goblet"],
        "gated_ids": ["kettlebell_swing", "barbell_thruster"],
        "planned": ["push_press", "wall_ball"],
    },
    "loaded_carry": {
        "label_sl": "Nošenje bremena",
        "status": "implemented",
        "implemented_ids": ["farmer_carry"],
        "planned": [],
    },
}

_DEFAULT_FORMATS = ("EMOM", "AMRAP", "INTERVALS", "CIRCUIT")

METCON_EXERCISES = {
    "squat_goblet": {
        "modality": "loaded_dynamic",
        "required_patterns": ["squat"],
        "allowed_regression_variants": {"squat": ["squat_goblet"]},
    },
    "farmer_carry": {"modality": "loaded_carry", "required_patterns": []},
    "box_jump": {
        "modality": "jumps",
        "required_patterns": ["squat"],
        "requires_landing_readiness": True,
    },
    "kettlebell_swing": {"modality": "loaded_dynamic", "required_patterns": ["hinge"]},
    "air_squat": {
        "modality": "bodyweight",
        "required_patterns": ["squat"],
        "allowed_regression_variants": {"squat": ["supported_squat", "air_squat"]},
    },
    "walking_lunge": {
        "modality": "locomotion",
        "required_patterns": ["lunge"],
        "allowed_regression_variants": {"lunge": ["supported_split_squat", "reverse_lunge"]},
    },
    "jump_rope": {
        "modality": "jumps",
        "required_patterns": ["squat"],
        "requires_landing_readiness": True,
    },
    "burpee": {
        "modality": "bodyweight",
        "required_patterns": ["squat", "horizontal_push"],
        "allowed_regression_variants": {
            "squat": ["supported_squat", "air_squat"],
            "horizontal_push": ["push_up_incline", "push_up"],
        },
    },
    "sled_push": {
        "modality": "sled",
        "required_patterns": ["squat", "horizontal_push"],
        "allowed_regression_variants": {
            "squat": ["supported_squat", "air_squat"],
            "horizontal_push": ["push_up_incline", "push_up"],
        },
    },
    "mountain_climber": {
        "modality": "bodyweight",
        "required_patterns": ["horizontal_push"],
        "allowed_regression_variants": {"horizontal_push": ["push_up_incline", "push_up"]},
    },
    "shuttle_run": {"modality": "locomotion", "required_patterns": ["lunge"]},
    "step_up_intervals": {
        "modality": "locomotion",
        "required_patterns": ["lunge"],
        "allowed_regression_variants": {"lunge": ["step_up", "supported_split_squat"]},
    },
    "squat_jump": {
        "modality": "jumps",
        "required_patterns": ["squat"],
        "requires_landing_readiness": True,
    },
    "barbell_thruster": {
        "modality": "loaded_dynamic",
        "required_patterns": ["squat", "vertical_push"],
    },
    "jumping_jacks": {
        "modality": "bodyweight",
        "required_patterns": ["squat"],
        "allowed_regression_variants": {"squat": ["supported_squat", "air_squat"]},
    },
}

METCON_EXERCISE_IDS = frozenset(METCON_EXERCISES)


class MetConCatalogueError(ValueError):
    """Raised when the MetCon registry and canonical exercise catalogue diverge."""


def get_metcon_candidates(
    exercise_catalogue: list[dict],
    *,
    allowed_ids: set[str] | None = None,
    include_jumps: bool = False,
    include_power: bool = False,
    strict: bool = False,
) -> list[dict]:
    """Return validated MetCon candidates enriched with modality metadata.

    Power-role exercises are excluded from conditioning by default. A caller may
    opt in only after a separate, explicit power-readiness assessment; a READY
    result for one of the six foundational movement patterns is not sufficient.
    """
    indexed = {
        item.get("id"): item
        for item in exercise_catalogue
        if isinstance(item, dict) and item.get("id")
    }
    missing = METCON_EXERCISE_IDS - set(indexed)
    if strict and missing:
        raise MetConCatalogueError(
            "MetCon registry references missing exercise IDs: " + ", ".join(sorted(missing))
        )

    candidates = []
    for exercise_id, metadata in METCON_EXERCISES.items():
        exercise = indexed.get(exercise_id)
        if exercise is None:
            # Language-aware catalogues intentionally omit records whose guidance
            # has not been reviewed in that language. Never use an unreviewed
            # exercise as a fallback.
            continue
        if exercise.get("metcon_eligible") is not True:
            raise MetConCatalogueError(
                f"Exercise {exercise_id} is in the MetCon registry but is not marked metcon_eligible."
            )
        if set(exercise.get("metcon_requires_patterns", [])) != set(metadata["required_patterns"]):
            raise MetConCatalogueError(
                f"MetCon readiness dependencies do not match for {exercise_id}."
            )
        if not exercise.get("regressions") or not exercise.get("progressions"):
            raise MetConCatalogueError(
                f"MetCon exercise {exercise_id} is missing a reviewed Scale or progression path."
            )
        if allowed_ids is not None and exercise_id not in allowed_ids:
            continue
        if exercise.get("training_role") == "power" and not include_power:
            continue
        if metadata.get("requires_landing_readiness") and not include_jumps:
            continue

        candidate = deepcopy(exercise)
        modality = metadata["modality"]
        candidate["metcon_modality"] = modality
        candidate["metcon_modality_label_sl"] = METCON_MODALITIES[modality]["label_sl"]
        candidate["metcon_allowed_regression_variants"] = deepcopy(
            metadata.get("allowed_regression_variants", {})
        )
        candidate["metcon_rpe_target_range"] = "7–8"
        candidate["metcon_formats"] = list(_DEFAULT_FORMATS)
        candidate["metcon_rx_source"] = "canonical_exercise_execution_guidance"
        candidate["metcon_scale_source"] = "canonical_exercise_regressions"
        candidate["metcon_progression_source"] = "canonical_exercise_progressions"
        candidate["metcon_scale"] = deepcopy(exercise["regressions"])
        candidate["metcon_progression"] = deepcopy(exercise["progressions"])
        candidates.append(candidate)

    return candidates
