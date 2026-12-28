"""Deterministic, catalogue-backed training-program generator with Phase 5 quality rules."""
from __future__ import annotations

from collections import Counter
from typing import Any

from training.catalogue import equipment_is_available, get_exercises, has_reviewed_guidance
from training.goals import CANONICAL_GOALS, normalize_goal
from training.localization import normalize_language
from training.metcon_catalogue import get_metcon_candidates
from training.movement_assessment import (
    MovementAssessmentError, SUPPORTED_VARIANTS, SYMPTOM_REGRESSION_VARIANTS, TASK_PATTERNS,
    assess_movement_competence,
)
from training.movement_coaching import (
    PATTERN_DEFINITIONS, VALID_DECISIONS, MovementCoachingError, get_exercise_options,
    validate_symptom_regression_report,
)
from training.video_demonstrations import get_video_demonstrations


STRENGTH_RESISTANCE_GOALS = frozenset({"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"})
STRENGTH_RESISTANCE_PATTERNS = frozenset({
    "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
    "vertical_push", "vertical_pull", "hip_extension",
})
EXTERNAL_RESISTANCE_EQUIPMENT = frozenset({
    "barbell", "dumbbell", "kettlebell", "resistance_band", "cable",
    "weight_plate", "household_load", "backpack",
})


def _has_external_resistance_available(equipment: set[str]) -> bool:
    """Whether the profile has a genuine external resistance implement."""
    return bool(EXTERNAL_RESISTANCE_EQUIPMENT & set(equipment))


def _is_strength_work_candidate(exercise: dict, has_external_resistance: bool) -> bool:
    """Fail closed: only a real, scalable main resistance exercise can fill a work slot."""
    if not isinstance(exercise, dict):
        return False
    if exercise.get("training_role") != "main":
        return False
    if exercise.get("loading_potential") not in {"moderate", "high"}:
        # A low-potential exercise is acceptable only if it is still genuinely
        # externally loaded, or if it is a foundational bodyweight main exercise
        # for a profile with no external resistance. A light counterbalance or
        # balance/learning drill does not become a work set.
        low_potential_external = (
            exercise.get("loading_potential") == "low"
            and exercise.get("loading_mode") == "external_load"
        )
        low_potential_bodyweight_only = (
            exercise.get("loading_potential") == "low"
            and exercise.get("loading_mode") == "bodyweight_or_fixed_environment"
            and not has_external_resistance
        )
        if not (low_potential_external or low_potential_bodyweight_only):
            return False
    if not ({"strength", "hypertrophy"} & set(exercise.get("training_purposes", []))):
        return False
    return exercise.get("loading_mode") in {
        "external_load", "mixed", "bodyweight_or_fixed_environment"
    }


def _exercise_equipment_is_available(exercise: dict, equipment: set[str]) -> bool:
    """Validate mandatory, optional and explicitly required setup for a chosen item."""
    equipment = set(equipment)
    available = equipment | {"bodyweight"}
    optional = set(exercise.get("equipment_any", []))
    # ATENA currently has no approved kettlebell hip-extension implementation.
    # Do not let the mixed glute-bridge record silently become an unloaded
    # substitute in a kettlebell-only strength plan. Keep its bodyweight and
    # dumbbell implementations available to the profiles that actually match.
    if (
        exercise.get("pattern") == "hip_extension"
        and exercise.get("loading_mode") == "mixed"
        and "bodyweight" in optional
        and "kettlebell" in equipment
        and "dumbbell" not in equipment
        and "kettlebell" not in optional
    ):
        return False

    return equipment_is_available(exercise, equipment)


def _learning_task_videos(pattern: str, method_id: str | None, exercise_id: str | None) -> list[dict]:
    """Prefer exact method/exercise videos; allow a clearly generic pattern demo as fallback."""
    exact = []
    if method_id:
        exact = get_video_demonstrations(learning_method_id=method_id)
        exact = [video for video in exact if video.get("movement_pattern") == pattern]
    if not exact and exercise_id:
        exact = get_video_demonstrations(exercise_id=exercise_id)
        exact = [video for video in exact if video.get("movement_pattern") == pattern]
    # The registry is also an audit inventory: pending records must never be
    # exposed as user-facing demonstrations. Require explicit content approval
    # and confirmed embed permission before attaching a video to a programme.
    # C1's six foundational learning patterns use ATENA-owned demonstrations
    # only. There is deliberately no FZS/third-party fallback for these modules.
    c1_patterns = {"squat", "hinge", "lunge", "horizontal_push", "horizontal_pull", "vertical_push"}
    publishable = lambda video: (
        video.get("active") is True
        and video.get("review_status") == "owner_approved"
        and video.get("rights_status") in {"owner_approved", "youtube_platform_embed_only"}
        and video.get("embed_allowed") is True
        and isinstance(video.get("embed_url"), str)
        and video.get("embed_url").startswith("https://")
    )
    exact = [
        video for video in exact
        if publishable(video)
        and (pattern not in c1_patterns or video.get("channel_name") == "ATENA")
    ]
    if exact:
        return exact
    # C1 modules must not substitute a generic pattern video for a precise
    # learning method (e.g. a loaded deadlift for the stick-based hinge task).
    if pattern in c1_patterns:
        return []
    # A generic pattern demonstration may support the corresponding learning
    # task, but it must be explicitly classified as such and pass the same
    # approval + embed gate as an exact exercise video.
    generic_scope = f"general_{pattern}_demonstration"
    generic = [
        video for video in get_video_demonstrations(movement_pattern=pattern)
        if video.get("exercise_id") is None
        and video.get("learning_method_id") is None
        and video.get("content_scope") == generic_scope
        and publishable(video)
        and (pattern not in c1_patterns or video.get("channel_name") == "ATENA")
    ]
    return generic

def _has_approved_exercise_demonstration(exercise: dict) -> bool:
    """A work-set exercise is eligible only with its own approved, exact demo."""
    if not isinstance(exercise, dict) or not isinstance(exercise.get("id"), str):
        return False
    return bool(_exercise_demonstrations(
        exercise["id"],
        exercise.get("demonstration_reference_id"),
    ))


def _exercise_demonstrations(
    exercise_id: str,
    demonstration_reference_id: str | None = None,
) -> list[dict]:
    """Return an exact exercise demo, or an explicitly approved base-variation reference."""
    videos = get_video_demonstrations(exercise_id=exercise_id)
    uses_reference = False
    if not videos and demonstration_reference_id:
        videos = get_video_demonstrations(exercise_id=demonstration_reference_id)
        uses_reference = True

    demonstrations = []
    for video in videos:
        if not (
            video.get("active") is True
            and video.get("review_status") == "owner_approved"
            and video.get("rights_status") in {"owner_approved", "youtube_platform_embed_only"}
            and video.get("embed_allowed") is True
            and isinstance(video.get("source_url"), str)
            and video["source_url"].startswith("https://")
            and isinstance(video.get("embed_url"), str)
            and video["embed_url"].startswith("https://")
        ):
            continue
        demonstration = {
            "video_id": video["video_id"],
            "title": video.get("title") or video.get("source_title") or "Demonstracija vaje",
            "language": video.get("language", "en"),
            "provider": video.get("provider", "youtube"),
            "channel_name": video.get("channel_name"),
            "source_url": video["source_url"],
            "embed_url": video["embed_url"],
            "content_scope": video.get("content_scope"),
        }
        if uses_reference:
            demonstration["reference_exercise_id"] = demonstration_reference_id
            reference_notes = {
                "supported_split_squat": {
                    "en": "This video shows the base split squat. Use light hand support as described for this variation.",
                    "sl": "Videoposnetek prikazuje osnovni izpadni počep na mestu. Pri tej različici se rahlo oprimi stabilne opore.",
                },
                "dumbbell_bent_over_row": {
                    "en": "This video shows the bent-over row with a barbell. The prescribed variation uses a matched pair of dumbbells; keep the same hip hinge, neutral spine and controlled elbow path.",
                    "sl": "Videoposnetek prikazuje veslanje z drogom v predklonu. Predpisana različica uporablja par ročk; ohrani enak predklon, nevtralno hrbtenico in nadzorovano pot komolcev.",
                },
                "trx_row": {
                    "en": "This is the shared inverted-row demonstration. The movement may be performed with a properly installed suspension trainer, gymnastic rings or a securely fixed low bar. Follow the setup-specific safety instructions and keep the body aligned.",
                    "sl": "To je skupna demonstracija inverted row. Gib lahko izvajaš na pravilno nameščenem TRX-u, gimnastičnih krogih ali varno pritrjenem nizkem drogu. Upoštevaj navodila za konkretno postavitev in ohrani telo v enotni liniji.",
                },
            }
            note = reference_notes.get(exercise_id, {})
            demonstration["reference_note_en"] = note.get(
                "en", "This video shows the base movement variation; follow the exercise-specific instructions for the prescribed variation."
            )
            demonstration["reference_note_sl"] = note.get(
                "sl", "Videoposnetek prikazuje osnovno različico giba; za predpisano različico upoštevaj navodila za vajo."
            )
        demonstrations.append(demonstration)
    return demonstrations


SUPPORTED_GOALS = {"hypertrophy", "strength", "strength_hypertrophy", "fat_loss", "general_fitness", "functional", "power", "endurance", "mobility"}
SUPPORTED_LEVELS = {"beginner", "intermediate", "advanced"}
SUPPORTED_SESSIONS = {2, 3, 4}
PATTERN_LABELS = {
    "squat": "počep",
    "lunge": "izpadni korak",
    "hinge": "predklon z nevtralno hrbtenico",
    "hip_extension": "izteg kolkov",
    "horizontal_push": "horizontalni potisk",
    "horizontal_pull": "horizontalni poteg",
    "vertical_push": "vertikalni potisk",
    "vertical_pull": "vertikalni poteg",
    "carry": "nošenje",
    "anti_rotation": "preprečevanje rotacije",
    "trunk_stability": "stabilizacija trupa",
    "jump": "skok",
    "hinge_power": "eksplozivni izteg kolkov",
    "accessory": "dopolnilna vaja",
    "conditioning": "kondicijska vadba",
    "locomotion": "lokomocija",
    "mobility": "aktivna mobilnost",
    "mobility_stretch": "raztezanje",
    "knee_flexion": "upogib kolena",
    "balance": "ravnotežje",
    "coordination": "koordinacija",
}
PATTERN_LABELS_EN = {
    "squat": "squat",
    "lunge": "lunge",
    "hinge": "hip hinge",
    "hip_extension": "hip extension",
    "horizontal_push": "horizontal push",
    "horizontal_pull": "horizontal pull",
    "vertical_push": "vertical push",
    "vertical_pull": "vertical pull",
    "carry": "loaded carry",
    "anti_rotation": "anti-rotation",
    "trunk_stability": "trunk stability",
    "jump": "jumping",
    "hinge_power": "hip-hinge power",
    "accessory": "accessory work",
    "conditioning": "conditioning",
    "locomotion": "aerobic locomotion",
    "mobility": "active mobility",
    "mobility_stretch": "mobility/stretching",
    "knee_flexion": "knee flexion",
    "balance": "balance",
    "coordination": "coordination",
}
GOAL_PRIMARY_PURPOSE = {
    "strength": "strength",
    "hypertrophy": "hypertrophy",
    "general_fitness": "general_fitness",
    "functional": "functional_fitness",
    "power": "power",
    "endurance": "cardiorespiratory_conditioning",
    "mobility": "mobility",
}
GOAL_PURPOSES = {
    "strength": {"strength"},
    "hypertrophy": {"hypertrophy"},
    "strength_hypertrophy": {"strength", "hypertrophy"},
    "fat_loss": {"strength", "hypertrophy", "general_fitness", "cardiorespiratory_conditioning"},
    "general_fitness": {"general_fitness", "functional_fitness", "strength", "cardiorespiratory_conditioning", "mobility", "balance", "coordination"},
    "functional": {"functional_fitness", "general_fitness", "strength", "cardiorespiratory_conditioning", "mobility", "balance", "coordination", "power"},
    "power": {"power", "strength"},
    "endurance": {"cardiorespiratory_conditioning", "muscular_endurance", "general_fitness"},
    "mobility": {"mobility", "strength", "general_fitness", "functional_fitness", "balance", "coordination"},
}
PATTERN_ORDER = [
    "squat", "lunge", "hinge", "hip_extension", "horizontal_push", "horizontal_pull",
    "vertical_push", "vertical_pull", "carry", "anti_rotation",
    "trunk_stability", "jump", "hinge_power", "conditioning", "locomotion", "mobility", "mobility_stretch", "knee_flexion", "balance", "coordination",
]


class ProgramValidationError(ValueError):
    """Raised when the supplied training profile cannot be safely planned."""


class ProgramSafetyBlock(ProgramValidationError):
    """Raised when feedback indicates that automatic programme adaptation must stop."""


def _validate_feedback(feedback: object) -> dict | None:
    if feedback is None:
        return None
    if not isinstance(feedback, dict):
        raise ProgramValidationError("Povratna informacija mora biti JSON objekt.")
    difficulty = feedback.get("difficulty", "right")
    completed = feedback.get("completed", True)
    discomfort = feedback.get("discomfort", "no")
    if not isinstance(difficulty, str) or difficulty not in {"easy", "right", "hard"}:
        raise ProgramValidationError("Težavnost mora biti easy, right ali hard.")
    if not isinstance(completed, bool):
        raise ProgramValidationError("completed mora biti true ali false.")
    if not isinstance(discomfort, str) or discomfort not in {"no", "yes"}:
        raise ProgramValidationError("discomfort mora biti yes ali no.")
    if discomfort == "yes":
        raise ProgramSafetyBlock(
            "Ob bolečini ali novem nelagodju ne bom samodejno spreminjal programa. " 
            "Prekini oziroma prilagodi vadbo; če so simptomi novi, izraziti ali vztrajajo, " 
            "se posvetuj z ustreznim zdravstvenim strokovnjakom."
        )
    movement_control = feedback.get("movement_control", "none")
    if not isinstance(movement_control, str) or movement_control not in {"none", "spinal_flexion", "bracing", "both"}:
        raise ProgramValidationError("movement_control mora biti none, spinal_flexion, bracing ali both.")
    recovery = feedback.get("recovery", "normal")
    if not isinstance(recovery, str) or recovery not in {"good", "normal", "poor"}:
        raise ProgramValidationError("recovery mora biti good, normal ali poor.")
    return {"difficulty": difficulty, "completed": completed, "movement_control": movement_control, "recovery": recovery}


def _positive_int(value: Any, field: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ProgramValidationError(f"Polje {field} mora biti celo število med {minimum} in {maximum}.")
    return value


def validate_profile(profile: object) -> dict:
    if not isinstance(profile, dict):
        raise ProgramValidationError("Profil mora biti JSON objekt.")
    goal = profile.get("goal")
    if goal not in SUPPORTED_GOALS:
        raise ProgramValidationError(f"Cilj mora biti eden od: {', '.join(sorted(SUPPORTED_GOALS))}.")
    level = profile.get("experience")
    if level not in SUPPORTED_LEVELS:
        raise ProgramValidationError("Izkušnje morajo biti beginner, intermediate ali advanced.")
    sessions = _positive_int(profile.get("sessions_per_week"), "sessions_per_week", 2, 4)
    if sessions not in SUPPORTED_SESSIONS:
        raise ProgramValidationError("Za zdaj so podprti 2, 3 ali 4 treningi na teden.")
    duration = _positive_int(profile.get("session_minutes"), "session_minutes", 25, 120)
    equipment = profile.get("equipment")
    if not isinstance(equipment, list) or any(not isinstance(x, str) or not x.strip() for x in equipment):
        raise ProgramValidationError("equipment mora biti seznam razpoložljive opreme.")
    exclusions = profile.get("excluded_exercise_ids", [])
    excluded_patterns = profile.get("excluded_patterns", [])
    for field, values in (("excluded_exercise_ids", exclusions), ("excluded_patterns", excluded_patterns)):
        if not isinstance(values, list) or any(not isinstance(x, str) or not x.strip() for x in values):
            raise ProgramValidationError(f"{field} mora biti seznam nizov.")
    accessories = profile.get("include_accessories", level == "advanced")
    if not isinstance(accessories, bool):
        raise ProgramValidationError("include_accessories mora biti true ali false.")
    if accessories and level != "advanced":
        raise ProgramValidationError("Enosklepne dopolnilne vaje so v tej fazi na voljo le naprednim vadečim.")
    training_emphasis = profile.get("training_emphasis", "balanced")
    if training_emphasis not in {"balanced", "strength", "hypertrophy"}:
        raise ProgramValidationError("training_emphasis mora biti balanced, strength ali hypertrophy.")
    fat_loss_conditioning = profile.get("fat_loss_conditioning", "z2")
    if fat_loss_conditioning not in {"z2", "intervals", "easy_metcon"}:
        raise ProgramValidationError("fat_loss_conditioning mora biti z2, intervals ali easy_metcon.")
    metcon_format = profile.get("metcon_format", "emom")
    if metcon_format not in {"emom", "amrap"}:
        raise ProgramValidationError("metcon_format mora biti emom ali amrap.")
    if goal != "fat_loss":
        fat_loss_conditioning = "z2"
    if goal != "functional" and not (goal == "fat_loss" and fat_loss_conditioning == "easy_metcon"):
        metcon_format = "emom"
    # Within the combined Strength + Muscle Mass track, training_emphasis
    # specialisation is reserved for advanced users. The separate "strength"
    # goal has its own specific-strength prescription for intermediate/advanced.
    if level != "advanced" or goal != "strength_hypertrophy":
        training_emphasis = "balanced"
    pistol_squat_capable = profile.get("pistol_squat_capable", False)
    if not isinstance(pistol_squat_capable, bool):
        raise ProgramValidationError("pistol_squat_capable mora biti true ali false.")
    return {
        **profile,
        "pistol_squat_capable": pistol_squat_capable,
        "sessions_per_week": sessions,
        "session_minutes": duration,
        "equipment": sorted(set(equipment) | {"bodyweight"}),
        "excluded_exercise_ids": set(exclusions),
        "excluded_patterns": set(excluded_patterns),
        "include_accessories": accessories,
        "training_emphasis": training_emphasis,
        "fat_loss_conditioning": fat_loss_conditioning,
        "metcon_format": metcon_format,
    }


def _session_patterns(session_index: int, sessions: int, goal: str, include_accessories: bool = False, include_stability: bool = False, experience: str = "intermediate", session_minutes: int = 60, fat_loss_conditioning: str = "z2") -> list[str]:
    """Compact full-body templates; trunk-control work is added only when feedback supports it."""
    if goal == "fat_loss" and sessions >= 3 and session_index >= 2:
        # Additional days are Z2 by default; interval choice uses a distinct aerobic interval block.
        return ["conditioning"] if fat_loss_conditioning == "intervals" else ["locomotion"]
    if goal == "strength" and experience in {"intermediate", "advanced"}:
        # Specific Strength uses focused straight-set sessions so the primary
        # 5x5 lifts retain adequate 3–5 minute recovery instead of being crowded
        # into a full-body template with too many heavy main lifts.
        advanced_strength_templates = {
            2: [
                ["squat", "horizontal_push", "horizontal_pull", "lunge"],
                (
                    ["hinge", "vertical_push", "vertical_pull", "hip_extension"]
                    + (["lunge"] if session_minutes <= 45 else [])
                ),
            ],
            3: [
                ["squat", "horizontal_push", "horizontal_pull"],
                ["hinge", "vertical_push", "vertical_pull"],
                ["lunge", "hip_extension", "horizontal_push", "horizontal_pull", "vertical_pull"],
            ],
            4: [
                ["squat", "horizontal_push", "horizontal_pull"],
                ["hinge", "vertical_push", "vertical_pull"],
                ["squat", "hip_extension", "horizontal_push", "horizontal_pull", "vertical_pull"],
                ["hinge", "lunge", "vertical_push", "horizontal_pull"],
            ],
        }
        return list(advanced_strength_templates[sessions][session_index])
    if goal == "hypertrophy" and experience == "advanced":
        # Advanced hypertrophy uses focused straight-set sessions with room for
        # direct accessory work instead of a crowded full-body exercise list.
        advanced_hypertrophy_templates = {
            2: [
                ["squat", "hinge", "horizontal_push", "horizontal_pull"],
                ["squat", "hinge", "vertical_push", "vertical_pull"],
            ],
            3: [
                ["squat", "horizontal_push", "horizontal_pull"],
                ["hinge", "vertical_push", "vertical_pull"],
                ["lunge", "hip_extension", "horizontal_push", "horizontal_pull"],
            ],
            4: [
                ["squat", "horizontal_push", "horizontal_pull"],
                ["hinge", "vertical_push", "vertical_pull"],
                ["lunge", "horizontal_push", "horizontal_pull"],
                ["hip_extension", "vertical_push", "vertical_pull"],
            ],
        }
        patterns = list(advanced_hypertrophy_templates[sessions][session_index])
        if include_accessories:
            patterns.append("accessory")
        return patterns
    if goal == "functional":
        # Functional work rotates balanced strength emphases rather than repeating
        # the same four patterns three or four times every week. Each session
        # includes active mobility/full-ROM work and a simple conditioning block.
        if session_minutes <= 30 and sessions == 2:
            # Confirmed v2.1 structure for two short functional sessions:
            # one strength-focused day and one separate, scaled MetCon day.
            # MetCon must not displace the week's required resistance work.
            templates = {
                2: [
                    ["squat", "horizontal_push", "horizontal_pull", "hip_extension"],
                    ["conditioning", "conditioning", "conditioning"],
                ]
            }
        else:
            if session_minutes <= 30:
                # For 3–4 short sessions, retain a balanced pattern rotation.
                functional_a = ["squat", "horizontal_push", "horizontal_pull", "conditioning", "conditioning"]
                functional_b = ["hinge", "vertical_push", "vertical_pull", "conditioning", "conditioning"]
                functional_c = ["lunge", "horizontal_push", "horizontal_pull", "conditioning", "conditioning"]
            else:
                # Longer sessions can combine strength and a short MetCon block.
                functional_a = ["squat", "hinge", "horizontal_push", "horizontal_pull", "conditioning", "conditioning"]
                functional_b = ["lunge", "hip_extension", "vertical_push", "vertical_pull", "conditioning", "conditioning"]
                functional_c = ["squat", "hinge", "horizontal_push", "vertical_pull", "conditioning", "conditioning"]
            templates = {
                2: [functional_a, functional_b],
                3: [functional_a, functional_b, functional_c],
                4: [functional_a, functional_b, functional_a, functional_b],
            }
        patterns = list(templates[sessions][session_index])
        if include_stability:
            patterns.insert(0, "trunk_stability")
        # Experience is not a landing-readiness screen: no default jumps.
        return patterns
    if goal == "endurance":
        # Keep a minimum viable session even when no loaded carry equipment exists.
        # Carry is an optional fourth pattern and is omitted when no safe load is available.
        return ["locomotion", "lunge", "conditioning"]
    if goal == "mobility":
        # Mobility sessions stay compact and combine active range work with
        # foundational loaded patterns. Rotate emphasis across the week instead
        # of placing every mobility and strength pattern into one long session.
        mobility_templates = [
            ["mobility", "mobility", "mobility_stretch", "squat", "lunge", "horizontal_push"],
            ["mobility", "mobility", "mobility_stretch", "hinge", "horizontal_pull", "accessory"],
        ]
        patterns = mobility_templates[session_index % len(mobility_templates)]
        if include_stability:
            patterns = ["trunk_stability"] + patterns[:-1]
        return patterns
    if goal in {"strength", "hypertrophy", "strength_hypertrophy", "general_fitness"}:
        # Balanced A/B/C distribution. Across the week, knee- and hip-dominant
        # lower-body work and horizontal/vertical push-pull exposures are shared
        # without repeating every foundational pattern in every session.
        strength_a = ["squat", "hinge", "horizontal_push", "horizontal_pull"]
        if sessions == 2 and goal in {"strength", "hypertrophy"} and session_minutes <= 45:
            # Compact two-day plans add a unilateral knee-dominant exposure;
            # longer sessions distribute squat and lunge work across the week.
            strength_a = ["squat", "hinge", "lunge", "horizontal_push", "horizontal_pull"]
        strength_b = ["lunge", "hip_extension", "vertical_push", "vertical_pull"]
        strength_c = ["squat", "hinge", "vertical_push", "vertical_pull"]
        if goal == "strength_hypertrophy" and sessions == 3:
            # The approved F2 pattern uses horizontal rowing twice weekly:
            # first session (squat + row + push + hip extension), third session
            # (hinge + push + lunge + row). Vertical pulling remains equipment-gated.
            strength_a = ["squat", "horizontal_push", "horizontal_pull", "hip_extension"]
            strength_c = ["hinge", "horizontal_push", "lunge", "horizontal_pull"]
        templates = {
            2: [strength_a, strength_b],
            3: [strength_a, strength_b, strength_c],
            4: [strength_a, strength_b, strength_a, strength_b],
        }
        patterns = list(templates[sessions][session_index])
        if include_stability:
            patterns.insert(0, "trunk_stability")
        if include_accessories and session_minutes >= 60:
            if sessions == 2 or session_index == 1:
                if len(patterns) < 6:
                    patterns.append("accessory")
        return patterns

    if goal == "fat_loss":
        # Two-day plans integrate the selected conditioning mode with resistance.
        # With three or four days, keep the extra days aerobic Z2 by default.
        if sessions == 2:
            conditioning_pattern = (
                "conditioning"
                if fat_loss_conditioning in {"intervals", "easy_metcon"}
                else "locomotion"
            )
            if session_minutes <= 30:
                fat_loss_a = ["squat", "horizontal_push", "horizontal_pull", conditioning_pattern]
                fat_loss_b = ["hinge", "vertical_push", "vertical_pull", conditioning_pattern]
            else:
                fat_loss_a = ["squat", "hinge", "horizontal_push", "horizontal_pull", conditioning_pattern]
                fat_loss_b = ["squat", "hinge", "vertical_push", "vertical_pull", conditioning_pattern]
        else:
            optional_conditioning = (
                ["conditioning"] if fat_loss_conditioning in {"intervals", "easy_metcon"} else []
            )
            fat_loss_a = ["squat", "hinge", "horizontal_push", "horizontal_pull", *optional_conditioning]
            fat_loss_b = ["squat", "hinge", "vertical_push", "vertical_pull", *optional_conditioning]
        templates = {
            2: [fat_loss_a, fat_loss_b],
            3: [fat_loss_a, fat_loss_b, ["locomotion"]],
            4: [fat_loss_a, fat_loss_b, ["locomotion"], ["locomotion"]],
        }
        patterns = list(templates[sessions][session_index])
        if include_stability and session_index < 2:
            patterns.insert(0, "trunk_stability")
        return patterns
    base = ["squat", "hinge", "horizontal_push", "horizontal_pull"]
    if sessions == 2:
        extras = [["lunge", "vertical_push"], ["lunge", "vertical_pull"]]
    elif sessions == 3:
        extras = [["lunge", "vertical_push"], ["vertical_pull", "lunge"], ["lunge", "vertical_push"]]
    else:
        extras = [["lunge", "vertical_push"], ["vertical_pull", "lunge"], ["lunge", "vertical_push"], ["vertical_pull", "lunge"]]
    # Keep optional accessory work inside the six-exercise cap. Preserve the
    # vertical-pull exposure by assigning it to the accessory session and
    # retain the other optional patterns on the remaining days.
    if include_accessories and "vertical_pull" in extras[session_index]:
        patterns = base + ["vertical_pull"]
    else:
        patterns = base + (extras[session_index][:1] if include_stability else extras[session_index])

    # In 60+ minute strength/muscle-building plans, distribute direct hip
    # extension and unilateral knee-dominant work across the two sessions.
    if (
        session_minutes >= 60
        and session_index == 1
        and not include_accessories
        and goal in {"strength", "hypertrophy", "strength_hypertrophy"}
    ):
        if "lunge" in patterns:
            patterns = [
                "hip_extension" if pattern == "lunge" else pattern
                for pattern in patterns
            ]
        elif "hip_extension" not in patterns:
            # Keep the six-pattern cap when stability work is also included.
            if include_stability and "horizontal_push" in patterns:
                patterns.remove("horizontal_push")
            patterns.append("hip_extension")
    if include_stability:
        patterns.insert(0, "trunk_stability")
    if goal == "power":
        patterns += ["jump", "hinge_power"]
    if include_accessories and session_index == 1 and len(patterns) < 6:
        patterns += ["accessory"]
    return patterns


def _prescription(goal: str, level: str, pattern: str, exercise: dict, session_minutes: int = 60, integrated_z2: bool = False) -> dict:
    """Prescribe by goal, training age and movement class; beginners build skill first."""
    unilateral = bool(exercise.get("unilateral"))
    is_stability = pattern in {"trunk_stability", "anti_rotation"}
    is_power = pattern in {"jump", "hinge_power"}
    rir_range = None
    advanced_main_lifts = {
        "back_squat", "front_squat", "deadlift", "romanian_deadlift",
        "barbell_bench_press", "overhead_press", "barbell_overhead_press",
    }
    is_advanced_main_lift = (
        not unilateral
        and exercise.get("loading_mode") == "external_load"
        and (
            (pattern in {"squat", "hinge"} and exercise.get("training_role") == "main")
            or exercise.get("id") in advanced_main_lifts
        )
    )
    if goal == "mobility" and pattern == "mobility_stretch":
        sets, reps, rir, rest = (3, "20–30 s", None, 30) if level == "advanced" else (2, "20–30 s", None, 30)
    elif goal == "mobility" and exercise.get("mobility_strength"):
        sets, reps, rir, rest = (3, "6–10", 3, 90) if level == "advanced" else (2, "8–12", 3, 75)
    elif goal == "mobility" or pattern in {"mobility", "mobility_stretch"}:
        if level == "beginner":
            sets, reps, rir, rest = 2, "5–8", None, 30
        elif level == "intermediate":
            sets, reps, rir, rest = 2, "6–10", None, 30
        else:
            sets, reps, rir, rest = 3, "6–10", None, 45
    elif goal == "functional" and pattern == "locomotion":
        # Functional sessions use one short aerobic preparation block, not
        # three nominal resistance sets without a meaningful time prescription.
        sets, reps, rir, rest = 1, "10 min", None, 0
    elif goal == "fat_loss" and pattern == "locomotion":
        # Additional fat-loss sessions are aerobic Z2 exposures, not short
        # token intervals; reserve five minutes for warm-up and transitions.
        duration = f"{max(15, session_minutes - 15)} min"
        sets, reps, rir, rest = 1, duration, None, 0
    elif goal == "fat_loss" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        sets = {"beginner": 2, "intermediate": 3, "advanced": 4}[level]
        if kind == "aerobic":
            reps, rir, rest = "1 min", None, 60
        elif kind == "anaerobic":
            reps, rir, rest = "15–20 s", None, 60
        else:
            reps, rir, rest = "20–30 s", None, 60
    elif goal == "functional" and pattern == "conditioning":
        # Light, repeatable MetCon supports the strength base; it is not an
        # all-out finisher or a test of maximal capacity. Timed work is stored
        # as work_seconds (not a textual reps value) for duration calculations.
        sets = {"beginner": 2, "intermediate": 3, "advanced": 4}[level]
        reps, rir = "1", None
        kind = exercise.get("endurance_type")
        rest = 60 if kind == "anaerobic" else 45
    elif goal == "endurance" and pattern == "locomotion":
        sets, reps, rir, rest = 1, "20–30 min", None, 0
    elif goal == "endurance" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        # Keep the agreed four-interval structure; scale interval duration by experience below.
        sets = 4
        if kind == "aerobic":
            reps, rir, rest = "2–3 min", None, 90
        elif kind == "anaerobic":
            reps, rir, rest = "15–20 s", None, 90
        else:
            reps, rir, rest = "20–30 s", None, 60
    elif goal == "endurance" and pattern in {"carry", "lunge"}:
        sets, reps, rir, rest = 2, "12–20", None, 45
    elif is_power:
        sets, reps, rir, rest = 3, "3–5", 4, 180
    elif exercise.get("id") == "l_sit":
        sets, reps, rir, rest = 3, "8–15 s", None, 60
    elif pattern == "balance":
        sets, reps, rir, rest = 2, "5–8", None, 45
    elif pattern == "coordination":
        sets, reps, rir, rest = 3, "10–15 s", None, 45
    elif level == "beginner" and goal in {"strength", "hypertrophy", "strength_hypertrophy"}:
        # Beginners first build repeatable technique with moderate reps and a clear reserve.
        if pattern in {"lunge"} or unilateral:
            sets, reps, rir, rest = 2, "8–12", 3, 90
        elif pattern in {"vertical_push", "vertical_pull"}:
            sets, reps, rir, rest = 3, "8–12", 3, 90
        elif pattern == "carry":
            sets, reps, rir, rest = 2, "10–15", 3, 75
        else:
            sets, reps, rir, rest = 3, "8–12", 3, 120 if pattern in {"squat", "hinge"} else 90
        rir_range = "2–3"
    elif level == "intermediate" and goal in {"strength", "hypertrophy", "strength_hypertrophy"}:
        # Specific Strength is a separate pathway: selected compound main lifts
        # use 5x5. General Strength + Muscle Mass remains on its 8–15 rep range.
        if goal == "strength" and is_advanced_main_lift:
            # Keep strength rests within the FZS 3–5 minute guidance while
            # allowing the focused session template to fit realistic durations.
            strength_rest = (
                180 if session_minutes <= 45
                else 240 if pattern in {"squat", "hinge"}
                else 180
            )
            sets, reps, rir, rest = 5, "5", 2, strength_rest
        # Regular trainees in the general pathways receive a more demanding dose
        # without unnecessary volume, with controlled unilateral work.
        elif pattern in {"lunge"} or unilateral:
            sets, reps, rir, rest = 2, "8–10", 2, (60 if session_minutes <= 45 and goal == "strength" else 90)
        elif pattern in {"vertical_push", "vertical_pull"}:
            sets = 2 if pattern == "vertical_pull" and session_minutes <= 45 and goal == "strength" else 3
            reps, rir, rest = "8–12", 2, (60 if pattern == "vertical_pull" and session_minutes <= 45 and goal == "strength" else 90)
        elif pattern in {"hip_extension", "carry"}:
            sets, reps, rir, rest = 2, "10–15", 2, (60 if session_minutes <= 45 and goal == "strength" else 75)
        elif pattern in {"squat", "hinge"}:
            sets, reps, rir, rest = 3, "6–10", 2, 150
        else:
            sets, reps, rir, rest = 3, "8–12", 2, (60 if session_minutes <= 45 and goal == "strength" else 90)
        rir_range = "2–3"
    elif level == "intermediate" and goal == "fat_loss":
        if pattern in {"lunge"} or unilateral:
            sets, reps, rir, rest = 2, "8–10", 2, 90
        elif pattern in {"vertical_push", "vertical_pull"}:
            sets, reps, rir, rest = 2, "8–12", 2, 90
        elif pattern in {"hip_extension", "carry"}:
            sets, reps, rir, rest = 2, "10–15", 2, 75
        elif pattern in {"squat", "hinge"}:
            sets, reps, rir, rest = 3, "6–10", 2, 120
        else:
            sets, reps, rir, rest = 3, "8–12", 2, 90
    elif level == "beginner":
        # Beginners still train toward the selected goal; the goal changes the
        # dose while technique and a conservative effort reserve remain priorities.
        if is_stability:
            sets, reps, rir, rest = 2, "10–15", 3, 60
        elif goal == "strength":
            if pattern in {"squat", "hinge"}:
                sets, reps, rir, rest = 3, "8–12", 3, 150
            elif pattern == "lunge" or unilateral:
                sets, reps, rir, rest = 2, "8–10", 3, 90
            elif pattern in {"vertical_push", "vertical_pull"}:
                sets, reps, rir, rest = 3, "8–12", 3, 90
            elif pattern == "carry":
                sets, reps, rir, rest = 2, "10–15", 3, 75
            else:
                sets, reps, rir, rest = 3, "8–12", 3, 90
        elif goal == "fat_loss":
            if pattern == "lunge" or unilateral:
                sets, reps, rir, rest = 2, "8–12", 3, 90
            elif pattern == "carry":
                sets, reps, rir, rest = 2, "10–15", 3, 75
            else:
                sets, reps, rir, rest = 2, "8–12", 3, 120 if pattern in {"squat", "hinge"} else 90
        else:
            if pattern in {"lunge"} or unilateral:
                sets, reps, rir, rest = 2, "8–10", 3, 90
            elif pattern in {"vertical_push", "vertical_pull"}:
                sets, reps, rir, rest = 2, "8–12", 3, 90
            elif pattern in {"hip_extension", "carry"}:
                sets, reps, rir, rest = 2, "10–15", 3, 75
            else:
                sets, reps, rir, rest = 3, "8–12", 3, 90
        rir_range = "2–3"
    elif goal == "strength":
        if level in {"intermediate", "advanced"} and is_advanced_main_lift:
            # Specific-strength main lifts use high relative loading and low reps.
            # Do not infer kilograms; the user must have a reliable load basis.
            strength_rest = (
                180 if session_minutes <= 45
                else 240 if pattern in {"squat", "hinge"}
                else 180
            )
            sets, reps, rir, rest = 5, "5", 2, strength_rest
        elif level == "advanced" and pattern in {"horizontal_pull", "vertical_pull"}:
            # At 75+ minutes, four pulling sets balance the weekly volume against
            # 5x5 pressing without changing the main-lift prescription. Shorter
            # sessions retain three sets to protect the time budget.
            sets, reps, rir, rest = (4 if session_minutes >= 75 else 3), "6–8", 2, 90
        elif pattern in {"squat", "hinge"}:
            if level == "beginner":
                sets, reps, rir, rest = 3, "8–12", 3, 120
            elif level == "intermediate":
                sets, reps, rir, rest = 3, "6–10", 2, 180
            else:
                sets, reps, rir, rest = 4, "3–6", 2, 210
        elif is_stability:
            sets, reps, rir, rest = 2, "10–15", 3, 60
        elif pattern in {"carry", "hip_extension"}:
            sets = (3 if pattern == "hip_extension" and session_minutes >= 60 else 2)
            reps, rir, rest = "8–12", 2, 90
        else:
            sets, reps, rir, rest = 3, "6–8", 2, 120
    elif goal == "strength_hypertrophy":
        if pattern in {"squat", "hinge"}:
            sets, reps, rir, rest = 3, "5–8", 2, 180
        elif is_stability:
            sets, reps, rir, rest = 2, "10–15", 3, 60
        elif pattern in {"lunge", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull"} or unilateral:
            sets, reps, rir, rest = 3, "8–12", 2, 90
        elif pattern in {"carry", "hip_extension"}:
            sets, reps, rir, rest = 2, "10–15", 2, 75
        else:
            sets, reps, rir, rest = 2, "10–15", 2, 75
    elif goal == "hypertrophy" and level == "advanced":
        if is_stability:
            sets, reps, rir, rest = 2, "10–15", 3, 60
        elif exercise.get("training_role") == "main":
            # Advanced hypertrophy follows straight sets: three work sets for
            # every main exercise, with two minutes of recovery.
            if pattern in {"squat", "hinge"}:
                sets, reps = 3, "6–10"
            elif pattern == "lunge" or unilateral:
                sets, reps = 3, "8–10"
            elif pattern in {"vertical_push", "vertical_pull"}:
                sets, reps = 3, "8–12"
            elif pattern in {"hip_extension", "carry"}:
                sets, reps = 3, "10–15"
            else:
                sets, reps = 3, "8–12"
            rir, rest = 2, 120
        elif exercise.get("training_role") == "accessory":
            sets, reps, rir, rest = 3, "10–15", 2, 90
        else:
            sets, reps, rir, rest = 2, "10–15", 3, 60
    elif goal in {"hypertrophy", "fat_loss"}:
        if pattern in {"squat", "hinge"}:
            sets, reps, rir, rest = 3, ("8–12" if level == "beginner" else "6–10"), (3 if level == "beginner" else 2), 90 if level == "beginner" else 120
        elif pattern == "lunge" or unilateral:
            sets, reps, rir, rest = 2, "8–10", (2 if level != "beginner" else 3), 90
        elif pattern in {"vertical_push", "vertical_pull"}:
            sets, reps, rir, rest = 2, "8–12", (2 if level != "beginner" else 3), 90
        elif pattern in {"trunk_stability", "anti_rotation"}:
            sets, reps, rir, rest = 2, "10–15", 3, 60
        elif pattern in {"hip_extension", "carry"}:
            sets, reps, rir, rest = 2, "10–15", 2 if level != "beginner" else 3, 75
        else:
            sets, reps, rir, rest = 3, "8–12", (2 if level != "beginner" else 3), 90
    else:
        if pattern in {"trunk_stability", "anti_rotation"}:
            sets, reps, rir, rest = (2, "10–15", 3, 60) if level == "intermediate" else (3, "10–15", 2, 60)
        elif pattern in {"hip_extension", "carry"}:
            sets, reps, rir, rest = (2, "10–15", 3, 75) if level == "intermediate" else (3, "8–12", 2, 90)
        elif level == "intermediate":
            sets, reps, rir, rest = 3, "8–12", 3, 90
        else:
            sets, reps, rir, rest = 3, "6–10", 2, 120
    # Regular trainees use three work sets for the main resistance patterns
    # in general Strength + Muscle Mass, Functional and Fat Loss programmes.
    # The explicitly confirmed two-set unilateral exception applies to beginners;
    # intermediate/regular work stays within the FZS 2–4 set hypertrophy guidance.
    if (
        level == "intermediate"
        and goal in {"strength_hypertrophy", "functional", "fat_loss"}
        and exercise.get("training_role") == "main"
        and pattern in {"squat", "hinge", "lunge", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull", "hip_extension"}
    ):
        sets = 3

    # Goal-specific effort reserve is independent of experience-based rep/set
    # scaling. General Strength + Muscle Mass stays deliberately submaximal;
    # specific Strength and Hypertrophy retain distinct effort targets.
    if (
        exercise.get("training_role") == "main"
        and pattern in {"squat", "hinge", "lunge", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull", "hip_extension"}
    ):
        if goal == "strength_hypertrophy":
            rir = 3
            rir_range = "3"
        elif goal == "hypertrophy":
            rir = 1 if level in {"intermediate", "advanced"} else 3
            rir_range = str(rir)
        elif goal == "strength":
            rir = 2 if level in {"intermediate", "advanced"} else 3
            rir_range = str(rir)

    # Main work in the general pathways uses the approved rep-first ranges.
    # Specific Strength remains separate: intermediate/advanced main squat, hinge
    # and selected compound lifts retain the specialist dose; advanced main work
    # keeps its goal-specific straight-set dosing and weekly balance.
    specific_strength_specialist = (
        goal == "strength"
        and exercise.get("training_role") == "main"
        and (
            level == "advanced"
            or (level == "intermediate" and is_advanced_main_lift)
        )
    )
    if (
        goal in {"strength", "strength_hypertrophy", "functional", "fat_loss"}
        and exercise.get("training_role") == "main"
        and pattern in {"squat", "hinge", "lunge", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull", "hip_extension"}
        and not is_power
        and not specific_strength_specialist
    ):
        if goal in {"strength", "strength_hypertrophy"}:
            # Beginner dose is conservative; general Strength + Muscle Mass uses 8–15.
            # The two-set unilateral rule is specifically the beginner baseline.
            if level == "beginner":
                sets = 2 if (pattern == "lunge" or unilateral) else 3
            # Keep the existing goal/experience-specific set allocation for
            # regular and advanced trainees; only normalize the confirmed rep range.
            reps = "8–12" if level == "beginner" else "8–15"
        else:
            # Conditioning-oriented goals retain their own planned set volume.
            reps = "10–15"
        rest = 120 if pattern in {"squat", "hinge"} else 90

    if pattern == "mobility_stretch":
        tempo, tempo_description, tempo_seconds = "zadržanje", "Zadrži blag do zmeren razteg, dihaj sproščeno in ne sili v končni položaj.", 0
    elif goal == "mobility" and exercise.get("mobility_strength"):
        tempo, tempo_description, tempo_seconds = (
            "2–1–1–0",
            "2 s nadzorovan prehod v amplitudo · 1 s stabilen nadzor · 1 s nadzorovana vrnitev · brez sunkov ali siljenja.",
            4,
        )
    elif goal == "mobility" or pattern == "mobility":
        tempo, tempo_description, tempo_seconds = "kontrolirano", "Aktivno raziskuj razpoložljivo amplitudo brez sunkov in prisiljevanja.", 4
    elif (goal in {"endurance", "fat_loss", "functional"} and pattern in {"locomotion", "conditioning"}):
        tempo, tempo_description, tempo_seconds = "ritmično", "Ohrani enakomeren ritem in intenzivnost, ki ustreza predpisanemu cilju.", 0
    elif is_power:
        tempo, tempo_description, tempo_seconds = "kontrolirano", "Gib začni iz stabilnega položaja. Izvedi ga eksplozivno oziroma z namero hitrega premika, vendar ohrani učinkovito mehaniko, ravnotežje in nadzor doskoka oziroma zaključka.", 0
    elif pattern in {"balance", "coordination"}:
        tempo, tempo_description, tempo_seconds = "kontrolirano", "Najprej kakovost in nadzor; hitrost ali doseg povečuj šele, ko je izvedba ponovljiva.", 0
    elif is_stability:
        tempo, tempo_description, tempo_seconds = "2–1–1–0", "2 s nadzorovan odmik · 1 s stabilen nadzor · 1 s nadzorovana vrnitev.", 4
    elif goal == "endurance" and pattern not in {"locomotion", "conditioning"}:
        tempo, tempo_description, tempo_seconds = (
            "1–0–1–0",
            "1 s nadzorovana ekscentrična faza · brez dodatnega premora · 1 s nadzorovana koncentrična faza · ritem ostane tekoč, brez sunkov.",
            2,
        )
    else:
        tempo, tempo_description, tempo_seconds = (
            "2–1–1–0",
            "2 s nadzorovan spust oziroma ekscentrična faza · 1 s stabilen nadzor · 1 s nadzorovana vrnitev oziroma dvig · brez sunkov in brez izgube položaja.",
            4,
        )
    prescription = {
        "sets": sets,
        "reps": reps,
        "rest_seconds": rest,
        "rep_unit": "per_side" if (unilateral or exercise.get("reps_per_side")) else "total",
        "tempo": tempo,
        "tempo_description": tempo_description,
        "tempo_seconds_per_rep": tempo_seconds,
    }
    # Keep one practical recovery window for normal resistance work. The
    # midpoint remains the duration-estimation value; the UI presents the
    # flexible 1–2 minute range rather than implying an exact mandatory rest.
    if (
        exercise.get("training_role") == "main"
        and pattern in {
            "squat", "lunge", "hinge", "hip_extension",
            "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull",
        }
        and goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss", "functional"}
        and rest <= 120
    ):
        prescription["rest_range_seconds"] = [60, 120]
    elif (
        goal == "strength"
        and specific_strength_specialist
        and exercise.get("training_role") == "main"
        and rest >= 180
    ):
        # Specific-strength main lifts use longer recovery; display a flexible
        # 3–5 minute window rather than implying an exact mandatory pause.
        prescription["rest_range_seconds"] = [180, 300]

    if goal == "functional" and pattern == "locomotion":
        prescription.update({
            "work_seconds": 600,
            "time_label": "aerobne priprave",
            "effort_target": "Enakomeren lahek do zmeren tempo; lahko govoriš v celih stavkih.",
        })
    if goal == "fat_loss" and pattern == "locomotion":
        prescription.update({
            # One continuous aerobic block, not multiple repeated 10–20 minute sets.
            "sets": 1,
            "work_seconds": (600 if session_minutes <= 30 else max(600, min(1200, session_minutes * 20))) if integrated_z2 else max(900, (session_minutes - 15) * 60),
            "time_label": "aerobnega dela",
        })
    if session_minutes <= 30 and pattern in {
        "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
        "vertical_push", "vertical_pull", "hip_extension",
    } and not specific_strength_specialist and not (
        level == "beginner" and goal in {"strength", "hypertrophy", "strength_hypertrophy"}
    ):
        # Keep the agreed slow learning tempo; fit short general sessions by
        # reducing volume and rest, never by rushing the movement. A specific
        # Strength 5x5 is not silently converted into 2 sets; if it cannot fit,
        # the programme-level time check must surface the conflict.
        prescription["sets"] = min(2, prescription["sets"])
        # Keep the goal-appropriate recovery interval. Short sessions are made
        # compact by reducing sets, not by rushing recovery between compound lifts.
    if exercise.get("id") == "l_sit":
        prescription.update({"reps": "8–15 s", "work_seconds": 12, "time_label": "zadržanja"})
    elif exercise.get("time_based") and pattern in {"trunk_stability", "anti_rotation"}:
        prescription.update({"reps": "8–15 s", "work_seconds": 10, "time_label": "zadržanja"})
    elif pattern == "coordination":
        prescription.update({"work_seconds": 12, "time_label": "koordinacijskega intervala"})
    if goal == "fat_loss" and pattern == "locomotion":
        prescription.update({
            "work_seconds": (600 if session_minutes <= 30 else max(600, min(1200, session_minutes * 20))) if integrated_z2 else max(900, (session_minutes - 15) * 60),
            "time_label": "aerobnega dela v območju Z2",
            "intensity_zone": "Z2",
            "effort_target": "Enakomeren pogovorni tempo; dihanje je pospešeno, vendar lahko govoriš v celih stavkih.",
        })
    elif goal == "fat_loss" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        work_seconds = 60 if kind == "aerobic" else (18 if kind == "anaerobic" else 25)
        prescription.update({"work_seconds": work_seconds, "time_label": "kratek kondicijski interval", "effort_target": "Nadzorovana intenzivnost; ne izvajaj maksimalno in ne žrtvuj tehnike."})
    elif goal == "functional" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        work_seconds = (
            {"beginner": 30, "intermediate": 40, "advanced": 45}[level]
            if kind == "aerobic" else
            {"beginner": 10, "intermediate": 12, "advanced": 15}[level]
            if kind == "anaerobic" else
            {"beginner": 20, "intermediate": 25, "advanced": 30}[level]
        )
        prescription.update({
            "work_seconds": work_seconds,
            "time_label": "nadzorovanega kondicijskega intervala",
            "effort_target": "Zmeren, ponovljiv napor; zaključi interval, preden se poslabšata tehnika ali nadzor dihanja.",
        })
    elif goal == "endurance" and pattern == "locomotion":
        prescription.update({"work_seconds": 1200, "time_label": "neprekinjene aerobne aktivnosti", "effort_target": "Zmeren pogovorni tempo; lahko govoriš v stavkih, vendar čutiš pospešeno dihanje."})
    elif goal == "endurance" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        duration = (
            {"beginner": 120, "intermediate": 150, "advanced": 180}[level]
            if kind == "aerobic" else
            {"beginner": 15, "intermediate": 18, "advanced": 20}[level]
            if kind == "anaerobic" else
            {"beginner": 20, "intermediate": 25, "advanced": 30}[level]
        )
        target = (
            "Zmeren, enakomeren napor; ohrani pogovorni tempo in tehniko."
            if kind == "aerobic" else
            "Kratek intenzivnejši interval; kakovost izvedbe ostane pred hitrostjo."
            if kind == "anaerobic" else
            "Ponavljaj delo z enakomerno tehniko; končaj interval, ko se kakovost poslabša."
        )
        prescription.update({"work_seconds": duration, "time_label": "intervala", "effort_target": target})
    elif (goal == "mobility" or pattern in {"mobility", "mobility_stretch"}) and exercise.get("time_based"):
        duration = 30 if pattern == "mobility_stretch" else 20
        target = "Zadrži blag do zmeren razteg brez bolečine, mravljinčenja ali prisiljevanja." if pattern == "mobility_stretch" else "Deluj v kontrolirani neboleči amplitudi; brez siljenja v končni položaj."
        prescription.update({"work_seconds": duration, "time_label": "zadržanja" if pattern == "mobility_stretch" else "aktivnega zadržanja", "effort_target": target})
    if exercise.get("id") == "l_sit":
        prescription["effort_target"] = "Zadrži kakovosten položaj z aktivnim potiskom v oporo; končaj, preden izgubiš stabilen položaj ramen ali medenice."
    elif pattern == "balance":
        prescription["effort_target"] = "Ohrani stabilno oporo in nadzor; končaj serijo, ko se kakovost izvedbe poslabša."
    elif pattern == "coordination":
        prescription["effort_target"] = "Izvedi kratke, kakovostne ponovitve; ustavi interval, ko se poslabša koordinacija ali zaviranje."
    elif is_stability:
        prescription["effort_target"] = (
            "Serijo zaključi, preden izgubiš stabilen položaj ali nadzor nad gibanjem."
        )
        if exercise.get("training_role") == "main" and pattern in STRENGTH_RESISTANCE_PATTERNS:
            prescription["rir"] = rir
            if rir_range:
                prescription["rir_range"] = rir_range
    else:
        prescription["rir"] = rir
        if rir_range:
            prescription["rir_range"] = rir_range

    # v2.1: RPE is the user-facing effort measure; RIR remains an internal
    # reference. The conversion is the agreed practical approximation.
    if pattern == "conditioning" and goal == "functional":
        prescription["rpe_target_range"] = "7–8"
    else:
        rir_value = prescription.get("rir_range", prescription.get("rir"))
        if rir_value is not None:
            rir_parts = [
                int(part.strip())
                for part in str(rir_value).replace("-", "–").split("–")
                if part.strip().isdigit()
            ]
            if len(rir_parts) == 1:
                prescription["rpe_target"] = max(6, min(10, 10 - rir_parts[0]))
            elif len(rir_parts) >= 2:
                lower_rpe = max(6, min(10, 10 - max(rir_parts)))
                upper_rpe = max(6, min(10, 10 - min(rir_parts)))
                prescription["rpe_target_range"] = f"{lower_rpe}–{upper_rpe}"

    if goal == "strength" and level in {"intermediate", "advanced"} and is_advanced_main_lift:
        prescription.update({
            "load_guidance": (
                "Če imaš zanesljiv 1RM ali trening maksimum za to vajo, uporabi približno 80 % ali več. "
                "Če ga nimaš, izberi breme, s katerim izvedeš vseh 5 ponovitev z okoli 2 RIR. "
                "ATENA ne izračunava ali ugiba kilogramov."
            ),
            "load_guidance_sl": (
                "Če imaš zanesljiv 1RM ali trening maksimum za to vajo, uporabi približno 80 % ali več. "
                "Če ga nimaš, izberi breme, s katerim izvedeš vseh 5 ponovitev z okoli 2 RIR. "
                "ATENA ne izračunava ali ugiba kilogramov."
            ),
            "load_guidance_en": (
                "If you have a reliable 1RM or training max for this lift, use approximately 80% or above. "
                "If not, choose a load that allows all 5 reps at about RPE 8. "
                "ATENA does not calculate or guess kilograms."
            ),
        })
    if (
        exercise.get("training_role") == "main"
        and pattern in STRENGTH_RESISTANCE_PATTERNS
        and not (isinstance(prescription.get("rir"), int) and 1 <= prescription["rir"] <= 10)
    ):
        # Every main resistance exercise needs an explicit, conservative effort
        # target, including legacy endurance/mobility pathways that also contain
        # strength work. Beginner defaults to 3 RIR; regular/advanced to 2 RIR.
        prescription["rir"] = 3 if level == "beginner" else 2
        prescription["rir_range"] = str(prescription["rir"])
    return prescription


AMRAP_DOSES = {
    # Conservative per-round targets. AMRAP means quality rounds inside a time cap,
    # not a race to failure. All movements in the MetCon-eligible catalogue are mapped.
    "air_squat": {
        "beginner": ("6", "6"), "intermediate": ("8", "8"), "advanced": ("10", "10"),
    },
    "squat_goblet": {
        "beginner": ("6", "6"), "intermediate": ("8", "8"), "advanced": ("10", "10"),
    },
    "step_up_intervals": {
        "beginner": ("5 / side", "5 / stran"), "intermediate": ("6 / side", "6 / stran"), "advanced": ("8 / side", "8 / stran"),
    },
    "walking_lunge": {
        "beginner": ("4 / side", "4 / stran"), "intermediate": ("6 / side", "6 / stran"), "advanced": ("8 / side", "8 / stran"),
    },
    "farmer_carry": {
        "beginner": ("15 m", "15 m"), "intermediate": ("20 m", "20 m"), "advanced": ("25 m", "25 m"),
    },
    "mountain_climber": {
        "beginner": ("12 alternating knee drives", "12 izmeničnih pritegov kolen"),
        "intermediate": ("16 alternating knee drives", "16 izmeničnih pritegov kolen"),
        "advanced": ("20 alternating knee drives", "20 izmeničnih pritegov kolen"),
    },
    "shuttle_run": {
        "beginner": ("2 controlled shuttles", "2 nadzorovana teka s spremembo smeri"),
        "intermediate": ("3 controlled shuttles", "3 nadzorovani teki s spremembo smeri"),
        "advanced": ("4 controlled shuttles", "4 nadzorovani teki s spremembo smeri"),
    },
    "squat_jump": {
        "beginner": ("3 quality jumps", "3 kakovostni skoki"),
        "intermediate": ("4 quality jumps", "4 kakovostni skoki"),
        "advanced": ("5 quality jumps", "5 kakovostnih skokov"),
    },
    "jumping_jacks": {
        "beginner": ("10", "10"), "intermediate": ("12", "12"), "advanced": ("15", "15"),
    },
    "burpee": {
        "beginner": ("3", "3"), "intermediate": ("4", "4"), "advanced": ("5", "5"),
    },
    "box_jump": {
        "beginner": ("3 quality jumps", "3 kakovostni skoki"),
        "intermediate": ("4 quality jumps", "4 kakovostni skoki"),
        "advanced": ("5 quality jumps", "5 kakovostnih skokov"),
    },
    "jump_rope": {
        "beginner": ("20 single-unders", "20 osnovnih preskokov"),
        "intermediate": ("30 single-unders", "30 osnovnih preskokov"),
        "advanced": ("40 single-unders", "40 osnovnih preskokov"),
    },
    "sled_push": {
        "beginner": ("10 m", "10 m"), "intermediate": ("15 m", "15 m"), "advanced": ("20 m", "20 m"),
    },
    "kettlebell_swing": {
        "beginner": ("6", "6"), "intermediate": ("8", "8"), "advanced": ("10", "10"),
    },
    "barbell_thruster": {
        "beginner": ("4", "4"), "intermediate": ("5", "5"), "advanced": ("6", "6"),
    },
}


def _amrap_time_cap_seconds(level: str, session_minutes: int) -> int:
    """Short time caps preserve movement quality and fit the available session."""
    duration_band = "short" if session_minutes <= 30 else ("medium" if session_minutes <= 45 else "long")
    caps = {
        "beginner": {"short": 240, "medium": 300, "long": 360},
        "intermediate": {"short": 300, "medium": 360, "long": 480},
        "advanced": {"short": 360, "medium": 480, "long": 600},
    }
    return caps[level][duration_band]


def _amrap_target(exercise_id: str, level: str) -> tuple[str, str]:
    """Return canonical English and reviewed-working Slovenian per-round doses."""
    target = AMRAP_DOSES.get(exercise_id, {}).get(level)
    if target is None:
        raise ProgramValidationError(
            f"Vaja {exercise_id} nima določene kakovostne AMRAP doze; izberi EMOM."
        )
    return target


def _estimated_minutes(exercises: list[dict], warm_up_minutes: int = 7) -> int:
    # Approximation includes flexible 5–10 min warm-up, execution, rests and transitions.
    total_seconds = warm_up_minutes * 60
    amrap_items = [
        item for item in exercises
        if item["prescription"].get("conditioning_format") == "AMRAP"
    ]
    if amrap_items:
        caps = {
            item["prescription"].get("amrap_time_cap_seconds")
            for item in amrap_items
        }
        caps.discard(None)
        if len(caps) != 1:
            raise ProgramValidationError("Vsi gibi v istem AMRAP bloku morajo uporabljati isti časovni limit.")
        total_seconds += next(iter(caps)) + 45
    for item in exercises:
        prescription = item["prescription"]
        if prescription.get("conditioning_format") == "AMRAP":
            # The shared time cap is counted once above, not once per exercise.
            continue
        sets = prescription["sets"]
        sides = 2 if prescription.get("rep_unit") == "per_side" else 1
        if prescription.get("work_seconds") is not None:
            execution = prescription["work_seconds"] * sets * sides
        else:
            rep_bounds = [int(value) for value in prescription["reps"].split("–")]
            reps = round(sum(rep_bounds) / len(rep_bounds))
            execution = reps * prescription.get("tempo_seconds_per_rep", 4) * sets * sides
        rests = max(0, sets - 1) * prescription["rest_seconds"]
        total_seconds += execution + rests + 45
    return round(total_seconds / 60)


def _display_exercise_reference(value: str, names: dict[str, str]) -> str:
    """Translate catalogue IDs used in regressions/alternatives to user-facing names."""
    return names.get(value, value)



# Methodology v2.1: indicative weekly working-set references.
# These are coaching reference bands, not minimum quotas or automatic targets.
_VOLUME_REFERENCE_BANDS = {
    "beginner": {
        "quadriceps": (4, 6), "hamstrings": (4, 6), "glutes": (4, 6),
        "chest": (4, 6), "back": (4, 6), "shoulders": (2, 4),
        "trunk": (2, 4), "calves": (2, 4),
    },
    "recreational": {
        "quadriceps": (8, 12), "hamstrings": (6, 10), "glutes": (6, 10),
        "chest": (8, 12), "back": (8, 12), "shoulders": (4, 8),
        "trunk": (4, 8), "calves": (4, 8),
    },
}
_VOLUME_MUSCLE_GROUPS = {
    "quadriceps": {"quadriceps", "rectus_femoris"},
    "hamstrings": {"hamstrings"},
    "glutes": {"gluteus_maximus", "gluteus_medius", "gluteus_minimus"},
    "chest": {"pectoralis_major", "pectorals"},
    "back": {"latissimus_dorsi", "rhomboids", "trapezius", "erector_spinae", "spinal_erectors"},
    "shoulders": {"deltoids", "anterior_deltoid", "anterior_deltoids", "lateral_deltoid", "posterior_shoulder", "rear_deltoids", "supraspinatus"},
    "trunk": {"abdominals", "rectus_abdominis", "obliques", "quadratus_lumborum", "trunk"},
    "calves": {"calves", "gastrocnemius", "soleus"},
}


def _build_methodology_volume_reference(estimated_exposure: dict, experience: str) -> dict:
    """Compare estimated direct + weighted indirect exposure with v2.1 reference bands."""
    reference_level = (
        "beginner" if experience == "beginner"
        else "recreational" if experience == "intermediate"
        else "individualized"
    )
    groups = {}
    for group, muscle_ids in _VOLUME_MUSCLE_GROUPS.items():
        estimated = round(sum(
            value for muscle, value in estimated_exposure.items() if muscle in muscle_ids
        ), 1)
        band = _VOLUME_REFERENCE_BANDS.get(reference_level, {}).get(group)
        if band is None:
            status = "individualized_review"
            lower = upper = None
        else:
            lower, upper = band
            status = "below_reference" if estimated < lower else "above_reference" if estimated > upper else "within_reference"
        groups[group] = {
            "estimated_work_set_exposure": estimated,
            "reference_min": lower,
            "reference_max": upper,
            "status": status,
            "is_hard_quota": False,
        }
    return {
        "reference_version": "ATENA_MASTER_METHODOLOGY_V2_1",
        "reference_level": reference_level,
        "groups": groups,
        "interpretation": (
            "Razponi so orientacijski. Upoštevaj posredne učinke večsklepnih vaj, cilj, "
            "izkušenost, kakovost izvedbe, regeneracijo in odziv posameznika. Odstopanje "
            "je razlog za razlago in pregled, ne samodejno dodajanje ali odvzemanje serij."
        ),
    }


def _build_warm_up(minutes: int, selected: list[dict], language: str) -> dict:
    """Return a structured three-phase warm-up; preparation sets never count as work sets."""
    if minutes <= 5:
        phase_minutes = (2, 2, 1)
    elif minutes <= 7:
        phase_minutes = (2, 3, 2)
    else:
        phase_minutes = (3, 4, 3)
    is_sl = language == "sl"
    main_items = [
        item for item in selected
        if item.get("training_role") == "main"
        and item.get("program_component") not in {"metcon", "aerobic_intervals", "aerobic_base"}
    ][:2]
    specific = [{
        "exercise_id": item["exercise_id"],
        "name": item.get("name_sl") if is_sl else item.get("name_en"),
        "preparation_sets": 1 if minutes <= 5 else 1,
        "load": "zelo lahko / brez dodatne obremenitve" if is_sl else "very light / no added load",
        "instruction": (
            "Izvedi 1 lažjo pripravljalno serijo; uporabi lažjo različico ali manjše breme, "
            "ohrani nadzor in končaj daleč od utrujenosti."
            if is_sl else
            "Perform one easy preparation set using an easier variation or lighter load; "
            "keep control and stop well before fatigue."
        ),
        "counts_as_work_sets": False,
    } for item in main_items]
    phases = [
        {
            "id": "general",
            "minutes": phase_minutes[0],
            "title": "Splošno ogrevanje" if is_sl else "General warm-up",
            "instruction": (
                "2 min lahkotnega gibanja; postopno zvišaj temperaturo."
                if is_sl else "Easy continuous movement to gradually raise temperature; do not become breathless."
            ),
        },
        {
            "id": "dynamic_mobility_activation",
            "minutes": phase_minutes[1],
            "title": "Dinamična mobilnost in aktivacija" if is_sl else "Dynamic mobility and activation",
            "instruction": (
                "2 min dinamične mobilnosti in aktivacije za današnje vaje; gibaj se v udobni amplitudi."
                if is_sl else
                "Choose 2–3 dynamic movements for the joints and muscles used most in the session. "
                "Stay within a comfortable range; avoid prolonged passive stretching."
            ),
        },
        {
            "id": "specific_preparation",
            "minutes": phase_minutes[2],
            "title": "Specifična priprava" if is_sl else "Specific preparation",
            "instruction": (
                "Pripravi največ 1–2 nova vzorca; pred prvo vajo izvedi 1 lažjo pripravljalno serijo."
                if is_sl else
                "Prepare no more than 1–2 new patterns. Use an easier variation and a gradual "
                "ramp-up set before the main exercise; learning and preparation sets are not work volume."
            ),
            "exercises": specific,
        },
    ]
    return {
        "duration_minutes": minutes,
        "phases": phases,
        "maximum_new_patterns": 2,
        "learning_and_preparation_sets_count_as_work_sets": False,
    }


def _build_functional_skill_audit(sessions: list[dict]) -> dict:
    """Report functional skill exposure without treating warm-up drills or MetCon as power work."""
    skill_sessions = {"balance": set(), "coordination": set()}
    for session in sessions:
        session_number = session.get("session")
        mobility_exercises = (session.get("mobility_block") or {}).get("exercises", [])
        for item in mobility_exercises:
            pattern = item.get("pattern")
            if pattern in skill_sessions:
                skill_sessions[pattern].add(session_number)

    standalone_power_sessions = set()
    metcon_power_ids = set()
    unverified_power_ids = set()
    for session in sessions:
        session_number = session.get("session")
        for item in session.get("exercises", []):
            if item.get("training_role") != "power":
                continue
            if item.get("program_component") == "metcon":
                metcon_power_ids.add(item.get("exercise_id", "unknown"))
                continue
            readiness = item.get("power_readiness")
            explicitly_ready = (
                isinstance(readiness, dict)
                and readiness.get("status") == "ready"
                and readiness.get("source") == "separate_power_and_landing_assessment"
            )
            if item.get("program_component") == "power" and explicitly_ready:
                standalone_power_sessions.add(session_number)
            else:
                unverified_power_ids.add(item.get("exercise_id", "unknown"))
    standalone_power_sessions = sorted(standalone_power_sessions)
    metcon_power_ids = sorted(metcon_power_ids)
    unverified_power_ids = sorted(unverified_power_ids)

    warnings_sl = []
    warnings_en = []
    for pattern, label_sl, label_en in (
        ("balance", "ravnotežje", "balance"),
        ("coordination", "koordinacijo", "coordination"),
    ):
        if not skill_sessions[pattern]:
            warnings_sl.append(
                f"V programu ni vključene potrjene vaje za {label_sl}; ATENA tega ne nadomesti z ugibanjem."
            )
            warnings_en.append(
                f"No reviewed {label_en} exercise is included; ATENA does not invent a substitute."
            )
    if not standalone_power_sessions:
        warnings_sl.append(
            "Eksplozivna moč ni vključena: ločena ocena pripravljenosti za hitro izvedbo in pristanek še ni vzpostavljena. "
            "Šest osnovnih gibalnih vzorcev ali MetCon sama po sebi tega ne potrdita."
        )
        warnings_en.append(
            "Explosive power is not prescribed because a separate readiness assessment for rapid force production "
            "and landing control is not yet available. The six foundational patterns or MetCon alone do not establish it."
        )
    if metcon_power_ids:
        warnings_sl.append(
            "V kondicijskem sklopu so zaznane vaje z vlogo eksplozivne moči: "
            + ", ".join(metcon_power_ids)
            + ". Te ne štejejo kot samostojen razvoj moči."
        )
        warnings_en.append(
            "Power-role exercises appear in the conditioning block: "
            + ", ".join(metcon_power_ids)
            + ". They do not count as standalone power development."
        )

    if unverified_power_ids:
        warnings_sl.append(
            "V programu so izbrane vaje z vlogo eksplozivne moči brez ločene potrditve pripravljenosti: "
            + ", ".join(unverified_power_ids)
            + ". Te vaje se ne štejejo kot potrjeno eksplozivno delo."
        )
        warnings_en.append(
            "Power-role exercises appear without a separate readiness confirmation: "
            + ", ".join(unverified_power_ids)
            + ". They are not counted as approved explosive-power work."
        )

    balance_sessions = sorted(skill_sessions["balance"])
    coordination_sessions = sorted(skill_sessions["coordination"])
    complete = bool(
        balance_sessions and coordination_sessions and standalone_power_sessions
        and not metcon_power_ids and not unverified_power_ids
    )
    return {
        "status": "complete" if complete else "limited",
        "balance": {
            "status": "included" if balance_sessions else "not_included",
            "sessions": balance_sessions,
        },
        "coordination": {
            "status": "included" if coordination_sessions else "not_included",
            "sessions": coordination_sessions,
        },
        "explosive_power": {
            "status": "included" if standalone_power_sessions else "not_prescribed",
            "sessions": standalone_power_sessions,
            "reason": (
                None if standalone_power_sessions else
                "separate_power_and_landing_readiness_assessment_not_available"
            ),
        },
        "metcon_power_exercise_ids": metcon_power_ids,
        "unverified_power_exercise_ids": unverified_power_ids,
        "power_is_separate_from_metcon": not metcon_power_ids,
        "complete": complete,
        "warnings_sl": warnings_sl,
        "warnings_en": warnings_en,
    }


def _build_program_quality_gate(
    profile: dict, sessions: list[dict], exercises: list[dict],
    weekly_volume_audit: dict, missing_patterns: set, practice_only_patterns: set,
    movement_adaptation_events: list, planning_goal: str, language: str,
    functional_skill_audit: dict | None = None,
) -> dict:
    """Eight-point, fail-closed final check before a generated programme is returned."""
    checks = []

    def add(check_id, title, passed, *, warning=None, details=None):
        checks.append({
            "id": check_id,
            "title": title,
            "status": "pass" if passed and not warning else "warning" if passed else "blocked",
            "blocking": not passed,
            "details": details or [],
            **({"warning": warning} if warning else {}),
        })

    # 1. User goal, frequency, equipment and duration fit.
    profile_ok = (
        len(sessions) == profile.get("sessions_per_week")
        and all(
            session.get("available_minutes") == profile.get("session_minutes")
            and session.get("estimated_minutes", profile.get("session_minutes") + 1) <= profile.get("session_minutes")
            for session in sessions
        )
        and bool(exercises)
    )
    add("profile_fit", "Cilj, oprema, pogostost in trajanje", profile_ok,
        details=["Število treningov in ocenjeni čas sta preverjena glede na profil."])

    # 2. Movement suitability and reviewed, language-appropriate exercise guidance.
    locale_key = "sl" if language == "sl" else "en"
    unsuitable = []
    for item in exercises:
        guidance_status = (item.get("guidance_review") or {}).get(locale_key, {}).get("status")
        review_status = item.get(f"review_status_{locale_key}") or item.get("review_status")
        if (
            review_status not in {"reviewed", "approved"}
            or item.get("technique_review_status") not in {"reviewed", "approved"}
            or item.get("safety_review_status") not in {"reviewed", "approved"}
            or guidance_status not in {"reviewed", "approved"}
            or not item.get(f"execution_instructions_{locale_key}")
            or not item.get(f"range_of_motion_{locale_key}")
        ):
            unsuitable.append(item.get("exercise_id", "unknown"))
    functional_skill_warnings = (
        (functional_skill_audit or {}).get("warnings_sl" if locale_key == "sl" else "warnings_en", [])
        if planning_goal == "functional" else []
    )
    movement_suitability_warning = " ".join(functional_skill_warnings) or None
    movement_suitability_details = (
        ["Vse izbrane vaje imajo pregledana navodila, amplitudo in varnostne podatke."]
        if not unsuitable else ["Neustrezni zapisi: " + ", ".join(unsuitable)]
    )
    add(
        "movement_suitability",
        "Primernost gibov in pregledana navodila",
        not unsuitable,
        warning=movement_suitability_warning,
        details=movement_suitability_details,
    )

    # 3. Movement-pattern coverage. Missing patterns are allowed only as explicit limitations.
    known_patterns = set(PATTERN_LABELS)
    unknown_patterns = sorted({
        item.get("pattern") for item in exercises
        if isinstance(item.get("pattern"), str) and item.get("pattern") not in known_patterns
    })
    empty_sessions = [
        session for session in sessions
        if not (
            session.get("working_patterns")
            or session.get("learning_tasks")
            or session.get("mobility_block")
            or session.get("conditioning_block")
        )
    ]
    documented_omissions = bool(missing_patterns or practice_only_patterns or movement_adaptation_events)
    underfilled_resistance_sessions = []
    if planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "functional", "fat_loss"}:
        for session in sessions:
            work_patterns = {
                item.get("pattern")
                for item in session.get("exercises", [])
                if item.get("program_component") == "resistance"
                and item.get("training_role") == "main"
            }
            # Conditioning-only or movement-learning sessions are not treated as
            # resistance workouts and therefore do not trigger this warning.
            if len(work_patterns) == 1:
                underfilled_resistance_sessions.append(
                    f"trening {session.get('session')}: "
                    + ", ".join(sorted(PATTERN_LABELS.get(pattern, pattern) for pattern in work_patterns))
                )
    session_coverage_ok = bool(sessions) and all(
        set(session.get("working_patterns", [])).issubset(set(session.get("covered_patterns", [])))
        and (
            session not in empty_sessions
            or session.get("session_focus") == "movement_learning"
            or documented_omissions
        )
        for session in sessions
    )
    coverage_ok = session_coverage_ok and not unknown_patterns
    coverage_warnings = []
    if missing_patterns or practice_only_patterns or empty_sessions:
        coverage_warnings.append(
            "Nekateri vzorci ali vadbeni sklopi so izpuščeni oziroma ostajajo v učenju; razlogi so navedeni v prilagoditvah."
        )
    if underfilled_resistance_sessions:
        coverage_warnings.append(
            "Vsaj ena vadba vsebuje samo en glavni delovni vzorec. To je omejena vadba, ne polnovreden trening moči; "
            "pred izvedbo dokončaj učenje dodatnega vzorca ali preveri varno razpoložljivo opremo. "
            + "; ".join(underfilled_resistance_sessions)
        )
    coverage_warning = " ".join(coverage_warnings) or None
    add("pattern_coverage", "Pokritost gibalnih vzorcev", coverage_ok,
        warning=coverage_warning,
        details=(
            ["Izbrani vzorci so usklajeni s povzetkom vadbe; morebitne prazne vadbe imajo izrecno navedeno učno ali prilagoditveno omejitev."]
            if coverage_ok else (
                ["Vadba za moč/mišično maso nima uravnoteženih delovnih vzorcev (potrebna sta vsaj en spodnji in en zgornji vzorec): "
                 + "; ".join(underfilled_resistance_sessions)]
                if underfilled_resistance_sessions else [
                    "Neznani vzorci: " + ", ".join(unknown_patterns)
                    if unknown_patterns else "Vsaj ena vadba nima delovnih vzorcev, učnih nalog ali ločenega kondicijskega/mobilnostnega bloka in nima pojasnjene omejitve."
                ]
            )
        ))

    # Short beginner strength sessions must be real, balanced resistance sessions.
    # A two-exercise / 10–15 minute output is not presented as a completed 30-minute plan.
    short_beginner_strength = (
        profile.get("experience") == "beginner"
        and profile.get("session_minutes", 0) <= 30
        and profile.get("goal") == "strength_hypertrophy"
    )
    if short_beginner_strength:
        short_session_issues = []
        available = set(profile.get("equipment", []))
        # A suspension trainer/rings or an anchored band provides a horizontal
        # row independent of hinge readiness. A barbell or dumbbell row is only
        # available after its own hinge-readiness checks and is counted below
        # when it is actually selected as main work.
        pull_setup_available = bool(
            {"suspension_trainer", "gymnastic_rings"} & available
            or {"resistance_band", "anchor_point"}.issubset(available)
        )
        for session in sessions:
            main_items = [
                item for item in session.get("exercises", [])
                if item.get("program_component") == "resistance"
                and item.get("training_role") == "main"
            ]
            work_patterns = {item.get("pattern") for item in main_items}
            work_sets = sum((item.get("prescription") or {}).get("sets", 0) for item in main_items)
            safe_pull = "horizontal_pull" in work_patterns
            problems = []
            pull_required = pull_setup_available or safe_pull
            minimum_patterns = 3 if pull_required else 2
            minimum_sets = 5 if pull_required else 4
            if pull_setup_available and not safe_pull:
                problems.append(
                    "oprema omogoča horizontalni priteg, vendar v glavnem delu ni vključena potrjena vaja za priteg"
                )
            minimum_estimated_minutes = max(15, profile.get("session_minutes", 30) - 12)
            if session.get("estimated_minutes", 0) < minimum_estimated_minutes:
                problems.append(
                    f"vadba je ocenjena na {session.get('estimated_minutes', 0)} min; za izbranih "
                    f"{profile.get('session_minutes')} min mora smiselno uporabiti najmanj {minimum_estimated_minutes} min"
                )
            if len(work_patterns) < minimum_patterns or work_sets < minimum_sets:
                problems.append(
                    f"premalo glavnega dela ({len(work_patterns)} vzorci, {work_sets} serij; cilj najmanj {minimum_patterns} vzorcev in {minimum_sets} serij)"
                )
            if problems:
                short_session_issues.append(
                    f"vadba {session.get('session')}: " + "; ".join(problems)
                )
        add(
            "short_session_workload",
            "Polnovrednost 30-minutne vadbe za začetnika",
            not short_session_issues,
            details=(
                ["Vsaka kratka vadba vsebuje najmanj tri glavne gibalne vzorce in pet delovnih serij; varna možnost pritega je vključena, kadar je potrjena."]
                if not short_session_issues else short_session_issues
            ),
        )

    # 4. Volume and intensity. v2.1 bands inform the review but are not rigid quotas.
    invalid_doses = []
    for item in exercises:
        dose = item.get("prescription") or {}
        exercise_id = item.get("exercise_id", "unknown")
        if not isinstance(dose.get("sets"), int) or isinstance(dose.get("sets"), bool) or dose.get("sets", 0) < 1:
            invalid_doses.append(f"{exercise_id} (serije)")
        if (
            item.get("training_role") == "main"
            and item.get("program_component") not in {"metcon", "aerobic_intervals", "aerobic_base"}
            and item.get("pattern") in STRENGTH_RESISTANCE_PATTERNS
            and not (isinstance(dose.get("rir"), int) and 1 <= dose["rir"] <= 10)
        ):
            invalid_doses.append(f"{exercise_id} (RIR={dose.get('rir')!r})")
    has_metcon = any(item.get("program_component") == "metcon" for item in exercises)
    has_resistance_main = any(
        item.get("training_role") == "main"
        and item.get("program_component") not in {"metcon", "aerobic_intervals", "aerobic_base"}
        and item.get("pattern") in STRENGTH_RESISTANCE_PATTERNS
        for item in exercises
    )
    if planning_goal in {"functional", "fat_loss"} and has_metcon and not has_resistance_main:
        invalid_doses.append("MetCon brez obveznega odporovnega sklopa")
    volume_ok = bool(weekly_volume_audit.get("per_session")) and not invalid_doses
    volume_reference = weekly_volume_audit.get("methodology_v2_1_reference", {}).get("groups", {})
    outside_reference = [
        group for group, item in volume_reference.items()
        if item.get("status") in {"below_reference", "above_reference"}
    ]
    volume_warning = (
        "Orientacijski razponi v2.1 odstopajo pri skupinah: " + ", ".join(outside_reference)
        + ". To ni avtomatičen razlog za dodajanje ali odvzemanje serij."
        if outside_reference else None
    )
    add("volume_intensity", "Delovni volumen in intenzivnost", volume_ok,
        warning=volume_warning,
        details=(
            ["RIR je določen za glavne odporovne vaje; orientacijski razponi v2.1 so opozorilni, ne toge kvote."]
            if not invalid_doses else ["Neveljaven odmerek: " + ", ".join(sorted(set(invalid_doses)))]
        ))

    # 5. Recovery audit must reconcile with the weekly plan and preserve
    # the severity of the overlap calculated for each adjacent session pair.
    recovery_transitions = weekly_volume_audit.get("between_session_recovery", [])
    valid_overlap_levels = {"low", "moderate", "high"}
    recovery_ok = (
        len(weekly_volume_audit.get("per_session", [])) == len(sessions)
        and len(recovery_transitions) == max(0, len(sessions) - 1)
        and all(
            isinstance(item, dict) and item.get("overlap_level") in valid_overlap_levels
            for item in recovery_transitions
        )
    )
    recovery_levels = {
        item.get("overlap_level")
        for item in recovery_transitions
        if isinstance(item, dict)
    }
    recovery_warning = None
    recovery_details = [
        "Prekrivanje mišic in visoko utrujajočih vzorcev je preverjeno. Dejanski koledarski razmik ni znan in se ne ugiba."
    ]
    if recovery_ok and "high" in recovery_levels:
        recovery_warning = (
            "Zaznano je veliko prekrivanje med zaporednimi treningi. Pred izvedbo preveri razporeditev; "
            "po potrebi vstavi dan počitka ali zmanjša volumen oziroma intenzivnost."
        )
        recovery_details.append(
            "Vsaj en par zaporednih treningov ima veliko prekrivanje primarnih mišičnih skupin ali visoko utrujajočih vzorcev."
        )
    elif recovery_ok and "moderate" in recovery_levels:
        recovery_warning = (
            "Zaznano je zmerno prekrivanje med zaporednimi treningi. Spremljaj počutje in kakovost izvedbe; "
            "po potrebi prilagodi obremenitev ali razmik."
        )
        recovery_details.append(
            "Vsaj en par zaporednih treningov ima zmerno prekrivanje mišičnih skupin, vzorcev ali kondicijske obremenitve."
        )
    add(
        "recovery",
        "Regeneracija med treningi",
        recovery_ok,
        warning=recovery_warning,
        details=(
            recovery_details
            if recovery_ok else
            ["Manjka veljaven zapis regeneracije ali stopnja prekrivanja ni prepoznana."]
        ),
    )

    # 6. Only approved demo URLs are exposed. Missing demos are disclosed, not fabricated.
    invalid_demos = []
    missing_demos = []
    for item in exercises:
        demos = item.get("demonstrations") or []
        if not demos:
            missing_demos.append(item.get("exercise_id", "unknown"))
        for demo in demos:
            if not (
                isinstance(demo.get("source_url"), str) and demo["source_url"].startswith("https://")
                and isinstance(demo.get("embed_url"), str) and demo["embed_url"].startswith("https://")
            ):
                invalid_demos.append(item.get("exercise_id", "unknown"))
    demos_ok = not invalid_demos
    add("demonstrations", "Demonstracije", demos_ok,
        warning=("Za nekatere vaje demonstracija še ni na voljo; aplikacija je ne sme prikazati kot potrjeno: "
                 + ", ".join(sorted(set(missing_demos))) if missing_demos else None),
        details=(["Vse prikazane demonstracije imajo potrjene HTTPS povezave."]
                 if not invalid_demos else ["Neveljavne demonstracije: " + ", ".join(sorted(set(invalid_demos)))]))

    # 7. Each selected exercise must explain how to regress and progress safely.
    missing_scaling = [
        item.get("exercise_id", "unknown") for item in exercises
        if not (item.get("coaching_logic") or {}).get("regress_when")
        or not (item.get("coaching_logic") or {}).get("progress_when")
    ]
    scaling_ok = not missing_scaling
    add("regression_progression", "Regresije in progresije", scaling_ok,
        details=(["Vsaka vaja vsebuje merila za zmanjšanje in stopnjevanje."]
                 if scaling_ok else ["Manjkajo merila: " + ", ".join(missing_scaling)]))

    # 8. No duplicate exercises within one session or contradictory prescription.
    duplicate_ids = []
    for session in sessions:
        ids = [item.get("exercise_id") for item in session.get("exercises", [])]
        repeated = sorted({value for value in ids if value and ids.count(value) > 1})
        if repeated:
            duplicate_ids.append(f"trening {session.get('session')}: " + ", ".join(repeated))
    missing_tempo = [
        item.get("exercise_id", "unknown") for item in exercises
        if not item.get("prescription", {}).get("tempo_description")
    ]
    duplicate_ids.extend("manjka tempo: " + value for value in missing_tempo)
    duplication_ok = not duplicate_ids
    add("duplication_conflicts", "Podvajanje in nasprotujoča navodila", duplication_ok,
        details=(["V posameznem treningu ni podvojenih vaj ali manjkajočih navodil za tempo."]
                 if duplication_ok else ["Potrebna revizija: " + ", ".join(duplicate_ids)]))

    blocked = [item["id"] for item in checks if item["blocking"]]
    warnings = [item["id"] for item in checks if item["status"] == "warning"]
    issue_checks = [item for item in checks if item["status"] in {"warning", "blocked"}]
    english_titles = {
        "profile_fit": "Goal, equipment, frequency and duration",
        "movement_suitability": "Movement suitability and reviewed guidance",
        "pattern_coverage": "Movement-pattern coverage",
        "volume_intensity": "Working volume and intensity",
        "recovery": "Recovery between sessions",
        "demonstrations": "Demonstrations",
        "regression_progression": "Regressions and progressions",
        "duplication_conflicts": "Duplication and conflicting instructions",
    }
    complete = not blocked and not warnings
    if blocked:
        summary_sl = "Program ni prestal vseh obveznih preverjanj in ni potrjen kot dokončan."
        summary_en = "The programme did not pass all required checks and is not approved as complete."
    elif warnings:
        summary_sl = "Program vsebuje omejitve ali opozorila, ki jih preglej pred izvedbo."
        summary_en = "The programme includes limitations or warnings to review before use."
    else:
        summary_sl = "Program je prestal vsa preverjanja kakovosti."
        summary_en = "The programme passed all quality checks."
    return {
        "version": "ATENA_PROGRAM_QUALITY_GATE_V2_1",
        "status": "blocked" if blocked else "pass_with_warnings" if warnings else "pass",
        "complete": complete,
        "can_display": not blocked,
        "summary_sl": summary_sl,
        "summary_en": summary_en,
        "issues_sl": [item.get("warning") or item["title"] for item in issue_checks],
        "issues_en": [english_titles.get(item["id"], item["id"].replace("_", " ").title()) for item in issue_checks],
        "checks": checks,
        "blocking_checks": blocked,
        "warnings": warnings,
        "warning_only_volume_references": True,
    }


def generate_program(
    profile: object,
    feedback: object = None,
    movement_assessment: object = None,
    movement_decisions: object = None,
    camera_coordination_observed: bool = False,
    language: str = "en",
) -> dict:
    """Generate a repeatable catalogue plan, conservatively adapting to the last session."""
    if not isinstance(camera_coordination_observed, bool):
        raise ProgramValidationError("camera_coordination_observed mora biti true ali false.")
    language = normalize_language(language)
    if language is None:
        raise ProgramValidationError("Jezik programa mora biti 'en' ali 'sl'.")
    p = validate_profile(profile)
    reference_catalogue = get_exercises(
        include_accessories=True, include_learning=True, include_internal=True, language=language
    )
    if not reference_catalogue:
        raise ProgramSafetyBlock(
            f"No exercises have reviewed technique and safety guidance in the selected language ({language})."
        )
    planning_goal = p["goal"]
    if p["goal"] == "strength_hypertrophy" and p["experience"] == "advanced":
        if p["training_emphasis"] in {"strength", "hypertrophy"}:
            planning_goal = p["training_emphasis"]
    response = _validate_feedback(feedback)
    movement_summary = None
    movement_status_by_pattern: dict[str, str] = {}
    movement_tasks_by_pattern: dict[str, list[str]] = {}
    movement_adaptation_events = []
    if movement_assessment is not None:
        try:
            movement_summary = assess_movement_competence(movement_assessment)
        except MovementAssessmentError as exc:
            raise ProgramValidationError(str(exc)) from exc
        status_priority = {"comfortable": 0, "not_assessed": 0, "uncertain": 1, "needs_support": 2, "symptoms_reported": 3}
        for task, status in movement_assessment.items():
            for pattern in TASK_PATTERNS[task]:
                current = movement_status_by_pattern.get(pattern)
                if current is None or status_priority[status] > status_priority[current]:
                    movement_status_by_pattern[pattern] = status
                movement_tasks_by_pattern.setdefault(pattern, []).append(task)

    # Structured six-pattern decisions are a separate, versioned input from
    # legacy self-report. Do not combine two sources that could conflict.
    movement_decisions_by_pattern: dict[str, dict] = {}
    if movement_decisions is not None:
        if movement_assessment is not None:
            raise ProgramValidationError(
                "Strukturirane ocene šestih vzorcev ne kombiniraj s staro samooceno v istem zahtevku."
            )
        if not isinstance(movement_decisions, dict) or not movement_decisions:
            raise ProgramValidationError("movement_decisions mora biti neprazen JSON objekt.")
        unknown_patterns = sorted(set(movement_decisions) - set(PATTERN_DEFINITIONS))
        if unknown_patterns:
            raise ProgramValidationError("Neznani gibalni vzorci: " + ", ".join(unknown_patterns))
        for pattern, record in movement_decisions.items():
            if not isinstance(record, dict):
                raise ProgramValidationError(f"Ocena za {pattern} mora biti JSON objekt.")
            if record.get("movement_pattern") != pattern:
                raise ProgramValidationError(f"movement_pattern se ne ujema s ključem {pattern}.")
            decision = record.get("decision")
            if decision not in VALID_DECISIONS:
                raise ProgramValidationError(f"Neveljavna odločitev za {pattern}.")
            method_id = record.get("selected_learning_method")
            # Compatibility bridge for the current Pages mapper. The canonical
            # registry ID is light_overhead_press; retire this alias once the
            # frontend and its proxy allow-list send that canonical ID.
            if pattern == "vertical_push" and method_id == "light_implement_press":
                method_id = "light_overhead_press"
            method_options = PATTERN_DEFINITIONS[pattern]["learning_methods"]
            method = next((item for item in method_options if item["id"] == method_id), None)
            if method_id is not None and method is None:
                raise ProgramValidationError(f"Učna metoda {method_id} ne pripada vzorcu {pattern}.")
            # A very light bent-over row is the direct learning check.
            # Do not require the separate hinge pattern to be READY in advance:
            # trunk-angle stability is assessed inside the row module.
            if pattern in p["excluded_patterns"]:
                raise ProgramValidationError(f"Gibalni vzorec {pattern} je izrecno izključen iz profila.")
            available_options = [
                item for item in get_exercise_options(
                    pattern, equipment=p["equipment"], experience=p["experience"], goal=None
                )
                if item["id"] not in p["excluded_exercise_ids"]
                and has_reviewed_guidance(item, language)
            ]
            available_ids = {item["id"] for item in available_options}
            selected_id = record.get("selected_exercise_id")
            method_exercise_id = method.get("exercise_id") if method else None
            # An explicit user-selected exercise must be compatible. A method's
            # default catalogue example is only a preference: if it does not fit
            # this profile's equipment or experience, choose a compatible starter
            # variation below rather than rejecting the entire programme.
            bilateral_row_selection = (
                pattern == "horizontal_pull"
                and selected_id == "dumbbell_bent_over_row"
                and bool({"dumbbell", "kettlebell"} & set(p["equipment"]))
                and "two_implements" in set(p["equipment"])
            )
            if bilateral_row_selection:
                # A pair of implements is necessary but not sufficient: the
                # hinge must be explicitly assessed READY for every experience
                # level before loaded bent-over rowing enters a work programme.
                hinge_ready = (
                    isinstance(movement_decisions, dict)
                    and movement_decisions.get("hinge", {}).get("decision") == "READY"
                )
                if not hinge_ready:
                    raise ProgramValidationError(
                        "Za predklonjeno obojeročno veslanje mora biti gibalni vzorec predklona najprej potrjen kot READY."
                    )
                selected_catalogue_item = next(
                    (item for item in reference_catalogue if item["id"] == selected_id),
                    None,
                )
                if (
                    selected_catalogue_item is None
                    or selected_catalogue_item.get("catalogue_status") != "active"
                    or selected_catalogue_item.get("training_role") != "main"
                    or selected_catalogue_item.get("loading_mode") != "external_load"
                    or not ({"dumbbell", "kettlebell"} & set(p["equipment"]) & set(selected_catalogue_item.get("equipment_any", [])))
                    or "two_implements" not in set(p["equipment"])
                    or not has_reviewed_guidance(selected_catalogue_item, language)
                ):
                    raise ProgramValidationError(
                        f"Vaja {selected_id} ni potrjena za izbrano opremo, jezik ali glavni obremenjeni sklop."
                    )
            if selected_id and selected_id not in available_ids and not bilateral_row_selection:
                raise ProgramValidationError(
                    f"Vaja {selected_id} za {pattern} ni združljiva z opremo ali izkušnjami v profilu."
                )
            target_id = selected_id or method_exercise_id
            if target_id and target_id not in available_ids and not selected_id:
                target_id = None
            user_report = record.get("user_report", {})
            if not isinstance(user_report, dict):
                raise ProgramValidationError(f"Uporabnikovo poročilo za {pattern} mora biti objekt.")
            report_status = user_report.get("status")
            if target_id == "heel_elevated_squat":
                movement_control = user_report.get("movement_control")
                heel_reason = (
                    movement_control.get("heel_elevation_reason")
                    if isinstance(movement_control, dict) else None
                )
                technical_adaptation = (
                    decision == "REGRESS"
                    and report_status == "needs_support"
                    and heel_reason in {"limited_dorsiflexion", "excessive_forward_lean", "balance_issue"}
                )
                quad_bias_progression = (
                    decision == "READY"
                    and report_status == "movement_controlled"
                    and heel_reason == "quad_bias"
                    and planning_goal in {"strength", "hypertrophy", "strength_hypertrophy"}
                )
                if (
                    not isinstance(movement_control, dict)
                    or movement_control.get("heel_elevation_indicated") is not True
                    or not (technical_adaptation or quad_bias_progression)
                ):
                    raise ProgramValidationError(
                        "Podpora pod petami zahteva jasno določen namen: tehnična prilagoditev "
                        "zaradi omejene dorzalne fleksije, ravnotežja ali prekomernega predklona; "
                        "ali progresija za poudarek kvadricepsov pri cilju moči oziroma mišične mase."
                    )
            omission_reason = None
            if decision == "REGRESS" and report_status == "symptoms_reported" and not target_id:
                raise ProgramValidationError(
                    f"Za simptomatsko regresijo vzorca {pattern} mora biti izbrana točno preizkušena vaja."
                )
            if decision in {"LEARN", "REGRESS"} and not target_id and report_status != "symptoms_reported":
                if method and method.get("equipment_free") is True:
                    # A very light household object (e.g. a small water bottle) is enough
                    # for this learning check; it is not a loaded work-set exercise.
                    pass
                elif not available_options:
                    # Do not invent a no-equipment press or row. Omit only this pattern
                    # and explain the equipment gap rather than pretending a drill is
                    # an effective loaded exercise.
                    decision = "UNASSESSABLE"
                    omission_reason = "no_equipment_compatible_learning_variant"
                else:
                    loading_rank = {"low": 0, "moderate": 1, "high": 2}
                    option_order = {
                        item["id"]: index for index, item in enumerate(available_options)
                    }
                    starter = min(
                        available_options,
                        key=lambda item: (
                            loading_rank.get(item.get("loading_potential", "high"), 2),
                            option_order[item["id"]],
                        ),
                    )
                    target_id = starter["id"]
                    if method is None:
                        method = next(
                            (item for item in method_options if item.get("exercise_id") == target_id),
                            None,
                        )
                        method_id = method["id"] if method else None
            if report_status is not None and report_status not in {
                "comfortable", "needs_support", "uncertain", "symptoms_reported", "not_assessed", "movement_controlled", "learning_completed_by_user"
            }:
                raise ProgramValidationError(f"Neveljaven status uporabnikovega poročila za {pattern}.")
            if report_status in {"uncertain", "not_assessed"} and decision != "UNASSESSABLE":
                raise ProgramValidationError(
                    f"Vzorec {pattern} je označen kot nejasen ali neocenjen, zato ne sme biti označen kot READY."
                )
            if decision == "READY" and report_status != "movement_controlled":
                raise ProgramValidationError(
                    f"Vzorec {pattern} ne more biti READY samo na podlagi udobne samoocene ali manjkajočega poročila; potreben je preverjen seznam motoričnega nadzora."
                )
            if report_status == "comfortable" and decision == "READY":
                raise ProgramValidationError(
                    f"Vzorec {pattern} je samoocenjen kot udoben, vendar še nima potrjenega učenja motoričnega nadzora; uporabi LEARN."
                )
            if report_status == "movement_controlled":
                required_control = {
                    "squat": {"tempo", "balance", "knee_hip_foot_control", "lumbopelvic_control", "tolerated_rom"},
                    "hinge": {"tempo", "hip_hinge_coordination", "spine_control", "balance", "tolerated_rom"},
                    "horizontal_push": {"tempo", "shoulder_elbow_wrist_control", "trunk_control", "stable_support", "tolerated_rom"},
                    "horizontal_pull": {"tempo", "scapular_arm_control", "trunk_control", "stable_base", "tolerated_rom"},
                    "vertical_push": {"tempo", "overhead_control", "trunk_control", "balance", "tolerated_rom"},
                    "lunge": {"tempo", "balance", "pelvis_hip_knee_foot_control", "trunk_control", "tolerated_rom"},
                }[pattern]
                control = user_report.get("movement_control")
                criteria = control.get("criteria") if isinstance(control, dict) else None
                if (
                    decision != "READY"
                    or record.get("training_phase") != "capacity_development"
                    or not isinstance(control, dict)
                    or control.get("confirmed_by_user") is not True
                    or control.get("repeatable") is not True
                    or not isinstance(criteria, dict)
                    or set(criteria) != required_control
                    or any(criteria.get(key) is not True for key in required_control)
                ):
                    raise ProgramValidationError(
                        f"Vzorec {pattern} ne more preiti v razvoj moči brez ponovljive potrditve vseh kriterijev motoričnega nadzora."
                    )
            if report_status == "symptoms_reported":
                allowed_regressions = SYMPTOM_REGRESSION_VARIANTS.get(pattern, ())
                if decision == "REGRESS" and target_id not in allowed_regressions:
                    raise ProgramValidationError(
                        f"Vaja {target_id} ni potrjena simptomatska regresija za vzorec {pattern}."
                    )
                try:
                    validate_symptom_regression_report(
                        user_report, decision, target_id, allowed_regressions
                    )
                except MovementCoachingError as exc:
                    raise ProgramValidationError(str(exc)) from exc
                regression_test = user_report.get("regression_test", {})
                if decision == "REGRESS":
                    support_requirements = {
                        "supported_squat": {
                            "trx": {"suspension_trainer"},
                            "band": {"resistance_band", "anchor_point"},
                            "fixed_bar": {"rack"},
                            "stable_support": {"household_support"},
                        },
                        "band_row": {"band": {"resistance_band", "anchor_point"}},
                        "band_overhead_press": {"band": {"resistance_band", "anchor_point"}},
                        "trx_row": {"trx": {"suspension_trainer"}},
                    }
                    if target_id in support_requirements:
                        support_method = regression_test.get("support_method")
                        method_requirements = support_requirements[target_id]
                        if target_id == "supported_squat":
                            required_support = method_requirements.get(support_method, set())
                        else:
                            required_support = method_requirements.get(support_method, set())
                        if not required_support or not required_support.issubset(set(p["equipment"])):
                            raise ProgramValidationError(
                                "Izbrana opora ni potrjena v uporabnikovi opremi. "
                                "Elastika zahteva namensko sidrišče, TRX pa izrecno potrjeno uporabo."
                            )
                        if support_method == "band" and regression_test.get("anchor_point_confirmed") is not True:
                            raise ProgramValidationError("Elastika nima potrjenega varnega sidrišča.")
                # Only a specifically retested, tolerated regression is eligible
                # for a supported variant; all other symptom reports stay omitted.
                movement_status_by_pattern[pattern] = (
                    "needs_support" if decision == "REGRESS" else "symptoms_reported"
                )
                movement_tasks_by_pattern.setdefault(pattern, []).append(
                    PATTERN_DEFINITIONS[pattern]["task_id"]
                )
            if report_status == "needs_support" and decision == "READY":
                raise ProgramValidationError(
                    f"Vzorec {pattern} potrebuje oporo ali lažjo različico in ne sme biti označen kot READY."
                )
            movement_decisions_by_pattern[pattern] = {
                **record,
                "decision": decision,
                "selected_learning_method": method_id,
                "resolved_exercise_id": target_id,
                "learning_only": bool(method and method.get("learning_only") is True),
                "learning_task_only": bool(
                    (
                        decision == "LEARN"
                        and (
                            method is None
                            or method.get("learning_only") is True
                            or target_id is None
                            or (
                                target_id is not None
                                and (
                                    next((item for item in reference_catalogue if item["id"] == target_id), {}).get("training_role") == "skill"
                                    or (
                                        next((item for item in reference_catalogue if item["id"] == target_id), {}).get("loading_potential") == "low"
                                        and next((item for item in reference_catalogue if item["id"] == target_id), {}).get("loading_mode") == "bodyweight_or_fixed_environment"
                                    )
                                )
                            )
                        )
                    )
                    or (
                        decision == "REGRESS"
                        and (
                            (method and method.get("learning_only") is True and target_id is None)
                            or (
                                target_id is not None
                                and next((item for item in reference_catalogue if item["id"] == target_id), {}).get("training_role") == "skill"
                            )
                        )
                    )
                ),
                "learning_task_visible": bool(
                    (method and method.get("learning_only") is not True)
                    or (
                        method and method.get("learning_only") is True and target_id is None
                    )
                    or (
                        target_id is not None
                        and next((item for item in reference_catalogue if item["id"] == target_id), {}).get("training_role") == "skill"
                    )

                ),
                **({"omission_reason": omission_reason} if omission_reason else {}),
            }
    if movement_decisions is not None:
        for pattern in PATTERN_DEFINITIONS:
            if pattern in movement_decisions_by_pattern:
                continue
            movement_decisions_by_pattern[pattern] = {
                "movement_pattern": pattern,
                "decision": "UNASSESSABLE",
                "selected_learning_method": None,
                "resolved_exercise_id": None,
                "learning_only": False,
                "user_report": {"status": "not_assessed"},
                "confidence": "not_assessed",
                "capture_quality": "not_applicable",
                "observations": {"source": "not_selected_for_current_programme", "status": "not_assessed"},
                "decision_reason": "The user did not select this pattern for the current programme.",
                "omission_reason": "not_selected_for_current_programme",
                "is_diagnosis": False,
            }
    reduce_load = bool(response and (
        response["difficulty"] == "hard" or not response["completed"] or response["recovery"] == "poor"
    ))
    # A single session-level "easy" rating is not sufficient progression evidence.
    # Per-exercise progression is handled by training.exercise_progression using
    # two comparable, set-by-set logged exposures and readiness/recovery gates.
    include_stability = bool(response and response.get("movement_control", "none") != "none")
    goal_sources = {
        "fat_loss": ["strength", "hypertrophy", "general_fitness", "endurance"],
        "strength_hypertrophy": ["strength", "hypertrophy"],
        "functional": ["functional", "general_fitness", "strength", "mobility"],
        "general_fitness": ["general_fitness", "functional", "strength", "endurance"],
        "power": ["power", "strength", "general_fitness"],
        "endurance": ["endurance", "general_fitness"],
        "mobility": ["mobility", "functional", "general_fitness"],
    }.get(planning_goal, [planning_goal])
    catalogue_by_id = {}
    allowed_purposes = set(GOAL_PURPOSES.get(planning_goal, {planning_goal}))
    if include_stability:
        allowed_purposes.add("stability")
    for source_goal in goal_sources:
        for exercise in get_exercises(
            goal=source_goal,
            equipment=p["equipment"],
            include_accessories=p["include_accessories"],
            purposes=allowed_purposes,
            include_internal=True,
            language=language,
        ):
            catalogue_by_id[exercise["id"]] = exercise
    # Stability is an explicit coaching need, not an automatic accessory.
    # When feedback flags it, bring compatible stability-purpose options into
    # the candidate pool even if their legacy goal tags would otherwise omit them.
    if include_stability:
        for exercise in get_exercises(
            equipment=p["equipment"],
            include_accessories=p["include_accessories"],
            purposes={"stability"},
            include_internal=True,
            language=language,
        ):
            catalogue_by_id[exercise["id"]] = exercise
    catalogue = list(catalogue_by_id.values())
    catalogue = [
        item for item in catalogue
        if item["id"] not in p["excluded_exercise_ids"]
        and item["pattern"] not in p["excluded_patterns"]
    ]
    catalogue_names = {item["id"]: item["name"] for item in reference_catalogue}
    reference_by_name = {item["name"]: item for item in reference_catalogue}
    # Camera may add only this low-demand, beginner-level warm-up skill drill.
    # It never changes readiness, symptoms, loading, or main exercise selection.
    camera_coordination_exercise = next(
        (
            item for item in reference_catalogue
            if item["id"] == "controlled_lateral_step"
            and item.get("pattern") == "coordination"
            and item.get("level") == "beginner"
            and item["id"] not in p["excluded_exercise_ids"]
            and "coordination" not in p["excluded_patterns"]
            and set(item.get("equipment", [])).issubset(set(p["equipment"]))
            and (
                not item.get("equipment_any")
                or set(item["equipment_any"]).intersection(set(p["equipment"]))
            )
        ),
        None,
    ) if camera_coordination_observed else None

    def safe_references(
        values: list[str],
        current_id: str,
        current_pattern: str,
        *,
        manual_progression: bool = False,
    ) -> list[str]:
        resolved = []
        compatible_patterns = {current_pattern}
        if current_pattern in {"anti_rotation", "trunk_stability"}:
            compatible_patterns.update({"anti_rotation", "trunk_stability"})
        for value in values:
            reference = next((item for item in reference_catalogue if item["id"] == value), None)
            if reference is None:
                reference = reference_by_name.get(value)
            available = set(p["equipment"]) | {"bodyweight"}
            if reference is None:
                # Curated descriptive variants may not need a separate catalogue record.
                # Keep them only when any explicitly named equipment is available.
                equipment_requirements = [
                    (("kettlebell",), {"kettlebell"}),
                    (("ročk",), {"dumbbell"}),
                    (("elastik",), {"resistance_band"}),
                    (("bradl", "dips"), {"dip_bars"}),
                    (("zgib",), {"pull_up_bar"}),
                    (("zaboj",), {"box"}),
                    (("step-up", "step up"), {"step", "box", "bench"}),
                    (("sani",), {"sled"}),
                    (("kolebn",), {"jump_rope"}),
                    (("vesla",), {"rowing_machine"}),
                    (("enoročno veslanje", "veslanje z eno roko"), {"dumbbell", "kettlebell", "barbell"}),
                    (("skierg",), {"ski_erg"}),
                    (("škrip", "napravi"), {"cable"}),
                    (("trap",), {"trap_bar"}),
                    (("medicink",), {"medicine_ball"}),
                    (("mrtvi dvig z dvignjenega položaja", "mrtvi dvig s premorom", "sprednji počep", "počep zadaj"), {"dumbbell", "kettlebell", "barbell", "trap_bar"}),
                    (("večjo obremenitvijo", "dodatno obremenitvijo", "dodatno obtežitvijo", "lažjim bremenom", "enoročne uteži", "uteži"), {"dumbbell", "kettlebell", "barbell", "weight_plate", "household_load", "backpack"}),
                    (("odrivom nog",), {"dumbbell", "kettlebell", "barbell"}),
                    (("nahrbtnik",), {"household_load", "backpack"}),
                    (("oporo prsnega koša", "povišani podlagi", "višji opori", "opori", "oporo", "stola", "klopi", "stol", "klop"), {"household_support", "chair", "bench", "wall", "step", "box"}),
                    (("lastno težo",), {"suspension_trainer", "gymnastic_rings", "household_support"}),
                    (("drsni upogib",), {"towel", "household_support"}),
                    (("drog",), {"barbell", "pull_up_bar"}),
                ]
                text_value = value.casefold()
                if "veslan" in text_value and "elastik" in text_value and "anchor_point" not in available:
                    continue
                if "drog" in text_value:
                    bar_requirement = {"pull_up_bar"} if "zgib" in text_value else {"barbell"}
                    if not (bar_requirement & available):
                        continue
                if any(
                    any(term in text_value for term in terms) and not (required & available)
                    for terms, required in equipment_requirements
                ):
                    continue
                if value not in resolved:
                    resolved.append(value)
                continue
            if reference.get("training_role") == "skill":
                continue
            if reference["id"] == current_id or reference["pattern"] not in compatible_patterns:
                continue
            if not set(reference["equipment"]).issubset(available):
                continue
            if reference["equipment_any"] and not set(reference["equipment_any"]).intersection(available):
                continue
            if manual_progression:
                source = next((item for item in reference_catalogue if item["id"] == current_id), None)
                allowed_roles = {source.get("training_role")} if source else set()
                if source and source.get("training_role") == "mobility":
                    allowed_roles.add("main")
                if (
                    reference.get("catalogue_status") != "active"
                    or reference.get("training_role") not in allowed_roles
                    or level_rank_for_selection.get(reference.get("level"), 99) > target_level_for_selection
                    or reference.get("review_status_en") not in {"reviewed", "approved"}
                    or reference.get("technique_review_status") not in {"reviewed", "approved"}
                    or reference.get("safety_review_status") not in {"reviewed", "approved"}
                    or reference.get("guidance_review", {}).get("en", {}).get("status") not in {"reviewed", "approved"}
                ):
                    continue
                goal_compatibility = {
                    "strength_hypertrophy": {"strength", "hypertrophy", "general_fitness"},
                    "strength": {"strength", "general_fitness"},
                    "hypertrophy": {"hypertrophy", "general_fitness"},
                    "fat_loss": {"fat_loss", "strength", "hypertrophy", "general_fitness", "functional"},
                    "functional": {"functional", "general_fitness", "strength", "hypertrophy", "mobility"},
                    "mobility": {"mobility", "functional", "general_fitness"},
                    "endurance": {"endurance", "functional", "general_fitness"},
                }
                compatible_goals = goal_compatibility.get(planning_goal, {planning_goal})
                if not compatible_goals.intersection(reference.get("goals", [])):
                    continue
            if reference["name"] not in resolved:
                resolved.append(reference["name"])
        return resolved
    by_pattern: dict[str, list[dict]] = {}
    for exercise in catalogue:
        by_pattern.setdefault(exercise["pattern"], []).append(exercise)
    # Publicly active exercises are preferred. Hidden internal-support variants
    # are considered only when no active option matches the user's equipment and
    # experience level for that pattern.
    level_rank_for_selection = {"beginner": 0, "intermediate": 1, "advanced": 2}
    target_level_for_selection = level_rank_for_selection[p["experience"]]
    selectable_resistance_patterns = {
        "squat", "lunge", "hinge", "hip_extension",
        "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull",
    }
    # A bilateral dumbbell/two-kettlebell bent-over row requires both a
    # confirmed pair of implements and an explicitly READY hinge pattern,
    # regardless of experience level. Never promote a unilateral internal-
    # support row into the main loaded horizontal-pull slot.
    bilateral_row_hinge_ready = (
        bool({"dumbbell", "kettlebell"} & set(p["equipment"]))
        and "two_implements" in set(p["equipment"])
        and movement_decisions_by_pattern.get("hinge", {}).get("decision") == "READY"
    )
    non_main_unilateral_pull_ids = {"one_arm_row", "kettlebell_one_arm_row"}
    for pattern_key in selectable_resistance_patterns:
        options = by_pattern.get(pattern_key, [])
        active_compatible = [
            item for item in options
            if item.get("catalogue_status", "active") == "active"
            and not (
                pattern_key == "horizontal_pull"
                and item.get("id") == "dumbbell_bent_over_row"
                and not bilateral_row_hinge_ready
            )
            and (
                level_rank_for_selection.get(item.get("level"), 0) <= target_level_for_selection
                or (
                    pattern_key == "horizontal_pull"
                    and item.get("id") == "dumbbell_bent_over_row"
                    and bilateral_row_hinge_ready
                )
            )
            and not (
                pattern_key == "horizontal_pull"
                and item.get("id") in non_main_unilateral_pull_ids
            )
        ]
        if active_compatible:
            by_pattern[pattern_key] = active_compatible
        else:
            by_pattern[pattern_key] = [
                item for item in options
                if item.get("catalogue_status") == "internal_support"
                and level_rank_for_selection.get(item.get("level"), 0) <= target_level_for_selection
                and not (
                    pattern_key == "horizontal_pull"
                    and item.get("id") in non_main_unilateral_pull_ids
                )
            ]

    def metcon_dependencies_ready(exercise: dict) -> bool:
        """Require READY or an explicitly selected, catalogue-supported regression."""
        has_movement_screen = movement_assessment is not None or movement_decisions is not None
        for dependency in exercise.get("metcon_requires_patterns", []):
            status = movement_status_by_pattern.get(dependency)
            decision_record = movement_decisions_by_pattern.get(dependency)
            if decision_record and decision_record.get("decision") == "REGRESS":
                selected_variant = decision_record.get("selected_exercise_id")
                allowed_variants = set(
                    exercise.get("metcon_allowed_regression_variants", {}).get(dependency, [])
                )
                report = decision_record.get("user_report", {})
                report_status = report.get("status") if isinstance(report, dict) else None
                if (
                    selected_variant not in allowed_variants
                    or not exercise.get("regressions")
                    or report_status in {"uncertain", "not_assessed", "not_tolerated", "symptoms_reported"}
                    or decision_record.get("learning_task_only") is True
                ):
                    return False
                # A REGRESS decision is usable only with the explicit supported
                # variant above; the MetCon exercise must also expose its own Scale.
                continue
            if status in {"uncertain", "not_assessed", "needs_support", "symptoms_reported"}:
                return False
            if decision_record:
                # A pattern explicitly omitted from the current screen is not evidence
                # of readiness for a MetCon variation that uses that pattern.
                if decision_record.get("omission_reason") == "not_selected_for_current_programme":
                    return False
                if decision_record.get("decision") != "READY":
                    return False
                report = decision_record.get("user_report", {})
                if isinstance(report, dict) and report.get("status") in {
                    "uncertain", "not_assessed", "not_tolerated", "needs_support", "symptoms_reported"
                }:
                    return False
                if decision_record.get("learning_task_only") is True:
                    return False
            elif has_movement_screen and status != "comfortable":
                # A partial legacy screen does not clear an omitted required pattern.
                return False
        return True

    if planning_goal == "functional":
        # MetCon uses its own modality/selection registry. Exercise cues,
        # regressions and exact demonstrations remain linked to the canonical
        # exercise records. Landing-demanding options stay gated by readiness.
        by_pattern["conditioning"] = get_metcon_candidates(catalogue)
    elif planning_goal == "fat_loss" and p["fat_loss_conditioning"] == "easy_metcon":
        easy_metcon_ids = {
            "air_squat", "step_up_intervals", "walking_lunge",
            "farmer_carry", "mountain_climber",
        }
        by_pattern["conditioning"] = get_metcon_candidates(
            catalogue,
            allowed_ids=easy_metcon_ids,
        )
    elif planning_goal == "fat_loss" and p["fat_loss_conditioning"] == "intervals":
        # Aerobic intervals are not MetCon. Keep this pool modality-specific and
        # do not mix it with strength-oriented or high-impact MetCon exercises.
        by_pattern["conditioning"] = [
            item for item in catalogue
            if item.get("endurance_type") == "aerobic"
            and (
                item.get("training_role") == "conditioning"
                or item["id"] == "brisk_walking"
            )
        ]

    # A main hinge slot in a strength / hypertrophy programme must remain
    # an externally loaded, bilateral hinge. Balance and unilateral skill demands
    # are not substitutes for the intended loaded strength stimulus.
    if planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"}:
        available_hinge_load = {"barbell", "dumbbell", "kettlebell"} & set(p["equipment"])
        loaded_hinge_ids = {"romanian_deadlift", "deadlift", "dumbbell_deadlift"}
        hinge_candidates = [
            item for item in by_pattern.get("hinge", [])
            if item.get("id") in loaded_hinge_ids
            and item.get("training_role") == "main"
            and item.get("loading_mode") == "external_load"
            and item.get("unilateral") is not True
            and available_hinge_load
        ]
        # Never relabel a bridge, leg curl, single-leg balance drill or unloaded
        # hinge-learning task as the programme's hinge work set.
        by_pattern["hinge"] = hinge_candidates

    plans = []
    used_counts: Counter[str] = Counter()
    exposure: Counter[str] = Counter()
    missing_patterns: set[str] = set()
    external_load_items = {
        "barbell", "dumbbell", "kettlebell", "resistance_band",
        "suspension_trainer", "gymnastic_rings", "pull_up_bar", "cable",
    }
    core_starting_patterns = ("squat", "lunge", "horizontal_push")
    practice_only_patterns = ("hinge", "horizontal_pull", "vertical_push")
    compact_bodyweight_beginner = (
        movement_decisions_by_pattern
        and planning_goal == "strength_hypertrophy"
        and p["experience"] == "beginner"
        and p["session_minutes"] <= 30
        and not (external_load_items & set(p["equipment"]))
        and all(
            movement_decisions_by_pattern.get(pattern, {}).get("decision") in {"READY", "LEARN"}
            and (
                pattern == "squat"
                or movement_decisions_by_pattern.get(pattern, {}).get("learning_task_only") is not True
            )
            for pattern in core_starting_patterns
        )
        and all(
            movement_decisions_by_pattern.get(pattern, {}).get("decision") == "LEARN"
            and movement_decisions_by_pattern.get(pattern, {}).get("learning_task_only") is True
            for pattern in practice_only_patterns
        )
    )
    compact_work_patterns = (
        (
            ["lunge", "horizontal_push", "hip_extension"]
            if movement_decisions_by_pattern.get("squat", {}).get("decision") == "LEARN"
            else ["squat", "horizontal_push", "hip_extension"]
        ),
        ["lunge", "horizontal_push", "hip_extension"],
    )
    compact_learning_patterns = (
        ["squat", "hinge", "horizontal_push", "lunge"],
        ["lunge", "horizontal_pull", "vertical_push"],
    )
    # Forty-five-minute bodyweight beginner sessions use the fuller A/B
    # template. If vertical pressing is still learning-only, retain a safe
    # horizontal push rather than leaving the second day without upper-body push.
    bodyweight_45_beginner = (
        planning_goal == "strength_hypertrophy"
        and p["experience"] == "beginner"
        and p["session_minutes"] > 30
        and not (external_load_items & set(p["equipment"]))
    )

    for session_index in range(p["sessions_per_week"]):
        patterns = _session_patterns(
            session_index, p["sessions_per_week"], planning_goal,
            p["include_accessories"] and (
                p["session_minutes"] >= 75
                or (planning_goal == "hypertrophy" and p["experience"] == "advanced")
            ) and not include_stability, include_stability,
            p["experience"], p["session_minutes"], p["fat_loss_conditioning"]
        )
        short_beginner_suspension_strength = (
            planning_goal == "strength_hypertrophy"
            and p["experience"] == "beginner"
            and p["session_minutes"] <= 30
            and p["sessions_per_week"] == 2
            and "suspension_trainer" in set(p["equipment"])
        )
        if short_beginner_suspension_strength:
            # Masterplan 2.0: two distinct short sessions. TRX inverted row is
            # independent of hinge readiness; only the loaded hinge itself is
            # gated by its own movement decision.
            patterns = (
                ["squat", "horizontal_push", "horizontal_pull"]
                if session_index == 0
                else ["hinge", "lunge", "horizontal_pull"]
            )
        if bodyweight_45_beginner:
            vertical_push_decision = movement_decisions_by_pattern.get("vertical_push", {}).get("decision")
            if vertical_push_decision in {"LEARN", "REGRESS", "UNASSESSABLE"} and "horizontal_push" not in patterns:
                patterns.append("horizontal_push")
        # Kettlebell-only strength profiles currently have no approved,
        # equipment-compatible hip-extension main exercise in the catalogue:
        # glute_bridge is bodyweight/dumbbell, while hip_thrust requires a bench
        # and barbell. Do not backfill that slot with an unloaded bridge. If the
        # squat pattern is already confirmed READY and a loaded KB squat exists,
        # add that genuine work pattern to preserve a useful second session.
        if (
            planning_goal == "strength_hypertrophy"
            and "kettlebell" in p["equipment"]
            and "hip_extension" in patterns
            and "squat" not in patterns
            and "squat" not in p["excluded_patterns"]
        ):
            available_equipment = set(p["equipment"])
            loaded_hip_extension_exists = any(
                item.get("catalogue_status", "active") == "active"
                and item.get("training_role") == "main"
                and item.get("level") in {"beginner", p["experience"]}
                and _exercise_equipment_is_available(item, available_equipment)
                and _is_strength_work_candidate(item, has_external_resistance=True)
                and bool(
                    (set(item.get("equipment", [])) | set(item.get("equipment_any", [])))
                    & available_equipment
                    & EXTERNAL_RESISTANCE_EQUIPMENT
                )
                for item in by_pattern.get("hip_extension", [])
            )
            squat_decision = movement_decisions_by_pattern.get("squat", {})
            loaded_squat_exists = any(
                item.get("catalogue_status", "active") == "active"
                and item.get("training_role") == "main"
                and item.get("level") in {"beginner", p["experience"]}
                and _exercise_equipment_is_available(item, available_equipment)
                and _is_strength_work_candidate(item, has_external_resistance=True)
                and item["id"] not in p["excluded_exercise_ids"]
                for item in by_pattern.get("squat", [])
            )
            squat_was_already_selected = any(
                used_counts[item["id"]] > 0
                for item in by_pattern.get("squat", [])
            )
            squat_is_cleared_for_repeat = (
                squat_decision.get("decision") == "READY"
                or (not squat_decision and squat_was_already_selected)
            )
            if (
                not loaded_hip_extension_exists
                and squat_is_cleared_for_repeat
                and loaded_squat_exists
            ):
                patterns.append("squat")
                movement_adaptation_events.append({
                    "pattern": "hip_extension",
                    "action": "omitted_missing_kettlebell_variant_added_confirmed_loaded_squat",
                    "message": (
                        "Katalog še nima potrjene kettlebell različice za glavni izteg kolkov. "
                        "ATENA zato ne uporabi neobremenjenega mostu kot nadomestila; ker je počep "
                        "že potrjen in je na voljo ustrezna obremenjena različica, doda še en "
                        "obremenjeni počep za uravnotežen drugi trening."
                    ),
                })
        no_external_hinge_load = not bool({"barbell", "dumbbell", "kettlebell"} & set(p["equipment"]))
        equipment_set = set(p["equipment"])
        has_safe_horizontal_pull_setup = bool(
            {"barbell", "suspension_trainer", "gymnastic_rings"} & equipment_set
            or ("two_implements" in equipment_set and bool({"dumbbell", "kettlebell"} & equipment_set))
            or {"resistance_band", "anchor_point"}.issubset(equipment_set)
        )
        if (
            planning_goal == "strength_hypertrophy"
            and p["experience"] == "beginner"
            and p["session_minutes"] <= 30
            and p["sessions_per_week"] == 2
            and session_index == 1
            and has_safe_horizontal_pull_setup
            and movement_decisions_by_pattern.get("hinge", {}).get("decision") == "READY"
            and movement_decisions_by_pattern.get("horizontal_pull", {}).get("decision") == "READY"
        ):
            # Keep the second short beginner session aligned with Masterplan 2.0:
            # hinge + unilateral knee-dominant strength + the same approved row.
            patterns = ["hinge", "lunge", "horizontal_pull"]
        if (
            planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"}
            and no_external_hinge_load
            and not has_safe_horizontal_pull_setup
        ):
            # Add other genuine work patterns to keep a useful bodyweight/band
            # session. These are additional patterns, never substitutes for the
            # omitted loaded hinge or an unavailable pull.
            if planning_goal == "fat_loss" and p["sessions_per_week"] >= 3 and session_index >= 2:
                fallback_patterns = []
            elif planning_goal == "fat_loss":
                fallback_patterns = (
                    ["hip_extension", "lunge"]
                    if session_index % 2 == 0
                    else ["lunge", "hip_extension"]
                )
            else:
                fallback_patterns = (
                    ["hip_extension", "lunge", "horizontal_push"]
                    if session_index % 2 == 0
                    else ["lunge", "hip_extension", "horizontal_push"]
                )
            for fallback_pattern in fallback_patterns:
                if fallback_pattern not in patterns and len(patterns) < 6:
                    patterns.append(fallback_pattern)
        if (
            "conditioning" not in patterns
            and movement_decisions_by_pattern.get("horizontal_push", {}).get("decision") == "READY"
            and "horizontal_push" not in patterns
            and "horizontal_push" not in p["excluded_patterns"]
        ):
            # Preserve a confirmed horizontal press on a session where vertical
            # pressing is unassessable (common in bodyweight-only C4 profiles).
            patterns.append("horizontal_push")
        if (
            planning_goal in {"hypertrophy", "strength_hypertrophy"}
            and movement_decisions_by_pattern.get("hinge", {}).get("decision") == "LEARN"
            and not ({"barbell", "dumbbell", "kettlebell"} & set(p["equipment"]))
            and "hip_extension" not in patterns
        ):
            # Keep a trainable posterior-chain pattern in the work programme
            # while the unloaded hinge remains a separate learning task.
            patterns.append("hip_extension")
        if (
            planning_goal in {"strength", "hypertrophy"}
            and p["experience"] == "advanced"
            and any(pattern in {"horizontal_pull", "vertical_pull"} for pattern in patterns)
            and not (
                {"barbell", "suspension_trainer", "gymnastic_rings", "pull_up_bar"} & set(p["equipment"])
                or ("two_implements" in set(p["equipment"]) and bool({"dumbbell", "kettlebell"} & set(p["equipment"])))
                or {"resistance_band", "anchor_point"}.issubset(set(p["equipment"]))
            )
        ):
            # Do not invent a bodyweight row or pull-up when the profile has no
            # safe pulling implement; use a different supported lower-body pattern.
            replacement_pattern = "hip_extension" if "lunge" in patterns else "lunge"
            patterns = [replacement_pattern if pattern in {"horizontal_pull", "vertical_pull"} else pattern for pattern in patterns]
        # Keep each session compact. Drop optional accessories/pull variations
        # before removing a pattern explicitly requested for stability work.
        for optional_pattern in ("accessory", "carry", "vertical_pull", "anti_rotation"):
            if len(patterns) <= 6:
                break
            if optional_pattern in patterns:
                patterns.remove(optional_pattern)
        # Learning tasks are practice exposures, not work-set volume. Repeat
        # explicit LEARN patterns where space remains, without exceeding six patterns.
        # The compact bodyweight beginner pathway keeps these tasks separate from
        # the three actual work patterns in each 30-minute session.
        if not compact_bodyweight_beginner:
            for learning_pattern, learning_record in movement_decisions_by_pattern.items():
                if len(patterns) >= 6:
                    break
                if learning_record.get("decision") == "LEARN" and learning_pattern not in patterns:
                    patterns.append(learning_pattern)
        if compact_bodyweight_beginner:
            patterns = list(compact_work_patterns[session_index])
            if no_external_hinge_load:
                movement_adaptation_events.append({
                    "pattern": "hinge",
                    "tasks": [],
                    "action": "omitted_no_loaded_hinge_available",
                    "message": (
                        "Za ta trening ni na voljo ustrezne obremenjene dvostranske vaje za hinge. "
                        "ATENA je zato ohranila ločene učne naloge in izbrala druge primerne delovne vzorce; "
                        "enonožni predklon ni uporabljen kot nadomestilo."
                    ),
                })
        warm_up_minutes = (
            5 if p["session_minutes"] <= 45 and planning_goal == "strength"
            else 5 if p["session_minutes"] <= 30
            else 7 if p["session_minutes"] <= 60
            else 10
        )
        camera_coordination_block = None
        if camera_coordination_exercise is not None:
            camera_coordination_block = {
                "source": "adequate_positive_camera_proxy",
                "purpose": "Neobvezna, kratka koordinacijska priprava; ne predstavlja ocene pripravljenosti ali pomanjkljivosti.",
                "is_readiness_assessment": False,
                "exercises": [{
                    "exercise_id": camera_coordination_exercise["id"],
                    "name": camera_coordination_exercise["name"],
                    "component": "koordinacija",
                    "sets": 1,
                    "work_seconds": 10,
                    "tempo": "počasi in nadzorovano",
                    "equipment": camera_coordination_exercise["equipment"],
                    "cues": camera_coordination_exercise["cues"],
                    "warnings": camera_coordination_exercise["warnings"],
                }],
            }
        mobility_block = None
        if p["goal"] == "functional" and by_pattern.get("mobility") and "mobility" not in p["excluded_patterns"]:
            # Functional preparation must represent all declared pillars, not
            # mobility alone. Keep balance/coordination as short skill practice
            # inside the warm-up, not as extra loaded work.
            mobility_candidates = sorted(by_pattern["mobility"], key=lambda item: item["id"])
            start = (session_index * 2) % len(mobility_candidates)
            selected_mobility = [
                mobility_candidates[(start + offset) % len(mobility_candidates)]
                for offset in range(min(2 if p["session_minutes"] > 30 else 1, len(mobility_candidates)))
            ]
            level_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
            target_level = level_rank[p["experience"]]
            preferred_skill_pattern = "balance" if session_index % 2 == 0 else "coordination"
            skill_pattern_order = [preferred_skill_pattern, "coordination" if preferred_skill_pattern == "balance" else "balance"]
            selected_skill = None
            selected_skill_pattern = None
            for skill_pattern in skill_pattern_order:
                if skill_pattern in p["excluded_patterns"]:
                    continue
                compatible = [
                    item for item in by_pattern.get(skill_pattern, [])
                    if level_rank.get(item["level"], 0) <= target_level
                ]
                if compatible:
                    compatible.sort(key=lambda item: (0 if skill_pattern != "coordination" or item["id"] == "controlled_lateral_step" else 1, target_level - level_rank.get(item["level"], 0), item["id"]))
                    selected_skill = compatible[0]
                    selected_skill_pattern = skill_pattern
                    break
            prep_exercises = [
                {
                    "exercise_id": item["id"],
                    "name": item["name"],
                    "component": "mobilnost",
                    "sets": 1,
                    "reps": 6 if item.get("unilateral") else 8,
                    "reps_per_side": bool(item.get("unilateral") or item.get("reps_per_side")),
                    "tempo": "počasi in nadzorovano",
                    "equipment": item["equipment"],
                    "cues": item["cues"],
                    "warnings": item["warnings"],
                }
                for item in selected_mobility
            ]
            if selected_skill is not None:
                is_balance = selected_skill_pattern == "balance"
                work_seconds = None if is_balance else (10 if p["experience"] == "beginner" else 15)
                prep_exercises.append({
                    "exercise_id": selected_skill["id"],
                    "name": selected_skill["name"],
                    "pattern": selected_skill_pattern,
                    "component_id": selected_skill_pattern,
                    "component": "ravnotežje" if is_balance else "koordinacija",
                    "sets": 1,
                    "reps": 5 if is_balance else f"{work_seconds} s",
                    "work_seconds": work_seconds,
                    "reps_per_side": is_balance,
                    "tempo": "počasi in nadzorovano",
                    "equipment": selected_skill["equipment"],
                    "cues": selected_skill["cues"],
                    "warnings": selected_skill["warnings"],
                })
            selected_stability = next(
                (
                    item for item in by_pattern.get("trunk_stability", [])
                    if item["id"] == "dead_bug"
                ),
                None,
            ) if not include_stability else None
            if selected_stability is not None:
                prep_exercises.append({
                    "exercise_id": selected_stability["id"],
                    "name": selected_stability["name"],
                    "component": "stabilnost",
                    "sets": 1,
                    "reps": 6,
                    "reps_per_side": True,
                    "tempo": "počasi in nadzorovano",
                    "equipment": selected_stability["equipment"],
                    "cues": selected_stability["cues"],
                    "warnings": selected_stability["warnings"],
                })
            mobility_block = {
                "purpose": "Gibalna priprava: aktivna mobilnost, nadzor trupa ter kratka, potrjena vaja ravnotežja ali koordinacije, kadar je na voljo.",
                "estimated_minutes": 2 + int(selected_skill is not None) + int(selected_stability is not None),
                "amplitude_rule": "Gib izvedi skozi največjo trenutno nadzorovano in tolerirano amplitudo; brez sunkov, izgube ravnotežja ali siljenja.",
                "exercises": prep_exercises,
            }
        selected = []
        seen_patterns = set()
        for pattern in patterns:
            # Conditioning is intentionally repeatable within a session so the
            # MetCon block can contain two different global movements. Other
            # duplicate patterns remain suppressed.
            if pattern in seen_patterns and not (
                pattern == "conditioning" and planning_goal == "functional"
            ) and planning_goal != "mobility":
                continue
            seen_patterns.add(pattern)
            movement_status = movement_status_by_pattern.get(pattern)
            affected_tasks = movement_tasks_by_pattern.get(pattern, [])
            structured_decision = movement_decisions_by_pattern.get(pattern)
            if (
                structured_decision
                and structured_decision.get("omission_reason") == "not_selected_for_current_programme"
            ):
                # An untouched pattern is deliberately absent, not a negative movement finding.
                continue
            early_symptom_report = (
                structured_decision.get("user_report", {})
                if structured_decision and isinstance(structured_decision.get("user_report"), dict)
                else {}
            )
            symptom_tolerated = (
                early_symptom_report.get("status") == "symptoms_reported"
                and structured_decision.get("decision") == "REGRESS"
            )
            if pattern == "locomotion" and movement_status == "needs_support":
                raise ProgramValidationError(
                    "Pri hoji si navedel/-la uporabo opore ali pomoč druge osebe. ATENA ti ne bo samodejno predpisala hitre hoje. "
                    "Pred pripravo kondicijskega programa morava v pogovoru razjasniti, kakšna hoja je zate običajna in varna."
                )
            if movement_status == "symptoms_reported" and not symptom_tolerated:
                missing_patterns.add(pattern)
                movement_adaptation_events.append({
                    "pattern": pattern, "tasks": affected_tasks,
                    "action": "omitted_pending_symptom_review",
                    "message": "Ta gibalni vzorec je iz programa izpuščen, ker si pri povezani nalogi navedel/-la bolečino ali nelagodje. ATENA ga ne nadomesti samodejno.",
                })
                continue
            structured_decision = movement_decisions_by_pattern.get(pattern)
            structured_report_status = (
                structured_decision.get("user_report", {}).get("status")
                if structured_decision and isinstance(structured_decision.get("user_report"), dict)
                else None
            )
            if (
                movement_status in {"uncertain", "not_assessed"}
                or (structured_decision and structured_decision.get("decision") == "UNASSESSABLE")
                or structured_report_status in {"uncertain", "not_assessed"}
            ):
                missing_patterns.add(pattern)
                equipment_limited = bool(
                    structured_decision
                    and structured_decision.get("omission_reason") == "no_equipment_compatible_learning_variant"
                )
                movement_adaptation_events.append({
                    "pattern": pattern, "tasks": affected_tasks,
                    "action": (
                        "omitted_no_equipment_compatible_learning_variant"
                        if equipment_limited else "omitted_unassessable_pending_reassessment"
                    ),
                    "message": (
                        "Vzorec je izpuščen, ker trenutna oprema in izkušnje ne omogočajo varne, preverjene lažje različice. "
                        "Samoocena ostane shranjena; ko dodaš ustrezno opremo ali izbereš drugo varno možnost, ga lahko ATENA ponovno vključi."
                        if equipment_limited else
                        "Vzorec je izpuščen, ker ATENA še nima dovolj zanesljive informacije o tvoji izvedbi. Najprej ga ponovno preveri ali izberi ustrezno lažjo učno različico."
                    ),
                })
                continue
            candidates = by_pattern.get(pattern, [])
            if pattern == "conditioning":
                all_conditioning_candidates = candidates
                eligible_conditioning = [
                    item for item in candidates
                    if not item.get("metcon_eligible") or metcon_dependencies_ready(item)
                ]
                if all_conditioning_candidates and not eligible_conditioning:
                    missing_patterns.add("conditioning")
                    if not any(event.get("pattern") == "conditioning" for event in movement_adaptation_events):
                        movement_adaptation_events.append({
                            "pattern": "conditioning",
                            "tasks": [],
                            "action": "omitted_metcon_dependencies_not_ready",
                            "message": (
                                "MetCon je izpuščen, ker eden ali več vzorcev, potrebnih za varno izvedbo izbranih vaj, "
                                "še ni potrjen kot pripravljen. Najprej dokončaj učenje ali ponovno preverjanje teh vzorcev."
                            ),
                        })
                    continue
                # A session may have two conditioning slots, but it must not
                # repeat the same exact exercise within one session or reuse a
                # main resistance exercise as a MetCon duplicate.
                already_selected_ids = {item.get("exercise_id") for item in selected}
                distinct_conditioning = [
                    item for item in eligible_conditioning
                    if item.get("id") not in already_selected_ids
                ]
                if eligible_conditioning and not distinct_conditioning:
                    missing_patterns.add("conditioning")
                    movement_adaptation_events.append({
                        "pattern": "conditioning",
                        "tasks": [],
                        "action": "omitted_no_distinct_safe_conditioning_exercise",
                        "message": (
                            "Dodatni kondicijski interval je izpuščen, ker ni druge ločene, varne in potrjene vaje. "
                            "ATENA ne bo ponavljala iste vaje ali z njo podvajala glavnega sklopa."
                        ),
                    })
                    continue
                candidates = distinct_conditioning
            if pattern == "squat":
                # Keep heel elevation out of default selection. It is included
                # only when the user explicitly selects it with a justified purpose.
                decision_record = movement_decisions_by_pattern.get("squat", {})
                if decision_record.get("selected_exercise_id") != "heel_elevated_squat":
                    candidates = [item for item in candidates if item["id"] != "heel_elevated_squat"]
            if pattern == "horizontal_push":
                # ATENA's coaching standard excludes wall push-ups; use floor or
                # stable elevated support variations only.
                candidates = [item for item in candidates if item["id"] != "wall_push_up"]
            if planning_goal in {"endurance", "fat_loss"} and pattern == "locomotion":
                candidates = [item for item in candidates if item.get("endurance_type") == "aerobic"]
            if pattern == "horizontal_pull":
                # Generic household_support is not proof that a table is stable or safe.
                # Until the user can explicitly confirm a suitable fixed anchor, never
                # prescribe inverted rows under household furniture for any goal.
                candidates = [item for item in candidates if item["id"] != "inverted_row_table"]
            if movement_status == "needs_support" and pattern != "balance":
                preferred_ids = SUPPORTED_VARIANTS.get(pattern, ())
                available_for_regression = set(p["equipment"]) | {"bodyweight"}
                supported_candidates = [
                    item for item in reference_catalogue
                    if item["id"] in preferred_ids
                    and item["pattern"] == pattern
                    and not (pattern == "horizontal_push" and item["id"] == "wall_push_up")
                    and not item["single_joint"]
                    and item["level"] in {"beginner", p["experience"]}
                    and set(item["equipment"]).issubset(available_for_regression)
                    and (not item["equipment_any"] or bool(set(item["equipment_any"]) & available_for_regression))
                    and bool(set(item["training_purposes"]) & allowed_purposes)
                    and (
                        planning_goal not in STRENGTH_RESISTANCE_GOALS
                        or _is_strength_work_candidate(
                            item,
                            _has_external_resistance_available(set(p["equipment"])),
                        )
                    )
                    and item["pattern"] not in p["excluded_patterns"]
                    and item["id"] not in p["excluded_exercise_ids"]
                ]
                if supported_candidates:
                    candidates = supported_candidates
                else:
                    missing_patterns.add(pattern)
                    movement_adaptation_events.append({
                        "pattern": pattern, "tasks": affected_tasks,
                        "action": "omitted_no_verified_supported_variant",
                        "message": (
                            "Predklon najprej utrdi kot učno nalogo s palico ali metlo. Dokler nadzor ni potrjen, ATENA ne predpiše delovne serije."
                            if pattern == "hinge" else
                            "Za ta gibalni vzorec ni na voljo preverjene lažje različice z izbrano opremo. Vzorec je zato izpuščen, namesto da bi ATENA ugibala."
                        ),
                    })
                    continue
            structured_decision = movement_decisions_by_pattern.get(pattern)
            if structured_decision and structured_decision["decision"] == "READY" and structured_decision.get("selected_exercise_id"):
                # An explicit READY selection is a deliberate exercise choice,
                # not an inferred default. Keep the chosen catalogue item.
                target = next(
                    (item for item in reference_catalogue
                     if item["id"] == structured_decision["selected_exercise_id"]),
                    None,
                )
                if target is None or target["pattern"] != pattern:
                    raise ProgramValidationError(
                        f"Izbrana vaja {structured_decision['selected_exercise_id']} za {pattern} ni v potrjenem katalogu."
                    )
                if pattern == "horizontal_pull" and target["id"] in non_main_unilateral_pull_ids:
                    raise ProgramValidationError(
                        "Enoročno veslanje ni dovoljeno kot glavna obremenjena vaja za horizontalni poteg."
                    )
                if (
                    pattern == "horizontal_pull"
                    and target["id"] == "dumbbell_bent_over_row"
                    and not bilateral_row_hinge_ready
                ):
                    raise ProgramValidationError(
                        "Za predklonjeno obojeročno veslanje mora biti gibalni vzorec predklona najprej potrjen kot READY."
                    )
                candidates = [target]

            if structured_decision and structured_decision["decision"] in {"LEARN", "REGRESS"}:
                target_id = structured_decision.get("resolved_exercise_id")
                method = next(
                    (item for item in PATTERN_DEFINITIONS[pattern]["learning_methods"]
                     if item["id"] == structured_decision.get("selected_learning_method")),
                    None,
                )
                if target_id is None and method is not None and method.get("learning_only") is True:
                    movement_adaptation_events.append({
                        "pattern": pattern,
                        "tasks": affected_tasks,
                        "action": "unloaded_learning_task_only",
                        "message": "ATENA najprej vodi učenje koordinacije brez zunanjega bremena. Obremenjena vaja se uvede šele po ponovljivi potrditvi motoričnega nadzora.",
                    })
                    continue
                target = next((item for item in reference_catalogue if item["id"] == target_id), None)
                if target is not None and (
                    target.get("training_role") == "skill"
                    or (
                        structured_decision["decision"] == "LEARN"
                        and target.get("loading_potential") == "low"
                        and target.get("loading_mode") == "bodyweight_or_fixed_environment"
                    )
                ):
                    movement_adaptation_events.append({
                        "pattern": pattern,
                        "tasks": affected_tasks,
                        "action": "unloaded_learning_task_only",
                        "message": "Predklon z nevtralno hrbtenico najprej utrdi kot učno nalogo s palico ali metlo. Učna naloga ne šteje kot delovna serija.",
                    })
                    continue
                if target is None or target["pattern"] != pattern:
                    raise ProgramValidationError(f"Izbrana učna različica {target_id} za {pattern} ni v potrjenem katalogu.")
                candidates = [target]

            if pattern == "squat":
                available_setup = set(p["equipment"])
                explicitly_selected_id = (
                    structured_decision.get("selected_exercise_id")
                    if structured_decision and structured_decision.get("decision") == "READY"
                    else None
                )
                selected_item = next(
                    (item for item in candidates if item.get("id") == explicitly_selected_id),
                    None,
                )
                if selected_item and not set(selected_item.get("required_setup", [])).issubset(available_setup):
                    raise ProgramValidationError(
                        "Obremenjeni globoki počep zahteva potrjeno stabilno podporo pod obema petama. "
                        "Brez te opreme vaje ni mogoče izbrati."
                    )
                candidates = [
                    item for item in candidates
                    if set(item.get("required_setup", [])).issubset(available_setup)
                ]

            if (
                planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"}
                and pattern == "hinge"
            ):
                loaded_hinge_ids = {"romanian_deadlift", "deadlift", "dumbbell_deadlift"}
                explicitly_selected_id = (
                    structured_decision.get("selected_exercise_id")
                    if structured_decision and structured_decision.get("decision") == "READY"
                    else None
                )
                if explicitly_selected_id and explicitly_selected_id not in loaded_hinge_ids:
                    raise ProgramValidationError(
                        f"Vaja {explicitly_selected_id} je učna ali enonožna stabilnostna različica; "
                        "ne more nadomestiti obremenjene glavne vaje za hinge."
                    )
                candidates = [
                    item for item in candidates
                    if item.get("id") in loaded_hinge_ids
                    and item.get("training_role") == "main"
                    and item.get("loading_mode") == "external_load"
                    and item.get("unilateral") is not True
                ]
                if not candidates:
                    missing_patterns.add(pattern)
                    movement_adaptation_events.append({
                        "pattern": "hinge",
                        "tasks": affected_tasks,
                        "action": "omitted_no_loaded_hinge_available",
                        "message": (
                            "Za glavni hinge sklop vadbe za moč, mišično maso ali zmanjšanje maščobne mase ni na voljo "
                            "ustrezne obremenjene dvostranske vaje. ATENA ne bo uporabila enonožnega "
                            "predklona, vaje za ravnotežje ali neobremenjene učne naloge kot nadomestila. "
                            "Dodaj ustrezno utež oziroma izberi drug varen obremenjen vzorec."
                        ),
                    })
                    continue

            # The TRX row currently has no exact approved work-set demonstration.
            # Do not prescribe it; use an eligible, demonstrated alternative when hinge
            # control and equipment requirements are met.
            if pattern == "horizontal_pull":
                explicitly_selected_pull = (
                    structured_decision.get("selected_exercise_id")
                    if structured_decision and structured_decision.get("decision") == "READY"
                    else None
                )
                selected_trx = next(
                    (item for item in candidates if item.get("id") == "trx_row"),
                    None,
                )
                if selected_trx is not None and not _has_approved_exercise_demonstration(selected_trx):
                    if explicitly_selected_pull == "trx_row":
                        raise ProgramValidationError(
                            "Veslanje na TRX-u še nima potrjene natančne demonstracije. Izberi potrjeno različico pritega."
                        )
                    candidates = [item for item in candidates if item.get("id") != "trx_row"]

            # Universal work-set gate: the main resistance block may contain
            # only genuine main-role strength/hypertrophy exercises. Learning,
            # balance, stability, mobility, power and accessory roles never
            # backfill a missing work slot. Low-potential drills are permitted
            # only for bodyweight-only profiles and only when explicitly tagged
            # for strength/hypertrophy.
            if planning_goal in STRENGTH_RESISTANCE_GOALS and pattern in STRENGTH_RESISTANCE_PATTERNS:
                has_external_resistance = _has_external_resistance_available(set(p["equipment"]))
                if structured_decision and structured_decision.get("decision") == "READY":
                    explicitly_selected = next(
                        (item for item in candidates
                         if item.get("id") == structured_decision.get("selected_exercise_id")),
                        None,
                    )
                    if explicitly_selected is not None and (
                        not _exercise_equipment_is_available(explicitly_selected, set(p["equipment"]))
                        or not _is_strength_work_candidate(explicitly_selected, has_external_resistance)
                    ):
                        raise ProgramValidationError(
                            f"Izbrana vaja {explicitly_selected['id']} ni primerna za glavni obremenjeni sklop "
                            "ali zahteva opremo, ki ni na voljo. Izberi potrjeno glavno vajo z ustreznim "
                            "potencialom obremenitve; učna, ravnotežna in stabilizacijska vaja ne morejo biti nadomestilo."
                        )
                candidates = [
                    item for item in candidates
                    if _exercise_equipment_is_available(item, set(p["equipment"]))
                    and _is_strength_work_candidate(item, has_external_resistance)
                ]
                if not candidates:
                    missing_patterns.add(pattern)
                    movement_adaptation_events.append({
                        "pattern": pattern,
                        "tasks": affected_tasks,
                        "action": "omitted_no_eligible_strength_work_exercise",
                        "message": (
                            f"Za glavni obremenjeni sklop vzorca {pattern} ni ustrezne vaje, "
                            "ki bi bila potrjena kot glavna vaja za moč/mišično maso, imela "
                            "ustrezen potencial obremenitve in bila izvedljiva z razpoložljivo opremo. "
                            "ATENA sklopa ne bo zapolnila z učno, ravnotežno, stabilizacijsko, "
                            "mobilnostno ali drugo neustrezno vajo."
                        ),
                    })
                    continue

            if not candidates:
                missing_patterns.add(pattern)
                movement_adaptation_events.append({
                    "pattern": pattern,
                    "tasks": affected_tasks,
                    "action": "omitted_no_equipment_compatible_exercise",
                    "message": (
                        f"Vzorec {pattern} je izpuščen, ker razpoložljiva oprema in potrjena raven "
                        "izvedbe ne omogočata ustrezne vaje. ATENA ga ne bo nadomestila z drugim "
                        "gibalnim vzorcem ali z neustrezno različico."
                    ),
                })
                continue
            # Rank variants by goal, experience and actual available loading.
            available_equipment = set(p["equipment"]) | {"bodyweight"}
            external_load_items = {"dumbbell", "kettlebell", "barbell", "resistance_band", "household_load", "backpack", "cable"}
            def effective_loading(item: dict) -> str:
                potential = item.get("loading_potential", "low")
                selected_options = set(item["equipment_any"]) & available_equipment
                has_external_load = bool((set(item["equipment"]) | selected_options) & external_load_items)
                if potential == "high" and not has_external_load and selected_options == {"bodyweight"}:
                    return "moderate"
                return potential

            # READY confirms a controlled starting pattern, not tolerance of maximal load.
            # High loading potential describes future scalability; it must not exclude
            # an exercise that can be started with a light, individually selected load.

            def selection_priority(item: dict) -> int:
                if pattern == "squat" and planning_goal in {"strength", "strength_hypertrophy", "hypertrophy"}:
                    has_bilateral_loaded_main_squat = any(
                        candidate.get("training_role") == "main"
                        and candidate.get("unilateral") is not True
                        and candidate.get("loading_mode") == "external_load"
                        and candidate.get("loading_potential") in {"moderate", "high"}
                        for candidate in candidates
                    )
                    if has_bilateral_loaded_main_squat and item.get("unilateral") is True:
                        return 20
                if pattern == "horizontal_push":
                    # When a full-ROM external press is available, prefer it
                    # over bodyweight push-ups for an equipped strength session.
                    # If no suitable bench setup exists, push-ups remain a valid
                    # loaded-by-bodyweight option; the shortened floor press is
                    # not promoted merely because dumbbells are present.
                    has_full_rom_loaded_press = any(
                        candidate.get("loading_mode") == "external_load"
                        and candidate.get("training_role") == "main"
                        and candidate.get("loading_potential") in {"moderate", "high"}
                        and candidate.get("id") in {"dumbbell_bench_press", "barbell_bench_press"}
                        for candidate in candidates
                    )
                    if has_full_rom_loaded_press:
                        if item["id"] == "barbell_bench_press":
                            return -25 if planning_goal == "strength" else -15
                        if item["id"] == "dumbbell_bench_press":
                            return -20
                        if item["id"] == "push_up":
                            return 10
                if planning_goal == "fat_loss" and pattern == "locomotion":
                    if item["id"] == "brisk_walking":
                        return -20
                    if item["id"] == "running_easy" and p["experience"] == "beginner":
                        return 20
                if pattern == "conditioning" and planning_goal == "functional" and item.get("metcon_eligible"):
                    # Build a varied two-movement block: one core movement and one
                    # additional movement, rotating which tier appears first.
                    metcon_index = sum(
                        1 for chosen in selected if chosen.get("program_component") == "metcon"
                    )
                    preferred_tier = "core" if (session_index + metcon_index) % 2 == 0 else "additional"
                    return -5 if item.get("metcon_priority") == preferred_tier else 0
                if movement_status == "needs_support":
                    preferred = SUPPORTED_VARIANTS.get(pattern, ())
                    if item["id"] in preferred:
                        return -100 + preferred.index(item["id"])
                if pattern in {"trunk_stability", "anti_rotation"}:
                    # Use foundational trunk control when a stability need is flagged;
                    # advanced static calisthenics remain skill options, not default rehab-like drills.
                    if item["id"] == "dead_bug":
                        return -30
                    if item["id"] in {"l_sit", "tuck_sit", "hollow_body_hold"}:
                        return 30
                if planning_goal == "mobility" and pattern == "hinge":
                    if item["id"] == "romanian_deadlift" and ({"dumbbell", "barbell", "kettlebell"} & available_equipment):
                        return -15
                    if item["id"] == "single_leg_rdl" and p["experience"] != "beginner":
                        return -10
                if planning_goal == "mobility" and pattern == "squat":
                    if item["id"] == "loaded_deep_squat" and {"dumbbell", "kettlebell"} & available_equipment:
                        return -10
                    if item["id"] == "reaching_squat":
                        return -5
                if pattern == "squat" and planning_goal in {"hypertrophy", "strength", "strength_hypertrophy"}:
                    weighted_squat_equipment = {"barbell", "dumbbell", "kettlebell"}
                    has_weighted_squat = bool(weighted_squat_equipment & available_equipment)
                    if not has_weighted_squat and p["experience"] == "advanced" and p["pistol_squat_capable"] and item["id"] == "pistol_squat":
                        return -20
                    if not has_weighted_squat and p["experience"] in {"intermediate", "advanced"} and item["id"] == "single_leg_box_squat":
                        return -20
                    if not has_weighted_squat and p["experience"] in {"intermediate", "advanced"} and item["id"] == "cossack_squat":
                        return -15
                    if item["id"] in {"back_squat", "front_squat"} and {"barbell", "rack"}.issubset(available_equipment):
                        return -10 if planning_goal == "strength" else -5
                    # Keep heel elevation out of the default choice; explicit
                    # movement decisions may still select it for technical support
                    # or quad bias.
                    if item["id"] == "heel_elevated_squat":
                        return 50
                    if "kettlebell" in available_equipment and "dumbbell" not in available_equipment:
                        if item["id"] == "squat_goblet":
                            return -12
                        if item["id"] == "dumbbell_squat_front_rack":
                            return -8
                    if "dumbbell" in available_equipment:
                        if item["id"] == "dumbbell_squat_front_rack":
                            return -12
                        if item["id"] == "squat_goblet":
                            return -10
                    if item["id"] in {"dumbbell_squat_side", "two_dumbbell_squat"}:
                        return 40
                if pattern == "lunge":
                    if session_index == 0 and item["id"] == "split_squat":
                        return -12
                    if session_index == 1 and item["id"] == "reverse_lunge":
                        return -12
                if pattern == "horizontal_push":
                    if item["id"] == "barbell_bench_press":
                        if planning_goal == "strength" and p["experience"] == "advanced":
                            return -20
                        if planning_goal == "strength_hypertrophy" and p["experience"] != "advanced":
                            return 10
                        if planning_goal == "strength" and p["experience"] != "beginner":
                            return -10 if session_index % 2 == 0 else 5
                        return 5
                    if item["id"] == "dumbbell_bench_press" and planning_goal in {"hypertrophy", "strength_hypertrophy"}:
                        return -10 if session_index % 2 == 0 else 5
                    if item["id"] == "bench_dip":
                        return 10
                    if item["id"] == "parallel_bar_dip":
                        return -5 if p["experience"] == "advanced" else 5
                    if item["id"] == "dumbbell_floor_press" and any(
                        candidate["id"] in {"push_up", "dumbbell_bench_press"} for candidate in candidates
                    ):
                        return 10
                    if item["id"] == "dumbbell_bench_press":
                        return 0 if {"dumbbell", "bench"}.issubset(available_equipment) else 5
                    if item["id"] == "push_up":
                        if planning_goal == "strength_hypertrophy" and p["experience"] != "advanced":
                            return -20
                        if planning_goal == "strength_hypertrophy" and p["experience"] == "advanced":
                            return -15 if session_index == 0 else -5
                        # Bodyweight work is a deliberate part of mixed-equipment plans,
                        # not something discarded merely because weights are available.
                        return -5 if session_index % 2 == 1 else 0
                if pattern == "conditioning" and planning_goal == "endurance":
                    if item["id"] == "box_jump_intervals":
                        return 100
                    if item["id"] in {"rower_intervals", "ski_erg_intervals", "air_bike_intervals", "sled_push", "sled_backward_drag"}:
                        return -5
                    if item["id"] == "jump_rope":
                        return -3
                if pattern == "hinge" and p["experience"] == "beginner":
                    has_loaded_hinge = bool({"dumbbell", "kettlebell", "barbell"} & available_equipment)
                    if not has_loaded_hinge and item["id"] == "supported_single_leg_rdl":
                        return -25
                    if not has_loaded_hinge and item["id"] == "bodyweight_hip_hinge":
                        return -20
                if pattern == "vertical_push" and "kettlebell" in available_equipment and item["id"] == "overhead_press":
                    return -10
                if pattern == "horizontal_pull" and planning_goal in {"hypertrophy", "strength", "strength_hypertrophy"}:
                    if planning_goal == "strength" and p["experience"] != "beginner" and item["id"] == "barbell_bent_over_row" and "barbell" in available_equipment:
                        return -10
                    if planning_goal == "hypertrophy" and session_index % 2 == 0 and item["id"] in {"dumbbell_bent_over_row"}:
                        return -10
                    if planning_goal == "hypertrophy" and session_index % 2 == 1 and item["id"] in {"band_row", "trx_row", "ring_row"}:
                        return -10
                    if session_index % 2 == 0 and item["id"] in {"dumbbell_bent_over_row"}:
                        return -5
                    if session_index % 2 == 1 and item["id"] in {"band_row", "trx_row", "ring_row"}:
                        return -5
                if pattern == "hinge":
                    has_dumbbell = "dumbbell" in available_equipment
                    has_barbell = "barbell" in available_equipment
                    if planning_goal in {"strength", "strength_hypertrophy"} and p["experience"] != "beginner" and item["id"] == "deadlift" and has_barbell:
                        return -15
                    if has_dumbbell and not has_barbell and item["id"] == "romanian_deadlift":
                        return -20
                    if p["experience"] in {"intermediate", "advanced"} and {"dumbbell", "kettlebell"} & available_equipment and item["id"] == "single_leg_rdl":
                        return -12
                    if item["id"] == "dumbbell_deadlift":
                        return 35
                    if item["id"] == "bodyweight_hip_hinge" and (has_dumbbell or has_barbell or "kettlebell" in available_equipment):
                        return 25
                    if planning_goal == "hypertrophy" and item["id"] == "romanian_deadlift":
                        return -15
                    if item["id"] in {"romanian_deadlift", "deadlift"}:
                        return -5 if set(item["equipment"]).issubset(available_equipment) else 5
                    if planning_goal == "hypertrophy" and item["id"] in {"slider_leg_curl", "long_lever_glute_bridge", "elevated_heel_hip_lift"}:
                        return -5
                    if item["id"] == "bodyweight_hip_hinge":
                        return 20 if planning_goal == "hypertrophy" else 0
                return 0

            level_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
            target_level = level_rank[p["experience"]]
            primary_purpose = GOAL_PRIMARY_PURPOSE.get(planning_goal)
            candidate = min(candidates, key=lambda item: (
                selection_priority(item),
                0 if primary_purpose and primary_purpose in item["training_purposes"] else 1,
                0 if item.get("training_role") == "main" or planning_goal not in {"hypertrophy", "strength_hypertrophy"} else 1,
                used_counts[item["id"]],
                abs(level_rank[item["level"]] - target_level),
                {"high": 0, "moderate": 1, "low": 2}[effective_loading(item)] if planning_goal in {"hypertrophy", "strength", "strength_hypertrophy"} else 0,
                item["id"],
            ))
            effective_pattern = candidate["pattern"]
            used_counts[candidate["id"]] += 1
            # Every selected exercise has an explicit component; conditioning overrides it below.
            program_component = "resistance"
            prescription_pattern = "conditioning" if pattern == "conditioning" else effective_pattern
            prescription = _prescription(
                planning_goal, p["experience"], prescription_pattern, candidate, p["session_minutes"],
                integrated_z2=(planning_goal == "fat_loss" and p["sessions_per_week"] == 2 and effective_pattern == "locomotion"),
            )
            if pattern == "conditioning":
                is_easy_metcon = planning_goal == "functional" or (
                    planning_goal == "fat_loss" and p["fat_loss_conditioning"] == "easy_metcon"
                )
                program_component = "metcon" if is_easy_metcon else "aerobic_intervals"
                conditioning_format = p["metcon_format"].upper() if is_easy_metcon else "INTERVALS"
                prescription["conditioning_format"] = conditioning_format
                if program_component == "metcon":
                    prescription["rpe_target_range"] = candidate.get("metcon_rpe_target_range", "7–8")
                if conditioning_format == "EMOM" and prescription.get("work_seconds") is not None:
                    prescription["rest_seconds"] = max(0, 60 - int(prescription["work_seconds"]))
                elif conditioning_format == "AMRAP":
                    target_en, target_sl = _amrap_target(candidate["id"], p["experience"])
                    time_cap_seconds = _amrap_time_cap_seconds(p["experience"], p["session_minutes"])
                    prescription.update({
                        "sets": 1,
                        "reps": target_en,
                        "amrap_target_sl": target_sl,
                        "amrap_time_cap_seconds": time_cap_seconds,
                        "work_seconds": None,
                        "rest_seconds": None,
                        "effort_target": "Complete quality repetitions at a repeatable pace. Rest as needed; stop or slow down before technique changes.",
                        "effort_target_sl": "Ponovitve izvajaj kakovostno in v ponovljivem tempu. Počivaj po potrebi; upočasni ali prekini, še preden se tehnika poslabša.",
                    })
            if (
                p["goal"] == "strength_hypertrophy"
                and p["experience"] == "advanced"
                and p.get("training_emphasis") == "hypertrophy"
                and effective_pattern in {"squat", "hinge"}
            ):
                # Advanced hypertrophy keeps its heavier compound range; the
                # general 10–15 rep-first rule applies to the standard pathway.
                prescription["reps"] = "6–10"
                prescription["sets"] = 3
                prescription["rest_seconds"] = 120
            movement_note = None
            symptom_report = (
                structured_decision.get("user_report", {})
                if structured_decision and isinstance(structured_decision.get("user_report"), dict)
                else {}
            )
            symptom_tolerated = (
                symptom_report.get("status") == "symptoms_reported"
                and structured_decision.get("decision") == "REGRESS"
            )
            if structured_decision and structured_decision["decision"] in {"LEARN", "REGRESS"}:
                prescription["sets"] = min(2, prescription.get("sets", 2))
                if prescription.get("rir") is not None:
                    prescription["rir"] = max(3, prescription["rir"])
                if prescription.get("rir_range") is not None:
                    prescription["rir_range"] = "3–4"
                method_id = structured_decision.get("selected_learning_method")
                method = next(
                    (item for item in PATTERN_DEFINITIONS[pattern]["learning_methods"] if item["id"] == method_id),
                    None,
                )
                if method and method.get("learning_only") is True:
                    completed_learning = (
                        "Učenje koordinacije lopatic je zaključeno. "
                        if method_id == "scapular_coordination"
                        else "Učni korak za vzorec potisk nad glavo. "
                        if pattern == "vertical_push"
                        else "Učenje potiska nad glavo z zelo lahkim bremenom je zaključeno. "
                    )
                    movement_note = (
                        completed_learning
                        + f"Zdaj začni z začetno različico: {candidate['name']}. "
                        + "Izvedi največ dve nadzorovani seriji; zahtevnost povečuj šele po ponovljivih izvedbah."
                    )
                else:
                    movement_note = (
                        f"Učni korak za vzorec {PATTERN_DEFINITIONS[pattern]['label']}: "
                        f"{method['label'] if method else candidate['name']}. "
                        "Začni z največ dvema nadzorovanima serijama; zahtevnost povečuj šele po ponovljivi izvedbi."
                    )
                movement_adaptation_events.append({
                    "pattern": pattern,
                    "action": "learning_or_regression_variant_selected",
                    "decision": structured_decision["decision"],
                    "learning_method": method_id,
                    "exercise_id": candidate["id"],
                    "exercise_name": candidate["name"],
                    "message": movement_note,
                })
            elif structured_decision and structured_decision["decision"] == "READY":
                movement_adaptation_events.append({
                    "pattern": pattern,
                    "action": "ready_for_conservative_starting_variation",
                    "message": "Dve zabeleženi kakovostni izpostavitvi potrjujeta ponovljiv začetni nadzor, ne pa tolerance na veliko breme. Program zato začne s konservativno različico; večje obremenitve zahtevajo nadaljnjo progresijo z zabeleženimi ponovitvami, RIR in odzivom na regeneracijo.",
                })
            if symptom_tolerated:
                # Mild, stable discomfort is not an automatic exclusion. Keep the
                # exact tested variant, reduce resistance, slow the tempo and
                # stay inside the tolerated range; never progress this exposure.
                prescription["sets"] = min(2, prescription.get("sets", 2))
                if prescription.get("rir") is not None:
                    prescription["rir"] = max(4, prescription["rir"])
                if prescription.get("rir_range") is not None:
                    prescription["rir_range"] = "4+"
                prescription["tempo"] = "4–1–2–0"
                prescription["tempo_description"] = (
                    "Počasen, nadzorovan tempo: 4 s spuščanje, 1 s nadzor, "
                    "2 s vračanje. Ne pospešuj izvedbe."
                )
                prescription["tempo_seconds_per_rep"] = 7
                movement_note = (
                    (movement_note + " " if movement_note else "")
                    + "Ker si navedel/-la blago nelagodje, začni z manjšo obremenitvijo "
                    "(eno stopnjo lažje oziroma lastna teža), največ dvema serijama, "
                    "tempom 4–1–2–0 in samo v amplitudi, ki ostaja tolerirana. "
                    "Če se bolečina stopnjuje, postane ostra ali spremeni gibanje, prekini."
                )
                movement_adaptation_events.append({
                    "pattern": pattern,
                    "action": "mild_symptom_load_tempo_and_rom_adjustment",
                    "exercise_id": candidate["id"],
                    "pain_during": symptom_report["regression_test"]["pain_during"],
                    "load_guidance": "reduce_one_step_or_use_bodyweight",
                    "range_guidance": "stay_within_tolerated_range",
                    "progression_allowed": False,
                    "message": movement_note,
                })
            if movement_status == "needs_support" and not symptom_tolerated:
                if pattern == "balance":
                    movement_note = "Izvedi ob stabilni opori, ki jo lahko z roko dosežeš; obseg in trajanje prilagodi tako, da ostaneta nadzorovana."
                else:
                    movement_note = "Na podlagi tvoje samoocene je izbrana lažja različica istega gibalnega vzorca. Začni z največ dvema kakovostnima serijama in ohrani vsaj 3 ponovitve v rezervi; če ni udobno, vajo prekini in preveri ustreznost."
                    prescription["sets"] = min(2, prescription.get("sets", 2))
                    if prescription.get("rir") is not None:
                        prescription["rir"] = max(3, prescription["rir"])
                    if prescription.get("rir_range") is not None:
                        prescription["rir_range"] = "3–4"
                movement_adaptation_events.append({
                    "pattern": pattern, "tasks": affected_tasks,
                    "action": "simpler_catalogue_variant_selected" if pattern != "balance" else "stable_support_cue",
                    "exercise_id": candidate["id"], "exercise_name": candidate["name"],
                    "message": movement_note,
                })
            elif movement_status == "uncertain":
                movement_note = "Pri tej nalogi nisi prepričan/-a. ATENA zato ni spreminjala izbire na podlagi ugibanja; pred prvo delovno serijo preveri, ali je različica udobna in nadzorovana. Če nisi prepričan/-a, vprašaj trenerja za lažjo možnost."
                movement_adaptation_events.append({
                    "pattern": pattern, "tasks": affected_tasks,
                    "action": "kept_selection_pending_user_clarification",
                    "exercise_id": candidate["id"], "exercise_name": candidate["name"],
                    "message": movement_note,
                })
            if planning_goal == "endurance" and effective_pattern == "locomotion":
                # Reserve time for warm-up, transitions and interval work; locomotion is a flexible aerobic block.
                    prescription["work_seconds"] = max(600, int(p["session_minutes"] * 15))
            if reduce_load and response["recovery"] == "poor" and response["difficulty"] != "hard" and response["completed"]:
                # Poor recovery alone trims only optional training cost; preserve
                # accessory and non-compound work unless the session was also hard.
                is_compound = (
                    not candidate["single_joint"]
                    and pattern not in {
                        "trunk_stability", "anti_rotation", "mobility",
                        "mobility_stretch", "conditioning", "locomotion", "hip_extension"
                    }
                )
                if is_compound and prescription.get("sets", 1) > 2:
                    prescription["sets"] -= 1
                    if prescription.get("rir") is not None:
                        prescription["rir"] = min(4, prescription["rir"] + 1)
                    prescription["rest_seconds"] += 30
                    prescription["adjustment_note"] = (
                        "Regeneracija je bila slabša, zato je zmanjšan samo del glavnega "
                        "večsklepnega volumna; ostalo delo ostaja nespremenjeno."
                    )
            elif reduce_load:
                # A "too hard" report must change the actual next prescription,
                # including aerobic and mobility work, not only its explanatory text.
                if prescription.get("sets", 1) > 2:
                    prescription["sets"] -= 1
                elif prescription.get("work_seconds") is not None:
                    floor = 300 if pattern == "locomotion" else 10
                    prescription["work_seconds"] = max(floor, int(prescription["work_seconds"] * 0.85))
                else:
                    bounds = [int(value) for value in prescription.get("reps", "").split("–") if value.isdigit()]
                    if len(bounds) == 2:
                        low, high = bounds
                        prescription["reps"] = f"{low}–{max(low, high - 2)}"
                if prescription.get("rir") is not None:
                    prescription["rir"] = min(4, prescription["rir"] + 1)
                    if prescription.get("rir_range") is not None:
                        # Display the new target, not a stale pre-adjustment range.
                        prescription["rir_range"] = str(prescription["rir"])
                prescription["rest_seconds"] += 30
                if isinstance(prescription.get("rest_range_seconds"), list):
                    prescription["rest_range_seconds"] = [
                        seconds + 30 for seconds in prescription["rest_range_seconds"]
                    ]
                prescription["adjustment_note"] = (
                    "Ker je bil zadnji trening pretežek oziroma regeneracija slabša, "
                    "je naslednji vadbeni odmerek konservativno zmanjšan. Ohrani nadzorovano izvedbo."
                )
            if movement_note:
                existing_note = prescription.get("adjustment_note")
                prescription["adjustment_note"] = movement_note + ((" " + existing_note) if existing_note else "")
            def equipment_priority(item: str) -> tuple[int, str]:
                if item in {"dumbbell", "kettlebell", "barbell", "resistance_band"}:
                    return (0, item)
                if item in {"backpack", "jump_rope", "bicycle", "rowing_machine", "ski_erg", "air_bike"}:
                    return (1, item)
                if item == "bodyweight":
                    return (2, item)
                if item in {"household_support", "household_load"}:
                    return (3, item)
                return (1, item)
            optional_equipment = sorted(
                set(candidate["equipment_any"]) & set(p["equipment"]),
                key=equipment_priority,
            )
            if candidate["equipment"]:
                optional_equipment = [item for item in optional_equipment if item != "bodyweight"]
            selected_equipment = candidate["equipment"] + optional_equipment[:1]
            regressions = safe_references(candidate["regressions"], candidate["id"], effective_pattern)
            progression_values = (
                list(candidate.get("progression_ids") or [])
                + list(candidate.get("progressions") or [])
            )
            progressions = safe_references(
                progression_values,
                candidate["id"],
                effective_pattern,
            )
            # Keep descriptive, manually reviewed steps distinct from links to
            # another catalogue exercise. They may be suggested for coach/user
            # confirmation, but must never trigger an automatic exercise swap.
            progression_id_values = set(candidate.get("progression_ids") or [])
            manual_progression_values = [
                value for value in (candidate.get("progressions") or [])
                if value not in progression_id_values
                and value not in reference_by_name
                and not any(item["id"] == value for item in reference_catalogue)
            ]
            manual_progression_notes = safe_references(
                manual_progression_values,
                candidate["id"],
                effective_pattern,
                manual_progression=True,
            )
            alternatives = [
                value for value in safe_references(candidate["alternatives"], candidate["id"], effective_pattern)
                if value not in regressions
            ]
            exercise_category = (
                "conditioning" if pattern == "conditioning"
                else "stability" if effective_pattern in {"trunk_stability", "anti_rotation"}
                else "mobility" if candidate.get("training_role") == "mobility"
                else "conditioning" if candidate.get("training_role") == "conditioning"
                else "hip_extension" if effective_pattern == "hip_extension"
                else "accessory" if candidate["single_joint"]
                else "compound"
            )
            # Only implements whose actual kilogram load is captured per set
            # count as an automatic load-progression path. Band tension is a
            # manually confirmed resistance change, not a kg-based load record.
            external_load_implements = {
                "barbell", "dumbbell", "kettlebell",
                "weight_plate", "household_load", "backpack",
            }
            has_external_load_step = bool(external_load_implements & set(selected_equipment))
            has_catalogue_variant_step = bool(candidate.get("progression_ids"))
            execution_parameters = candidate.get("execution_parameters", {})
            parameterized_steps = {
                key: {
                    "allowed": value.get("allowed", []),
                    "default": value.get("default"),
                    "readiness_requirement": value.get("single_leg_readiness") or value.get("readiness_requirement"),
                }
                for key, value in execution_parameters.items()
                if isinstance(value, dict) and len(value.get("allowed", [])) > 1
            } if isinstance(execution_parameters, dict) else {}
            progression_order = [
                "najprej postopno dodaj ponovitve znotraj predpisanega razpona",
            ]
            if has_external_load_step:
                progression_order.append(
                    "nato dodaj najmanjši razpoložljivi zunanji upor, če ostaneta tehnika in predpisani RIR ustrezna"
                )
            if has_catalogue_variant_step:
                progression_order.append(
                    "nato uporabi samo naslednjo javno aktivno, strokovno pregledano različico, ki ustreza cilju, ravni in opremi"
                )
            elif parameterized_steps:
                progression_order.append(
                    "spremeni parameter izvedbe samo po izrecni potrditvi posebnega kriterija pripravljenosti"
                )
            elif manual_progression_notes:
                progression_order.append(
                    "kataloški opis uporabi samo kot ročno potrjen korak; ne spreminjaj vaje ali upora samodejno"
                )
            else:
                progression_order.append(
                    "če ni potrjene naslednje različice ali varnega dodatnega bremena, ohrani vajo; ne izmišljaj zahtevnejše različice"
                )
            progression_order.append(
                "spreminjaj samo eno glavno spremenljivko naenkrat"
            )
            selected.append({
                "exercise_id": candidate["id"],
                "exercise_category": exercise_category,
                "program_component": program_component,
                "metcon_eligible": bool(candidate.get("metcon_eligible")),
                "metcon_priority": candidate.get("metcon_priority"),
                "metcon_requires_patterns": candidate.get("metcon_requires_patterns", []),
                "metcon_modality": candidate.get("metcon_modality"),
                "metcon_modality_label_sl": candidate.get("metcon_modality_label_sl"),
                "metcon_rpe_target_range": candidate.get("metcon_rpe_target_range"),
                "metcon_formats": candidate.get("metcon_formats", []),
                "metcon_rx_source": candidate.get("metcon_rx_source"),
                "metcon_scale_source": candidate.get("metcon_scale_source"),
                "metcon_progression_source": candidate.get("metcon_progression_source"),
                "metcon_scale": candidate.get("metcon_scale", []),
                "metcon_progression": candidate.get("metcon_progression", []),
                # Canonical product copy is English; Slovenian is a pilot-only
                # localization. Keep explicit locale fields in the API contract.
                # Keep the legacy `name` alias Slovenian for existing callers;
                # new clients must select the explicit locale field.
                "name": candidate["name"],
                "name_en": candidate["name_en"],
                "name_sl": candidate["name"],
                "pattern": effective_pattern,
                "movement_pattern": candidate["movement_pattern"],
                "training_purposes": candidate["training_purposes"],
                "stability_role": candidate["stability_role"],
                "stability_focus": candidate["stability_focus"],
                "pattern_label": PATTERN_LABELS.get(effective_pattern, effective_pattern),
                "joint_type": candidate["joint_type"],
                "loading_mode": candidate["loading_mode"],
                "loading_potential": effective_loading(candidate),
                "training_role": candidate["training_role"],
                "endurance_type": candidate.get("endurance_type"),
                "target_systems": candidate.get("target_systems", []),
                "target_regions": candidate.get("target_regions", []),
                "time_based": bool(candidate.get("time_based")),
                "mobility_strength": bool(candidate.get("mobility_strength")),
                "reps_per_side": bool(candidate.get("unilateral") or candidate.get("reps_per_side")),
                "primary_muscles": candidate["primary_muscles"],
                "secondary_muscles": candidate["secondary_muscles"],
                "equipment": selected_equipment,
                # Legacy unqualified fields remain Slovenian for compatibility.
                # New frontend code must use explicit *_en or *_sl fields.
                "cues": candidate["cues"],
                "cues_en": candidate.get("cues_en", []),
                "cues_sl": candidate["cues"],
                "execution_instructions_sl": candidate["cues"],
                "execution_instructions_en": candidate.get("cues_en", []),
                "execution_steps_sl": candidate.get("execution_steps_sl", []),
                "execution_steps_en": candidate.get("execution_steps_en") or candidate.get("cues_en", []),
                "canonical_language": candidate.get("canonical_language", "en"),
                "review_status": candidate.get("review_status", "needs_review"),
                "review_status_en": candidate.get("review_status_en", "needs_review"),
                "review_status_sl": candidate.get("review_status_sl", "needs_review"),
                "localization_status": candidate.get("localization_status", "needs_review"),
                "technique_review_status": candidate.get("technique_review_status", "needs_review"),
                "safety_review_status": candidate.get("safety_review_status", "needs_review"),
                "guidance_review": candidate.get("guidance_review", {}),
                "technique_guidance_en": candidate.get("technique_guidance_en", {}),
                "safety_guidance_en": candidate.get("safety_guidance_en", []),
                "common_errors": candidate["common_errors"],
                "common_errors_sl": candidate["common_errors"],
                "common_errors_en": candidate.get("common_errors_en", []),
                "demonstrations": _exercise_demonstrations(candidate["id"], candidate.get("demonstration_reference_id")),
                "range_of_motion": candidate.get("range_of_motion") or (candidate.get("range_of_motion_guidance_sl") or {}).get("target_range") or "",
                "range_of_motion_en": candidate.get("range_of_motion_en") or (candidate.get("technique_guidance_en") or {}).get("range_of_motion") or "",
                "range_of_motion_sl": candidate.get("range_of_motion") or (candidate.get("range_of_motion_guidance_sl") or {}).get("target_range") or "",
                "range_of_motion_guidance_sl": candidate.get("range_of_motion_guidance_sl") or {},
                "warnings": candidate["warnings"],
                "warnings_en": candidate.get("warnings_en", []),
                "warnings_sl": candidate["warnings"],
                "regressions": regressions,
                "progressions": progressions,
                "manual_progression_notes": manual_progression_notes,
                "alternatives": alternatives,
                # Machine-readable coaching criteria keep the progression logic
                # available to the application even when the UI stays minimal.
                "coaching_logic": {
                    "regress_when": [
                        "ne dosežeš spodnje meje predpisanih ponovitev z ustrezno tehniko",
                        "izgubiš nadzor, ravnotežje ali načrtovano amplitudo",
                        "predpisani RIR ni dosežen oziroma je napor previsok",
                        "pojavi se bolečina ali novo nelagodje; avtomatska progresija se ustavi",
                        "oprema ali opora ni varna oziroma je ni mogoče potrditi",
                    ],
                    "progress_when": [
                        "vse serije dosežejo zgornjo mejo ponovitev",
                        "tehnika in kontrolirana amplituda ostaneta ponovljivi",
                        "ohraniš predpisani RIR",
                        "enak uspeh se ponovi na najmanj dveh izpostavitvah in regeneracija je ustrezna",
                        "ni bolečine ali novega zaskrbljujočega simptoma",
                    ],
                    "progression_order": progression_order,
                    "progression_capabilities": {
                        "repetition_step": True,
                        "external_load_step": has_external_load_step,
                        "verified_catalogue_variant": has_catalogue_variant_step,
                        "parameterized_execution_step": bool(parameterized_steps),
                        "manual_catalogue_step": bool(manual_progression_notes),
                        "parameterized_steps": parameterized_steps,
                    },
                    "regressions": regressions,
                    "progressions": progressions,
                },
                "prescription": prescription,
                **({"movement_adaptation_note": movement_note} if movement_note else {}),
                **({
                    "coaching_note": "Ciljno pripravljalno delo za nadzor trupa, vključeno na podlagi tvoje povratne informacije. Izvedi po splošnem ogrevanju in pred glavnimi vajami."
                } if pattern == "trunk_stability" and include_stability else {}),
            })
            for muscle in candidate["primary_muscles"]:
                exposure[muscle] += prescription["sets"]

        # The session duration is an approximate envelope, not a rigid work/rest split.
        planning_budget = p["session_minutes"]

        def is_specialist_strength_item(item: dict) -> bool:
            dose = item.get("prescription") or {}
            return (
                planning_goal == "strength"
                and p["experience"] in {"intermediate", "advanced"}
                and item.get("training_role") == "main"
                and dose.get("sets") == 5
                and dose.get("reps") == "5"
                and dose.get("rir") == 2
            )

        beginner_baseline_profile = (
            p["experience"] == "beginner"
            and planning_goal in {"strength", "hypertrophy", "strength_hypertrophy"}
        )

        def is_beginner_baseline_item(item: dict) -> bool:
            return (
                beginner_baseline_profile
                and item.get("training_role") == "main"
                and item.get("pattern") in {
                    "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
                    "vertical_push", "vertical_pull", "hip_extension",
                }
            )

        # Preserve the main compound patterns; trim optional work first when needed.
        volume_adjustments = []
        while selected and _estimated_minutes(selected, warm_up_minutes) > planning_budget:
            # Remove truly optional work first; preserve the weekly movement-pattern map.
            removal_priority = ("accessory", "carry")
            removable = next(
                (next((i for i, item in enumerate(selected) if item["pattern"] == pattern), None)
                 for pattern in removal_priority
                 if any(item["pattern"] == pattern for item in selected)),
                None,
            )
            if removable is not None:
                removed = selected.pop(removable)
                missing_patterns.add(removed["pattern"])
                used_counts[removed["exercise_id"]] -= 1
                for muscle in removed["primary_muscles"]:
                    exposure[muscle] -= removed["prescription"]["sets"]
                continue

            # If the time budget is still exceeded, reduce a main compound lift
            # from three to two sets before dropping a foundational movement pattern.
            reducible = next(
                (item for item in selected
                 if item["pattern"] in {"squat", "hinge", "hip_extension", "knee_flexion", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull"}
                 and item["prescription"]["sets"] > 2
                 and not is_specialist_strength_item(item)
                 and not is_beginner_baseline_item(item)),
                None,
            )
            if reducible is not None:
                reducible["prescription"]["sets"] -= 1
                for muscle in reducible["primary_muscles"]:
                    exposure[muscle] -= 1
                volume_adjustments.append(reducible["name"])
                continue

            # Only as a last resort trim non-core additions; keep trunk control work.
            final_priority = ("vertical_push", "vertical_pull", "lunge", "anti_rotation")
            final_index = next(
                (i for pattern in final_priority
                 for i, item in enumerate(selected) if item["pattern"] == pattern),
                None,
            )
            if final_index is None:
                break
            removed = selected.pop(final_index)
            missing_patterns.add(removed["pattern"])
            used_counts[removed["exercise_id"]] -= 1
            for muscle in removed["primary_muscles"]:
                exposure[muscle] -= removed["prescription"]["sets"]

        # Approximate set-volume bands are a planning guide, not a target to chase.
        # Keep the foundational patterns; trim excess sets before removing a secondary pattern.
        session_set_cap = (
            None if (
                (planning_goal == "strength" and p["experience"] in {"intermediate", "advanced"})
                or beginner_baseline_profile
            )
            else 10 if p["session_minutes"] <= 30
            else 15 if p["session_minutes"] <= 45
            else None
        )
        if session_set_cap is not None:
            while sum(item["prescription"]["sets"] for item in selected) > session_set_cap:
                reducible = next(
                    (item for item in selected
                     if item["pattern"] in {"squat", "hinge", "hip_extension", "knee_flexion", "horizontal_push", "horizontal_pull", "vertical_push", "vertical_pull"}
                     and item["prescription"]["sets"] > 2
                     and not is_specialist_strength_item(item)),
                    None,
                )
                if reducible is not None:
                    reducible["prescription"]["sets"] -= 1
                    for muscle in reducible["primary_muscles"]:
                        exposure[muscle] -= 1
                    volume_adjustments.append(reducible["name"])
                    continue

                removal_priority = ("vertical_push", "vertical_pull", "lunge", "carry")
                removal_index = next(
                    (i for pattern in removal_priority
                     for i, item in enumerate(selected) if item["pattern"] == pattern),
                    None,
                )
                if removal_index is None:
                    break
                removed = selected.pop(removal_index)
                missing_patterns.add(removed["pattern"])
                used_counts[removed["exercise_id"]] -= 1
                for muscle in removed["primary_muscles"]:
                    exposure[muscle] -= removed["prescription"]["sets"]

        if p["session_minutes"] <= 30 and 3 <= len(selected) <= 4:
            current_work_sets = sum(item["prescription"]["sets"] for item in selected)
            if current_work_sets < 7:
                # The compact-session minimum applies to resistance work only.
                # Never add a second aerobic block/set to integrated Z2 merely
                # because the total work-set count is low.
                first_resistance = next(
                    (
                        item for item in selected
                        if item.get("program_component") == "resistance"
                        and item.get("pattern") in STRENGTH_RESISTANCE_PATTERNS
                    ),
                    None,
                )
                if first_resistance is not None:
                    first_resistance["prescription"]["sets"] += 1

        # Pair complementary compound movements into simple supersets only
        # for the non-advanced combined strength-and-muscle pathway. Advanced
        # strength and hypertrophy remain traditional straight sets.
        if planning_goal == "strength_hypertrophy" and p["experience"] != "advanced":
            pair_patterns = (
                [("squat", "horizontal_pull"), ("hinge", "horizontal_push")]
                if session_index % 2 == 0
                else [("lunge", "vertical_push"), ("hip_extension", "horizontal_push")]
            )
            paired_ids = set()
            paired_order = []
            for pattern_a, pattern_b in pair_patterns:
                first = next((item for item in selected
                              if item["pattern"] == pattern_a
                              and item["exercise_id"] not in paired_ids), None)
                second = next((item for item in selected
                               if item["pattern"] == pattern_b
                               and item["exercise_id"] not in paired_ids), None)
                if (
                    first is None or second is None
                    or first["exercise_category"] != "compound"
                    or second["exercise_category"] != "compound"
                    or first["prescription"]["sets"] != second["prescription"]["sets"]
                    or first["prescription"].get("work_seconds") is not None
                    or second["prescription"].get("work_seconds") is not None
                ):
                    continue
                group = chr(ord("A") + len(paired_order) // 2)
                for order, item in enumerate((first, second), start=1):
                    item["superset_group"] = group
                    item["superset_order"] = order
                    item["superset_transition_seconds"] = 15
                    item["superset_round_rest_seconds"] = 90
                    paired_ids.add(item["exercise_id"])
                    paired_order.append(item)
            if paired_order:
                selected[:] = paired_order + [
                    item for item in selected if item["exercise_id"] not in paired_ids
                ]

        if planning_goal == "fat_loss" and p["session_minutes"] <= 30:
            # Compact dose: preserve the session's main work and Z2 block without
            # allowing the added bodyweight patterns to exceed the time budget.
            for selected_item in selected:
                prescription = selected_item.get("prescription") or {}
                if (
                    isinstance(prescription.get("sets"), int)
                    and not is_specialist_strength_item(selected_item)
                    and not is_beginner_baseline_item(selected_item)
                ):
                    prescription["sets"] = min(prescription["sets"], 2)
                if isinstance(prescription.get("rest_seconds"), int) and not is_specialist_strength_item(selected_item):
                    prescription["rest_seconds"] = min(prescription["rest_seconds"], 60)

        estimated = _estimated_minutes(selected, warm_up_minutes)
        if estimated > p["session_minutes"]:
            exercise_names = ", ".join(item.get("name", item.get("exercise_id", "vaja")) for item in selected)
            dose_summary = []
            for item in selected:
                dose = item.get("prescription", {})
                sides = 2 if dose.get("rep_unit") == "per_side" else 1
                if dose.get("work_seconds") is not None:
                    dose_text = f"{dose.get('sets')} × {dose.get('work_seconds')} s × {sides} stran(i)"
                else:
                    dose_text = f"{dose.get('sets')} × {dose.get('reps')} ponovitev; odmor {dose.get('rest_seconds')} s"
                dose_summary.append(f"{item.get('exercise_id')}: {dose_text}")
            raise ProgramValidationError(
                f"Z razpoložljivim časom {p['session_minutes']} min ni mogoče sestaviti uravnoteženega treninga "
                f"(ocena {estimated} min; izbrane vaje: {exercise_names}; odmerek: {'; '.join(dose_summary)}). "
                "Povečaj čas ali zmanjša zahtevnost cilja."
            )
        if movement_decisions is not None:
            learning_pattern_scope = (
                set(compact_learning_patterns[session_index])
                if compact_bodyweight_beginner else set(patterns)
            )
            base_learning_records = [
                (pattern_key, record)
                for pattern_key, record in movement_decisions_by_pattern.items()
                if pattern_key in learning_pattern_scope
                and record["decision"] in {"LEARN", "REGRESS"}
                and record.get("learning_task_visible", False)
            ]
            session_learning_records = base_learning_records[:4]
            eligible_records = [
                record for pattern_key, record in movement_decisions_by_pattern.items()
                if pattern_key in patterns and record.get("decision") in {"READY", "LEARN", "REGRESS"}
            ]
            work_pattern_count = sum(not record.get("learning_task_only", False) for record in eligible_records)
            if compact_bodyweight_beginner:
                work_pattern_count = len({item["pattern"] for item in selected})
            learning_task_count = len(session_learning_records)
        else:
            session_learning_records = []
            work_pattern_count, learning_task_count = (
                (1, 0) if planning_goal == "fat_loss" and session_index >= 2 else (3, 0)
            )
            if planning_goal == "functional" and patterns and all(
                pattern == "conditioning" for pattern in patterns
            ):
                # A movement-limited profile may have only two safe MetCon
                # modalities available. Require at least two distinct options,
                # but do not force a third unsafe or unrelated movement.
                safe_metcon_count = sum(
                    item.get("program_component") == "metcon" for item in selected
                )
                work_pattern_count = max(2, min(3, safe_metcon_count))
        # A session containing only explicit learning tasks is valid; it must not
        # invent a work-set exercise merely to satisfy the exercise-count floor.
        minimum_selected_exercises = min(3, max(1, work_pattern_count)) if work_pattern_count else 0
        safely_omitted_patterns = {
            event.get("pattern")
            for event in movement_adaptation_events
            if event.get("pattern") in patterns and str(event.get("action", "")).startswith("omitted_")
        }
        if minimum_selected_exercises:
            minimum_selected_exercises = max(
                1, minimum_selected_exercises - min(2, len(safely_omitted_patterns))
            )
        if (
            len(selected) < minimum_selected_exercises
            or (not selected and not learning_task_count and work_pattern_count > 0)
        ):
            raise ProgramValidationError(
                "Za izbrane gibalne vzorce in razpoložljivo opremo ni dovolj preverjenih vaj."
            )
        # The frontend renders the session heading from these explicit fields.
        # Derive coverage from exercises actually selected for this session plus
        # visible learning tasks; never send an empty "movement focus" fallback.
        visible_learning_patterns = [
            pattern_key for pattern_key, _record in session_learning_records
        ]
        working_patterns = sorted({item["pattern"] for item in selected})
        covered_patterns = sorted(set(working_patterns) | set(visible_learning_patterns))
        foundational_patterns = {
            "squat", "hinge", "horizontal_push", "horizontal_pull",
            "vertical_push", "lunge",
        }
        covered_foundational = foundational_patterns.intersection(working_patterns)
        session_focus = (
            "movement_learning" if not selected and visible_learning_patterns
            else "full_body" if len(covered_foundational) >= 4
            else "targeted"
        )
        warm_up = _build_warm_up(warm_up_minutes, selected, language)
        plans.append({
            "session": session_index + 1,
            "session_focus": session_focus,
            "working_patterns": working_patterns,
            "covered_patterns": covered_patterns,
            "title": (f"Trening {session_index + 1} – vzdržljivost" if planning_goal == "endurance" else f"Trening {session_index + 1} – mobilnost in gibljivost" if planning_goal == "mobility" else f"Trening {session_index + 1} – funkcionalna pripravljenost" if planning_goal == "functional" else f"Trening {session_index + 1} – aerobna in kondicijska priprava" if planning_goal == "fat_loss" and session_index >= 2 else f"Trening {session_index + 1} – celotno telo"),
            "warm_up_minutes": warm_up_minutes,
            "warm_up": warm_up,
            "warm_up_range": "5–7 min" if p["session_minutes"] <= 30 else "5–10 min",
            **({"mobility_block": mobility_block} if mobility_block else {}),
            **({"camera_coordination_block": camera_coordination_block} if camera_coordination_block else {}),
            "exercise_count": len(selected),
            "work_sets": sum(item["prescription"]["sets"] for item in selected),
            "estimated_minutes": estimated,
            "available_minutes": p["session_minutes"],
            "volume_adjustments": volume_adjustments,
            **({
                "conditioning_block": {
                    "format": next(
                        (item["prescription"].get("conditioning_format", "INTERVALS")
                         for item in selected
                         if item.get("program_component") in {"metcon", "aerobic_intervals"}),
                        "EMOM",
                    ),
                    "exercise_ids": [
                        item["exercise_id"] for item in selected
                        if item.get("program_component") in {"metcon", "aerobic_intervals"}
                    ],
                    "time_cap_seconds": max(
                        (item["prescription"].get("amrap_time_cap_seconds", 0) for item in selected
                         if item.get("program_component") == "metcon"),
                        default=0,
                    ) or None,
                    "rounds": (
                        None
                        if any(item["prescription"].get("conditioning_format") == "AMRAP" for item in selected)
                        else max(
                            (item["prescription"]["sets"] for item in selected
                             if item.get("program_component") in {"metcon", "aerobic_intervals"}),
                            default=0,
                        )
                    ),
                    "work_seconds": [
                        item["prescription"].get("work_seconds")
                        for item in selected
                        if item.get("program_component") in {"metcon", "aerobic_intervals"}
                    ],
                    "rest_seconds": [
                        item["prescription"].get("rest_seconds")
                        for item in selected
                        if item.get("program_component") in {"metcon", "aerobic_intervals"}
                    ],
                    "rotation": (
                        "complete_quality_rounds"
                        if any(item["prescription"].get("conditioning_format") == "AMRAP" for item in selected)
                        else "alternate_exercises_each_minute"
                        if any(item.get("program_component") == "metcon" for item in selected)
                        and len([item for item in selected if item.get("program_component") == "metcon"]) > 1
                        else "repeat_same_exercise"
                    ),
                    "note": (
                        "Complete the prescribed repetitions for each movement in sequence, then repeat quality rounds until the time cap. "
                        "Rest as needed; the goal is controlled, repeatable work, not the highest score."
                        if any(item["prescription"].get("conditioning_format") == "AMRAP" for item in selected)
                        else "Alternate the selected movements, one per minute, then repeat the sequence. Keep every interval controlled; "
                        "movement quality comes before the number of rounds."
                        if any(item.get("program_component") == "metcon" for item in selected)
                        else "Perform the selected aerobic modality for the prescribed work and recovery intervals."
                    ),
                }
            } if any(item.get("program_component") in {"metcon", "aerobic_intervals"} for item in selected) else {}),
            "learning_tasks": [
                {
                    "movement_pattern": pattern_key,
                    "task_id": PATTERN_DEFINITIONS[pattern_key]["task_id"],
                    "method_id": record.get("selected_learning_method"),
                    "method": next(
                        (item["label"] for item in PATTERN_DEFINITIONS[pattern_key]["learning_methods"]
                         if item["id"] == record.get("selected_learning_method")),
                        "Izvedi izbrano učno metodo.",
                    ),
                    "description": next(
                        (item["description"] for item in PATTERN_DEFINITIONS[pattern_key]["learning_methods"]
                         if item["id"] == record.get("selected_learning_method")),
                        "",
                    ),
                    **(
                        {"learning_protocol": PATTERN_DEFINITIONS[pattern_key]["learning_protocol"]}
                        if pattern_key == "squat"
                        else {}
                    ),
                    "exercise_id": record.get("resolved_exercise_id"),
                    "demonstration_videos": _learning_task_videos(
                        pattern_key,
                        record.get("selected_learning_method"),
                        record.get("resolved_exercise_id"),
                    ),
                    "decision": record["decision"],
                }
                for pattern_key, record in session_learning_records
            ],
            "exercises": selected,
        })

    all_selected = [item for session in plans for item in session["exercises"]]
    total_sets = sum(item["prescription"]["sets"] for item in all_selected)
    timed_work_seconds = sum(
        (item["prescription"].get("work_seconds") or 0) * item["prescription"]["sets"] * (2 if item["prescription"].get("rep_unit") == "per_side" else 1)
        for item in all_selected
    ) + sum(
        session.get("conditioning_block", {}).get("time_cap_seconds", 0)
        for session in plans
        if session.get("conditioning_block", {}).get("format") == "AMRAP"
    )
    endurance_work_seconds: Counter[str] = Counter()
    for item in all_selected:
        if item.get("endurance_type") and item["prescription"].get("work_seconds") is not None:
            endurance_work_seconds[item["endurance_type"]] += item["prescription"]["work_seconds"] * item["prescription"]["sets"] * (2 if item["prescription"].get("rep_unit") == "per_side" else 1)
    pattern_session_frequency: Counter[str] = Counter()
    pattern_work_sets: Counter[str] = Counter()
    for session in plans:
        session_patterns_seen: set[str] = set()
        for item in session["exercises"]:
            report_pattern = "conditioning" if item.get("program_component") in {"metcon", "aerobic_intervals"} else item["pattern"]
            if report_pattern not in session_patterns_seen:
                pattern_session_frequency[report_pattern] += 1
                session_patterns_seen.add(report_pattern)
            pattern_work_sets[report_pattern] += item["prescription"]["sets"]
    # Timed conditioning, aerobic locomotion, mobility and power work are
    # tracked separately; they are not interchangeable with resistance sets.
    non_resistance_patterns = {
        "conditioning", "locomotion", "mobility", "mobility_stretch",
        "balance", "coordination", "jump", "hinge_power",
    }
    def is_resistance_item(item: dict) -> bool:
        return (
            item.get("program_component") not in {"metcon", "aerobic_intervals", "aerobic_base"}
            and item["pattern"] not in non_resistance_patterns
        )
    # Muscle-set exposure for strength/hypertrophy reporting includes resistance
    # work only. Keep all-work exposure separately for transparency.
    primary_muscle_sets: Counter[str] = Counter()
    secondary_muscle_sets: Counter[str] = Counter()
    all_work_primary_muscle_sets: Counter[str] = Counter()
    all_work_secondary_muscle_sets: Counter[str] = Counter()
    for item in all_selected:
        sets = item["prescription"]["sets"]
        for muscle in item.get("primary_muscles", []):
            all_work_primary_muscle_sets[muscle] += sets
            if is_resistance_item(item):
                primary_muscle_sets[muscle] += sets
        for muscle in item.get("secondary_muscles", []):
            all_work_secondary_muscle_sets[muscle] += sets
            if is_resistance_item(item):
                secondary_muscle_sets[muscle] += sets
    estimated_muscle_exposure = {
        muscle: round(primary_muscle_sets[muscle] + 0.5 * secondary_muscle_sets[muscle], 1)
        for muscle in sorted(set(primary_muscle_sets) | set(secondary_muscle_sets))
    }
    horizontal_push_sets = pattern_work_sets["horizontal_push"]
    vertical_push_sets = pattern_work_sets["vertical_push"]
    horizontal_pull_sets = pattern_work_sets["horizontal_pull"]
    vertical_pull_sets = pattern_work_sets["vertical_pull"]
    total_push_sets = horizontal_push_sets + vertical_push_sets
    total_pull_sets = horizontal_pull_sets + vertical_pull_sets
    knee_dominant_sets = pattern_work_sets["squat"] + pattern_work_sets["lunge"]
    hip_dominant_sets = pattern_work_sets["hinge"] + pattern_work_sets["hip_extension"]
    resistance_items = [item for item in all_selected if is_resistance_item(item)]
    resistance_primary_sets: Counter[str] = Counter()
    resistance_secondary_sets: Counter[str] = Counter()
    for item in resistance_items:
        sets = item["prescription"]["sets"]
        resistance_primary_sets.update({muscle: sets for muscle in item.get("primary_muscles", [])})
        resistance_secondary_sets.update({muscle: sets for muscle in item.get("secondary_muscles", [])})
    resistance_work_sets = sum(item["prescription"]["sets"] for item in resistance_items)
    conditioning_interval_sets = sum(
        item["prescription"]["sets"] for item in all_selected
        if item.get("program_component") in {"metcon", "aerobic_intervals"} or item["pattern"] == "conditioning"
    )
    aerobic_work_blocks = sum(
        item["prescription"]["sets"] for item in all_selected
        if item["pattern"] == "locomotion" and item.get("program_component") != "aerobic_intervals"
    )
    aerobic_work_seconds = sum(
        item["prescription"].get("work_seconds", 0) * item["prescription"]["sets"]
        * (2 if item["prescription"].get("rep_unit") == "per_side" else 1)
        for item in all_selected
        if item["pattern"] == "locomotion" and item.get("program_component") != "aerobic_intervals"
    )
    conditioning_work_seconds = sum(
        item["prescription"].get("work_seconds", 0) * item["prescription"]["sets"]
        * (2 if item["prescription"].get("rep_unit") == "per_side" else 1)
        for item in all_selected
        if (item.get("program_component") in {"metcon", "aerobic_intervals"} or item["pattern"] == "conditioning")
        and item["prescription"].get("conditioning_format") != "AMRAP"
    ) + sum(
        session.get("conditioning_block", {}).get("time_cap_seconds", 0)
        for session in plans
        if session.get("conditioning_block", {}).get("format") == "AMRAP"
    )
    power_work_sets = sum(
        item["prescription"]["sets"] for item in all_selected
        if item["pattern"] in {"jump", "hinge_power"} and item.get("program_component") != "metcon"
    )

    # Keep the weekly totals auditable at session level. This supports
    # subsequent recovery-spacing checks without assuming that sessions are
    # scheduled on specific weekdays.
    per_session_volume = []
    for session in plans:
        session_primary: Counter[str] = Counter()
        session_secondary: Counter[str] = Counter()
        session_all_work_primary: Counter[str] = Counter()
        session_all_work_secondary: Counter[str] = Counter()
        session_patterns: Counter[str] = Counter()
        session_resistance_primary: Counter[str] = Counter()
        session_resistance_secondary: Counter[str] = Counter()
        session_resistance_sets = 0
        session_conditioning_sets = 0
        session_aerobic_blocks = 0
        session_aerobic_seconds = 0
        session_conditioning_seconds = 0
        session_power_sets = 0
        for item in session["exercises"]:
            sets = item["prescription"]["sets"]
            pattern = item["pattern"]
            report_pattern = "conditioning" if item.get("program_component") in {"metcon", "aerobic_intervals"} else pattern
            session_patterns[report_pattern] += sets
            for muscle in item.get("primary_muscles", []):
                session_all_work_primary[muscle] += sets
            for muscle in item.get("secondary_muscles", []):
                session_all_work_secondary[muscle] += sets
            if is_resistance_item(item):
                session_resistance_sets += sets
                for muscle in item.get("primary_muscles", []):
                    session_primary[muscle] += sets
                    session_resistance_primary[muscle] += sets
                for muscle in item.get("secondary_muscles", []):
                    session_secondary[muscle] += sets
                    session_resistance_secondary[muscle] += sets
            elif item.get("program_component") in {"metcon", "aerobic_intervals"} or pattern == "conditioning":
                session_conditioning_sets += sets
                if item["prescription"].get("conditioning_format") != "AMRAP":
                    session_conditioning_seconds += item["prescription"].get("work_seconds", 0) * sets * (
                        2 if item["prescription"].get("rep_unit") == "per_side" else 1
                    )
            elif pattern == "locomotion" and item.get("program_component") != "aerobic_intervals":
                session_aerobic_blocks += sets
                session_aerobic_seconds += item["prescription"].get("work_seconds", 0) * sets * (
                    2 if item["prescription"].get("rep_unit") == "per_side" else 1
                )
            elif pattern in {"jump", "hinge_power"}:
                session_power_sets += sets
        if session.get("conditioning_block", {}).get("format") == "AMRAP":
            session_conditioning_seconds += session["conditioning_block"].get("time_cap_seconds", 0)
        session_hp = session_patterns["horizontal_push"]
        session_vp = session_patterns["vertical_push"]
        session_hpull = session_patterns["horizontal_pull"]
        session_vpull = session_patterns["vertical_pull"]
        session_knee = session_patterns["squat"] + session_patterns["lunge"]
        session_hip = session_patterns["hinge"] + session_patterns["hip_extension"]
        per_session_volume.append({
            "session": session["session"],
            "total_work_sets": sum(item["prescription"]["sets"] for item in session["exercises"]),
            "resistance_work_sets": session_resistance_sets,
            "conditioning_interval_sets": session_conditioning_sets,
            "aerobic_work_blocks": session_aerobic_blocks,
            "aerobic_work_seconds": session_aerobic_seconds,
            "conditioning_work_seconds": session_conditioning_seconds,
            "power_work_sets": session_power_sets,
            "resistance_primary_muscle_sets": dict(session_resistance_primary),
            "resistance_secondary_muscle_sets": dict(session_resistance_secondary),
            "primary_muscle_sets": dict(session_primary),
            "secondary_muscle_sets": dict(session_secondary),
            "all_work_primary_muscle_sets": dict(session_all_work_primary),
            "all_work_secondary_muscle_sets": dict(session_all_work_secondary),
            "pattern_work_sets": dict(session_patterns),
            "push_pull": {
                "total_push_sets": session_hp + session_vp,
                "total_pull_sets": session_hpull + session_vpull,
                "push_to_pull_ratio": round((session_hp + session_vp) / (session_hpull + session_vpull), 2)
                    if session_hpull + session_vpull else None,
            },
            "knee_hip_dominance": {
                "knee_dominant_sets": session_knee,
                "hip_dominant_sets": session_hip,
                "knee_to_hip_ratio": round(session_knee / session_hip, 2) if session_hip else None,
            },
        })

    # Phase 4: expose recovery-relevant overlap between the generated session
    # templates. Session order is not a calendar: without chosen weekdays the
    # generator must not claim that a particular number of hours has elapsed.
    high_fatigue_patterns = {
        "squat", "lunge", "hinge", "hip_extension", "jump", "hinge_power",
    }
    for session in per_session_volume:
        session["recovery_profile"] = {
            "primary_muscles": sorted(session["primary_muscle_sets"]),
            "secondary_muscles": sorted(session["secondary_muscle_sets"]),
            "high_fatigue_patterns": sorted(
                pattern for pattern in high_fatigue_patterns
                if session["pattern_work_sets"].get(pattern, 0) > 0
            ),
            "conditioning_interval_sets": session["conditioning_interval_sets"],
            "aerobic_work_blocks": session["aerobic_work_blocks"],
            "power_work_sets": session["power_work_sets"],
        }

    between_session_recovery = []
    for previous, following in zip(per_session_volume, per_session_volume[1:]):
        previous_profile = previous["recovery_profile"]
        following_profile = following["recovery_profile"]
        shared_primary = sorted(
            set(previous_profile["primary_muscles"])
            & set(following_profile["primary_muscles"])
        )
        shared_secondary = sorted(
            set(previous_profile["secondary_muscles"])
            & set(following_profile["secondary_muscles"])
        )
        shared_high_fatigue_patterns = sorted(
            set(previous_profile["high_fatigue_patterns"])
            & set(following_profile["high_fatigue_patterns"])
        )
        conditioning_adjacent_to_resistance = bool(
            (previous["conditioning_interval_sets"] and following["resistance_work_sets"])
            or (following["conditioning_interval_sets"] and previous["resistance_work_sets"])
        )
        if len(shared_primary) >= 2 or len(shared_high_fatigue_patterns) >= 2:
            overlap_level = "high"
        elif shared_primary or shared_secondary or shared_high_fatigue_patterns or conditioning_adjacent_to_resistance:
            overlap_level = "moderate"
        else:
            overlap_level = "low"
        guidance = (
            "Med tema treningoma načrtuj ustrezno regeneracijo prekrivajočih se mišičnih skupin; "
            "po potrebi vstavi dan počitka ali lahko aktivno regeneracijo."
            if overlap_level == "high" else
            "Preveri počutje in kakovost izvedbe; če je naslednja enota blizu ali so mišice še utrujene, "
            "zmanjšaj obremenitev ali vstavi lažji dan."
            if overlap_level == "moderate" else
            "Prekrivanje je majhno; razporeditev je praviloma primerna za nadaljnje preverjanje."
        )
        between_session_recovery.append({
            "previous_session": previous["session"],
            "next_session": following["session"],
            "overlap_level": overlap_level,
            "shared_primary_muscles": shared_primary,
            "shared_secondary_muscles": shared_secondary,
            "shared_high_fatigue_patterns": shared_high_fatigue_patterns,
            "conditioning_adjacent_to_resistance": conditioning_adjacent_to_resistance,
            "calendar_gap_known": False,
            "guidance": guidance,
        })

    weekly_volume_audit = {
        "primary_muscle_sets": dict(primary_muscle_sets),
        "secondary_muscle_sets": dict(secondary_muscle_sets),
        "estimated_muscle_exposure": estimated_muscle_exposure,
        "secondary_set_weight": 0.5,
        "resistance_work_sets": resistance_work_sets,
        "conditioning_interval_sets": conditioning_interval_sets,
        "aerobic_work_blocks": aerobic_work_blocks,
        "aerobic_work_seconds": aerobic_work_seconds,
        "conditioning_work_seconds": conditioning_work_seconds,
        "power_work_sets": power_work_sets,
        "resistance_primary_muscle_sets": dict(resistance_primary_sets),
        "resistance_secondary_muscle_sets": dict(resistance_secondary_sets),
        "all_work_primary_muscle_sets": dict(all_work_primary_muscle_sets),
        "all_work_secondary_muscle_sets": dict(all_work_secondary_muscle_sets),
        "per_session": per_session_volume,
        "between_session_recovery": between_session_recovery,
        "interpretation": "Sekundarna izpostavljenost je informativna ocena, ne enakovredna neposredni delovni seriji. Podatki so namenjeni pregledu razporeditve, ne samodejnemu določanju optimalnega volumna.",
        "push_pull": {
            "horizontal_push_sets": horizontal_push_sets,
            "vertical_push_sets": vertical_push_sets,
            "horizontal_pull_sets": horizontal_pull_sets,
            "vertical_pull_sets": vertical_pull_sets,
            "total_push_sets": total_push_sets,
            "total_pull_sets": total_pull_sets,
            "push_to_pull_ratio": round(total_push_sets / total_pull_sets, 2) if total_pull_sets else None,
        },
        "knee_hip_dominance": {
            "knee_dominant_sets": knee_dominant_sets,
            "hip_dominant_sets": hip_dominant_sets,
            "knee_to_hip_ratio": round(knee_dominant_sets / hip_dominant_sets, 2) if hip_dominant_sets else None,
        },
    }
    weekly_volume_audit["methodology_v2_1_reference"] = _build_methodology_volume_reference(
        estimated_muscle_exposure, p["experience"]
    )
    # Coach-led equipment discovery: do not silently omit pulling from a
    # strength programme when the profile has not yet described a safe setup.
    # A pull-up bar is not treated as a horizontal row, and a band is not safe
    # unless a purpose-built anchor is confirmed.
    profile_equipment = set(p["equipment"])
    has_safe_horizontal_pull_setup = bool(
        {"barbell", "suspension_trainer", "gymnastic_rings"} & profile_equipment
        or ("two_implements" in profile_equipment and bool({"dumbbell", "kettlebell"} & profile_equipment))
        or {"resistance_band", "anchor_point"}.issubset(profile_equipment)
    )
    has_safe_vertical_pull_setup = (
        "pull_up_bar" in profile_equipment
        and (
            p["experience"] != "beginner"
            or "resistance_band" in profile_equipment
            or {"barbell", "rack"}.issubset(profile_equipment)
        )
    )
    if planning_goal in (STRENGTH_RESISTANCE_GOALS | {"functional", "general_fitness"}) and (
        not has_safe_horizontal_pull_setup or not has_safe_vertical_pull_setup
    ):
        missing_pull_options = []
        if not has_safe_horizontal_pull_setup:
            missing_pull_options.append("horizontal_pull")
        if not has_safe_vertical_pull_setup:
            missing_pull_options.append("vertical_pull")
        movement_adaptation_events.append({
            "pattern": "pull",
            "action": "coach_prompt_pull_options",
            "missing_patterns": missing_pull_options,
            "message_sl": (
                "Za celovit razvoj hrbta preveriva še možnosti pritega. Za horizontalni priteg lahko uporabiš "
                "veslanje z drogom ali parom ročk/kettlebellov, elastiko z namenskim varnim sidriščem ali "
                "pravilno nameščen TRX/obroče. Za vertikalni priteg potrebuješ varen drog doma ali v parku. "
                "Za začetnika sam drog morda ne zadošča: preveriva, ali že zmoreš nadzorovan zgib ali imaš "
                "elastiko za asistenco oziroma ustrezno stojalo za varno pomoč stopal. "
                "Povej, do katerih možnosti imaš dostop. Če jih trenutno nimaš, pritega ne bom nadomestila z "
                "neustrezno vajo, ampak bom jasno označila omejitev."
            ),
            "message_en": (
                "Let's check your pulling options to make the programme more complete. Horizontal pulling can "
                "use a barbell or pair of dumbbells/kettlebells, a resistance band with a purpose-built secure "
                "anchor, or correctly installed suspension trainer/rings. Vertical pulling needs a secure "
                "pull-up bar at home or in a park. For a beginner, the bar alone may not be enough: confirm "
                "controlled pull-up ability or access to a band or suitable rack setup for assistance. "
                "Tell ATENA which options you can access. If none are available, "
                "the pull is clearly marked as a limitation rather than replaced with an unsuitable exercise."
            ),
        })

    all_programme_exercises = [
        item for session in plans for item in session["exercises"]
    ]
    available_equipment_for_gate = profile_equipment | {"bodyweight"}
    schedule_and_equipment_ok = (
        len(plans) == p["sessions_per_week"]
        and all(
            session["estimated_minutes"] <= session["available_minutes"]
            for session in plans
        )
        and all(
            set(item.get("equipment", [])).issubset(available_equipment_for_gate)
            for item in all_programme_exercises
        )
    )
    if not schedule_and_equipment_ok:
        schedule_status = "blocked"
        schedule_detail = "Čas, pogostost ali izbrana oprema niso skladni s profilom."
    else:
        schedule_status = "passed"
        schedule_detail = "Cilj, pogostost, trajanje in oprema so skladni s profilom."

    selected_main_patterns = {
        item["pattern"] for item in all_programme_exercises
        if item.get("program_component") == "resistance"
        and item.get("training_role") == "main"
    }
    screened_patterns = set(movement_decisions_by_pattern) | set(movement_status_by_pattern)
    if not (movement_decisions_by_pattern or movement_summary):
        movement_status = "review_required"
        movement_detail = "Pred potrditvijo programa je potrebna ocena gibalne pripravljenosti."
    elif not selected_main_patterns.issubset(screened_patterns):
        movement_status = "limited"
        movement_detail = "Nekateri delovni vzorci nimajo popolne ocene pripravljenosti."
    else:
        movement_status = "passed"
        movement_detail = "Izbrane delovne vaje so preverjene glede na razpoložljive odločitve o gibanju."

    coverage_status = "limited" if missing_patterns else "passed"
    coverage_detail = (
        "Nekateri vzorci so izpuščeni in morajo biti uporabniku prikazani kot omejitev: "
        + ", ".join(sorted(missing_patterns))
        if missing_patterns else
        "Načrtovani vzorci so pokriti."
    )

    main_resistance_items = [
        item for item in all_programme_exercises
        if item.get("program_component") == "resistance"
        and item.get("training_role") == "main"
    ]
    metcon_items = [
        item for item in all_programme_exercises
        if item.get("program_component") == "metcon"
    ]
    effort_ok = (
        all(
            item.get("prescription", {}).get("rpe_target") is not None
            or item.get("prescription", {}).get("rpe_target_range")
            for item in main_resistance_items
        )
        and all(
            item.get("prescription", {}).get("rpe_target_range") == "7–8"
            for item in metcon_items
        )
    )
    effort_status = "passed" if effort_ok else "blocked"
    effort_detail = (
        "Delovne serije imajo ciljni RPE; MetCon uporablja RPE 7–8."
        if effort_ok else
        "Delovna intenzivnost nima popolnega ciljnega RPE."
    )

    recovery_levels = [
        item.get("overlap_level")
        for item in between_session_recovery
    ]
    if "high" in recovery_levels:
        recovery_status = "review_required"
        recovery_detail = "Med zaporednimi vadbami je veliko prekrivanja; potrebna je presoja regeneracije."
    elif "moderate" in recovery_levels:
        recovery_status = "limited"
        recovery_detail = "Med vadbami je zmerno prekrivanje; preveri počutje in razporeditev."
    else:
        recovery_status = "passed"
        recovery_detail = "Ni zaznanega velikega prekrivanja; koledarski razmik še vedno ni znan."

    demonstrations_ok = all(
        any(
            demo.get("content_scope") in {
                "exact_exercise_demonstration",
                "exact_learning_method_demonstration",
            }
            for demo in item.get("demonstrations", [])
        )
        for item in all_programme_exercises
    )
    demonstration_status = "passed" if demonstrations_ok else "review_required"
    demonstration_detail = (
        "Vse izbrane delovne vaje imajo natančno demonstracijo."
        if demonstrations_ok else
        "Za eno ali več izbranih vaj je treba ročno potrditi natančno demonstracijo."
    )

    scaling_ok = all(
        item.get("regressions")
        and (
            item.get("progressions")
            or item.get("manual_progression_notes")
            or (item.get("coaching_logic") or {}).get("progression_capabilities")
        )
        for item in all_programme_exercises
    )
    scaling_status = "passed" if scaling_ok else "review_required"
    scaling_detail = (
        "Izbrane vaje imajo opredeljeno regresijo in pot napredovanja."
        if scaling_ok else
        "Pri eni ali več vajah je treba dopolniti oziroma pregledati skaliranje."
    )

    no_session_duplicates = all(
        len([item["exercise_id"] for item in session["exercises"]])
        == len({item["exercise_id"] for item in session["exercises"]})
        for session in plans
    )
    required_structure_ok = all(
        item.get("exercise_id")
        and item.get("name")
        and item.get("pattern")
        and isinstance(item.get("prescription"), dict)
        for item in all_programme_exercises
    )
    consistency_status = (
        "review_required" if no_session_duplicates and required_structure_ok
        else "blocked"
    )
    consistency_detail = (
        "Struktura in podvajanje sta preverjena; semantična skladnost navodil še vedno zahteva vsebinski pregled."
        if consistency_status == "review_required" else
        "Program vsebuje podvojene vaje ali manjkajoča obvezna polja."
    )
    quality_checks = [
        {"id": "profile_equipment_schedule", "status": schedule_status, "label_sl": "Cilj, oprema, čas in pogostost", "label_en": "Goal, equipment, time and frequency", "detail_sl": schedule_detail, "detail_en": "Goal, frequency, duration and selected equipment are checked against the profile."},
        {"id": "movement_readiness", "status": movement_status, "label_sl": "Gibalna pripravljenost", "label_en": "Movement readiness", "detail_sl": movement_detail, "detail_en": "Selected working patterns are checked against available movement-readiness decisions."},
        {"id": "pattern_coverage", "status": coverage_status, "label_sl": "Pokritost gibalnih vzorcev", "label_en": "Pattern coverage", "detail_sl": coverage_detail, "detail_en": "Missing patterns are reported as limitations, not silently replaced."},
        {"id": "volume_intensity", "status": effort_status, "label_sl": "Volumen in intenzivnost", "label_en": "Volume and intensity", "detail_sl": effort_detail, "detail_en": "Work sets carry an RPE target; MetCon uses the approved RPE 7–8 range."},
        {"id": "recovery", "status": recovery_status, "label_sl": "Regeneracija", "label_en": "Recovery", "detail_sl": recovery_detail, "detail_en": "Overlap between consecutive sessions is checked; actual calendar gaps are not inferred."},
        {"id": "demonstrations", "status": demonstration_status, "label_sl": "Demonstracije", "label_en": "Demonstrations", "detail_sl": demonstration_detail, "detail_en": "Each selected exercise must have an exact approved demonstration."},
        {"id": "scaling", "status": scaling_status, "label_sl": "Regresije in progresije", "label_en": "Regressions and progressions", "detail_sl": scaling_detail, "detail_en": "Selected exercises must have supported scaling and progression guidance."},
        {"id": "instruction_consistency", "status": consistency_status, "label_sl": "Podvajanje in skladnost navodil", "label_en": "Duplication and instruction consistency", "detail_sl": consistency_detail, "detail_en": "Duplicate exercises and missing fields are checked; semantic contradictions still require human review."},
    ]
    hard_quality_failure = any(
        item["status"] == "blocked" for item in quality_checks
    )
    has_quality_limitations = any(
        item["status"] in {"limited", "review_required"}
        for item in quality_checks
    )
    quality_gate_status = (
        "blocked" if hard_quality_failure
        else "passed_with_limitations" if has_quality_limitations
        else "passed"
    )
    quality_gate = {
        "status": quality_gate_status,
        "complete": quality_gate_status == "passed",
        "summary_sl": (
            "Program je blokiran in ga ne uporabljaj kot dokončanega."
            if quality_gate_status == "blocked" else
            "Program ni potrjen kot dokončan. Pred uporabo preveri navedene omejitve in preglede."
            if quality_gate_status == "passed_with_limitations" else
            "Program je uspešno prestal avtomatsko preverjanje kakovosti."
        ),
        "summary_en": (
            "The programme is blocked and must not be treated as complete."
            if quality_gate_status == "blocked" else
            "The programme is not approved as complete. Review the listed limitations before use."
            if quality_gate_status == "passed_with_limitations" else
            "The programme passed the automated quality checks."
        ),
        "issues_sl": [
            item["label_sl"] for item in quality_checks
            if item["status"] != "passed"
        ],
        "issues_en": [
            item["label_en"] for item in quality_checks
            if item["status"] != "passed"
        ],
        "checks": quality_checks,
    }

    functional_skill_audit = (
        _build_functional_skill_audit(plans)
        if planning_goal == "functional" else None
    )
    canonical_goal = normalize_goal(p["goal"])
    program = {
        "program_version": "3.1.0",
        "language": language,
        "canonical_language": "en",
        "camera_coordination_add_on_applied": camera_coordination_exercise is not None,
        "quality_gate": quality_gate,
        **({"functional_skill_audit": functional_skill_audit} if functional_skill_audit else {}),
        "goal_framework": CANONICAL_GOALS[canonical_goal],
        "nutrition_guidance": list(CANONICAL_GOALS[canonical_goal].get("nutrition_guidance", [])),
        "movement_adaptation": {
            "source": (
                "structured_six_pattern_decisions"
                if movement_decisions_by_pattern else "self_reported_movement_assessment"
            ),
            "is_diagnosis": False,
            "automatic_progression": "learning_checklist_alone_does_not_trigger_capacity_development",
            "events": movement_adaptation_events,
            "summary": movement_summary,
            "structured_decisions": movement_decisions_by_pattern,
        } if movement_summary is not None or movement_decisions_by_pattern or movement_adaptation_events else None,
        "goal": p["goal"],
        "training_emphasis": p["training_emphasis"],
        "metcon_format": p["metcon_format"],
        "experience": p["experience"],
        "sessions_per_week": p["sessions_per_week"],
        "session_minutes": p["session_minutes"],
        "methodology": {
            "exercise_source": "verified_catalogue_only",
            "compound_first": True,
            "single_joint_accessories": p["include_accessories"],
            "training_emphasis": p["training_emphasis"],
            "exercise_scaling": "Vsaka vaja ima označen potencial obremenitve, vlogo, zahteve glede opreme in stopnjevanje. Nizko obremenljive učne vaje niso privzeta glavna izbira za hipertrofijo.",
            "equipment_policy": "Brez uteži ne pomeni brez običajnih stabilnih gospodinjskih opor. Stol, kavč, miza, stopnica, brisača ali palica so dovoljeni le, kadar jih profil izrecno vključuje in so varni za uporabo.",
            "endurance_policy": "Vzdržljivost je ločen cilj; aerobne aktivnosti, intervali in mišična vzdržljivost so označeni ločeno.",
            "mobility_policy": "Mobilnost vključuje aktivne gibalne vaje, kontrolirano gibanje v končnih amplitudah in razvoj moči skozi čim večji nadzorovan in toleriran obseg (npr. predklon z nevtralno hrbtenico/RDL, ATG izpadni počep, Cossack squat in obremenjeni globoki počep), ne samo pasivnega raztezanja.",
            "fat_loss_policy": "Pri dveh treningih tedensko ohrani oba treninga moči za ohranitev mišične mase in v vsak trening vključi neprekinjen aerobni dražljaj v območju Z2. Trajanje prilagodi razpoložljivemu času. Pri treh ali štirih treningih ohrani dva treninga moči, dodatne enote pa so namenjene aerobnemu delu. MetCon naj bo nadzorovan, ne maksimalen in ne na račun tehnike ali regeneracije. Za zmanjšanje telesne maščobe je potreben vzdržen energijski primanjkljaj; vadba sama ga ne zagotavlja.",
            "experience_adaptation": (
                "Vzdržljivost: začetnik gradi predvsem enakomeren aerobni obseg v pogovornem tempu; intervale uvajaj postopno. Naprednejši lahko kombinira daljše aerobne enote, intervale in mišično vzdržljivost, vendar ne vsega maksimalno v isti vadbi."
                if planning_goal == "endurance" else
                "Hujšanje: ohrani kakovostna treninga moči kot osnovo, aerobno delo dodajaj glede na razpoložljiv čas in regeneracijo. Ne povečuj obsega vadbe zgolj zato, da bi porabil čim več kalorij."
                if planning_goal == "fat_loss" else
                "Mobilnost: začetnik začne z aktivnimi, podprtimi in kontroliranimi gibi. Napredovanje temelji na kakovosti, postopnem povečevanju neboleče amplitude in sposobnosti ustvarjanja sile v novih položajih; ne na siljenju v končni obseg."
                if planning_goal == "mobility" else
                "Začetnik: prednost imajo učenje osnovnih gibalnih vzorcev, nadzorovana amplituda in ponovljiva tehnika. Pri glavnih delovnih vajah za splošni Strength + Muscle Mass začni s 3 serijami po 8–12 ponovitev in približno 3 ponovitvami v rezervi; pri enostranskih vajah uporabi 2 seriji. Bremena ne povečuj, dokler tehnika in amplituda nista ponovljivi."
                if p["experience"] == "beginner" else
                "Intermediate: pri splošnem Strength + Muscle Mass uporablja približno 8–15 ponovitev; pri enostranskih vajah ohrani 2 seriji. Advanced: pri splošnem delu uporablja ustrezno individualiziran razpon; ločena specializacija specifične jakosti lahko uporablja protokol 5×5 z višjo relativno obremenitvijo in daljšimi odmori. Pri hipertrofiji je učinkovit širši razpon približno 6–30 ponovitev, če so serije dovolj blizu odpovedi in tehnika ostane kakovostna."
            ),
            "tempo": (
                "Cilj treninga in oznaka izkušenosti ne nadomeščata preverjanja motoričnega nadzora. Večina dinamičnih vaj za moč in mišično maso uporablja tempo 2–1–1–0. Pri mišični vzdržljivosti z manjšim bremenom in približno 15 ali več ponovitvami uporabljamo 1–0–1–0. Pri eksplozivnih vajah številčnega tempa ne zapisujemo: gib mora biti mehansko učinkovit, hiter po namenu in ves čas nadzorovan. Mobilnostne in aerobne naloge imajo preprosto navodilo za ritem oziroma nadzor. Šest učnih nalog ohrani svoje potrjene učne protokole."
            ),
            "range_of_motion": "Pri vsaki vaji uporabi največjo amplitudo, ki jo omogočata gibljivost in nadzor. Amplitudo postopno razvijaj; ne žrtvuj položaja, stabilnosti ali neboleče izvedbe. Pri mobilnosti kombiniraj aktivno gibanje in moč skozi razpoložljivo amplitudo.",
            "progression": ("Pri aerobni vzdržljivosti postopno povečuj trajanje ali obseg, nato po potrebi intenzivnost; pri intervalih spreminjaj le eno spremenljivko naenkrat. Ohraniti moraš ponovljivo tehniko in regeneracijo."
                if planning_goal == "endurance" else
                "Pri hujšanju ohrani ali postopno izboljšuj delovne obremenitve pri vajah za moč, da podpreš ohranitev mišične mase. Kondicijski obseg povečuj postopno; ne kompenziraj prehrane z nenadnim povečanjem treninga."
                if planning_goal == "fat_loss" else
                "Pri mobilnosti postopno povečuj nadzorovan obseg, kakovost končnega položaja in sposobnost ustvarjanja sile v njem. Ne sili v globino in ne napreduj skozi bolečino."
                if planning_goal == "mobility" else
                "Ko pri vseh serijah dosežeš zgornjo mejo ponovitev in ohraniš predpisano rezervo ter tehniko, povečaj dražljaj postopno: najprej obremenitev, če je na voljo; sicer težjo različico, daljši vzvod ali večjo nadzorovano amplitudo. Hitrost ni samodejna stopnja napredovanja: hitrejšo oziroma eksplozivno namero uvedi šele po ponovljivem obvladovanju giba skozi celotno tolerirano amplitudo v najmanj dveh primerljivih izpostavitvah in po izrecni strokovni potrditvi. Samoocena READY ali oznaka naprednih izkušenj sami po sebi ne dokazujeta obvladovanja. Če tehnika, simptomi ali regeneracija odstopajo, obdrži ali zmanjša zahtevnost."
            ),
            "deload": "Razbremenitev se ne določa avtomatično po koledarju; uporabi jo ob vztrajnem slabšanju zmogljivosti, regeneracije ali kakovosti izvedbe.",
            "last_session_adjustment": "reduce_sets_increase_reserve" if reduce_load else ("hold_pending_two_comparable_exposures" if response and response["difficulty"] == "easy" else "maintain"),
        },
        "feedback_applied": response,
        "sessions": plans,
        "weekly_summary": {
            "total_work_sets": total_sets,
            "exercise_frequency": dict(used_counts),
            "primary_muscle_set_exposure": (
                dict(primary_muscle_sets)
                if planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "fat_loss"} else {}
            ),
            "secondary_muscle_set_exposure": (
                dict(secondary_muscle_sets)
                if planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "fat_loss"} else {}
            ),
            "estimated_muscle_exposure": (
                estimated_muscle_exposure
                if planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "fat_loss"} else {}
            ),
            "weekly_volume_audit": weekly_volume_audit,
            **({"functional_skill_audit": functional_skill_audit} if functional_skill_audit else {}),
            "time_based_work_seconds": timed_work_seconds,
            "endurance_type_work_seconds": dict(endurance_work_seconds),
            "pattern_session_frequency": dict(pattern_session_frequency),
            "pattern_work_sets": dict(pattern_work_sets),
            "unfilled_patterns": sorted(missing_patterns),
        },
        "limitations_en": [
            "Session duration is an estimate; reserve about 5–10 minutes for warm-up and adjust the remaining time to exercise pace, rest and complexity.",
            "Stability exercises are not automatic filler in a strength or hypertrophy plan; include them when feedback identifies a specific control need.",
            "The exercise catalogue does not assess medical conditions. Have relevant symptoms and restrictions reviewed by an appropriate professional before exercise selection.",
            "Weekly muscle-group exposure from multi-joint exercises is not the same as the number of direct work sets for each muscle.",
        ] + (
            [
                "The following movement patterns are not included: "
                + ", ".join(PATTERN_LABELS_EN.get(pattern, pattern.replace("_", " ")) for pattern in sorted(missing_patterns))
                + ". ATENA has not substituted a different movement. The omission may reflect available equipment, movement readiness, profile exclusions or session time. To include these patterns, review equipment, reassess readiness or adjust session duration."
            ]
            if missing_patterns else []
        ) + (
            [
                "The following patterns are practice-only in this programme and are not prescribed as resistance work sets: "
                + ", ".join(PATTERN_LABELS_EN.get(pattern, pattern.replace("_", " ")) for pattern in practice_only_patterns)
                + ". Complete the guided learning tasks, then reassess readiness before adding these patterns as work sets."
            ]
            if compact_bodyweight_beginner else []
        ) + (
            [
                "Effective horizontal pulling (rowing) is not included because no safe setup could be confirmed without suitable equipment. Choose a bilateral barbell or dumbbell/kettlebell row, a resistance band with a purpose-built secure anchor, or a correctly installed suspension trainer/ring setup. A pull-up bar alone does not provide a horizontal row."
            ]
            if not has_safe_horizontal_pull_setup and planning_goal in (STRENGTH_RESISTANCE_GOALS | {"functional", "general_fitness"})
            else []
        ) + (
            [
                "Vertical pulling is not included because no secure pull-up bar was confirmed. A home or park bar can be an option; use band or foot assistance only when the exact setup and exercise variation are verified."
            ]
            if not has_safe_vertical_pull_setup and planning_goal in (STRENGTH_RESISTANCE_GOALS | {"functional", "general_fitness"})
            else []
        ) + (
            [
                "Long-term strength and muscle-mass development is limited without external resistance. This programme uses suitable unilateral and tempo variations where possible; additional resistance will eventually be useful for continued progression."
            ]
            if planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"}
            and not ({"barbell", "dumbbell", "kettlebell"} & available_equipment)
            else []
        ),
        "limitations": [
            "Čas treninga je okviren; ogrevanje traja približno 5–10 minut, preostanek pa se prilagodi tempu, odmorom in zahtevnosti vaj.",
            "Stabilizacijske vaje niso privzeti dodatek k hipertrofiji; vključijo se ciljno, kadar povratna informacija pokaže težavo z nadzorom trupa.",
            "Ocena trajanja je približek; dejanski čas je odvisen od hitrosti izvedbe, menjave opreme in individualnih odmorov.",
            "Katalog ne ocenjuje zdravstvenih stanj. Omejitve in simptome mora pred izbiro vaj pregledati trener oziroma ustrezen zdravstveni strokovnjak.",
            "Tedenska izpostavljenost mišičnih skupin pri večsklepnih vajah ni enaka številu neposrednih delovnih serij za posamezno mišico.",
        ] + (
            [
                "V tem programu niso vključeni naslednji gibalni vzorci: "
                + ", ".join(PATTERN_LABELS.get(pattern, pattern) for pattern in sorted(missing_patterns))
                + ". ATENA jih ni nadomestila z drugo vrsto giba. Izpust je lahko posledica razpoložljive opreme, gibalne ocene, izključitev v profilu ali časovne omejitve. "
                + "Če želiš te vzorce vključiti, preveri opremo, ponovno oceni izvedbo ali prilagodi trajanje treninga."
            ]
            if missing_patterns else []
        ) + (
            [
                "Učinkovitega horizontalnega potega (veslanja) trenutno ni mogoče vključiti, ker brez ustrezne opreme ni bila potrjena varna izvedba. Izberi obojeročno veslanje z drogom ali parom ročk/kettlebellov, elastiko z namenskim varnim sidriščem ali pravilno nameščen TRX oziroma obroče. Sam drog za zgibe ne omogoča horizontalnega veslanja."
            ]
            if not has_safe_horizontal_pull_setup and planning_goal in (STRENGTH_RESISTANCE_GOALS | {"functional", "general_fitness"})
            else []
        ) + (
            [
                "Vertikalni priteg ni vključen, ker ni bil potrjen varen drog za zgibe. Možnost je drog doma ali v parku; asistenco z elastiko ali stopali uporabi le, če sta konkretna postavitev in različica preverjeni."
            ]
            if not has_safe_vertical_pull_setup and planning_goal in (STRENGTH_RESISTANCE_GOALS | {"functional", "general_fitness"})
            else []
        ) + (
            [
                "Brez zunanjih bremen je dolgoročno povečevanje moči in mišične mase omejeno. Program zato uporablja zahtevnejše enonožne in tempo različice; za nadaljnjo progresijo bo sčasoma koristna dodatna obremenitev."
            ]
            if planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"}
            and not ({"barbell", "dumbbell", "kettlebell"} & available_equipment)
            else []
        ),
    }
    program["quality_gate"] = _build_program_quality_gate(
        p, plans, all_selected, weekly_volume_audit, missing_patterns,
        practice_only_patterns, movement_adaptation_events, planning_goal, language,
        functional_skill_audit,
    )
    if not program["quality_gate"]["can_display"]:
        blocking_details = [
            check["id"] + ": " + "; ".join(check.get("details", []))
            for check in program["quality_gate"]["checks"] if check["blocking"]
        ]
        raise ProgramSafetyBlock(
            "Program Quality Gate ni prestal vseh obveznih kontrol: "
            + ", ".join(program["quality_gate"]["blocking_checks"])
            + " | " + " | ".join(blocking_details)
        )
    return program
