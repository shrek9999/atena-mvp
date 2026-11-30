"""Deterministic, catalogue-backed training-program generator with Phase 5 quality rules."""
from __future__ import annotations

from collections import Counter
from typing import Any

from training.catalogue import get_exercises
from training.goals import CANONICAL_GOALS, normalize_goal
from training.movement_assessment import (
    MovementAssessmentError, SUPPORTED_VARIANTS, SYMPTOM_REGRESSION_VARIANTS, TASK_PATTERNS,
    assess_movement_competence,
)
from training.movement_coaching import (
    PATTERN_DEFINITIONS, VALID_DECISIONS, MovementCoachingError, get_exercise_options,
    validate_symptom_regression_report, get_method_english, get_pattern_english,
)
from training.video_demonstrations import get_video_demonstrations

# Reviewed English coaching copy for deterministic programme explanations.
_TEMPO_DESCRIPTION_EN = {
    "Zadrži blag do zmeren razteg, dihaj sproščeno in ne sili v končni položaj.": "Hold a mild to moderate stretch, breathe comfortably and do not force the end position.",
    "3 s nadzorovan povratek iz končne amplitude · 1 s stabilen nadzor v razpoložljivem končnem položaju · 2 s aktivna vrnitev · brez sunkov ali siljenja.": "3 seconds to return from the end of the range under control · 1 second of stable control in the available end position · 2 seconds for the active return · no bouncing or forcing.",
    "Aktivno raziskuj razpoložljivo amplitudo brez sunkov in prisiljevanja.": "Actively explore the available range of motion without bouncing or forcing the movement.",
    "Ohrani enakomeren ritem in intenzivnost, ki ustreza predpisanemu cilju.": "Maintain a steady rhythm and an intensity appropriate to the prescribed goal.",
    "Nadzorovan začetni položaj; dvig oziroma odriv izvedi hitro in tehnično čisto; med ponovitvami se ponastavi.": "Establish a controlled starting position; lift or push explosively with sound technique; reset between repetitions.",
    "Najprej kakovost in nadzor; hitrost ali doseg povečuj šele, ko je izvedba ponovljiva.": "Prioritize movement quality and control; increase speed or range only when execution is repeatable.",
    "2 s izteg oziroma odmik · 1 s nadzor · 2 s vrnitev · 1 s ponastavitev.": "2 seconds to extend or move away · 1 second of control · 2 seconds to return · 1 second to reset.",
    "Ohrani ponovljiv ritem intervala; intenzivnost prilagodi cilju in kakovosti izvedbe.": "Maintain a repeatable interval rhythm; adjust intensity to the goal and quality of execution.",
    "Hodi z naravnim, nadzorovanim korakom; ohrani stabilen trup in breme ob telesu.": "Walk with a natural, controlled stride; keep your trunk stable and the load close to your body.",
    "Nadzorovan spust skozi uporabno amplitudo in aktivna, tekoča vrnitev. Tempo prilagodi vaji; ne sili v počasnost ali hitrost na račun nadzora.": "Lower through a useful range under control and return actively and smoothly. Match the tempo to the exercise; do not force slowness or speed at the expense of control.",
    "3 s nadzorovan spust · 1 s nadzor v izbranem položaju · 2 s nadzorovana vrnitev · brez sunkov in izgube položaja.": "3 seconds for a controlled lowering phase · 1 second of control in the selected position · 2 seconds for a controlled return · no bouncing or loss of position.",
    "Počasen, nadzorovan tempo: 4 s spuščanje, 1 s nadzor, 2 s vračanje. Ne pospešuj izvedbe.": "Use a slow, controlled tempo: 4 seconds lowering, 1 second holding control and 2 seconds returning. Do not speed up the movement.",
}
_ADJUSTMENT_NOTE_EN = {
    "Regeneracija je bila slabša, zato je zmanjšan samo del glavnega večsklepnega volumna; ostalo delo ostaja nespremenjeno.": "Recovery was poorer, so only part of the main compound-exercise volume has been reduced; the remaining work is unchanged.",
    "Ker je bil zadnji trening pretežek oziroma regeneracija slabša, je naslednji vadbeni odmerek konservativno zmanjšan. Ohrani nadzorovano izvedbo.": "Because the previous session felt too hard or recovery was poorer, the next training dose has been conservatively reduced. Keep every repetition controlled.",
    "Ker je bil zadnji trening prelahek, je delovni interval podaljšan za majhen korak. Ohrani predpisano ciljno intenzivnost.": "Because the previous session felt too easy, the work interval has been increased by a small step. Maintain the prescribed target intensity.",
    "Ker je bil zadnji trening prelahek, je cilj naslednjič nekoliko višji: dodaj eno kakovostno ponovitev na serijo. Breme povečaj šele, ko večkrat dosežeš zgornjo mejo z ustrezno rezervo in tehniko.": "Because the previous session felt too easy, the next target is slightly higher: add one good-quality repetition per set. Increase the load only after repeatedly reaching the top of the range with the intended reserve and sound technique.",
}
_PATTERN_LABELS_EN = {
    "squat": "squat", "lunge": "lunge", "hinge": "hip hinge",
    "horizontal_push": "horizontal push", "horizontal_pull": "horizontal pull",
    "vertical_push": "overhead push", "vertical_pull": "vertical pull",
    "hip_extension": "hip extension", "carry": "loaded carry",
    "trunk_stability": "trunk stability", "anti_rotation": "anti-rotation",
    "balance": "balance", "coordination": "coordination",
    "conditioning": "conditioning", "locomotion": "locomotion",
    "mobility": "mobility", "mobility_stretch": "stretching",
}
_EVENT_MESSAGE_EN = {
    "mild_symptom_load_tempo_and_rom_adjustment": "Mild discomfort was reported. The same tested variation is retained with a lighter load, no more than two sets, a controlled 4–1–2–0 tempo and only the tolerated range of motion. Do not progress this exposure. Stop if pain increases, becomes sharp or changes the movement.",
    "simpler_catalogue_variant_selected": "Based on your movement self-assessment, an easier version of the same movement pattern has been selected. Start with no more than two quality sets and keep at least three repetitions in reserve. Stop if the movement is uncomfortable or cannot be controlled.",
    "stable_support_cue": "Use stable support within reach. Adjust the range and duration so the movement remains controlled.",
    "kept_selection_pending_user_clarification": "Your response for this task was uncertain, so ATENA has not changed the exercise based on a guess. Before the first working set, check that the variation is comfortable and controlled. If unsure, ask a coach for an easier option.",
    "ready_for_light_loaded_start": "The movement pattern has been demonstrated with repeatable control. Begin with a light to moderate load (RIR 3–4). Increase the load only after two well-tolerated exposures.",
    "learning_tasks_deferred_to_later_sessions": "Learning tasks have been scheduled for later training sessions. They remain separate from loaded exercise in this session.",
    "learning_or_regression_variant_selected": "A learning or regression variation has been selected for this movement pattern. Follow the listed setup and control requirements before adding load.",
    "learning_task_only": "This movement pattern remains in the learning phase without working sets. Repeat the short learning task and check the movement-control criteria.",
    "omitted_no_equipment_compatible_learning_variant": "This movement pattern is omitted because the available equipment does not support a safe, verified learning variation. It can be reassessed when suitable equipment or another safe option is available.",
    "omitted_unassessable_pending_reassessment": "This movement pattern is omitted because there is not yet enough reliable information about its execution. Reassess it or choose an appropriate easier learning variation.",
    "omitted_pending_symptom_review": "This movement pattern is omitted because pain or discomfort was reported during the related task. ATENA has not automatically replaced it. Clarify the symptoms before including it.",
    "omitted_no_verified_supported_variant": "No verified easier variation is available with the selected equipment, so this movement pattern has been omitted rather than guessed.",
    "fallback_loaded_patterns_added": "Fewer than three foundational movement patterns have confirmed readiness, so ATENA temporarily uses other suitable loaded exercises and conditioning. Unconfirmed patterns are not loaded; they can be added gradually after reassessment.",
    "omitted_no_conservative_starting_variant": "The basic movement pattern felt comfortable in the self-report, but the catalogue does not offer a verified conservative starting variation with the available equipment. ATENA will not guess tolerance to a heavy load.",
}


def _english_pattern_labels(patterns: list[str]) -> str:
    return ", ".join(_PATTERN_LABELS_EN.get(item, item.replace("_", " ")) for item in patterns)


def _event_message_english(event: dict) -> str | None:
    """Return reviewed English event copy; never guess-translate safety messages."""
    action = event.get("action")
    base = _EVENT_MESSAGE_EN.get(action)
    if base is None:
        return None
    patterns = event.get("patterns") or ([event.get("pattern")] if event.get("pattern") else [])
    labels = _english_pattern_labels(patterns)
    if action == "ready_for_light_loaded_start" and labels:
        return f"Movement patterns confirmed with repeatable control: {labels}. {base}"
    if action == "learning_tasks_deferred_to_later_sessions" and labels:
        return f"Learning tasks for {labels} have been scheduled for later sessions. They remain separate from loaded exercise in this session."
    return base




def _learning_task_videos(pattern: str, method_id: str | None, exercise_id: str | None) -> list[dict]:
    """Prefer exact method/exercise videos; allow a clearly generic pattern demo as fallback."""
    exact = []
    if method_id:
        exact = get_video_demonstrations(learning_method_id=method_id)
        exact = [video for video in exact if video.get("movement_pattern") == pattern]
    if not exact and exercise_id:
        exact = get_video_demonstrations(exercise_id=exercise_id)
        exact = [video for video in exact if video.get("movement_pattern") == pattern]
    if exact:
        return exact
    if pattern == "squat":
        return [
            video for video in get_video_demonstrations(movement_pattern=pattern)
            if video.get("exercise_id") is None
            and video.get("learning_method_id") is None
            and video.get("content_scope") == "general_squat_demonstration"
        ]
    return []

SUPPORTED_GOALS = {"hypertrophy", "strength", "strength_hypertrophy", "fat_loss", "weight_management", "general_fitness", "functional", "power", "endurance", "mobility"}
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
GOAL_PRIMARY_PURPOSE = {
    "strength": "strength",
    "hypertrophy": "hypertrophy",
    "strength_hypertrophy": "strength",
    "fat_loss": "strength",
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
    canonical_goal = normalize_goal(goal)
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
    # Strength and hypertrophy are one public goal for less-experienced users.
    # Advanced users may specialize; legacy explicit goal IDs remain compatible.
    if level != "advanced" or canonical_goal != "strength_hypertrophy":
        training_emphasis = "balanced"
    elif "training_emphasis" not in profile and goal in {"strength", "hypertrophy"}:
        training_emphasis = goal
    pistol_squat_capable = profile.get("pistol_squat_capable", False)
    if not isinstance(pistol_squat_capable, bool):
        raise ProgramValidationError("pistol_squat_capable mora biti true ali false.")
    return {
        **profile,
        "goal": canonical_goal,
        "pistol_squat_capable": pistol_squat_capable,
        "sessions_per_week": sessions,
        "session_minutes": duration,
        "equipment": sorted(set(equipment) | {"bodyweight"}),
        "excluded_exercise_ids": set(exclusions),
        "excluded_patterns": set(excluded_patterns),
        "include_accessories": accessories,
        "training_emphasis": training_emphasis,
    }


def _session_patterns(session_index: int, sessions: int, goal: str, include_accessories: bool = False, include_stability: bool = False, experience: str = "intermediate", session_minutes: int = 60) -> list[str]:
    """Compact full-body templates; trunk-control work is added only when feedback supports it."""
    if goal == "fat_loss" and sessions >= 3 and session_index >= 2:
        # Two resistance-focused full-body days remain the foundation. Additional days
        # add a short aerobic/conditioning session rather than more lifting volume.
        return ["locomotion"]
    if goal == "functional":
        # Every session combines four resistance patterns with a distinct
        # conditioning slot. Learning one pattern must not turn the whole
        # session into a movement-drill circuit.
        if session_index == 0:
            patterns = ["squat", "hinge", "horizontal_push", "vertical_pull", "conditioning"]
        else:
            patterns = ["lunge", "vertical_push", "horizontal_pull", "carry", "conditioning"]
        if include_stability:
            patterns.insert(0, "trunk_stability")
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
    base = ["squat", "hinge", "horizontal_push", "horizontal_pull"]
    if goal == "fat_loss":
        # Keep resistance as the foundation and condition in both sessions.
        # For 30-minute sessions use three resistance patterns plus conditioning;
        # longer sessions can accommodate an additional loaded pattern.
        if session_minutes <= 30:
            patterns = (
                ["squat", "hinge", "horizontal_push", "conditioning"]
                if session_index == 0 else
                ["lunge", "vertical_push", "horizontal_pull", "conditioning"]
            )
        elif session_index == 0:
            patterns = ["squat", "hinge", "horizontal_push", "hip_extension", "conditioning"]
        else:
            patterns = ["lunge", "vertical_push", "horizontal_pull", "vertical_pull", "conditioning"]
        if include_stability:
            patterns.insert(0, "trunk_stability")
        return patterns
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
    if goal == "fat_loss":
        patterns.append("conditioning")
    if include_stability:
        patterns.insert(0, "trunk_stability")
    if goal == "power":
        patterns += ["jump", "hinge_power"]
    if include_accessories and session_index == 1:
        # Add direct accessory work only when it fits; retain the vertical-pull
        # exposure rather than replacing a foundational movement pattern.
        if len(patterns) < 6:
            patterns.append("accessory")
    return patterns


def _prescription(goal: str, level: str, pattern: str, exercise: dict, session_minutes: int = 60) -> dict:
    """Prescribe by goal, training age and movement class; beginners build skill first."""
    unilateral = bool(exercise.get("unilateral"))
    is_stability = pattern in {"trunk_stability", "anti_rotation"}
    is_power = pattern in {"jump", "hinge_power"}
    rir_range = None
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
    elif goal == "fat_loss" and pattern == "locomotion":
        duration = {"beginner": "20 min", "intermediate": "25 min", "advanced": "30 min"}[level]
        sets, reps, rir, rest = 1, duration, None, 0
    elif goal == "fat_loss" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        sets = (4 if session_minutes <= 30 else 6) if level == "beginner" else (6 if session_minutes <= 30 else 8) if level == "intermediate" else (8 if session_minutes <= 30 else 10)
        if kind == "aerobic":
            reps, rir, rest = "1 min", None, 30
        elif kind == "anaerobic":
            reps, rir, rest = "15–20 s", None, 40
        else:
            reps, rir, rest = "20–30 s", None, 30
    elif goal == "functional" and pattern == "conditioning":
        # A meaningful, repeatable MetCon/interval block; scale by experience and time.
        sets = (4 if session_minutes <= 30 else 6) if level == "beginner" else (6 if session_minutes <= 30 else 8) if level == "intermediate" else (8 if session_minutes <= 30 else 10)
        reps, rir = "1", None
        kind = exercise.get("endurance_type")
        rest = 45 if kind == "aerobic" else 30
    elif goal == "functional" and pattern == "locomotion":
        # When no suitable machine or movement-ready MetCon option exists,
        # brisk walking intervals provide a scalable conditioning alternative.
        sets = {"beginner": 4, "intermediate": 6, "advanced": 8}[level]
        reps, rir, rest = "30–45 s", None, 30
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
            sets, reps, rir, rest = 2, "8–12", 3, 90
        elif pattern in {"hip_extension", "carry"}:
            sets, reps, rir, rest = 2, "10–15", 3, 75
        else:
            sets, reps, rir, rest = 3, "8–12", 3, 120 if pattern in {"squat", "hinge"} else 90
        rir_range = "2–3"
    elif level == "intermediate" and goal in {"strength", "hypertrophy", "strength_hypertrophy"}:
        # Preserve the agreed practical base dose for less-experienced lifters;
        # exercise selection and tempo provide the next level of technical demand.
        if pattern in {"lunge"} or unilateral:
            sets, reps, rir, rest = 2, "8–12", 3, 90
        elif pattern in {"vertical_push", "vertical_pull"}:
            sets, reps, rir, rest = 2, "8–12", 3, 90
        elif pattern in {"hip_extension", "carry"}:
            sets, reps, rir, rest = 2, "10–15", 3, 75
        else:
            sets, reps, rir, rest = 3, "8–12", 3, 120 if pattern in {"squat", "hinge"} else 90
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
                sets, reps, rir, rest = 2, "8–12", 3, 90
            elif pattern in {"hip_extension", "carry"}:
                sets, reps, rir, rest = 2, "10–15", 3, 75
            else:
                sets, reps, rir, rest = 3, "8–12", 3, 90
        elif goal in {"hypertrophy", "fat_loss"}:
            if pattern in {"squat", "hinge"}:
                sets, reps, rir, rest = 3, "8–12", 3, 120
            elif pattern == "lunge" or unilateral:
                sets, reps, rir, rest = 2, "8–10", 3, 90
            elif pattern in {"vertical_push", "vertical_pull"}:
                sets, reps, rir, rest = 2, "10–15", 3, 90
            elif pattern in {"hip_extension", "carry"}:
                sets, reps, rir, rest = 2, "12–15", 3, 75
            else:
                sets, reps, rir, rest = 3, "10–15", 3, 90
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
        if pattern == "squat":
            sets, reps, rir, rest = (5, "5", 2, 180) if level == "advanced" else (3, "5–8", 2, 180)
        elif pattern == "hinge":
            sets, reps, rir, rest = (3, "3–5", 2, 210) if level == "advanced" else (3, "5–8", 2, 180)
        elif is_stability:
            sets, reps, rir, rest = 2, "10–15", 3, 60
        elif pattern in {"carry", "hip_extension"}:
            sets, reps, rir, rest = 2, "8–12", 3, 75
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
    elif goal in {"hypertrophy", "fat_loss"}:
        if goal in {"hypertrophy", "strength_hypertrophy"} and pattern == "accessory":
            sets, reps, rir, rest = (3, "10–20", 2, 60) if level == "advanced" else (2, "12–15", 2, 60)
        elif pattern in {"squat", "hinge"}:
            sets, reps, rir, rest = 3, "6–10", (2 if level != "beginner" else 3), 120 if level == "advanced" else 90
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
    if pattern == "carry":
        carry_seconds = {"beginner": 20, "intermediate": 30, "advanced": 40}[level]
        sets = 2 if level != "advanced" else 3
        reps, rir, rest = f"{carry_seconds} s", (3 if level != "advanced" else 2), 60
    if pattern == "mobility_stretch":
        tempo, tempo_description, tempo_seconds = "zadržanje", "Zadrži blag do zmeren razteg, dihaj sproščeno in ne sili v končni položaj.", 0
    elif goal == "mobility" and exercise.get("mobility_strength"):
        tempo, tempo_description, tempo_seconds = (
            "3–1–2–0",
            "3 s nadzorovan povratek iz končne amplitude · 1 s stabilen nadzor v razpoložljivem končnem položaju · 2 s aktivna vrnitev · brez sunkov ali siljenja.",
            6,
        )
    elif goal == "mobility" or pattern == "mobility":
        tempo, tempo_description, tempo_seconds = "kontrolirano", "Aktivno raziskuj razpoložljivo amplitudo brez sunkov in prisiljevanja.", 4
    elif goal == "endurance" or (goal == "fat_loss" and pattern in {"locomotion", "conditioning"}):
        tempo, tempo_description, tempo_seconds = "ritmično", "Ohrani enakomeren ritem in intenzivnost, ki ustreza predpisanemu cilju.", 0
    elif is_power:
        tempo, tempo_description, tempo_seconds = "1–0–X–0", "Nadzorovan začetni položaj; dvig oziroma odriv izvedi hitro in tehnično čisto; med ponovitvami se ponastavi.", 3
    elif pattern in {"balance", "coordination"}:
        tempo, tempo_description, tempo_seconds = "kontrolirano", "Najprej kakovost in nadzor; hitrost ali doseg povečuj šele, ko je izvedba ponovljiva.", 0
    elif is_stability:
        tempo, tempo_description, tempo_seconds = "2–1–2–1", "2 s izteg oziroma odmik · 1 s nadzor · 2 s vrnitev · 1 s ponastavitev.", 6
    elif goal == "functional" and pattern in {"conditioning", "locomotion"}:
        tempo, tempo_description, tempo_seconds = "ritmično", "Ohrani ponovljiv ritem intervala; intenzivnost prilagodi cilju in kakovosti izvedbe.", 0
    elif pattern == "carry":
        tempo, tempo_description, tempo_seconds = "ritmično", "Hodi z naravnim, nadzorovanim korakom; ohrani stabilen trup in breme ob telesu.", 0
    elif goal == "functional":
        tempo, tempo_description, tempo_seconds = (
            "2–0–1–0",
            "Nadzorovan spust skozi uporabno amplitudo in aktivna, tekoča vrnitev. Tempo prilagodi vaji; ne sili v počasnost ali hitrost na račun nadzora.",
            3,
        )
    else:
        # Controlled default for strength and hypertrophy work.
        tempo, tempo_description, tempo_seconds = (
            "3–1–2–0",
            "3 s nadzorovan spust · 1 s nadzor v izbranem položaju · 2 s nadzorovana vrnitev · brez sunkov in izgube položaja.",
            6,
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
    prescription["tempo_description_en"] = _TEMPO_DESCRIPTION_EN.get(tempo_description)
    if session_minutes <= 30 and pattern in {
        "squat", "hinge", "lunge", "horizontal_push", "horizontal_pull",
        "vertical_push", "vertical_pull", "hip_extension",
    }:
        # Keep the agreed slow learning tempo; fit short sessions by reducing
        # volume and rest, never by rushing the movement.
        prescription["sets"] = min(2, prescription["sets"])
        prescription["rest_seconds"] = min(60, prescription["rest_seconds"])
    if pattern == "carry":
        carry_seconds = {"beginner": 20, "intermediate": 30, "advanced": 40}[level]
        prescription.update({
            "reps": f"{carry_seconds} s",
            "work_seconds": carry_seconds,
            "rir": 3 if level != "advanced" else 2,
            "time_label": "nošenja",
            "effort_target": "Uporabi breme, ki omogoča stabilno hojo in vsaj 3 ponovitve v rezervi; zaključi interval, preden se spremeni drža ali korak.",
        })
    elif exercise.get("id") == "l_sit":
        prescription.update({"reps": "8–15 s", "work_seconds": 12, "time_label": "zadržanja"})
    elif exercise.get("time_based") and pattern in {"trunk_stability", "anti_rotation"}:
        prescription.update({"reps": "8–15 s", "work_seconds": 10, "time_label": "zadržanja"})
    elif pattern == "coordination":
        prescription.update({"work_seconds": 12, "time_label": "koordinacijskega intervala"})
    if goal == "fat_loss" and pattern == "locomotion":
        duration_by_level = (
            {"beginner": 900, "intermediate": 1200, "advanced": 1380}
            if session_minutes <= 30
            else {"beginner": 1200, "intermediate": 1500, "advanced": 1800}
        )
        duration_seconds = duration_by_level[level]
        prescription.update({
            "sets": 1,
            "work_seconds": duration_seconds,
            "time_label": "daljše aerobne aktivnosti",
            "effort_target": "Zmeren pogovorni tempo; primerna je tudi hitra hoja v klanec. Končaj z občutkom, da bi lahko nadaljeval še nekaj minut.",
        })
    elif goal == "fat_loss" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        work_seconds = 60 if kind == "aerobic" else (18 if kind == "anaerobic" else 25)
        prescription.update({"work_seconds": work_seconds, "time_label": "kratek kondicijski interval", "effort_target": "Nadzorovana intenzivnost; ne izvajaj maksimalno in ne žrtvuj tehnike."})
    elif goal == "functional" and pattern == "conditioning":
        kind = exercise.get("endurance_type")
        work_seconds = (
            {"beginner": 35, "intermediate": 45, "advanced": 50}[level]
            if kind == "aerobic" else
            {"beginner": 15, "intermediate": 20, "advanced": 25}[level]
            if kind == "anaerobic" else
            {"beginner": 25, "intermediate": 30, "advanced": 35}[level]
        )
        prescription.update({
            "work_seconds": work_seconds,
            "time_label": "intervala",
            "effort_target": "Zmeren do zahtevnejši, vendar ponovljiv napor; končaj interval, preden se poslabšata tehnika ali nadzor dihanja.",
        })
    elif goal == "functional" and pattern == "locomotion":
        work_seconds = {"beginner": 30, "intermediate": 40, "advanced": 45}[level]
        prescription.update({
            "work_seconds": work_seconds,
            "time_label": "intervala živahne hoje",
            "effort_target": "Hodi živahno, po možnosti v blag klanec; med intervali se umiri. Ohrani tempo, pri katerem ne izgubiš nadzora.",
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
    else:
        prescription["rir"] = rir
        if rir_range:
            prescription["rir_range"] = rir_range
    return prescription


def _estimated_minutes(exercises: list[dict], warm_up_minutes: int = 7) -> int:
    # Approximation includes flexible 5–10 min warm-up, execution, rests and transitions.
    total_seconds = warm_up_minutes * 60
    for item in exercises:
        prescription = item["prescription"]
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


def generate_program(
    profile: object,
    feedback: object = None,
    movement_assessment: object = None,
    movement_decisions: object = None,
    camera_coordination_observed: bool = False,
) -> dict:
    """Generate a repeatable catalogue plan, conservatively adapting to the last session."""
    if not isinstance(camera_coordination_observed, bool):
        raise ProgramValidationError("camera_coordination_observed mora biti true ali false.")
    p = validate_profile(profile)
    available_equipment = set(p["equipment"]) | {"bodyweight"}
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
            method_options = PATTERN_DEFINITIONS[pattern]["learning_methods"]
            method = next((item for item in method_options if item["id"] == method_id), None)
            user_report = record.get("user_report", {})
            if not isinstance(user_report, dict):
                raise ProgramValidationError(f"Uporabnikovo poročilo za {pattern} mora biti objekt.")
            report_status = user_report.get("status")
            omission_reason = None
            if (
                decision in {"LEARN", "REGRESS"}
                and report_status != "symptoms_reported"
                and method is None
            ):
                preferred_learning_methods = {
                    "squat": "supported_squat_assistance" if report_status == "needs_support" else "reaching_counterbalance",
                    "hinge": "wall_hip_hinge" if report_status == "needs_support" else "dowel_four_point",
                    "horizontal_push": "incline_push_up",
                    "horizontal_pull": "scapular_coordination",
                    "vertical_push": (
                        "light_overhead_press"
                        if {"dumbbell", "kettlebell", "weight_plate", "barbell", "resistance_band"} & set(p["equipment"])
                        else None
                    ),
                    "lunge": "supported_split_squat",
                }
                preferred_id = preferred_learning_methods.get(pattern)
                method = next(
                    (
                        item for item in method_options
                        if item["id"] == preferred_id and item.get("learning_only") is True
                    ),
                    None,
                )
                method_id = method["id"] if method else None
            if (
                pattern == "vertical_push"
                and decision in {"LEARN", "REGRESS"}
                and report_status != "symptoms_reported"
                and method is None
                and method_id is None
            ):
                # Without an external implement, the overhead press cannot be learned or tested.
                # An unloaded arm raise belongs only to optional camera observation.
                decision = "UNASSESSABLE"
                omission_reason = "no_equipment_compatible_learning_variant"
            if pattern == "vertical_push" and decision in {"LEARN", "REGRESS"} and method is not None:
                available_press_equipment = {"dumbbell", "kettlebell", "weight_plate", "barbell", "resistance_band"}
                if method_id == "light_overhead_press" and not (available_press_equipment & set(p["equipment"])):
                    raise ProgramValidationError(
                        "Za učenje in preizkus potiska nad glavo potrebuješ primerno zunanje breme ali elastiko."
                    )
                if method_id == "band_overhead_press" and "resistance_band" not in p["equipment"]:
                    raise ProgramValidationError(
                        "Za izbrani potisk nad glavo z elastiko mora biti elastika navedena v opremi."
                    )
            if method_id is not None and method is None:
                raise ProgramValidationError(f"Učna metoda {method_id} ne pripada vzorcu {pattern}.")
            if pattern == "horizontal_pull" and method_id in {
                "light_one_arm_hinge_row", "light_barbell_row"
            }:
                hinge_record = movement_decisions.get("hinge")
                if not isinstance(hinge_record, dict) or hinge_record.get("decision") != "READY":
                    raise ProgramValidationError(
                        "Obremenjeno veslanje v predklonu zahteva predhodno oceno predklona kot READY. "
                        "Najprej utrdi predklon ali izberi horizontalno veslanje, ki ne zahteva predklona."
                    )
            if pattern in p["excluded_patterns"]:
                raise ProgramValidationError(f"Gibalni vzorec {pattern} je izrecno izključen iz profila.")
            available_options = [
                item for item in get_exercise_options(
                    pattern, equipment=p["equipment"], experience=p["experience"], goal=None
                )
                if item["id"] not in p["excluded_exercise_ids"]
            ]
            available_ids = {item["id"] for item in available_options}
            selected_id = record.get("selected_exercise_id")
            # LEARN and non-symptom REGRESS are teaching phases, not work sets.
            # Older records may carry the catalogue ID of the teaching variation;
            # accept it only when it matches that explicitly learning-only method.
            learning_phase = decision == "LEARN" or (
                decision == "REGRESS" and report_status != "symptoms_reported"
            )
            if learning_phase:
                if method is None or method.get("learning_only") is not True:
                    raise ProgramValidationError(
                        f"Za vzorec {pattern} mora biti izbrana ustrezna učna metoda."
                    )
                if selected_id is not None and selected_id != method.get("exercise_id"):
                    raise ProgramValidationError(
                        f"Izbrana učna metoda in različica za {pattern} se ne ujemata."
                    )
                target_id = None
            else:
                target_id = selected_id or (
                    method.get("exercise_id")
                    if method and method.get("learning_only") is not True else None
                )
            if target_id and target_id not in available_ids:
                raise ProgramValidationError(
                    f"Vaja {target_id} za {pattern} ni združljiva z opremo ali izkušnjami v profilu."
                )
            if decision == "REGRESS" and report_status not in {"symptoms_reported", "needs_support", None}:
                raise ProgramValidationError(
                    f"Regresija vzorca {pattern} nima ustreznega poročila za učno ali simptomatsko prilagoditev."
                )
            if decision == "LEARN" and report_status not in {"selected_for_learning", "comfortable", "needs_support", None}:
                raise ProgramValidationError(
                    f"Učna faza vzorca {pattern} zahteva izbiro za učenje, udobno samooceno ali potrebo po opori."
                )
            if decision == "REGRESS" and report_status == "symptoms_reported" and not target_id:
                raise ProgramValidationError(
                    f"Za simptomatsko regresijo vzorca {pattern} mora biti izbrana točno preizkušena vaja."
                )
            if decision in {"LEARN", "REGRESS"} and not target_id and report_status != "symptoms_reported":
                if method is not None and method.get("learning_only") is True:
                    # A learning task is not automatically converted into a working set; the selected method may use a very light implement.
                    pass
                elif decision == "LEARN":
                    raise ProgramValidationError(
                        f"Vzorec {pattern} mora ostati v učni fazi do potrditve vseh kriterijev."
                    )
                elif not available_options:
                    # Omit only this pattern when no verified learning variation is available.
                    decision = "UNASSESSABLE"
                    omission_reason = "no_equipment_compatible_learning_variant"
                else:
                    target_id = available_options[0]["id"]
                    if method is None:
                        method = next(
                            (item for item in method_options if item.get("exercise_id") == target_id),
                            None,
                        )
                        method_id = method["id"] if method else None
            if report_status is not None and report_status not in {
                "comfortable", "needs_support", "uncertain", "symptoms_reported", "not_assessed", "movement_controlled"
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
                    "vertical_push": {"tempo", "overhead_control", "trunk_control", "scapular_control", "tolerated_rom"},
                    "lunge": {"tempo", "balance", "pelvis_hip_knee_foot_control", "hip_extension", "trunk_control", "tolerated_rom"},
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
                **({"omission_reason": omission_reason} if omission_reason else {}),
            }
    # Any structured assessment activates strict pattern scope: only patterns
    # explicitly assessed in this record may contribute exercises or learning tasks.
    # Missing patterns are never inferred READY from goals, experience or equipment.
    strict_six_pattern_mode = bool(movement_decisions_by_pattern)
    reduce_load = bool(response and (
        response["difficulty"] == "hard" or not response["completed"] or response["recovery"] == "poor"
    ))
    progress_load = bool(response and response["difficulty"] == "easy"
                         and response["completed"] and response["recovery"] != "poor")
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
        ):
            catalogue_by_id[exercise["id"]] = exercise
    catalogue = list(catalogue_by_id.values())
    catalogue = [
        item for item in catalogue
        if item["id"] not in p["excluded_exercise_ids"]
        and item["pattern"] not in p["excluded_patterns"]
    ]
    reference_catalogue = get_exercises(include_accessories=True)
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

    def safe_references(values: list[str], current_id: str, current_pattern: str) -> list[str]:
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
            if reference["id"] == current_id or reference["pattern"] not in compatible_patterns:
                continue
            if not set(reference["equipment"]).issubset(available):
                continue
            if reference["equipment_any"] and not set(reference["equipment_any"]).intersection(available):
                continue
            if reference["name"] not in resolved:
                resolved.append(reference["name"])
        return resolved
    by_pattern: dict[str, list[dict]] = {}
    for exercise in catalogue:
        by_pattern.setdefault(exercise["pattern"], []).append(exercise)

    # A beginner's unsupported bodyweight hinge drill is useful for learning,
    # but it is not a reliable main strength/hypertrophy stimulus. When no external
    # load is available, prefer a mechanically demanding hip-extension / knee-flexion
    # option that can actually approach the target effort reserve.
    if planning_goal in {"hypertrophy", "strength_hypertrophy"}:
        has_external_load = bool({"barbell", "dumbbell", "kettlebell"} & set(p["equipment"]))
        hinge_candidates = [
            item for item in by_pattern.get("hinge", [])
            if item.get("loading_potential") in {"moderate", "high"}
            and (
                has_external_load
                or (
                    p["experience"] != "beginner"
                    and item["id"] != "single_leg_rdl"
                )
            )
        ]
        if not hinge_candidates:
            hinge_candidates = by_pattern.get("hip_extension", []) + by_pattern.get("knee_flexion", [])
        if hinge_candidates:
            by_pattern["hinge"] = hinge_candidates

    plans = []
    used_counts: Counter[str] = Counter()
    exposure: Counter[str] = Counter()
    # Keep the same main exercise for a READY pattern across weekly sessions.
    # This makes progression measurable instead of swapping between unrelated
    # regressions (e.g. air squat one day and chair sit-to-stand the next).
    selected_ready_exercise_by_pattern: dict[str, str] = {}
    missing_patterns: set[str] = set()

    for session_index in range(p["sessions_per_week"]):
        learning_task_limit = 1 if planning_goal in {"functional", "fat_loss"} else 2
        patterns = _session_patterns(
            session_index, p["sessions_per_week"], planning_goal,
            p["include_accessories"] and (planning_goal == "hypertrophy" or p["session_minutes"] >= 75) and not include_stability,
            include_stability, p["experience"], p["session_minutes"]
        )
        # Repeat every unmastered pattern in each weekly session. Motor learning
        # needs recurring practice; spreading six patterns 3+3 would expose each
        # pattern only once per week and slow the transition to controlled loading.
        learning_candidates = [
            pattern for pattern in PATTERN_DEFINITIONS
            if pattern in movement_decisions_by_pattern
            and movement_decisions_by_pattern[pattern].get("decision") in {"LEARN", "REGRESS"}
            and movement_decisions_by_pattern[pattern].get("learning_only") is True
        ]
        learning_task_limit = max(1, len(learning_candidates))
        if learning_candidates:
            selected_learning_patterns = list(learning_candidates)
            patterns = [
                pattern for pattern in patterns
                if pattern not in learning_candidates or pattern in selected_learning_patterns
            ]
            for selected_pattern in reversed(selected_learning_patterns):
                if selected_pattern not in patterns:
                    patterns.insert(0, selected_pattern)
        if planning_goal in {"functional", "fat_loss"}:
            ready_patterns = {
                pattern for pattern, decision in movement_decisions_by_pattern.items()
                if decision.get("decision") == "READY"
            }
            cardio_equipment = {"bicycle", "rowing_machine", "ski_erg", "air_bike", "sled"} & available_equipment
            bodyweight_metcon_ready = {"squat", "hinge", "horizontal_push"}.issubset(ready_patterns)
            if "conditioning" in patterns and not cardio_equipment and not bodyweight_metcon_ready:
                patterns = ["locomotion" if item == "conditioning" else item for item in patterns]
            symptom_reports = any(
                isinstance(item.get("user_report"), dict)
                and item["user_report"].get("status") == "symptoms_reported"
                for item in movement_decisions_by_pattern.values()
            )
            # Older partial structured payloads retain the compatibility fallback.
            # The current six-pattern contract is strict: it never invents extra
            # loaded patterns to fill time or reach a minimum exercise count.
            if (
                not strict_six_pattern_mode
                and len(movement_decisions_by_pattern) >= 3
                and len(ready_patterns) < 3
                and not symptom_reports
            ):
                fallback_added = False
                for fallback_pattern in ("hip_extension", "carry"):
                    if fallback_pattern not in patterns and fallback_pattern not in p["excluded_patterns"]:
                        patterns.append(fallback_pattern)
                        fallback_added = True
                if fallback_added and not any(
                    event.get("action") == "fallback_loaded_patterns_added"
                    for event in movement_adaptation_events
                ):
                    movement_adaptation_events.append({
                        "pattern": "program_baseline",
                        "action": "fallback_loaded_patterns_added",
                        "message": "Ker manj kot trije osnovni vzorci še nimajo potrjene pripravljenosti, ATENA začasno uporabi druge primerne obremenjene vaje in kondicijski del. Nepotrjenih vzorcev ne obremeni; po ponovnem preverjanju jih lahko postopno vključi.",
                    })
        warm_up_minutes = 5 if p["session_minutes"] <= 30 else (7 if p["session_minutes"] <= 60 else 10)
        camera_coordination_block = None
        if camera_coordination_exercise is not None:
            camera_coordination_block = {
                "source": "adequate_positive_camera_proxy",
                "purpose": "Neobvezna, kratka koordinacijska priprava; ne predstavlja ocene pripravljenosti ali pomanjkljivosti.",
                "purpose_en": "Optional brief coordination preparation; it is not an assessment of readiness or deficits.",
                "is_readiness_assessment": False,
                "exercises": [{
                    "exercise_id": camera_coordination_exercise["id"],
                    "name": camera_coordination_exercise["name"],
                    "name_en": camera_coordination_exercise.get("name_en"),
                    "component": "koordinacija",
                    "component_en": "coordination",
                    "sets": 1,
                    "work_seconds": 10,
                    "tempo": "počasi in nadzorovano",
                    "tempo_en": "slow and controlled",
                    "equipment": camera_coordination_exercise["equipment"],
                    "cues": camera_coordination_exercise["cues"],
                    "cues_en": camera_coordination_exercise.get("cues_en", []),
                    "warnings": camera_coordination_exercise["warnings"],
                    "warnings_en": camera_coordination_exercise.get("warnings_en", []),
                }],
            }
        mobility_block = None
        if p["goal"] == "functional" and by_pattern.get("mobility") and "mobility" not in p["excluded_patterns"]:
            # Keep the warm-up short. Functional mobility is developed mainly
            # through loaded, controlled full-ROM work in the main session.
            mobility_candidates = sorted(by_pattern["mobility"], key=lambda item: item["id"])
            start = (session_index * 2) % len(mobility_candidates)
            selected_mobility = [mobility_candidates[start]]
            level_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
            target_level = level_rank[p["experience"]]
            preferred_skill_pattern = "balance" if session_index % 2 == 0 else "coordination"
            skill_pattern_order = []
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
                    "name_en": item.get("name_en"),
                    "component": "mobilnost",
                    "component_en": "mobility",
                    "sets": 1,
                    "reps": 6 if item.get("unilateral") else 8,
                    "reps_per_side": bool(item.get("unilateral") or item.get("reps_per_side")),
                    "tempo": "počasi in nadzorovano",
                    "tempo_en": "slow and controlled",
                    "equipment": item["equipment"],
                    "cues": item["cues"],
                    "cues_en": item.get("cues_en", []),
                    "warnings": item["warnings"],
                    "warnings_en": item.get("warnings_en", []),
                }
                for item in selected_mobility
            ]
            if selected_skill is not None:
                is_balance = selected_skill_pattern == "balance"
                work_seconds = None if is_balance else (10 if p["experience"] == "beginner" else 15)
                prep_exercises.append({
                    "exercise_id": selected_skill["id"],
                    "name": selected_skill["name"],
                    "name_en": selected_skill.get("name_en"),
                    "component": "ravnotežje" if is_balance else "koordinacija",
                    "component_en": "balance" if is_balance else "coordination",
                    "sets": 1,
                    "reps": 5 if is_balance else f"{work_seconds} s",
                    "work_seconds": work_seconds,
                    "reps_per_side": is_balance,
                    "tempo": "počasi in nadzorovano",
                    "tempo_en": "slow and controlled",
                    "equipment": selected_skill["equipment"],
                    "cues": selected_skill["cues"],
                    "cues_en": selected_skill.get("cues_en", []),
                    "warnings": selected_skill["warnings"],
                    "warnings_en": selected_skill.get("warnings_en", []),
                })
            selected_stability = None
            if selected_stability is not None:
                prep_exercises.append({
                    "exercise_id": selected_stability["id"],
                    "name": selected_stability["name"],
                    "name_en": selected_stability.get("name_en"),
                    "component": "stabilnost",
                    "component_en": "stability",
                    "sets": 1,
                    "reps": 6,
                    "reps_per_side": True,
                    "tempo": "počasi in nadzorovano",
                    "tempo_en": "slow and controlled",
                    "equipment": selected_stability["equipment"],
                    "cues": selected_stability["cues"],
                    "cues_en": selected_stability.get("cues_en", []),
                    "warnings": selected_stability["warnings"],
                    "warnings_en": selected_stability.get("warnings_en", []),
                })
            mobility_block = {
                "purpose": "Kratka, ciljno izbrana aktivna priprava pred glavnimi vajami.",
                "estimated_minutes": 1,
                "amplitude_rule": "Gib izvedi skozi največjo trenutno nadzorovano in tolerirano amplitudo; brez sunkov, izgube ravnotežja ali siljenja.",
                "purpose_en": "Brief, targeted active preparation before the main exercises.",
                "amplitude_rule_en": "Move through the greatest range you can currently control and tolerate, without jerking, losing balance or forcing the end position.",
                "exercises": prep_exercises,
            }
        selected = []
        learning_tasks_for_session = []
        deferred_learning_patterns = (
            learning_candidates[learning_task_limit * p["sessions_per_week"]:]
            if session_index == p["sessions_per_week"] - 1
            and len(learning_candidates) > learning_task_limit * p["sessions_per_week"]
            else []
        )
        ready_loaded_patterns = []
        # Keep each session focused while allowing several short, unloaded
        # learning tasks when the user has many patterns still to confirm.
        seen_patterns = set()
        for pattern in patterns:
            if pattern in seen_patterns and planning_goal != "mobility":
                continue
            seen_patterns.add(pattern)
            # The six-pattern engine must not silently introduce additional
            # unassessed patterns (e.g. vertical pull, carry or hip extension).
            if strict_six_pattern_mode and pattern not in movement_decisions_by_pattern:
                continue
            movement_status = movement_status_by_pattern.get(pattern)
            affected_tasks = movement_tasks_by_pattern.get(pattern, [])
            structured_decision = movement_decisions_by_pattern.get(pattern)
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
            if pattern == "horizontal_push":
                # ATENA's coaching standard excludes wall push-ups; use floor or
                # stable elevated support variations only.
                candidates = [item for item in candidates if item["id"] != "wall_push_up"]
            if planning_goal in {"endurance", "fat_loss", "functional"} and pattern == "locomotion":
                candidates = [item for item in candidates if item.get("endurance_type") == "aerobic"]
            if planning_goal in {"functional", "fat_loss"} and pattern == "conditioning" and movement_decisions_by_pattern:
                conditioning_demands = {
                    "burpee": {"squat", "hinge", "horizontal_push"},
                    "mountain_climber": {"hinge", "horizontal_push"},
                    "bear_crawl": {"hinge", "horizontal_push"},
                    "shuttle_run": {"squat", "lunge"},
                    "step_up_intervals": {"squat", "lunge"},
                    "jump_rope": {"squat", "lunge"},
                    "box_jump_intervals": {"squat", "lunge"},
                }
                candidates = [
                    item for item in candidates
                    if all(
                        movement_decisions_by_pattern.get(required, {}).get("decision") == "READY"
                        for required in conditioning_demands.get(item["id"], set())
                    )
                ]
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
                        "message": "Za ta gibalni vzorec ni na voljo preverjene lažje različice z izbrano opremo. Vzorec je zato izpuščen, namesto da bi ATENA ugibala.",
                    })
                    continue
            structured_decision = movement_decisions_by_pattern.get(pattern)
            if structured_decision and structured_decision["decision"] in {"LEARN", "REGRESS"}:
                target_id = structured_decision.get("resolved_exercise_id")
                method = next(
                    (item for item in PATTERN_DEFINITIONS[pattern]["learning_methods"]
                     if item["id"] == structured_decision.get("selected_learning_method")),
                    None,
                )
                if target_id is None and method is not None and method.get("learning_only") is True:
                    if len(learning_tasks_for_session) < learning_task_limit:
                        learning_tasks_for_session.append({
                            "movement_pattern": pattern,
                            "task_id": PATTERN_DEFINITIONS[pattern]["task_id"],
                            "pattern_label_en": (get_pattern_english(pattern) or {}).get("label"),
                            "task_en": (get_pattern_english(pattern) or {}).get("task"),
                            "method_id": method["id"],
                            "method": method["label"],
                            "method_en": (get_method_english(method["id"]) or (None, None))[0],
                            "description": method["description"],
                            "description_en": (get_method_english(method["id"]) or (None, None))[1],
                            "exercise_id": None,
                            "demo_url": method.get("demo_url"),
                            "demonstration_videos": _learning_task_videos(pattern, method["id"], None),
                            "decision": structured_decision["decision"],
                            "sets": 2,
                            "reps": (
                                "4–6 controlled reps per side" if pattern == "lunge" else
                                "6–8 controlled reps" if pattern == "horizontal_pull" else
                                "4–6 controlled reps"
                            ),
                            "tempo": "3-1-1",
                            "rest_seconds": 30,
                            "estimated_minutes": 2,
                        })
                        movement_adaptation_events.append({
                            "pattern": pattern,
                            "tasks": affected_tasks,
                            "action": "learning_task_only",
                            "message": (
                                f"Vzorec {PATTERN_LABELS.get(pattern, pattern)} ostane v učni fazi brez delovnih serij; "
                                "najprej ponovi kratko učno nalogo in preveri kriterije nadzora."
                            ),
                        })
                    else:
                        deferred_learning_patterns.append(pattern)
                    continue
                target = next((item for item in reference_catalogue if item["id"] == target_id), None)
                if target is None or target["pattern"] != pattern:
                    raise ProgramValidationError(f"Izbrana učna različica {target_id} za {pattern} ni v potrjenem katalogu.")
                candidates = [target]

            if not candidates:
                # A vertical pull requires a safely available bar, band anchor or equivalent equipment.
                if pattern in {"vertical_pull", "vertical_push", "carry", "anti_rotation", "trunk_stability"}:
                    missing_patterns.add(pattern)
                    continue
                missing_patterns.add(pattern)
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

            # A comfortable bodyweight/pattern self-check is not evidence of
            # tolerance for a high-load variation. Start with a verified
            # low/moderate-loading option; load progression is earned from
            # exercise-specific training history, not inferred from READY.
            if structured_decision and structured_decision["decision"] == "READY":
                conservative_candidates = [
                    item for item in candidates
                    if effective_loading(item) != "high"
                    or (
                        planning_goal == "functional"
                        and item.get("mobility_strength") is True
                        and item.get("training_role") == "main"
                    )
                ]
                if not conservative_candidates:
                    missing_patterns.add(pattern)
                    movement_adaptation_events.append({
                        "pattern": pattern,
                        "action": "omitted_no_conservative_starting_variant",
                        "message": "Osnovni vzorec je bil v samooceni udoben, vendar katalog z razpoložljivo opremo ne ponuja preverjene konservativne začetne različice. ATENA ne bo ugibala o toleranci na veliko breme.",
                    })
                    continue
                candidates = conservative_candidates

            def selection_priority(item: dict) -> int:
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
                if planning_goal == "functional" and pattern in {"squat", "hinge", "lunge"}:
                    if item.get("mobility_strength") and item.get("loading_potential") in {"moderate", "high"}:
                        return -15
                if planning_goal == "fat_loss" and pattern == "hinge" and item["id"] == "romanian_deadlift" and ({"dumbbell", "barbell", "kettlebell"} & available_equipment):
                    return -15
                if planning_goal == "functional" and pattern == "locomotion":
                    if item["id"] == "brisk_walking":
                        return -10
                    if item["id"] == "running_easy" and p["experience"] == "advanced":
                        return -5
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
                if pattern == "squat" and planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "functional", "fat_loss"}:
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
                    if item["id"] == "heel_elevated_squat" and {"weight_plate", "heel_wedge", "slant_board"} & available_equipment:
                        return -8
                    if item["id"] in {"dumbbell_squat_front_rack", "squat_goblet"} and {"dumbbell", "kettlebell"} & available_equipment:
                        return -10
                    if item["id"] in {"dumbbell_squat_side", "two_dumbbell_squat"}:
                        return 40
                    if item["id"] == "single_leg_box_squat" and not (external_load_items & available_equipment):
                        return -5
                if pattern == "horizontal_push":
                    if item["id"] == "barbell_bench_press":
                        if planning_goal in {"strength", "strength_hypertrophy"} and p["experience"] != "beginner":
                            # Preserve a strength-specific barbell exposure, then rotate a
                            # suitable bodyweight push variation into the next session.
                            return -10 if session_index % 2 == 0 else 5
                        return 5
                    if item["id"] == "dumbbell_bench_press" and planning_goal in {"hypertrophy", "strength_hypertrophy", "functional", "fat_loss"}:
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
                        # Bodyweight work is a deliberate part of mixed-equipment plans,
                        # not something discarded merely because weights are available.
                        return -5 if session_index % 2 == 1 else 0
                if pattern == "conditioning" and planning_goal in {"functional", "fat_loss", "endurance"}:
                    # Prefer low-skill cyclical conditioning when equipment is available;
                    # avoid using box-jump intervals as a default conditioning option.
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
                if pattern == "horizontal_pull" and planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "functional", "fat_loss"}:
                    if planning_goal == "strength" and p["experience"] != "beginner" and item["id"] == "barbell_bent_over_row" and "barbell" in available_equipment:
                        return -10
                    if planning_goal == "hypertrophy" and session_index % 2 == 0 and item["id"] in {"dumbbell_bent_over_row", "one_arm_row", "kettlebell_one_arm_row"}:
                        return -10
                    if planning_goal == "hypertrophy" and session_index % 2 == 1 and item["id"] in {"band_row", "trx_row", "ring_row"}:
                        return -10
                    if session_index % 2 == 0 and item["id"] in {"dumbbell_bent_over_row", "one_arm_row", "kettlebell_one_arm_row"}:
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
            preferred_ready_id = (
                selected_ready_exercise_by_pattern.get(pattern)
                if structured_decision and structured_decision["decision"] == "READY"
                else None
            )
            candidate = next(
                (item for item in candidates if item["id"] == preferred_ready_id),
                None,
            ) if preferred_ready_id else None
            if candidate is None:
                candidate = min(candidates, key=lambda item: (
                    selection_priority(item),
                    0 if primary_purpose and primary_purpose in item["training_purposes"] else 1,
                    0 if item.get("training_role") == "main" or planning_goal not in {"hypertrophy", "strength_hypertrophy"} else 1,
                    used_counts[item["id"]],
                    # READY confirms control of the pattern, not competence in the
                    # hardest exercise variation. Start from the easiest verified
                    # catalogue level; exercise-specific loading is earned later.
                    (
                        level_rank[item["level"]]
                        if structured_decision and structured_decision["decision"] == "READY"
                        else abs(level_rank[item["level"]] - target_level)
                    ),
                    {"high": 0, "moderate": 1, "low": 2}[effective_loading(item)] if planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "functional", "fat_loss"} else 0,
                    item["id"],
                ))
            if structured_decision and structured_decision["decision"] == "READY":
                selected_ready_exercise_by_pattern.setdefault(pattern, candidate["id"])
            effective_pattern = candidate["pattern"]
            used_counts[candidate["id"]] += 1
            prescription = _prescription(planning_goal, p["experience"], effective_pattern, candidate, p["session_minutes"])
            if (planning_goal == "fat_loss" and effective_pattern == "locomotion"
                    and not (p["sessions_per_week"] >= 3 and session_index >= 2)):
                # When no movement-ready interval option or cardio machine is available,
                # use a short walking dose alongside resistance work. Longer aerobic
                # sessions are reserved for additional training days.
                walk_minutes = 5 if p["session_minutes"] <= 30 else 10 if p["session_minutes"] <= 45 else 12
                prescription.update({
                    "sets": 1,
                    "reps": f"{walk_minutes} min",
                    "work_seconds": walk_minutes * 60,
                    "time_label": "hitre hoje oziroma hoje v klanec",
                    "effort_target": "Zmeren pogovorni tempo; ohrani enakomeren korak in nadzor dihanja.",
                })
            if planning_goal == "fat_loss" and p["session_minutes"] <= 30 and effective_pattern != "locomotion":
                prescription["rest_seconds"] = 45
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
                prescription["sets"] = min(2, prescription.get("sets", 2))
                if prescription.get("rir") is not None:
                    prescription["rir"] = max(3, prescription["rir"])
                if prescription.get("rir_range") is not None:
                    prescription["rir_range"] = "3–4"
                movement_note = (
                    "Izberi različico in obremenitev, pri kateri ti po seriji ostanejo približno "
                    "3–4 ponovitve v rezervi (RIR 3–4). Breme ali zahtevnost povečaj šele po "
                    "dveh dobro toleriranih vadbah z enako kakovostjo izvedbe. Potrjena "
                    "pripravljenost gibalnega vzorca še ne pomeni dovoljenja za težke serije."
                )
                ready_loaded_patterns.append(pattern)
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
                    if prescription.get("rir_range") == "2–3":
                        prescription["rir_range"] = "3–4"
                prescription["rest_seconds"] += 30
                prescription["adjustment_note"] = (
                    "Ker je bil zadnji trening pretežek oziroma regeneracija slabša, "
                    "je naslednji vadbeni odmerek konservativno zmanjšan. Ohrani nadzorovano izvedbo."
                )
            elif progress_load and movement_status not in {"needs_support", "uncertain"}:
                # One easy report earns only a small, reversible progression:
                # one additional target rep or a small work-time increase. Never
                # invent a kilogram increase without knowing the actual load.
                if prescription.get("work_seconds") is not None:
                    ceiling = 1800 if pattern == "locomotion" else 300
                    prescription["work_seconds"] = min(
                        ceiling, int(prescription["work_seconds"] * 1.05)
                    )
                    prescription["adjustment_note"] = (
                        "Ker je bil zadnji trening prelahek, je delovni interval "
                        "podaljšan za majhen korak. Ohrani predpisano ciljno intenzivnost."
                    )
                else:
                    bounds = [int(value) for value in prescription.get("reps", "").split("–") if value.isdigit()]
                    if len(bounds) == 2 and bounds[0] < bounds[1]:
                        low, high = bounds
                        prescription["reps"] = f"{low + 1}–{high}"
                    prescription["adjustment_note"] = (
                        "Ker je bil zadnji trening prelahek, je cilj naslednjič nekoliko višji: "
                        "dodaj eno kakovostno ponovitev na serijo. Breme povečaj šele, ko "
                        "večkrat dosežeš zgornjo mejo z ustrezno rezervo in tehniko."
                    )
            if movement_note:
                existing_note = prescription.get("adjustment_note")
                prescription["adjustment_note"] = movement_note + ((" " + existing_note) if existing_note else "")
            if prescription.get("adjustment_note"):
                prescription["adjustment_note_en"] = _ADJUSTMENT_NOTE_EN.get(prescription["adjustment_note"])
            if movement_note:
                prescription["movement_adaptation_note_en"] = (
                    "A movement-specific adjustment has been made based on the assessment. "
                    "Follow the selected variation, range and control requirements; do not progress "
                    "until the stated criteria are met."
                )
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
            progressions = safe_references(candidate["progressions"], candidate["id"], effective_pattern)
            alternatives = [
                value for value in safe_references(candidate["alternatives"], candidate["id"], effective_pattern)
                if value not in regressions
            ]
            exercise_category = (
                "stability" if effective_pattern in {"trunk_stability", "anti_rotation"}
                else "mobility" if candidate.get("training_role") == "mobility"
                else "conditioning" if candidate.get("training_role") == "conditioning"
                else "hip_extension" if effective_pattern == "hip_extension"
                else "accessory" if candidate["single_joint"]
                else "compound"
            )
            selected.append({
                "exercise_id": candidate["id"],
                "exercise_category": exercise_category,
                "name": candidate["name"],
                "name_en": candidate.get("name_en"),
                "pattern": effective_pattern,
                "movement_pattern": candidate["movement_pattern"],
                "training_purposes": candidate["training_purposes"],
                "stability_role": candidate["stability_role"],
                "stability_focus": candidate["stability_focus"],
                "pattern_label": PATTERN_LABELS.get(effective_pattern, effective_pattern),
                "pattern_label_en": _PATTERN_LABELS_EN.get(effective_pattern, effective_pattern.replace("_", " ").title()),
                "joint_type": candidate["joint_type"],
                "loading_potential": effective_loading(candidate),
                "training_role": candidate["training_role"],
                "endurance_type": candidate.get("endurance_type"),
                "target_systems": candidate.get("target_systems", []),
                "target_regions": candidate.get("target_regions", []),
                "time_based": bool(candidate.get("time_based")),
                "mobility_strength": bool(candidate.get("mobility_strength")),
                "reps_per_side": bool(candidate.get("unilateral") or candidate.get("reps_per_side")),
                "primary_muscles": candidate["primary_muscles"],
                "equipment": selected_equipment,
                "cues": candidate["cues"],
                "cues_en": candidate.get("cues_en", []),
                "common_errors_en": candidate.get("common_errors_en", []),
                "range_of_motion_en": (
                    "Use a natural stride and stable posture; increase duration or distance gradually."
                    if pattern == "carry" else
                    "Maintain a repeatable range and rhythm that support good-quality execution; adjust intensity to the goal."
                    if pattern in {"conditioning", "locomotion"} else
                    "For loaded exercises, use the greatest range of motion you can currently control and tolerate without sacrificing stability or execution quality. Progress towards full range gradually."
                    if planning_goal == "functional" else
                    candidate.get("range_of_motion_en") or (
                        "Explore the greatest range you can currently control and tolerate; do not force the end position."
                        if candidate.get("training_role") == "mobility" else
                        "Maintain a repeatable range and rhythm that support good-quality execution; adjust intensity to the goal."
                        if candidate.get("time_based") else
                        "Use the greatest range of motion you can currently control and tolerate without sacrificing stability or execution quality. Progress towards full range gradually."
                    )
                ),
                "range_of_motion": (
                    "Ohrani naraven korak in stabilno držo; trajanje ali razdaljo povečuj postopno."
                    if pattern == "carry" else
                    "Ohrani ponovljiv obseg in ritem, ki omogočata kakovostno izvedbo; intenzivnost prilagodi tehniki."
                    if pattern in {"conditioning", "locomotion"} else
                    "Pri obremenjeni vaji uporabi največjo trenutno obvladano in tolerirano amplitudo. "
                    "Cilj je postopno razvijati polno amplitudo z močjo; ne žrtvuj stabilnosti ali kakovosti izvedbe."
                    if planning_goal == "functional" else
                    candidate.get("range_of_motion") or (
                        "Uporabi največjo amplitudo, ki jo lahko izvedeš neboleče in z nadzorom. "
                        "Amplitudo postopno povečuj, ne da bi izgubil stabilnost ali položaj telesa."
                    )
                ),
                "warnings": candidate["warnings"],
                "warnings_en": candidate.get("warnings_en", []),
                "regressions": regressions,
                "regressions_en": candidate.get("regressions_en", []),
                "progressions": progressions,
                "progressions_en": candidate.get("progressions_en", []),
                "alternatives": alternatives,
                "alternatives_en": candidate.get("alternatives_en", []),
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
                    "progression_order": [
                        "najprej postopno dodaj ponovitve znotraj predpisanega razpona",
                        "nato dodaj majhno obremenitev, če je na voljo in varna",
                        "sicer uporabi naslednjo preverjeno progresijo iz kataloga",
                        "spreminjaj samo eno glavno spremenljivko naenkrat",
                    ],
                    "regressions": regressions,
                    "progressions": progressions,
                },
                "prescription": prescription,
                **({"movement_adaptation_note": movement_note} if movement_note else {}),
                **({
                    "movement_adaptation_note_en": "A movement-specific adjustment has been made based on your feedback. Follow the selected variation, range and control requirements; do not progress until the stated criteria are met."
                } if movement_note else {}),
                **({
                    "coaching_note": "Ciljno pripravljalno delo za nadzor trupa, vključeno na podlagi tvoje povratne informacije. Izvedi po splošnem ogrevanju in pred glavnimi vajami.",
                    "coaching_note_en": "Targeted trunk-control preparation added in response to your feedback. Perform it after the general warm-up and before the main exercises."
                } if pattern == "trunk_stability" and include_stability else {}),
            })
            if exercise_category in {"compound", "accessory"}:
                for muscle in candidate["primary_muscles"]:
                    exposure[muscle] += prescription["sets"]

        if ready_loaded_patterns:
            ready_labels = [PATTERN_LABELS.get(value, value) for value in ready_loaded_patterns]
            movement_adaptation_events.append({
                "pattern": ready_loaded_patterns[0],
                "patterns": ready_loaded_patterns,
                "action": "ready_for_light_loaded_start",
                "message": (
                    "Ponovljivo nadzorovani vzorci: " + ", ".join(ready_labels)
                    + ". Začni z lahko do zmerno obremenitvijo (RIR 3–4); breme povečuj "
                    "šele po dveh dobro toleriranih izpostavitvah."
                ),
            })
        if deferred_learning_patterns:
            deferred_labels = [PATTERN_LABELS.get(value, value) for value in deferred_learning_patterns]
            movement_adaptation_events.append({
                "pattern": deferred_learning_patterns[0],
                "patterns": deferred_learning_patterns,
                "action": "learning_tasks_deferred_to_later_sessions",
                "message": (
                    "Učne naloge za vzorce " + ", ".join(deferred_labels)
                    + " so razporejene v naslednje vadbene izpostavitve; v tem treningu "
                    "ostanejo brez obremenjene različice."
                ),
            })

        # Pattern-learning tasks are performed at the start of the session as part
        # of the warm-up, not as a separate practice block after the warm-up.
        # Learning checks are a separate motor-learning task, not part of the
        # workout warm-up or loaded-session duration. Keep their time visible
        # separately so a short readiness-limited workout is not misreported
        # as having a 15–20 minute warm-up.
        learning_task_minutes = sum(task["estimated_minutes"] for task in learning_tasks_for_session)
        warm_up_range = "5–7 min" if p["session_minutes"] <= 30 else "5–10 min"

        # The session duration is an approximate envelope, not a rigid work/rest split.
        planning_budget = p["session_minutes"]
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
                if removed["exercise_category"] in {"compound", "accessory"}:
                    for muscle in removed["primary_muscles"]:
                        exposure[muscle] -= removed["prescription"]["sets"]
                continue

            # If the time budget is still exceeded, reduce a main compound lift
            # from three to two sets before dropping a foundational movement pattern.
            reducible = next(
                (item for item in selected
                 if item["pattern"] in {"squat", "hinge", "hip_extension", "knee_flexion", "horizontal_push", "horizontal_pull"}
                 and item["prescription"]["sets"] > 2),
                None,
            )
            if reducible is not None:
                reducible["prescription"]["sets"] -= 1
                for muscle in reducible["primary_muscles"]:
                    exposure[muscle] -= 1
                volume_adjustments.append(reducible["name"])
                continue

            # Very short fat-loss sessions may need a single-set floor to
            # retain the resistance patterns plus a brief aerobic dose.
            if planning_goal == "fat_loss" and p["session_minutes"] <= 30:
                short_session_reducible = next(
                    (item for item in selected
                     if item["pattern"] in {"squat", "hinge", "hip_extension", "horizontal_push", "horizontal_pull", "lunge", "vertical_push"}
                     and item["prescription"]["sets"] > 1),
                    None,
                )
                if short_session_reducible is not None:
                    short_session_reducible["prescription"]["sets"] -= 1
                    for muscle in short_session_reducible["primary_muscles"]:
                        exposure[muscle] -= 1
                    volume_adjustments.append(short_session_reducible["name"])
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
        session_set_cap = 10 if p["session_minutes"] <= 30 else (15 if p["session_minutes"] <= 45 else None)
        if session_set_cap is not None:
            while sum(
                item["prescription"]["sets"] for item in selected
                if item["pattern"] not in {"conditioning", "locomotion", "mobility", "mobility_stretch", "balance", "coordination", "trunk_stability", "anti_rotation"}
            ) > session_set_cap:
                reducible = next(
                    (item for item in selected
                     if item["pattern"] in {"squat", "hinge", "hip_extension", "knee_flexion", "horizontal_push", "horizontal_pull"}
                     and item["prescription"]["sets"] > 2),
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
                if removed["exercise_category"] in {"compound", "accessory"}:
                    for muscle in removed["primary_muscles"]:
                        exposure[muscle] -= removed["prescription"]["sets"]

        estimated = _estimated_minutes(selected, warm_up_minutes)
        if estimated > p["session_minutes"]:
            raise ProgramValidationError(
                f"Trening {session_index + 1} za cilj {planning_goal} je ocenjen na {estimated} min, na voljo pa je {p['session_minutes']} min. Skrajšaj vadbo ali izberi daljši termin."
            )
        if (len(selected) < 3 and not learning_tasks_for_session
                and not movement_decisions_by_pattern
                and not (planning_goal == "fat_loss" and p["sessions_per_week"] >= 3 and session_index >= 2)):
            raise ProgramValidationError(
                "Za izbrano opremo in omejitve ni dovolj preverjenih vaj ali učnih nalog. Potrebujem več opreme ali manj izključitev."
            )
        # Session focus describes loaded training work, not the unloaded
        # learning variations that may be carried alongside it.
        def counts_as_training_pattern(item: dict) -> bool:
            decision = movement_decisions_by_pattern.get(item["pattern"])
            if strict_six_pattern_mode and not decision:
                return False
            if not decision:
                return True
            if decision.get("decision") == "READY":
                return True
            report = decision.get("user_report", {})
            return (
                decision.get("decision") == "REGRESS"
                and isinstance(report, dict)
                and report.get("status") == "symptoms_reported"
                and isinstance(report.get("regression_test"), dict)
                and report["regression_test"].get("status") == "tolerated"
            )

        covered_patterns = list(dict.fromkeys(
            item["pattern"] for item in selected if counts_as_training_pattern(item)
        ))
        lower_patterns = {"squat", "lunge", "hinge", "hip_extension", "knee_flexion"}
        has_lower = bool(set(covered_patterns) & lower_patterns)
        has_push = bool(set(covered_patterns) & {"horizontal_push", "vertical_push"})
        has_pull = bool(set(covered_patterns) & {"horizontal_pull", "vertical_pull"})
        if not covered_patterns and learning_tasks_for_session:
            session_focus = "movement_learning"
        elif has_lower and has_push and has_pull and len(covered_patterns) >= 3:
            session_focus = "full_body"
        elif len(covered_patterns) == 1:
            session_focus = "targeted"
        else:
            session_focus = "focused"

        if session_focus == "movement_learning":
            session_title = f"Trening {session_index + 1} – učenje gibalnih vzorcev"
        elif planning_goal == "endurance":
            session_title = f"Trening {session_index + 1} – vzdržljivost"
        elif planning_goal == "mobility":
            session_title = f"Trening {session_index + 1} – mobilnost in gibljivost"
        elif planning_goal == "functional":
            session_title = f"Trening {session_index + 1} – funkcionalna pripravljenost: moč + kondicija"
        elif planning_goal == "fat_loss" and session_index >= 2:
            session_title = f"Trening {session_index + 1} – aerobna in kondicijska priprava"
        elif session_focus == "full_body":
            session_title = f"Trening {session_index + 1} – celotno telo"
        else:
            focus_labels = [PATTERN_LABELS.get(value, value) for value in covered_patterns]
            focus_name = " + ".join(focus_labels) if focus_labels else "omejen nabor vzorcev"
            session_title = (
                f"Trening {session_index + 1} – ciljno delo: {focus_name}"
                if session_focus == "targeted"
                else f"Trening {session_index + 1} – usmerjena vadba: {focus_name}"
            )

        pattern_labels_en = {
            "squat": "Squat", "lunge": "Lunge", "hinge": "Hip Hinge",
            "hip_extension": "Hip Extension", "horizontal_push": "Horizontal Push",
            "horizontal_pull": "Horizontal Pull", "vertical_push": "Vertical Push",
            "vertical_pull": "Vertical Pull", "carry": "Carry",
            "anti_rotation": "Anti-Rotation", "trunk_stability": "Trunk Stability",
            "jump": "Jump", "hinge_power": "Explosive Hip Extension",
            "accessory": "Accessory", "conditioning": "Conditioning",
            "locomotion": "Locomotion", "mobility": "Active Mobility",
            "mobility_stretch": "Stretching", "knee_flexion": "Knee Flexion",
            "balance": "Balance", "coordination": "Coordination",
        }
        if session_focus == "movement_learning":
            session_title_en = f"Session {session_index + 1} – Movement Pattern Learning"
        elif planning_goal == "endurance":
            session_title_en = f"Session {session_index + 1} – Endurance"
        elif planning_goal == "mobility":
            session_title_en = f"Session {session_index + 1} – Mobility"
        elif planning_goal == "functional":
            session_title_en = f"Session {session_index + 1} – Functional Fitness: Strength + Conditioning"
        elif planning_goal == "fat_loss" and session_index >= 2:
            session_title_en = f"Session {session_index + 1} – Aerobic and Conditioning Work"
        elif session_focus == "full_body":
            session_title_en = f"Session {session_index + 1} – Full Body"
        else:
            focus_name_en = " + ".join(pattern_labels_en.get(value, value.replace("_", " ").title()) for value in covered_patterns) or "Selected Movement Patterns"
            session_title_en = (
                f"Session {session_index + 1} – Targeted Work: {focus_name_en}"
                if session_focus == "targeted"
                else f"Session {session_index + 1} – Focused Training: {focus_name_en}"
            )

        plans.append({
            "session": session_index + 1,
            "title": session_title,
            "title_en": session_title_en,
            "session_focus": session_focus,
            "covered_patterns": covered_patterns,
            "learning_tasks_estimated_minutes": learning_task_minutes,
            "session_phase": "movement_learning" if not covered_patterns and learning_tasks_for_session else "mixed_or_capacity",
            "warm_up_minutes": warm_up_minutes,
            "warm_up_range": warm_up_range,
            **({"mobility_block": mobility_block} if mobility_block else {}),
            **({"camera_coordination_block": camera_coordination_block} if camera_coordination_block else {}),
            "exercise_count": len(selected),
            "work_sets": sum(item["prescription"]["sets"] for item in selected),
            "estimated_minutes": estimated,
            "available_minutes": p["session_minutes"],
            "volume_adjustments": volume_adjustments,
            "learning_tasks": learning_tasks_for_session,
            "exercises": selected,
        })

    all_selected = [item for session in plans for item in session["exercises"]]
    total_sets = sum(item["prescription"]["sets"] for item in all_selected)
    timed_work_seconds = sum(
        item["prescription"].get("work_seconds", 0) * item["prescription"]["sets"] * (2 if item["prescription"].get("rep_unit") == "per_side" else 1)
        for item in all_selected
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
            if item["pattern"] not in session_patterns_seen:
                pattern_session_frequency[item["pattern"]] += 1
                session_patterns_seen.add(item["pattern"])
            pattern_work_sets[item["pattern"]] += item["prescription"]["sets"]
    canonical_goal = normalize_goal(p["goal"])
    return {
        "program_version": "3.2.0",
        "camera_coordination_add_on_applied": camera_coordination_exercise is not None,
        "goal_framework": CANONICAL_GOALS[canonical_goal],
        "goal_framework_en": {
            "id": canonical_goal,
            "label": {
                "strength_hypertrophy": "Strength + Muscle Mass",
                "functional": "Functional Fitness",
                "fat_loss": "Fat Loss",
            }[canonical_goal],
            "description": {
                "strength_hypertrophy": (
                    "For less experienced trainees, strength and muscle growth are closely related goals "
                    "and are developed together through loaded compound exercises. More advanced trainees "
                    "can choose a separate strength or hypertrophy emphasis."
                ),
                "functional": (
                    "Build practical strength through loaded compound exercises and the greatest controlled "
                    "range of motion available. Develop mobility primarily through strength across range "
                    "of motion, and conditioning through intervals, circuits or MetCon."
                ),
                "fat_loss": (
                    "Combine resistance training to preserve muscle mass, conditioning, and a sustainable "
                    "moderate energy deficit with adequate protein."
                ),
            }[canonical_goal],
            "pillars": list(CANONICAL_GOALS[canonical_goal]["pillars"]),
        },
        "nutrition_guidance": list(CANONICAL_GOALS[canonical_goal].get("nutrition_guidance", [])),
        "nutrition_guidance_en": (
            [
                "Create a moderate, sustainable energy deficit; avoid aggressive diets.",
                "Prioritize protein. A practical range is approximately 1.6–2.2 g/kg of target or adjusted body mass per day when there are no relevant medical restrictions.",
                "Keep regular resistance training to help preserve muscle mass and performance.",
                "Add conditioning through intervals, MetCon or longer uphill walks; adjust the volume to recovery.",
                "Track multi-week trends in body mass and waist circumference, and adjust nutrition sustainably.",
            ] if canonical_goal == "fat_loss" else []
        ),
        "movement_adaptation": {
            "source": (
                "structured_six_pattern_decisions"
                if movement_decisions_by_pattern else "self_reported_movement_assessment"
            ),
            "is_diagnosis": False,
            "automatic_progression": "movement_assessment_does_not_trigger_progression",
            "events": [
                {**event, **({"message_en": _event_message_english(event)} if _event_message_english(event) else {})}
                for event in movement_adaptation_events
            ],
            "summary": movement_summary,
            "structured_decisions": movement_decisions_by_pattern,
        } if movement_summary is not None or movement_decisions_by_pattern else None,
        "goal": p["goal"],
        "training_emphasis": p["training_emphasis"],
        "experience": p["experience"],
        "sessions_per_week": p["sessions_per_week"],
        "session_minutes": p["session_minutes"],
        "methodology": {
            "exercise_source": "verified_catalogue_only",
            "compound_first": True,
            "single_joint_accessories": p["include_accessories"],
            "training_emphasis": p["training_emphasis"],
            "exercise_scaling": "Izberi breme in različico, ki omogočata ponovljive ponovitve z ustreznim RIR. Učne različice so začasna pomoč, ne glavni trening.",
            "equipment_policy": "Uporabi samo opremo, navedeno v profilu, in stabilne opore, katerih varnost je potrjena.",
            "endurance_policy": (
                "Funkcionalnost: intervali, krožna vadba ali MetCon; daljša aerobna vadba je dodatna možnost."
                if planning_goal == "functional" else
                "Hujšanje: kondicijo kombiniraj z vadbo z obremenitvijo; izberi intervale/MetCon ali daljšo hojo v klanec."
                if planning_goal == "fat_loss" else
                "Vzdržljivost razvijaj z aerobnim delom, intervali ali mišično vzdržljivostjo glede na cilj."
            ),
            "mobility_policy": "Mobilnost razvijaj predvsem z obremenjenimi vajami skozi največjo trenutno obvladano amplitudo; mobilnostni drili so kratka priprava.",
            "functional_policy": "Vsak trening: obremenjena večsklepna vadba skozi polno obvladano amplitudo + MetCon ali intervali. Mobilnostni drili ostanejo kratko ogrevanje.",
            "fat_loss_policy": "Trije obvezni stebri: vadba z obremenitvijo za ohranjanje mišic, kondicija in vzdržen energijski primanjkljaj z dovolj beljakovinami.",
            "experience_adaptation": (
                "Funkcionalnost: obremenjene večsklepne vaje + odmerjen intervalni blok; učenje dodaj samo za vzorce, ki ga potrebujejo."
                if planning_goal == "functional" else
                "Hujšanje: ohrani vadbo z bremeni, dodaj kondicijo in uredi prehrano z zmernim energijskim primanjkljajem ter dovolj beljakovinami."
                if planning_goal == "fat_loss" else
                "Začetnik: moč + mišična masa sta skupen cilj; uporabi večsklepne vaje, praviloma 8–12 ponovitev in 2–3 ponovitve v rezervi. Učenje dodaj le, kadar je potrebno."
                if p["experience"] == "beginner" else
                "Vadeči z nekaj izkušnjami: ohrani večsklepno osnovo, postopno povečuj breme in volumen; večinoma 6–12 ponovitev."
                if p["experience"] == "intermediate" else
                "Napredni – strength: glavne vaje lahko uporabljaš v 5x5, mrtvi dvig praviloma v nižjem volumnu; 5/3/1 samo v ločenem večtedenskem ciklu s potrjenim trening maksimumom."
                if planning_goal == "strength" else
                "Napredni – hipertrofija: večsklepne vaje praviloma 6–12 ponovitev, dodatne in izolacijske vaje 10–20; volumen prilagodi regeneraciji."
                if planning_goal == "hypertrophy" else
                "Napredni – uravnoteženo: kombiniraj težje večsklepne serije in zmerne hipertrofijske razpone; specializacijo izberi šele, ko je cilj jasen."
            ),
            "tempo": "Tempo je odvisen od vaje: nadzoruj ekscentrično fazo, koncentrični del izvedi odločno in brez kompenzacij. Pri intervalih ohrani ponovljiv ritem.",
            "range_of_motion": "Pri obremenjenih vajah uporabi največjo trenutno obvladano in tolerirano amplitudo; postopno jo razvijaj brez kompenzacij.",
            "progression": (
                "Pri 5x5 dodaj najmanjši praktični korak bremena šele, ko vseh pet serij po pet ponovitev opraviš z načrtovanim RIR in dobro tehniko na dveh primerljivih izpostavitvah."
                if planning_goal == "strength" else
                "Pri funkcionalnosti postopno povečuj obremenitev ali obvladano amplitudo; pri intervalih spreminjaj samo eno spremenljivko naenkrat."
                if planning_goal == "functional" else
                "Pri hujšanju ohrani ali izboljšuj delovne obremenitve; kondicijski obseg povečuj postopno in ga prilagajaj regeneraciji."
                if planning_goal == "fat_loss" else
                "Ko dosežeš zgornjo mejo ponovitev z ustreznim RIR in tehniko na dveh primerljivih izpostavitvah, postopno povečaj breme ali zahtevnost."
            ),
            "deload": "Razbremeni ob vztrajnem slabšanju zmogljivosti, regeneracije ali kakovosti izvedbe.",
            "last_session_adjustment": "reduce_sets_increase_reserve" if reduce_load else ("hold_and_progress_by_rule" if response and response["difficulty"] == "easy" else "maintain"),
        },
        "methodology_en": {
            "exercise_source": "verified_catalogue_only",
            "compound_first": True,
            "single_joint_accessories": p["include_accessories"],
            "training_emphasis": p["training_emphasis"],
            "exercise_scaling": "Choose a load and variation that allow repeatable repetitions at the intended RIR. Learning variations are temporary support, not the main training stimulus.",
            "equipment_policy": "Use only equipment listed in the profile and supports whose stability has been confirmed.",
            "endurance_policy": (
                "Functional fitness: use intervals, circuit training or MetCon; longer aerobic work is optional."
                if planning_goal == "functional" else
                "Fat loss: combine resistance training with conditioning; choose intervals/MetCon or longer uphill walks."
                if planning_goal == "fat_loss" else
                "Develop endurance through aerobic work, intervals or muscular-endurance training according to the goal."
            ),
            "mobility_policy": "Develop mobility primarily through loaded exercises across the greatest currently controlled range of motion. Mobility drills are brief preparation.",
            "functional_policy": "Each session combines loaded multi-joint training through the greatest controlled range of motion with MetCon or intervals. Mobility drills remain a brief warm-up.",
            "fat_loss_policy": "Three essential elements: resistance training to preserve muscle, conditioning, and a sustainable energy deficit with adequate protein.",
            "tempo": "Tempo depends on the exercise: control the eccentric phase and perform the concentric phase decisively without compensations. Maintain a repeatable rhythm during intervals.",
            "range_of_motion": "For loaded exercises, use the greatest range of motion you can currently control and tolerate; develop it gradually without compensations.",
            "progression": "Change one principal variable at a time. Progress only after repeatable target performance, controlled technique and adequate recovery; use the smallest practical increase.",
            "deload": "Use a deload when performance, recovery or movement quality show a sustained decline.",
            "last_session_adjustment": "reduce_sets_increase_reserve" if reduce_load else ("hold_and_progress_by_rule" if response and response["difficulty"] == "easy" else "maintain"),
        },
        "limitations_en": [
            "Session duration is an estimate. Allow approximately 5–10 minutes for warm-up; the remaining time depends on tempo, rest periods and exercise difficulty.",
            "Stability exercises are not automatic additions to hypertrophy sessions. Include them when feedback identifies a relevant trunk-control need.",
            "Duration estimates are approximate and depend on execution speed, equipment changes and individual rest periods.",
            "The exercise catalogue does not assess medical conditions. A coach or appropriate healthcare professional should review relevant limitations and symptoms before exercise selection.",
            "Weekly muscle-group exposure from multi-joint exercises is not equivalent to the number of direct working sets for each muscle.",
        ] + (
            ["The following movement patterns are not included: " + _english_pattern_labels(sorted(missing_patterns)) + ". ATENA has not replaced them with unrelated movements. Their omission may reflect available equipment, movement assessment, profile exclusions or time limits. Review equipment, reassess movement or adjust session duration if you want to include them."]
            if missing_patterns else []
        ) + (
            ["Without suitable equipment, an effective horizontal pull (for example, a row) cannot be guaranteed. The programme does not replace it with unsuitable self-resisted exercises. Add a safe support, resistance band, bar or weight for balanced back development."]
            if "horizontal_pull" in missing_patterns else []
        ) + (
            ["Long-term strength and muscle-mass gains are limited without external resistance. The programme therefore uses more demanding unilateral and tempo variations; additional resistance may eventually be useful for further progression."]
            if planning_goal in {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss"} and not ({"barbell", "dumbbell", "kettlebell"} & available_equipment) else []
        ),
        "feedback_applied": response,
        "sessions": plans,
        "weekly_summary": {
            "total_work_sets": total_sets,
            "exercise_frequency": dict(used_counts),
            "primary_muscle_set_exposure": (
                {key: value for key, value in exposure.items() if value > 0}
                if planning_goal in {"hypertrophy", "strength", "strength_hypertrophy", "fat_loss"} else {}
            ),
            "time_based_work_seconds": timed_work_seconds,
            "endurance_type_work_seconds": dict(endurance_work_seconds),
            "pattern_session_frequency": dict(pattern_session_frequency),
            "pattern_work_sets": dict(pattern_work_sets),
            "unfilled_patterns": sorted(missing_patterns),
        },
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
                "Brez ustrezne opreme ni mogoče zagotoviti učinkovitega horizontalnega potega (npr. veslanja). Program tega ne nadomešča z neustreznimi samoupornimi vajami; za uravnotežen razvoj hrbtnih mišic dodaj varno oporo, elastiko, drog ali utež."
            ]
            if "horizontal_pull" in missing_patterns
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
