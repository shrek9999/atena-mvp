"""Validated exercise catalogue and deterministic filtering for ATENA Phase 1."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

CATALOGUE_PATH = Path(__file__).with_name("exercises.json")
REQUIRED_FIELDS = {
    "id", "name", "name_en", "pattern", "joint_type", "goals", "equipment", "equipment_any", "catalogue_status", "loading_mode", "unilateral",
    "movement_pattern", "movement_family", "training_purposes", "stability_role", "stability_focus",
    "level", "primary_muscles", "secondary_muscles", "cues", "common_errors",
    "regressions", "progressions", "alternatives", "warnings", "single_joint",
    "cues_en", "common_errors_en", "warnings_en", "canonical_language",
    "review_status", "review_status_en", "review_status_sl", "localization_status",
    "technique_review_status", "safety_review_status", "guidance_review",
}
VALID_JOINT_TYPES = {"multi_joint", "single_joint"}
VALID_LEVELS = {"beginner", "intermediate", "advanced"}
VALID_GUIDANCE_REVIEW_STATUSES = {"needs_review", "reviewed", "approved"}
VALID_LOADING_POTENTIALS = {"low", "moderate", "high"}
VALID_LOADING_MODES = {"external_load", "mixed", "bodyweight_or_fixed_environment"}
VALID_TRAINING_ROLES = {"main", "accessory", "mobility", "conditioning", "stability", "power", "skill"}
VALID_CATALOGUE_STATUSES = {"active", "internal_support", "legacy_inactive"}
VALID_ENDURANCE_TYPES = {"aerobic", "anaerobic", "muscular"}
VALID_MOVEMENT_PATTERNS = {
    "squat", "lunge", "hinge", "hip_extension", "push", "pull", "carry", "trunk_control",
    "locomotion", "conditioning", "mobility", "balance", "coordination", "accessory",
}
VALID_MOVEMENT_FAMILIES = {
    "knee_dominant", "single_leg_knee_dominant", "hip_hinge", "hip_extension",
    "upper_push", "upper_pull", "loaded_carry", "trunk_control", "accessory",
    "power", "knee_flexion", "locomotion", "conditioning", "mobility",
    "balance", "coordination", "squat_to_press",
}
VALID_PROGRAM_PATTERNS = {
    "squat", "lunge", "hinge", "hip_extension", "horizontal_push",
    "vertical_push", "vertical_pull", "horizontal_pull", "carry",
    "anti_rotation", "trunk_stability", "accessory", "jump", "hinge_power",
    "knee_flexion", "locomotion", "conditioning", "mobility",
    "mobility_stretch", "balance", "coordination",
}
# MetCon readiness uses the six user-facing assessed patterns (not the
# catalogue's coarser movement_pattern taxonomy).
VALID_METCON_DEPENDENCY_PATTERNS = {
    "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
    "vertical_push", "vertical_pull", "hip_extension",
}
VALID_TRAINING_PURPOSES = {
    "strength", "hypertrophy", "mobility", "stability", "trunk_bracing",
    "balance", "coordination", "power", "cardiorespiratory_conditioning",
    "muscular_endurance", "general_fitness", "functional_fitness",
    "weight_management", "skill",
}
VALID_STABILITY_ROLES = {"primary", "supporting", "incidental", "none"}
VALID_STABILITY_FOCUS = {"trunk_control", "trunk_bracing", "balance", "coordination", "joint_control"}


class CatalogueValidationError(ValueError):
    """Raised when exercise data is incomplete or internally inconsistent."""


def load_catalogue(path: Path | str = CATALOGUE_PATH) -> list[dict]:
    """Load and validate the exercise dataset; fail closed on invalid records."""
    with Path(path).open(encoding="utf-8") as handle:
        data = json.load(handle)
    validate_catalogue(data)
    return data


def validate_catalogue(exercises: object) -> None:
    if not isinstance(exercises, list) or not exercises:
        raise CatalogueValidationError("Katalog mora biti neprazen seznam vaj.")
    seen: set[str] = set()
    for index, exercise in enumerate(exercises):
        prefix = f"Vaja na mestu {index}"
        if not isinstance(exercise, dict):
            raise CatalogueValidationError(f"{prefix} ni objekt.")
        missing = REQUIRED_FIELDS - exercise.keys()
        if missing:
            raise CatalogueValidationError(f"{prefix} nima polj: {', '.join(sorted(missing))}.")
        exercise_id = exercise["id"]
        if not isinstance(exercise_id, str) or not exercise_id.strip():
            raise CatalogueValidationError(f"{prefix} nima veljavnega ID-ja.")
        if exercise_id in seen:
            raise CatalogueValidationError(f"Podvojen ID vaje: {exercise_id}.")
        seen.add(exercise_id)
        for field in ("name", "name_en", "pattern", "level"):
            if not isinstance(exercise[field], str) or not exercise[field].strip():
                raise CatalogueValidationError(f"{exercise_id}: polje {field} mora biti neprazen niz.")
        if exercise["joint_type"] not in VALID_JOINT_TYPES:
            raise CatalogueValidationError(f"{exercise_id}: neveljaven joint_type.")
        if exercise["level"] not in VALID_LEVELS:
            raise CatalogueValidationError(f"{exercise_id}: neveljavna zahtevnost.")
        if exercise["single_joint"] != (exercise["joint_type"] == "single_joint"):
            raise CatalogueValidationError(f"{exercise_id}: single_joint in joint_type nista usklajena.")
        if "progression_ids" in exercise and (
            not isinstance(exercise["progression_ids"], list)
            or any(not isinstance(item, str) or not item.strip() for item in exercise["progression_ids"])
            or len(exercise["progression_ids"]) != len(set(exercise["progression_ids"]))
        ):
            raise CatalogueValidationError(f"{exercise_id}: progression_ids mora biti seznam enoličnih ID-jev vaj.")
        if "unilateral" in exercise and not isinstance(exercise["unilateral"], bool):
            raise CatalogueValidationError(f"{exercise_id}: unilateral mora biti true ali false.")
        if exercise["pattern"] not in VALID_PROGRAM_PATTERNS:
            raise CatalogueValidationError(f"{exercise_id}: neveljaven pattern.")
        if exercise["movement_pattern"] not in VALID_MOVEMENT_PATTERNS:
            raise CatalogueValidationError(f"{exercise_id}: neveljaven movement_pattern.")
        if exercise["movement_family"] not in VALID_MOVEMENT_FAMILIES:
            raise CatalogueValidationError(f"{exercise_id}: neveljaven movement_family.")
        if not isinstance(exercise["training_purposes"], list) or not exercise["training_purposes"] or not set(exercise["training_purposes"]).issubset(VALID_TRAINING_PURPOSES):
            raise CatalogueValidationError(f"{exercise_id}: training_purposes vsebuje neveljavne ali manjkajoče oznake.")
        if exercise["stability_role"] not in VALID_STABILITY_ROLES:
            raise CatalogueValidationError(f"{exercise_id}: neveljaven stability_role.")
        if not isinstance(exercise["stability_focus"], list) or not set(exercise["stability_focus"]).issubset(VALID_STABILITY_FOCUS):
            raise CatalogueValidationError(f"{exercise_id}: stability_focus vsebuje neveljavne oznake.")
        if exercise["stability_role"] == "none" and exercise["stability_focus"]:
            raise CatalogueValidationError(f"{exercise_id}: stability_focus mora biti prazen, ko je stability_role none.")
        if exercise["stability_role"] != "none" and not exercise["stability_focus"]:
            raise CatalogueValidationError(f"{exercise_id}: stability_focus ne sme biti prazen, ko je stabilnostni namen določen.")
        if exercise.get("catalogue_status") not in VALID_CATALOGUE_STATUSES:
            raise CatalogueValidationError(f"{exercise_id}: catalogue_status ni veljaven.")
        required_setup = exercise.get("required_setup", [])
        if not isinstance(required_setup, list) or not all(isinstance(value, str) and value for value in required_setup):
            raise CatalogueValidationError(f"{exercise_id}: required_setup mora biti seznam ne-praznih nizov.")
        equipment_any_requirements = exercise.get("equipment_any_requirements", {})
        if not isinstance(equipment_any_requirements, dict):
            raise CatalogueValidationError(f"{exercise_id}: equipment_any_requirements mora biti objekt.")
        for option, requirements in equipment_any_requirements.items():
            if option not in exercise.get("equipment_any", []):
                raise CatalogueValidationError(f"{exercise_id}: equipment_any_requirements vsebuje možnost, ki ni v equipment_any.")
            if not isinstance(requirements, list) or not all(isinstance(value, str) and value for value in requirements):
                raise CatalogueValidationError(f"{exercise_id}: vsaka zahteva equipment_any_requirements mora biti seznam ne-praznih nizov.")
        if exercise.get("loading_potential") not in VALID_LOADING_POTENTIALS:
            raise CatalogueValidationError(f"{exercise_id}: loading_potential mora biti low, moderate ali high.")
        if exercise.get("loading_mode") not in VALID_LOADING_MODES:
            raise CatalogueValidationError(f"{exercise_id}: loading_mode ni veljaven.")
        if not isinstance(exercise.get("unilateral"), bool):
            raise CatalogueValidationError(f"{exercise_id}: unilateral mora biti true ali false.")
        if (
            exercise.get("loading_mode") == "external_load"
            and isinstance(exercise.get("equipment"), list)
            and isinstance(exercise.get("equipment_any"), list)
        ):
            external_implements = {
                "barbell", "dumbbell", "kettlebell", "resistance_band",
                "cable", "weight_plate", "household_load", "backpack",
            }
            declared_implements = set(exercise["equipment"]) | set(exercise["equipment_any"])
            if not (external_implements & declared_implements):
                raise CatalogueValidationError(
                    f"{exercise_id}: external_load mora zahtevati ali dovoljevati zunanji upor."
                )
        if exercise.get("training_role") not in VALID_TRAINING_ROLES:
            raise CatalogueValidationError(f"{exercise_id}: training_role ni veljaven.")
        if "metcon_eligible" in exercise:
            if not isinstance(exercise["metcon_eligible"], bool):
                raise CatalogueValidationError(f"{exercise_id}: metcon_eligible mora biti true ali false.")
            if exercise["metcon_eligible"]:
                if exercise.get("metcon_priority") not in {"core", "additional"}:
                    raise CatalogueValidationError(f"{exercise_id}: metcon_priority mora biti core ali additional.")
                if "functional_fitness" not in exercise["training_purposes"]:
                    raise CatalogueValidationError(f"{exercise_id}: MetCon vaja mora imeti namen functional_fitness.")
                dependencies = exercise.get("metcon_requires_patterns", [])
                if (
                    not isinstance(dependencies, list)
                    or len(dependencies) != len(set(dependencies))
                    or not set(dependencies).issubset(VALID_METCON_DEPENDENCY_PATTERNS)
                ):
                    raise CatalogueValidationError(f"{exercise_id}: metcon_requires_patterns mora vsebovati enolične veljavne vzorce.")
            elif exercise.get("metcon_priority") is not None or exercise.get("metcon_requires_patterns"):
                raise CatalogueValidationError(f"{exercise_id}: MetCon metapodatki niso dovoljeni, če vaja ni MetCon.")
        elif "metcon_priority" in exercise or "metcon_requires_patterns" in exercise:
            raise CatalogueValidationError(f"{exercise_id}: MetCon metapodatki zahtevajo metcon_eligible.")
        if exercise.get("endurance_type") is not None and exercise["endurance_type"] not in VALID_ENDURANCE_TYPES:
            raise CatalogueValidationError(f"{exercise_id}: endurance_type ni veljaven.")
        if "time_based" in exercise and not isinstance(exercise["time_based"], bool):
            raise CatalogueValidationError(f"{exercise_id}: time_based mora biti true ali false.")
        for field in ("target_systems", "target_regions"):
            if field in exercise and (
                not isinstance(exercise[field], list)
                or any(not isinstance(item, str) or not item.strip() for item in exercise[field])
            ):
                raise CatalogueValidationError(f"{exercise_id}: {field} mora biti seznam nepraznih nizov.")
        for field in ("goals", "equipment", "equipment_any", "primary_muscles", "secondary_muscles",
                      "cues", "common_errors", "regressions", "progressions",
                      "alternatives", "warnings", "cues_en", "common_errors_en", "warnings_en"):
            value = exercise[field]
            if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
                raise CatalogueValidationError(f"{exercise_id}: polje {field} mora biti seznam nepraznih nizov.")
        if not exercise["goals"] or not (exercise["equipment"] or exercise["equipment_any"]) or not exercise["primary_muscles"] or not exercise.get("loading_potential") or not exercise.get("training_role"):
            raise CatalogueValidationError(f"{exercise_id}: goals, vsaj ena zahteva glede opreme in primary_muscles ne smejo biti prazni.")
        if exercise["canonical_language"] != "en":
            raise CatalogueValidationError(f"{exercise_id}: angleščina mora biti kanonični jezik kataloga.")
        for field in ("review_status", "review_status_en", "review_status_sl", "localization_status",
                      "technique_review_status", "safety_review_status"):
            if exercise[field] not in VALID_GUIDANCE_REVIEW_STATUSES:
                raise CatalogueValidationError(f"{exercise_id}: neveljaven {field}.")
        review = exercise["guidance_review"]
        if not isinstance(review, dict) or review.get("canonical_language") != "en":
            raise CatalogueValidationError(f"{exercise_id}: guidance_review mora določati angleščino kot kanonični jezik.")
        for language in ("en", "sl"):
            locale_review = review.get(language)
            if not isinstance(locale_review, dict) or locale_review.get("status") not in VALID_GUIDANCE_REVIEW_STATUSES:
                raise CatalogueValidationError(f"{exercise_id}: manjka veljaven status pregleda za {language}.")
        if exercise["review_status"] != exercise["review_status_en"]:
            raise CatalogueValidationError(f"{exercise_id}: review_status mora slediti kanoničnemu angleškemu statusu.")
        if exercise["review_status_sl"] != review["sl"]["status"] or exercise["localization_status"] != review["sl"]["status"]:
            raise CatalogueValidationError(f"{exercise_id}: slovenski status mora slediti statusu pregleda prevoda.")
        if exercise["review_status"] in {"reviewed", "approved"} and (
            exercise["technique_review_status"] not in {"reviewed", "approved"}
            or exercise["safety_review_status"] not in {"reviewed", "approved"}
            or review["en"]["status"] not in {"reviewed", "approved"}
        ):
            raise CatalogueValidationError(f"{exercise_id}: angleški status ni skladen s pregledom tehnike in varnosti.")

    by_id = {exercise["id"]: exercise for exercise in exercises}
    for exercise in exercises:
        reference_id = exercise.get("demonstration_reference_id")
        if reference_id is not None:
            reference = by_id.get(reference_id)
            if (
                not isinstance(reference_id, str)
                or reference is None
                or reference["pattern"] != exercise["pattern"]
                or reference_id == exercise["id"]
                or reference.get("demonstration_reference_id") is not None
            ):
                raise CatalogueValidationError(
                    f"{exercise['id']}: demonstration_reference_id mora kazati na neposredno osnovno vajo istega vzorca."
                )
        for target_id in exercise.get("progression_ids", []):
            target = by_id.get(target_id)
            if target is None:
                raise CatalogueValidationError(f"{exercise['id']}: progression_ids vsebuje neznan ID {target_id}.")
            if target.get("catalogue_status") != "active":
                raise CatalogueValidationError(
                    f"{exercise['id']}: avtomatska progresija {target_id} ni javno aktivna vaja."
                )
            target_review = target.get("guidance_review", {}).get("en", {})
            if (
                target.get("review_status_en") not in {"reviewed", "approved"}
                or target.get("technique_review_status") not in {"reviewed", "approved"}
                or target.get("safety_review_status") not in {"reviewed", "approved"}
                or target_review.get("status") not in {"reviewed", "approved"}
            ):
                raise CatalogueValidationError(
                    f"{exercise['id']}: avtomatska progresija {target_id} nima potrjenih angleških navodil, tehnike in varnosti."
                )
            source_role = exercise.get("training_role")
            target_role = target.get("training_role")
            allowed_target_roles = {source_role}
            if source_role == "mobility":
                allowed_target_roles.add("main")
            if (
                target["pattern"] != exercise["pattern"]
                or source_role == "skill"
                or target_role == "skill"
                or target_role not in allowed_target_roles
            ):
                raise CatalogueValidationError(
                    f"{exercise['id']}: progresija {target_id} ni združljiva z gibalnim vzorcem in vlogo vaje."
                )
            level_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
            if level_rank[target["level"]] < level_rank[exercise["level"]]:
                raise CatalogueValidationError(
                    f"{exercise['id']}: avtomatska progresija {target_id} znižuje zahtevnost; "
                    "takšna različica sodi med regresije ali alternative."
                )

    # Automatic progression links must form a directed acyclic graph. A cycle
    # can make the coach alternate between two variations instead of progressing.
    visit_state: dict[str, int] = {}
    def visit_progression(exercise_id: str) -> None:
        state = visit_state.get(exercise_id, 0)
        if state == 1:
            raise CatalogueValidationError(
                f"Katalog vsebuje cikel v avtomatskih progresijah pri vaji {exercise_id}."
            )
        if state == 2:
            return
        visit_state[exercise_id] = 1
        for target_id in by_id[exercise_id].get("progression_ids", []):
            visit_progression(target_id)
        visit_state[exercise_id] = 2

    for exercise_id in by_id:
        visit_progression(exercise_id)


def has_reviewed_guidance(exercise: dict, language: str) -> bool:
    """Return true only when the selected locale has complete, explicitly reviewed guidance."""
    if language not in {"en", "sl"} or not isinstance(exercise, dict):
        return False
    review = exercise.get("guidance_review")
    locale_review = review.get(language) if isinstance(review, dict) else None
    if not isinstance(locale_review, dict) or locale_review.get("status") not in {"reviewed", "approved"}:
        return False
    if language == "en":
        return all(
            isinstance(exercise.get(field), list) and bool(exercise[field])
            for field in ("cues_en", "common_errors_en", "warnings_en")
        )
    return all(
        isinstance(exercise.get(field), list) and bool(exercise[field])
        for field in ("cues", "common_errors", "warnings")
    )


def get_exercises(
    goal: str | None = None,
    equipment: Iterable[str] | None = None,
    patterns: Iterable[str] | None = None,
    include_accessories: bool = False,
    level: str | None = None,
    path: Path | str = CATALOGUE_PATH,
    purposes: Iterable[str] | None = None,
    include_learning: bool = False,
    include_internal: bool = False,
    language: str | None = None,
) -> list[dict]:
    """Return deterministic matches; accessory work is opt-in by design.

    Equipment is interpreted as available equipment. Bodyweight is treated as
    universally available. No injury or symptom inference is performed here.
    """
    if language is not None and language not in {"en", "sl"}:
        raise CatalogueValidationError("language mora biti 'en' ali 'sl'.")
    records = load_catalogue(path)
    equipment_provided = equipment is not None
    available = set(equipment or [])
    wanted_patterns = set(patterns or [])
    wanted_purposes = set(purposes or [])
    result = []
    for exercise in records:
        status = exercise.get("catalogue_status", "active")
        if status == "legacy_inactive" or (status == "internal_support" and not include_internal):
            continue
        if exercise.get("training_role") == "skill" and not include_learning:
            continue
        if language is not None and not has_reviewed_guidance(exercise, language):
            continue
        if goal and goal not in exercise["goals"]:
            continue
        if wanted_patterns and exercise["pattern"] not in wanted_patterns:
            continue
        if wanted_purposes and not (wanted_purposes & set(exercise["training_purposes"])):
            continue
        if level and exercise["level"] != level:
            continue
        if exercise["single_joint"] and not include_accessories:
            if not (goal == "mobility" and (exercise.get("training_role") == "mobility" or exercise.get("mobility_strength") is True)):
                continue
        required = set(exercise["equipment"])
        optional_match = set(exercise["equipment_any"])
        required_setup = set(exercise.get("required_setup", []))
        if equipment_provided and not required_setup.issubset(available):
            continue
        if available:
            if not required.issubset(available | {"bodyweight"}):
                continue
            if optional_match and not (optional_match & (available | {"bodyweight"})):
                continue
        result.append(exercise)
    return result


def get_exercise(exercise_id: str, path: Path | str = CATALOGUE_PATH) -> dict | None:
    return next((item for item in load_catalogue(path) if item["id"] == exercise_id), None)


def equipment_is_available(exercise: dict, equipment: object) -> bool:
    """Check mandatory, optional, conditional and explicitly required setup."""
    if not isinstance(exercise, dict):
        return False
    available = set(equipment) if isinstance(equipment, (list, tuple, set)) else set()
    available.add("bodyweight")
    required = set(exercise.get("equipment", []))
    optional = set(exercise.get("equipment_any", []))
    required_setup = set(exercise.get("required_setup", []))
    conditional = exercise.get("equipment_any_requirements", {})
    eligible_optional = {
        option
        for option in optional & available
        if set(conditional.get(option, [])).issubset(available)
    }
    return (
        required.issubset(available)
        and (not optional or bool(eligible_optional))
        and required_setup.issubset(available)
    )
