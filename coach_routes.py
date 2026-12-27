"""Conservative, server-side conversational coach pilot for ATENA."""
import json
import os
import hmac
import logging
import re
import urllib.error
import urllib.request
import secrets
import socket
import time
import uuid
from datetime import date

from coach_store import (
    StorageUnavailable, ProfileNotFound, create_profile as store_create_profile,
    get_profile as store_get_profile, update_profile as store_update_profile,
    add_session as store_add_session, list_sessions as store_list_sessions,
    delete_profile as store_delete_profile, set_health_data_consent as store_set_health_data_consent,
    check_database_connection as store_check_database_connection, storage_enabled,
    save_movement_assessment as store_save_movement_assessment,
    get_movement_assessment as store_get_movement_assessment,
    save_learning_progress as store_save_learning_progress,
    get_learning_progress as store_get_learning_progress,
    add_program_version as store_add_program_version,
    list_program_versions as store_list_program_versions,
    get_program_version as store_get_program_version,
)
from training.catalogue import equipment_is_available, get_exercise, load_catalogue
from flask import Blueprint, jsonify, request
from training.program import ProgramSafetyBlock, ProgramValidationError, generate_program, _learning_task_videos
from training.progress import summarize_progress
from training.adaptation import assess_next_step
from training.adaptive_decision import decide_adaptation
from training.exercise_progression import recommend_exercise_progression, apply_exercise_progression
from training.longitudinal_progression import summarize_longitudinal_progression
from training.conditioning_progression import summarize_conditioning_progress
from training.periodization import summarize_training_cycle
from training.proactive_checkin import build_proactive_checkin
from training.coaching_protocols import (
    RDL_TECHNIQUE_PROTOCOL, RDL_SUBSTITUTION_ACCURACY,
    RDL_TECHNIQUE_PROTOCOL_EN, RDL_SUBSTITUTION_ACCURACY_EN,
)
from training.movement_assessment import (
    MovementAssessmentError, SYMPTOM_REGRESSION_VARIANTS, assess_movement_competence,
)
from training.camera_observations import CameraObservationError, validate_camera_observations
from training.goals import normalize_goal, public_goal_options
from training.localization import resolve_response_language, language_instruction, localize_guardrail_reply, normalize_language
from training.movement_coaching import (
    ASSESSMENT_VERSION as SIX_PATTERN_ASSESSMENT_VERSION,
    ACUTE_WARNING_SIGNS, PATTERN_DEFINITIONS, MovementCoachingError, build_movement_decision,
    validate_symptom_regression_report,
)

logger = logging.getLogger(__name__)

LEARNING_CONTROL_CRITERIA = {
    "squat": {"tempo", "balance", "foot_stability", "knee_control", "trunk_control", "tolerated_rom"},
    "hinge": {"tempo", "hip_movement", "knee_control", "spine_control", "balance", "tolerated_rom"},
    "lunge": {"tempo", "balance", "foot_knee_control", "pelvis_control", "trunk_control", "tolerated_rom"},
    "horizontal_push": {"tempo", "trunk_control", "shoulder_elbow_control", "scapular_control", "wrist_hand_support", "tolerated_rom"},
    "horizontal_pull": {"tempo", "base_stability", "trunk_position", "elbow_path", "scapular_arm_control", "tolerated_rom"},
    "vertical_push": {"tempo", "press_path", "scapular_control", "trunk_control", "bilateral_control", "tolerated_rom"},
}

LEARNING_EXCLUSION_REASONS = {"pain", "limitation", "uncertain", "deferred"}

DEFAULT_LEARNING_METHODS = {
    "squat": "bodyweight_squat",
    "hinge": "dowel_four_point",
    "horizontal_push": "incline_push_up",
    "horizontal_pull": "dowel_bent_over_row",
    "vertical_push": "light_overhead_press",
    "lunge": "reverse_lunge",
}

def _default_learning_methods_for_profile(profile: dict) -> dict:
    """Use the same stick-based C1 learning task for every equipment profile.

    Equipment changes the later programme exercise, not the movement pattern
    or teaching method used to learn the bent-over-row mechanics.
    """
    return dict(DEFAULT_LEARNING_METHODS)

# Six internal criterion IDs are retained for progress validation. The C1 UI
# groups them into four visible checkpoints; do not display these as six fields.
LEARNING_CRITERIA_PRESENTATION = {
    "hinge": [
        ("tempo", "Nadzorovan tempo", "Gib izvedem počasi in enakomerno."),
        ("hip_movement", "Predklon", "Boke pomikam nazaj, trup pa se kot celota nagne naprej."),
        ("knee_control", "Položaj kolen", "Kolena ostanejo rahlo pokrčena."),
        ("spine_control", "Nadzor hrbtenice", "Ohranjam vse tri stike palice in naravno ledveno krivino."),
        ("balance", "Ravnotežje", "Ohranim ravnotežje in se ustavim pri nadzorovani amplitudi."),
        ("tolerated_rom", "Amplituda", "Uporabim obseg, v katerem ohranim nadzor."),
    ],
    "horizontal_push": [
        ("tempo", "Nadzorovan tempo", "Spust in odriv sta nadzorovana."),
        ("trunk_control", "Nadzor trupa", "Trup ostaja čvrst; medenica se ne poveša."),
        ("shoulder_elbow_control", "Rame in komolci", "Komolci ostanejo približno 30–45° od trupa; ramen ne dvigujem proti ušesom."),
        ("scapular_control", "Nadzor lopatic", "Lopatice se pri spuščanju približata, pri odrivu razmakneta."),
        ("wrist_hand_support", "Opora dlani", "Zapestja ostanejo stabilna in udobna na opori."),
        ("tolerated_rom", "Amplituda", "Uporabim globino, pri kateri ohranim nadzor trupa, ramen in zapestij."),
    ],
    "horizontal_pull": [
        ("tempo", "Nadzorovan tempo", "Poteg in vračanje sta nadzorovana."),
        ("base_stability", "Stabilna osnova", "Položaj stopal in telesa ostaja stabilen."),
        ("trunk_position", "Položaj trupa", "Trup ohranja stabilen položaj."),
        ("elbow_path", "Pot komolcev", "Komolci potujejo nadzorovano."),
        ("scapular_arm_control", "Lopatice in roke", "Lopatice in roke se gibajo usklajeno."),
        ("tolerated_rom", "Amplituda", "Poteg poteka brez siljenja v obseg."),
    ],
    "vertical_push": [
        ("tempo", "Nadzorovan tempo", "Roki dvigujem in spuščam nadzorovano."),
        ("press_path", "Pot bremena", "Roki sledita gladki, ponovljivi poti brez zagona."),
        ("scapular_control", "Nadzor ramen", "Ramen ne dvigujem proti ušesom."),
        ("trunk_control", "Nadzor trupa", "Rebra ostanejo nad medenico; ne nagibam se nazaj ali usločam ledvenega dela."),
        ("bilateral_control", "Usklajenost rok", "Obe roki se gibljeta usklajeno."),
        ("tolerated_rom", "Amplituda", "Uporabim udobno, ponovljivo amplitudo brez siljenja v končni položaj."),
    ],
    "lunge": [
        ("tempo", "Nadzorovan tempo", "Spust in dvig sta nadzorovana."),
        ("balance", "Ravnotežje in stopala", "Ohranim stabilno ravnotežje in položaj stopal."),
        ("foot_knee_control", "Sprednje stopalo in koleno", "Sprednje stopalo ostane v celoti v stiku s podlago; koleno sledi smeri stopala."),
        ("pelvis_control", "Nadzor medenice", "Medenica ostane stabilna."),
        ("trunk_control", "Nadzor trupa", "Trup ostane stabilen."),
        ("tolerated_rom", "Amplituda", "Na obeh straneh uporabim enako, ponovljivo amplitudo."),
    ],
}


def _build_guided_learning_tasks(patterns=None):
    """Return concise, frontend-ready guidance for the requested movement patterns."""
    selected = set(patterns) if patterns is not None else set(PATTERN_DEFINITIONS)
    tasks = []
    for pattern, definition in PATTERN_DEFINITIONS.items():
        if pattern not in selected:
            continue
        method_id = DEFAULT_LEARNING_METHODS[pattern]
        method = next(
            (item for item in definition.get("learning_methods", []) if item.get("id") == method_id),
            None,
        )
        if method is None:
            continue
        task = {
            "movement_pattern": pattern,
            "task_id": definition["task_id"],
            "label": definition["label"],
            "task": definition["task"],
            "method_id": method_id,
            "method": method["label"],
            "description": method["description"],
        }
        if pattern == "squat":
            task["learning_protocol"] = definition["learning_protocol"]
            task["control_criteria"] = [
                {
                    "id": item["id"],
                    "label": item["label"],
                    "check": item["success"],
                }
                for item in definition["learning_protocol"]["criteria"]
            ]
        else:
            task["control_criteria"] = [
                {"id": criterion_id, "label": label, "check": check}
                for criterion_id, label, check in LEARNING_CRITERIA_PRESENTATION[pattern]
            ]
        tasks.append(task)
    return tasks


CAPACITY_CONTROL_CRITERIA = {
    "squat": {"tempo", "balance", "knee_hip_foot_control", "lumbopelvic_control", "tolerated_rom"},
    "hinge": {"tempo", "hip_hinge_coordination", "spine_control", "balance", "tolerated_rom"},
    "horizontal_push": {"tempo", "shoulder_elbow_wrist_control", "trunk_control", "stable_support", "tolerated_rom"},
    "horizontal_pull": {"tempo", "scapular_arm_control", "trunk_control", "stable_base", "tolerated_rom"},
    "vertical_push": {"tempo", "overhead_control", "trunk_control", "balance", "tolerated_rom"},
    "lunge": {"tempo", "balance", "pelvis_hip_knee_foot_control", "trunk_control", "tolerated_rom"},
}

def _validate_learning_progress_patterns(
    patterns, *, allow_in_progress=False, allow_partial=False
):
    """Validate only supplied patterns; absent patterns remain unassessed."""
    required_patterns = set(LEARNING_CONTROL_CRITERIA)
    if not isinstance(patterns, dict):
        return None, sorted(required_patterns)
    supplied_patterns = set(patterns)
    unknown_patterns = supplied_patterns - required_patterns
    missing_patterns = required_patterns - supplied_patterns
    if unknown_patterns:
        invalid = unknown_patterns | (missing_patterns if not allow_partial else set())
        return None, sorted(invalid)

    normalized = {}
    # When a full programme is requested, report both absent patterns and any
    # supplied patterns whose checklist is still incomplete.
    incomplete = list(missing_patterns) if not allow_partial else []
    for pattern in sorted(supplied_patterns):
        required = LEARNING_CONTROL_CRITERIA[pattern]
        item = patterns[pattern]
        if not isinstance(item, dict):
            incomplete.append(pattern)
            continue
        criteria_value = item.get("criteria")
        inferred_status = (
            "completed" if isinstance(criteria_value, dict) and all(value is True for value in criteria_value.values())
            else "in_progress"
        )
        status = item.get("status", inferred_status)
        if status == "excluded":
            reason = item.get("exclusion_reason")
            if set(item) not in ({"status", "exclusion_reason"}, {"status", "exclusion_reason", "criteria"}) or reason not in LEARNING_EXCLUSION_REASONS:
                incomplete.append(pattern)
                continue
            excluded_item = {"status": "excluded", "exclusion_reason": reason}
            if "criteria" in item:
                criteria = item["criteria"]
                if (
                    not isinstance(criteria, dict) or set(criteria) != required
                    or any(not isinstance(value, bool) for value in criteria.values())
                ):
                    incomplete.append(pattern)
                    continue
                excluded_item["criteria"] = dict(criteria)
            normalized[pattern] = excluded_item
            continue
        if status not in {"completed", "in_progress"} or set(item) not in ({"criteria"}, {"status", "criteria"}):
            incomplete.append(pattern)
            continue
        criteria = item.get("criteria")
        if not isinstance(criteria, dict) or set(criteria) != required or any(not isinstance(value, bool) for value in criteria.values()):
            incomplete.append(pattern)
            continue
        complete = all(criteria.values())
        if status == "completed" and not complete:
            incomplete.append(pattern)
            continue
        if status == "in_progress" and (not allow_in_progress or complete):
            incomplete.append(pattern)
            continue
        normalized[pattern] = {
            "status": "completed" if complete else "in_progress",
            "criteria": dict(criteria),
        }
    return (normalized if not incomplete else None), incomplete

INITIAL_SAFETY_QUESTION_SL = (
    "Ali imaš trenutno kakršno koli bolečino, poškodbo, gibalno omejitev ali "
    "zdravstveni zadržek, ki ga moram upoštevati pri vadbi — zlasti akutno ostro "
    "bolečino, novo oteklino, mišični spazem, svežo poškodbo, nenadno izgubo "
    "funkcije ali večjo ortopedsko oziroma zdravstveno omejitev?"
)
INITIAL_SAFETY_QUESTION_EN = (
    "Do you currently have any pain, injury, movement limitation, or health "
    "restriction I should account for in your training — especially acute sharp "
    "pain, new swelling, muscle spasm, a recent injury, sudden loss of function, "
    "or a major orthopedic or medical restriction?"
)
coach_bp = Blueprint("coach", __name__)
ALLOWED_ORIGINS = {
    "https://gregajenko.si",
    "https://www.gregajenko.si",
    # Temporary, isolated Netlify Deploy Preview used for the closed pilot only.
    "https://deploy-preview-7--tiny-figolla-016703.netlify.app",
    # Cloudflare Pages pilot preview used by the current ATENA frontend.
    "https://atena-ai-trener.pages.dev",
    "https://pilot-atena-profile-history.atena-ai-trener.pages.dev",
}

@coach_bp.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS or re.fullmatch(r"https://[a-z0-9][a-z0-9-]*\.atena-ai-trener\.pages\.dev", origin, re.IGNORECASE):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Pilot-Token, X-Profile-Id, X-Profile-Token"
        response.headers["Access-Control-Max-Age"] = "600"
    return response

MAX_USER_MESSAGE_CHARS = 1800
# Assistant replies are conversation history, not fresh user input. Allow longer
# model turns so a valid detailed answer cannot break the next chat turn.
MAX_MODEL_MESSAGE_CHARS = 6000
MAX_MESSAGES = 12


def _chat_message_character_limit(role):
    return MAX_USER_MESSAGE_CHARS if role == "user" else MAX_MODEL_MESSAGE_CHARS


def _has_explicit_no_pain_confirmation(text):
    return bool(re.search(
        r"\b(?:ne boli me|ne čutim bolečine|nimam bolečin|nima bolečin|brez bolečin|"
        r"no pain|no current pain|I have no pain|I don't have pain|I do not have pain|"
        r"not experiencing pain|without pain)\b",
        text,
        re.IGNORECASE,
    ))

def _has_explicit_safety_clearance(text):
    """Recognize an explicit negative answer without requiring every category to be repeated."""
    normalized = " ".join(str(text or "").split()).casefold()
    structured_profile = re.search(
        r"\btrenutna\s+bolečina\s*/\s*poškodba\s*/\s*zdravstvena\s+omejitev\s*:\s*ne\b",
        normalized,
    )
    if structured_profile:
        return True
    statements = re.split(r"(?<=[.!?;])\s+|\n+", normalized)
    for statement in statements:
        missing_report = bool(re.search(
            r"\b(?:brez\s+(?:izrecne\s+)?navedbe|ni\s+(?:bilo\s+)?(?:navedeno|podatka|podatkov)|"
            r"not\s+(?:reported|provided|specified)|no\s+(?:health\s+)?(?:information|data)\s+(?:about|on)|"
            r"no\s+(?:pain|injuries|limitations|health\s+issues).{0,80}\breported)\b",
            statement,
        ))
        if missing_report:
            continue
        negative = bool(re.search(r"\b(?:nimam|nima|brez|no|without|ne čutim)\b", statement))
        categories = sum((
            bool(re.search(r"\b(?:bolečin\w*|pain)\b", statement)),
            bool(re.search(r"\b(?:poškodb\w*|injur\w*)\b", statement)),
            bool(re.search(
                r"\b(?:omejit\w*|zdravstven\w*\s+težav\w*|health\s+(?:restrictions?|issues?)|limitations?)\b",
                statement,
            )),
        ))
        positive_issue = bool(re.search(
            r"\b(?:imam|občutim|čutim|me boli|boli me)\b.{0,60}(?:bolečin\w*|poškodb\w*|omejit\w*)|"
            r"\bi have (?:a |an )?(?:pain|injury|limitation)|"
            r"\bi am experiencing\b.{0,50}(?:pain|injury|limitation)",
            statement,
        ))
        if negative and categories >= 2 and not positive_issue:
            return True
    return False


def _is_safety_question(text):
    """Identify the initial broad safety-intake question, not a local symptom follow-up."""
    value = str(text or "")
    asks_about_health = bool(re.search(
        r"(?:ali\s+imaš|imaš\s+trenutno|do\s+you\s+have|are\s+you\s+experiencing|any\s+current)"
        r".{0,180}(?:bolečin\w*|poškodb\w*|omejitv\w*|zdravstven\w*|pain|injur\w*|limitation|medical restriction)",
        value,
        re.IGNORECASE | re.DOTALL,
    ))
    return "?" in value and asks_about_health


def _has_contextual_safety_clearance(messages):
    """Treat a short 'no' as an answer only when it directly follows ATENA's safety question."""
    uncertain = re.compile(
        r"^(?:ne vem|nisem prepričan(?:-a)?|nisem prepričana|mogoče|nisem siguren|"
        r"not sure|i don't know|i am not sure|maybe)\b",
        re.IGNORECASE,
    )
    negative = re.compile(
        r"^(?:ne|no|nope|nič od tega|none of these|none)\s*[.!?,]*$",
        re.IGNORECASE,
    )
    for index in range(1, len(messages)):
        current, previous = messages[index], messages[index - 1]
        if (
            isinstance(current, dict) and current.get("role") == "user"
            and isinstance(previous, dict) and previous.get("role") == "model"
            and _is_safety_question(previous.get("content", ""))
        ):
            answer = str(current.get("content") or "").strip()
            prior_user_history = "\n".join(
                item.get("content", "") for item in messages[:index - 1]
                if isinstance(item, dict) and item.get("role") == "user"
                and isinstance(item.get("content"), str)
            )
            prior_positive_symptom = bool(re.search(
                r"\bme\b.{0,25}\bboli\b|\bboli me\b|"
                r"\bimam\b.{0,60}(?:bolečin\w*|poškodb\w*|omejitv\w*)|"
                r"\bI have\b.{0,50}(?:pain|injur\w*|limitation)|"
                r"\bI am experiencing\b.{0,50}(?:pain|injur\w*|limitation)",
                prior_user_history,
                re.IGNORECASE,
            ))
            if not prior_positive_symptom and not uncertain.search(answer) and negative.fullmatch(answer):
                return True
    return False


def _has_initial_health_gate_clearance(text):
    """Recognize the structured one-time profile answer; never infer it from local symptoms."""
    normalized = " ".join(str(text or "").split()).casefold()
    return bool(re.search(
        r"varnostna potrditev:\s*nimam\s+večjih\s+zdravstvenih\s+omejitev.{0,100}"
        r"(?:svežih\s+poškodb|zdravniških\s+prepovedi)",
        normalized,
    ))


def _has_safety_clearance(messages):
    """Resolve the one-time safety gate from explicit wording or a contextual yes/no answer."""
    user_history = "\n".join(
        item.get("content", "") for item in messages
        if isinstance(item, dict) and item.get("role") == "user"
        and isinstance(item.get("content"), str)
    )
    return (
        _has_explicit_safety_clearance(user_history)
        or _has_initial_health_gate_clearance(user_history)
        or _has_contextual_safety_clearance(messages)
    )


def _has_answered_initial_safety_intake(messages):
    """Detect that the frontend's one-time onboarding safety question was already answered."""
    user_history = "\n".join(
        item.get("content", "")
        for item in messages
        if isinstance(item, dict) and item.get("role") == "user"
        and isinstance(item.get("content"), str)
    )
    return bool(re.search(
        r"initial onboarding safety question has already been answered",
        user_history,
        re.IGNORECASE,
    ))


def _has_localized_symptom_report(text):
    """Recognize a localized symptom as an answered intake item, never as medical clearance."""
    value = str(text or "")
    if _has_explicit_no_pain_confirmation(value):
        return False
    return bool(re.search(
        r"(?:bolečin\w*|pain).{0,65}(?:kolen\w*|ramen\w*|hrbt\w*|kolk\w*|gleženj|"
        r"počep\w*|izpadn\w*|RDL|sklec\w*)|"
        r"(?:kolen\w*|ramen\w*|hrbt\w*|kolk\w*|gleženj).{0,65}"
        r"(?:boli|bolečin\w*|zaboli|pain)|"
        r"(?:me\s+(?:blago\s+)?boli|boli\s+me|me\s+(?:blago\s+)?zaboli|"
        r"zaboli\s+me).{0,45}(?:kolen\w*|ramen\w*|hrbt\w*|kolk\w*|gleženj)?",
        value,
        re.IGNORECASE,
    ))


def _profile_from_messages(messages):
    user_text = "\n".join(
        item.get("content", "") for item in messages if item.get("role") == "user"
    )
    for match in re.finditer(r'\{[^{}]*"equipment"\s*:\s*\[[^\]]*\][^{}]*\}', user_text):
        try:
            profile = json.loads(match.group(0))
        except (TypeError, json.JSONDecodeError):
            continue
        if isinstance(profile, dict) and isinstance(profile.get("equipment"), list):
            return profile
    return {}




def _explicit_equipment_from_text(lowered: str) -> set[str]:
    """Only add specialized equipment after the user explicitly names it."""
    patterns = {
        "secure_ankle_anchor": r"nordic (?:hamstring )?(?:bench|klop)|secure ankle anchor|ankle anchor|partner.{0,30}(?:hold|drži).{0,30}(?:ankle|gležnj)",
        "dip_bars": r"\b(?:bradlj[ae]|dip bars?|parallel bars?|dip station)\b",
        "parallettes": r"\b(?:parallettes?|paralete)\b",
        "backpack": r"\b(?:nahrbtnik|backpack)\b",
        "household_load": r"\b(?:nahrbtnik|backpack|plastenka|water bottle|domače breme|household load)\b",
        "bicycle": r"\b(?:sobno kolo|kolo|bike|bicycle|stationary bike)\b",
        "sled": r"\b(?:sani|sled)\b",
        "couch": r"\b(?:kavč|sofa|couch)\b",
        "chair": r"\b(?:stol|stola|chair)\b",
        "table": r"\b(?:miza|mizo|table)\b",
        "step": r"\b(?:stopnic\w*|stairs?|step)\b",
        "towel": r"\b(?:brisača|towel)\b",
        "stick": r"\b(?:metla|broomstick|dowel|palica za metlo|lesena palica)\b",
        "stable_support": r"\b(?:stabilna opora|nepremična opora|stable support|fixed support)\b",
        "rowing_machine": r"\b(?:veslaški ergometer|veslaška naprava|rowing machine|rower)\b",
        "air_bike": r"\b(?:air bike|assault bike)\b",
        "ski_erg": r"\b(?:ski erg|smučarski ergometer)\b",
        "jump_rope": r"\b(?:kolebnica|jump rope|skipping rope)\b",
        "heel_wedge": r"podložk\w* za pete|heel wedge",
        "slant_board": r"poševn\w* podlag\w*|slant board",
    }
    available = {
        equipment
        for equipment, pattern in patterns.items()
        if re.search(pattern, lowered)
    }
    if {"heel_wedge", "slant_board"} & available or re.search(
        r"stabiln\w* (?:podlag\w*|opora).*pet|stable heel support|stable plate.*heels",
        lowered,
    ):
        available.add("stable_heel_support")
    if re.search(r"stable plate.*heels|stabiln\w* plošč\w*.*pet", lowered):
        available.add("weight_plate")
    if re.search(r"\b(?:par|dve|dva|two|2|pair of)\b.*\b(?:ročk\w*|dumbbell\w*|kettlebell\w*|girj\w*)", lowered):
        available.add("two_implements")
    if re.search(r"varn\w*.*sidrišč|sidrišč.*varn\w*|secure.*anchor|anchor.*secure|purpose-built anchor", lowered):
        available.add("anchor_point")
    return available


def _profile_available_equipment(messages):
    """Use structured equipment as authoritative; use text aliases only without a structured profile."""
    profile = _profile_from_messages(messages)
    if isinstance(profile.get("equipment"), list) and (
        profile.get("equipment_confirmed") is True or "equipment_confirmed" not in profile
    ):
        available = {
            value for value in profile["equipment"]
            if isinstance(value, str) and value.strip()
        }
        if {"heel_wedge", "slant_board"} & available:
            available.add("stable_heel_support")
        user_text = "\n".join(
            item.get("content", "") for item in messages if item.get("role") == "user"
        ).casefold()
        # Explicit chat clarification may add a pair; it never invents other gear.
        available.update(_explicit_equipment_from_text(user_text))
        return available

    # An empty/unconfirmed structured field must not mask equipment stated in chat.
    # Strip the serialized profile first so default values inside JSON are not
    # mistaken for free-text confirmation.
    user_text = "\n".join(
        item.get("content", "") for item in messages if item.get("role") == "user"
    )
    user_text = re.sub(r"\{[^{}]*\}", " ", user_text)
    lowered = user_text.casefold()
    available = set()
    aliases = {
        "bodyweight": ("lastno težo", "lastna teža", "brez opreme", "bodyweight"),
        "dumbbell": ("ročk", "dumbbell"),
        "barbell": ("olimpijska palica", "palica", "drog", "barbell"),
        "rack": ("stojal", "rack"),
        "bench": ("klop", "bench"),
        "resistance_band": ("elastik", "resistance band"),
        "cable": ("kabel", "cable"),
        "pull_up_bar": ("drog za zgibe", "drogu za zgibe", "drog za zgib", "pull-up", "pull up bar"),
        "kettlebell": ("kettlebell", "girj"),
        "box": ("škatl", "box"),
        "weight_plate": ("utežn plošč", "weight plate"),
        "heel_wedge": ("podložk za pete", "heel wedge"),
        "slant_board": ("poševn podlag", "slant board"),
        "chair": ("stol", "chair"),
        "step": ("stopničk", "step"),
        "rowing_machine": ("veslašk", "rowing machine"),
        "air_bike": ("air bike",),
        "ski_erg": ("ski erg",),
        "jump_rope": ("kolebn", "jump rope"),
    }
    for equipment, terms in aliases.items():
        if any(term in lowered for term in terms):
            available.add(equipment)
    available.update(_explicit_equipment_from_text(lowered))
    if re.search(r"\b(?:par|dve|dva|two|2|pair of)\b.*\b(?:ročk\w*|dumbbell\w*|kettlebell\w*|girj\w*)", lowered):
        available.add("two_implements")
    if re.search(r"varn\w*.*sidrišč|sidrišč.*varn\w*|secure.*anchor|anchor.*secure|purpose-built anchor", lowered):
        available.add("anchor_point")
    if {"heel_wedge", "slant_board"} & available:
        available.add("stable_heel_support")
    if re.search(r"\b(?:polno opremljen fitnes|full(?:y)? equipped gym|full gym)\b", lowered):
        available.update({
            "dumbbell", "two_implements", "barbell", "rack", "bench", "resistance_band",
            "cable", "pull_up_bar", "kettlebell", "box", "weight_plate",
            "chair", "step",
        })
    return available


def _verified_exercise_catalogue_context(messages):
    """Return a small equipment-, goal- and experience-filtered exercise list for Gemini."""
    user_text = "\n".join(
        item.get("content", "") for item in messages if item.get("role") == "user"
    )
    lowered = user_text.casefold()
    profile = _profile_from_messages(messages)
    available = _profile_available_equipment(messages)
    if not available:
        return ""

    goals = set()
    goal_value = profile.get("goal")
    if isinstance(goal_value, str) and goal_value.strip():
        normalized_goal = goal_value.strip().casefold()
        try:
            normalized_goal = normalize_goal(normalized_goal)
        except ValueError:
            normalized_goal = ""
        if normalized_goal == "fat_loss":
            goals.update({"strength", "hypertrophy", "general_fitness", "endurance"})
        elif normalized_goal == "strength_hypertrophy":
            goals.update({"strength", "hypertrophy"})
        elif normalized_goal == "functional":
            goals.update({"functional", "general_fitness", "mobility", "endurance", "power"})
    else:
        if "hypertrophy" in lowered or "hipertrof" in lowered or "mišičn" in lowered:
            goals.add("hypertrophy")
        if "strength" in lowered or "moč" in lowered or "jakost" in lowered:
            goals.add("strength")
        if "endurance" in lowered or "vzdržljiv" in lowered:
            goals.add("endurance")
        if "power" in lowered or "eksploziv" in lowered:
            goals.add("power")
        if "general_fitness" in lowered or "splošn" in lowered or "funkcionaln" in lowered:
            goals.add("general_fitness")

    experience = str(profile.get("experience", "")).casefold()
    if experience in {"beginner", "začetnik"}:
        levels = {"beginner"}
    elif experience in {"advanced", "napreden", "napredni"}:
        levels = {"beginner", "intermediate", "advanced"}
    elif experience in {"intermediate", "srednji", "srednje"}:
        levels = {"beginner", "intermediate"}
    elif "beginner" in lowered or "začetnik" in lowered:
        levels = {"beginner"}
    elif "advanced" in lowered or "napred" in lowered:
        levels = {"beginner", "intermediate", "advanced"}
    else:
        levels = {"beginner", "intermediate"}

    records = []
    for exercise in load_catalogue():
        if exercise["id"] in {"one_arm_row", "kettlebell_one_arm_row"}:
            continue
        if exercise["level"] not in levels:
            continue
        if goals and not (set(exercise["goals"]) & goals):
            continue
        available_with_bodyweight = available | {"bodyweight"}
        if not equipment_is_available(exercise, available_with_bodyweight):
            continue
        if exercise["single_joint"] and "advanced" not in levels:
            continue
        if exercise["training_role"] == "stability":
            continue
        records.append(exercise)

    if not records:
        return ""
    priority = {"main": 0, "power": 1, "conditioning": 2, "accessory": 3, "mobility": 4, "stability": 5}
    external_load = {"barbell", "dumbbell", "kettlebell", "weight_plate", "cable", "household_load", "backpack"}
    def bodyweight_option_rank(item):
        # Prefer bodyweight-capable options in the catalogue context even when
        # the user has weights; loaded strength-specific lifts remain available.
        required = set(item["equipment"])
        return 0 if not (required & external_load) else 1
    records.sort(key=lambda item: (
        priority.get(item["training_role"], 9),
        bodyweight_option_rank(item),
        item["single_joint"],
        item["name"],
    ))
    lines = [
        f"- {('predklon z nevtralno hrbtenico (RDL)' if item['id'] == 'romanian_deadlift' else item['name'])} [{item['pattern']}; {item['level']}; oprema: "
        + (", ".join(item["equipment"] + item["equipment_any"]) or "lastna teža")
        + "]"
        for item in records[:28]
    ]
    return (
        "\n\nVERIFIED EXERCISE CATALOGUE FOR THIS PROFILE:\n"
        + "\n".join(lines)
        + "\nUse the exact Slovenian names above. Recommend only exercises from this list "
        "unless you ask a clarifying question. Never infer equipment that is not listed."
    )

def _normalize_slovene_coaching_terms(answer):
    """Correct recurring language, malformed inline markup and hinge terminology."""
    answer = re.sub(r"<\s*/?\s*(?:strong|b|em|i)\s*>", "", answer, flags=re.IGNORECASE)
    answer = re.sub(r"\bvadinega\b", "vadečega", answer, flags=re.IGNORECASE)
    answer = re.sub(r"\bvpoteg\b", "poteg", answer, flags=re.IGNORECASE)
    answer = re.sub(
        r"\bz\s+ročkami\s+oziroma\s+hrbtom\s+se\s+povleci\b",
        "z rokami in hrbtom se povleci",
        answer,
        flags=re.IGNORECASE,
    )
    # Correct occasional mixed-script Cyrillic confusables from model output.
    answer = answer.replace("uravnoteжeno", "uravnoteženo")
    answer = answer.replace("Uravnoteжeno", "Uravnoteženo")
    typo_replacements = (
        (r"\bnaporne\s+presvete\s+krožne\s+treninge\b", "naporne, prehitre krožne treninge"),
        (r"\bpredenava\b", "Preden"),
        (r"\bzačetiva\b", "začniva"),
        (r"\bz\s+dve\s+ročkama\b", "z dvema ročkama"),
        (r"\bhrbtorse\b", "hrbta"),
        (r"\btrg\s+in\s+trup\s+ostajata\s+pokončna\b", "Trup naj ostane pokončen"),
        (r"\bspostiš\b", "spustiš"),
        (r"\brazbremeniša\b", "razbremeniš"),
        (r"\bokrevajnje\b", "okrevanje"),
        (r"\bpristjmp\b", "pristop"),
        (r"\bpovdarjenim\b", "poudarjenim"),
    )
    for pattern, replacement in typo_replacements:
        answer = re.sub(pattern, replacement, answer, flags=re.IGNORECASE)
    replacements = (
        (r"\bpoz\s+dravljen\b", "Pozdravljen"),
        (r"\bizrek gibanja\b", "izvedbo gibanja"),
        (r"\btrilogije\s*\(tricepsa\)", "tricepsa"),
        (r"\btrilogije\b", "tricepsa"),
        (r"\bprsni tisk\b", "potisk za prsi"),
        (r"\bsäte\b", "zadnjice"),
        (r"\bzadnji del hrbet\b", "zadnji del hrbta"),
        (r"\bzgornji del hrbet\b", "zgornji del hrbta"),
        (r"\bmišične masa\b", "mišične mase"),
        (r"\bprilezi daljši počitek\b", "vzemi si daljši počitek"),
        (r"\bna session\b", "na vadbeni dan"),
        (r"\*{0,2}(?:kuei|cua|kosi/napotki):\*{0,2}", "Namigi:"),
        (r"\bdvodimenzionalni potisk za prsi\b", "potisk ročk s tal"),
        (r"\bpredeniva\b", "Preden"),
        (r"\bprednoiva\b", "Preden"),
        (r"\blahko varno začutiva\b", "lahko varno začneva"),
        (r"\bv lasti imej\b", "v rezervi imej"),
        (r"\bpri zglobom\b", "pri sklepu"),
        (r"\bzglobom\b", "sklepom"),
        (r"\bravnomeren\b", "enakomeren"),
        (r"\b2 delovna sklopa na teden\b", "2 treninga na teden"),
        (r"\b2-krat na tedensko\b", "dvakrat tedensko"),
        (r"\bNjen namen\b", "Namen"),
        (r"ali bi z veseljem nadaljevala z naslednjim načrtovanim treningom ali pa morava tokratni urnik morda malce prilagoditi tvojim obveznostim\?", "ali želiš nadaljevati z naslednjim načrtovanim treningom ali pa naj urnik prilagodiva tvojim obveznostim?"),
        (r"ali bi naslednji teden raje ohranila enak načrt z dvem treningoma ali pa začetni obseg malce prilagodiva", "ali naj naslednji teden ohraniva enak načrt z dvema treningoma ali pa začetni obseg nekoliko prilagodiva"),

    )
    for pattern, replacement in replacements:
        def preserve_initial_case(match):
            if match.group(0)[:1].isupper():
                return replacement[:1].upper() + replacement[1:]
            return replacement
        answer = re.sub(pattern, preserve_initial_case, answer, flags=re.IGNORECASE)
    # In RDL/hinge explanations, avoid the misleading cue to keep a perfectly flat back.
    if re.search(r"\b(?:RDL|romunsk\w*\s+mrtv\w*\s+dvig|predklon\w*|hip hinge)\b", answer, re.IGNORECASE):
        hinge_replacements = (
            (r"\bkjer\s+še\s+držiš\s+(?:popolnoma\s+)?raven\s+hrbet\b", "kjer še ohranjaš nevtralni položaj hrbtenice"),
            (r"\bz\s+(?:(?:popolnoma|povsem)\s+)?ravnim(?:\s+in\s+nevtralnim)?\s+hrbtom\b", "z nevtralno hrbtenico"),
            (r"\bhrbet\s+(?:pa\s+)?(?:ohranjaš|ohranjaj|ohranja|naj\s+ostane|ostane)\s+(?:(?:ves\s+čas)\s+)?(?:(?:popolnoma|povsem)\s+)?raven\w*\b", "hrbtenica ohranja naravni nevtralni položaj"),
            (r"\bhrbet\s+ohranjaš\s+v\s+(?:popolnoma\s+)?ravnem\s+položaju\b", "hrbtenica ohranja naravni nevtralni položaj"),
            (r"\bhrbet\s+ostane\s+(?:ves\s+čas\s+)?(?:popolnoma\s+)?raven\b", "hrbtenica ohranja naravni nevtralni položaj"),
            (r"\bhrbet\s+naj\s+ostane\s+(?:ves\s+čas\s+)?(?:popolnoma\s+)?raven\b", "hrbtenica naj ohranja naravni nevtralni položaj"),
            (r"\b(?:popolnoma\s+)?raven\s+hrbet\b", "nevtralni položaj hrbtenice"),
        )
        for pattern, replacement in hinge_replacements:
            answer = re.sub(pattern, replacement, answer, flags=re.IGNORECASE)
    return answer


def _sanitize_power_and_progression_claims(answer):
    """Enforce progression and physiological-language rules consistently."""
    answer = re.sub(
        r"\s+in\s+(?:ustrezno\s+)?spočit(?:im|ega|emu)\s+živčno[- ]mišičn(?:im|ega|emu)\s+sistem(?:om|a|u)",
        "; med serijami pa si vzemi dovolj dolg odmor za ohranjanje hitrosti in kakovosti ponovitev",
        answer,
        flags=re.IGNORECASE,
    )
    answer = re.sub(
        r"(?:popoln(?:a|o)\s+)?obnov(?:a|o|itev)\s+živčn(?:ega|ega)\s+sistem(?:a|u)",
        "ohranjanje hitrosti in kakovosti ponovitev",
        answer,
        flags=re.IGNORECASE,
    )
    answer = re.sub(
        r"(?is)(?:da\s+se\s+)?(?:mišičn(?:i|ega)\s+sistem\s+in\s+)?"
        r"živčn(?:i|ega)\s+(?:odziv|sistem)(?:\s+v\s+celoti)?\s+"
        r"(?:spoči\w*|obnov(?:i|ita|ijo)|regenerir(?:a|ata|ajo))",
        "ohranjanje hitrosti in kakovosti ponovitev",
        answer,
    )
    # Avoid unsupported claims that a training session "exhausts" the CNS
    # or that a short self-report proves nervous-system adaptation.
    answer = re.sub(
        r"(?i)izčrp(?:al|ala|ali|amo|ati|anje)\s+"
        r"(?:centraln\w+\s+)?živčn\w+\s+sistem\w*",
        "povečali nepotrebno utrujenost",
        answer,
    )
    answer = re.sub(
        r"(?i)(?:telo\s+in\s+)?živčn\w+\s+sistem\w*\s+"
        r"(?:se\s+)?(?:(?:je|sta|so)\s+)?(?:lepo\s+)?prilagod\w*",
        "odziv na trening je bil dober",
        answer,
    )
    progression_section = re.compile(
        r"(?is)(\*\*pravilo napredovanja[^*]*\*\*\s*:?[ \t]*)(.*?)(?=\n\s*\n|$)"
    )
    match = progression_section.search(answer)
    if match:
        replacement = (
            match.group(1)
            + "Obremenitev ali zahtevnost povečaj šele, ko zgornjo mejo ciljnega "
            "razpona dosežeš v vsaj dveh primerljivih treningih, z načrtovanim RIR, "
            "stabilno tehniko in ustrezno regeneracijo. Če teh dveh uspešnih "
            "izpostavitev še nimaš, ohrani trenutno obremenitev in najprej potrdi "
            "ponovljivost."
        )
        answer = answer[:match.start()] + replacement + answer[match.end():]
    else:
        already_has_two_exposure_rule = bool(re.search(
            r"vsaj\s+dveh\s+(?:primerljivih|zaporednih|uspešnih)\s+treningih|"
            r"dveh\s+zaporednih\s+treningih|še\s+na\s+eno\s+(?:ponovitev|izpostavitev)",
            answer,
            re.IGNORECASE,
        ))

        def replace_unqualified_progression(_match):
            if already_has_two_exposure_rule:
                # The answer already states the two-exposure criterion.
                # Do not append a contradictory hold instruction to a valid progression.
                return _match.group(0)
            return (
                "\n\nNapredovanje je primerno šele, ko zgornjo mejo ciljnega razpona "
                "dosežeš v vsaj dveh primerljivih treningih z načrtovanim RIR, "
                "stabilno tehniko in ustrezno regeneracijo. Takrat povečaj le eno "
                "spremenljivko za najmanjši razpoložljivi korak; sicer ohrani "
                "trenutno obremenitev in odmerek.\n\n"
            )

        answer = re.sub(
            r"(?is)[^.!?]*(?:naslednji teden|v naslednjem tednu|naslednjem tednu|"
            r"naslednjem treningu|v naslednjem treningu|prihodnjič|naslednjič|"
            r"v naslednji vadbi|pri naslednji vadbi|pri naslednjem treningu)[^.!?]*"
            r"(?:poveč(?:aj|aš|ati|anje|a)|dod(?:aj|aš|ati|amo|a))[^.!?]*[.!?]",
            replace_unqualified_progression,
            answer,
            count=1,
        )
    return answer


def _sanitize_strength_rest_intervals(answer, messages):
    """Preserve adequate rest for primary strength lifts when a short session is requested."""
    user_history = "\n".join(
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    )
    strength_goal = bool(re.search(r"\b(?:moč\w*|strength|strength training)\b", user_history, re.IGNORECASE))
    compound_lift = bool(re.search(
        r"\b(?:počep\w*|squat\w*|mrtv\w*\s+dvig\w*|deadlift\w*|RDL|predklon\w*|"
        r"potisk\w*|bench\s+press|veslan\w*|row)\b",
        answer,
        re.IGNORECASE,
    ))
    if not strength_goal or not compound_lift:
        return answer

    short_rest = re.compile(r"\b(?:60|75|90)\s*(?:sekund\w*|seconds?|sec|s)\b", re.IGNORECASE)
    if not short_rest.search(answer):
        return answer

    answer = short_rest.sub("2–3 min", answer)
    time_limited = bool(re.search(r"\b(?:20|25|30)[-\s]*(?:minut\w*|min)\b", user_history, re.IGNORECASE))
    if time_limited:
        note = (
            "Pri glavnih večsklepnih vajah ohrani dovolj odmora za kakovost izvedbe. "
            "Če razpoložljivi čas ne zadošča, zmanjša število vaj ali delovnih serij, ne pa odmora."
        )
        if "zmanjša število vaj" not in answer.casefold():
            answer = answer.rstrip() + "\n\n" + note
    return answer


def _sanitize_model_markup(answer):
    """Remove accidental raw HTML tags emitted by the language model; Markdown remains supported."""
    return re.sub(
        r"</?(?:strong|b|em|i|p|br|ul|ol|li|div|span|h[1-6])\b[^>]*>",
        "",
        answer,
        flags=re.IGNORECASE,
    )


def _sanitize_onboarding_questions(answer, messages):
    """Keep intake to one high-value question and never skip an unanswered safety gate."""
    user_history = "\n".join(
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    )
    lowered = user_history.casefold()

    compound_health_intake = re.search(
        r"\s+(?:in|ter)\s+(?:ali\s+)?(?:imaš|občutiš|te\s+muči).{0,120}"
        r"(?:bolečin\w*|poškodb\w*|omejitv\w*|zdravstven\w*)",
        answer,
        re.IGNORECASE,
    )
    if compound_health_intake and "?" in answer:
        answer = answer[:compound_health_intake.start()].rstrip(" ,;:") + "?"

    fitness_intent = bool(re.search(
        r"(bolj fit|telesn\w*\s+pripravljenost|splošn\w*\s+pripravljenost|funkcional\w*|"
        r"kondic\w*|moč\w*|mišičn\w*\s+mas\w*|maščob\w*|redn\w* trenir|"
        r"začnem trenir|program\w*|vadbeni program|workout|training plan)",
        lowered,
    ))
    safety_clear = _has_safety_clearance(messages) if fitness_intent else True
    safety_question_present = "?" in answer and bool(re.search(
        r"(bolečin\w*|poškodb\w*|omejitv\w*|zdravstven\w*|pain|injur\w*|health restriction)",
        answer,
        re.IGNORECASE,
    ))

    if fitness_intent and safety_clear and _is_safety_question(answer):
        retained = [
            part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", answer)
            if part.strip() and not _is_safety_question(part)
        ]
        if retained:
            return " ".join(retained)
        return "Hvala, to sem upošteval. Nadaljujeva z naslednjim korakom priprave tvojega profila."

    if fitness_intent and not safety_clear:
        safety_gate_acknowledged = any(
            "varnostnega vprašanja še nisi odgovoril" in item.get("content", "").casefold()
            for item in messages
            if isinstance(item, dict) and item.get("role") == "model"
            and isinstance(item.get("content"), str)
        )
        non_prescriptive_intake_question = bool(
            safety_gate_acknowledged
            and answer.count("?") == 1
            and re.search(
                r"(izkušnj\w* z vadb|kakšno opremo|katero opremo|oprema.{0,30}na voljo|"
                r"kolikokrat.{0,30}(teden|tedensko)|koliko časa.{0,30}(trening|vadb)|"
                r"glavni cilj|kaj želiš predvsem|how much experience|what equipment|"
                r"how many days|how long|main goal)",
                answer,
                re.IGNORECASE,
            )
        )
        if non_prescriptive_intake_question:
            return answer
        if safety_question_present and answer.count("?") == 1:
            return answer
        if "?" in answer or re.search(
            r"(individualni program|vadbeni program|serij\w* po|ponovitev|delovn\w* serij)",
            answer,
            re.IGNORECASE,
        ):
            return (
                "Preden pripravim individualni trening, najprej preveriva varnost: " +
                INITIAL_SAFETY_QUESTION_SL
            )
        return answer

    if answer.count("?") > 1:
        return answer[:answer.find("?") + 1].strip()

    compound_request = re.search(
        r"\s+(?:in|ter)\s+(?:približno\s+)?(?:koliko\s+časa|koliko\s+minut|"
        r"kakšno\s+opremo|s\s+kakšno\s+opremo|kolikokrat\s+na\s+teden)\b",
        answer,
        re.IGNORECASE,
    )
    if compound_request and "?" in answer:
        return answer[:compound_request.start()].rstrip(" ,;:") + "?"
    return answer



def _sanitize_deadlift_substitution_claims(answer, messages):
    """Avoid presenting an RDL as a biomechanically identical deadlift substitute."""
    user_history = "\n".join(
        message.get("content", "")
        for message in messages
        if message.get("role") == "user" and isinstance(message.get("content"), str)
    )
    deadlift_context = re.search(
        r"\b(?:mrtv\w*\s+dvig\w*|deadlift)\b", user_history, re.IGNORECASE
    )
    substitution_context = re.search(
        r"\b(?:namesto|zamenj\w*|alternativ\w*|replace|substitut\w*)\b",
        user_history,
        re.IGNORECASE,
    )
    mentions_rdl = re.search(
        r"\b(?:RDL|romunsk\w*\s+mrtv\w*\s+dvig\w*)\b", answer, re.IGNORECASE
    )
    if not (deadlift_context and substitution_context and mentions_rdl):
        return answer

    answer = re.sub(
        r"\bpopolnoma\s+posnema\s+mehaniko\s+(?:klasičnega\s+)?mrtvega\s+dviga\b",
        "ohranja soroden vzorec kolčnega zgiba in poudarek na zadnji verigi, "
        "vendar ni biomehansko enak klasičnemu mrtvemu dvigu",
        answer,
        flags=re.IGNORECASE,
    )
    answer = re.sub(
        r"\b(?:completely|fully)\s+(?:mimics|replicates)\s+(?:the\s+)?"
        r"(?:mechanics|movement)\s+of\s+(?:a\s+)?(?:conventional\s+)?deadlift\b",
        "preserves a related hip-hinge and posterior-chain emphasis, but is not "
        "biomechanically identical to a conventional deadlift",
        answer,
        flags=re.IGNORECASE,
    )

    answer = re.sub(
        r"\b(?:RDL|romunsk\w*\s+mrtv\w*\s+dvig\w*)\s+"
        r"(?:je|predstavlja)\s+(?:popolnoma\s+)?"
        r"(?:enakovreden|enak|identičen)\s+(?:klasičnemu\s+)?mrtvemu\s+dvigu\b",
        "RDL ohranja soroden vzorec kolčnega zgiba in poudarek na zadnji verigi, "
        "vendar ni biomehansko enak klasičnemu mrtvemu dvigu",
        answer,
        flags=re.IGNORECASE,
    )
    answer = re.sub(
        r"\b(?:RDL|Romanian deadlift)\s+(?:is|represents)\s+"
        r"(?:fully\s+|completely\s+)?(?:equivalent|identical)\s+to\s+"
        r"(?:a\s+)?(?:conventional\s+)?deadlift\b",
        "RDL preserves a related hip-hinge and posterior-chain emphasis, but is "
        "not biomechanically identical to a conventional deadlift",
        answer,
        flags=re.IGNORECASE,
    )
    return answer



def _sanitize_unverified_exercise_parameters(answer, messages):
    """Prevent the model from inventing exercise doses absent from the user's record."""
    user_history = "\n".join(
        item.get("content", "")
        for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    )
    assistant_history = "\n".join(
        item.get("content", "")
        for item in messages
        if item.get("role") == "model" and isinstance(item.get("content"), str)
    )
    latest_user = next(
        (
            item.get("content", "")
            for item in reversed(messages)
            if item.get("role") == "user" and isinstance(item.get("content"), str)
        ),
        "",
    )

    deadlift_context = re.search(
        r"\b(?:mrtv\w*\s+dvig\w*|deadlift)\b", user_history, re.IGNORECASE
    )
    substitution_context = re.search(
        r"\b(?:namesto|zamenj\w*|alternativ\w*|replace|substitut\w*)\b",
        user_history,
        re.IGNORECASE,
    )
    mentions_rdl = re.search(
        r"\b(?:RDL|romunsk\w*\s+mrtv\w*\s+dvig\w*)\b",
        answer,
        re.IGNORECASE,
    )
    original_deadlift_dose = re.search(
        r"(?:mrtv\w*\s+dvig\w*|deadlift)[^\n]{0,100}"
        r"\b\d+\s*[x×]\s*\d+\b",
        user_history,
        re.IGNORECASE,
    ) or re.search(r"\b\d+\s*[x×]\s*\d+\b", latest_user)
    if deadlift_context and substitution_context and mentions_rdl and not original_deadlift_dose:
        already_asked = "prvotni odmerek" in assistant_history.casefold()
        if already_asked and re.search(r"(na voljo imam|klopi nimam|ročk)", latest_user, re.IGNORECASE):
            return (
                "Razumem: na voljo imaš ročke in lastno težo, klopi pa za RDL ne potrebuješ. "
                "Da ne bom ugibal o odmerku ali obremenitvi, mi povej še: kakšen je bil "
                "prvotni odmerek mrtvega dviga (serije × ponovitve) in katere teže ročk imaš?"
            )
        if already_asked and re.search(r"(ohraniti vzorec|enak namen|namen treninga)", latest_user, re.IGNORECASE):
            return (
                "Razumem. RDL ohranja soroden kolčni zgib in poudarek na zadnji verigi. "
                "Za konkreten odmerek mi manjkata še prvotni odmerek (serije × ponovitve) "
                "in teže ročk. Kakšen je bil prvotni odmerek in katere teže ročk imaš?"
            )
        return (
            "Z ročkami je lahko primerna alternativa **predklon z nevtralno hrbtenico (RDL)**, "
            "če ga obvladaš in razpoložljive ročke omogočajo ustrezen izziv. Ohranja soroden "
            "vzorec predklona in poudarek na zadnji verigi, vendar ni biomehansko enak "
            "klasičnemu mrtvemu dvigu: razlikujejo se začetni položaj, obseg giba, upogib "
            "kolen in razporeditev obremenitve. Ker ne poznam odmerka iz tvojega programa "
            "niti teže ročk, ne bom ugibal serij, ponovitev, tempa ali bremena. Pri prvi "
            "izvedbi izberi obvladljivo breme, ohrani ciljni napor iz programa le, če je "
            "primeren za RDL, in preveri kakovost gibanja. Kakšen je bil prvotni odmerek "
            "mrtvega dviga (serije in ponovitve) in katere teže ročk imaš na voljo?"
        )

    one_exposure = bool(re.search(
        r"prvi.{0,60}(?:uspeš\w*|izpostavitv\w*)|"
        r"šele\s+prvi\s+tak\s+uspeš\w*\s+trening",
        user_history,
        re.IGNORECASE,
    ))
    next_session_request = bool(re.search(
        r"(?:kaj\s+naj\s+naredim|kaj\s+naj\s+storim).{0,50}"
        r"(?:naslednj\w*\s+(?:vadb\w*|trening\w*)|pri\s+naslednj\w*)",
        latest_user,
        re.IGNORECASE,
    ))
    rep_match = re.search(
        r"(?:vse\s+serije\s+po\s+|\b)(\d{1,2})\s+ponovitev",
        user_history,
        re.IGNORECASE,
    )
    if one_exposure and rep_match and re.search(r"počep", user_history, re.IGNORECASE):
        exact_set_count = re.search(
            r"\b\d+\s*[x×]\s*\d+\b|"
            r"\b\d+\s+serij\w*.{0,40}\b\d+\s+ponovitev",
            user_history,
            re.IGNORECASE,
        )
        if not exact_set_count:
            reps = rep_match.group(1)
            rir_known = bool(re.search(r"RIR\s*3|3\s+ponovitev\s+v\s+rezervi", user_history, re.IGNORECASE))
            effort = "približno RIR 3" if rir_known else "enak načrtovani občutek napora kot zadnjič"
            if next_session_request:
                return (
                    f"Pri naslednjem treningu ponovi počep z isto obremenitvijo in enakim številom "
                    f"serij kot zadnjič. V vsaki seriji ciljaj na {reps} ponovitev in {effort}. "
                    "Ohrani enako kontrolirano amplitudo in tehniko. Natančnega števila serij "
                    "in tempa nimam zabeleženega, zato ju ne bom ugibal. Če boš enako dozo "
                    "ponovno izvedel z dobro tehniko in ustrezno regeneracijo, boš imel dve "
                    "primerljivi uspešni izpostavitvi; šele nato lahko razmisliva o najmanjšem "
                    "povečanju obremenitve."
                )
            if re.search(r"tehnik\w*", latest_user, re.IGNORECASE):
                recovery_question_already_asked = bool(re.search(
                    r"(?:regeneracij\w*|naslednji\s+dan|24\s*[–-]?\s*48).{0,120}"
                    r"(?:počutil|spoč|utrujen|bolečin)|"
                    r"(?:počutil|spoč|utrujen).{0,120}(?:naslednji\s+dan|24\s*[–-]?\s*48|po\s+treningu)",
                    assistant_history,
                    re.IGNORECASE,
                ))
                if recovery_question_already_asked:
                    return (
                        "Dobro, tehnika je bila dobra. Ker še nimam podatka o regeneraciji po "
                        "treningu, obdrži isto obremenitev in enako število serij kot zadnjič. "
                        f"Ohrani {reps} ponovitev na serijo z {effort}; breme povečaj šele po "
                        "drugi primerljivi uspešni izvedbi z ustrezno regeneracijo. "
                        "Ko boš lahko, sporoči, ali si v 24–48 urah po treningu okreval "
                        "običajno, brez nenavadne utrujenosti ali bolečin."
                    )
                return (
                    "Dobro, tehnika je bila dobra. Ker je bila to še vedno samo ena uspešna "
                    "izpostavitev, naslednjič ohrani isto obremenitev in enako število serij "
                    f"kot zadnjič ter izvedi {reps} ponovitev na serijo z {effort}. "
                    "Breme povečaj šele po drugi primerljivi uspešni izvedbi z ustrezno "
                    "regeneracijo. Kako si se počutil naslednji dan po treningu?"
                )
            if re.search(r"(poveč\w*|dodaj\w*).{0,30}(tež\w*|obremen|breme)", latest_user, re.IGNORECASE):
                return (
                    "Za zdaj še ne povečuj obremenitve. Ker je bila to prva uspešna izvedba "
                    f"{reps} ponovitev z {effort}, naslednjič ponovi enako vajo z isto težo "
                    "in enakim številom serij kot zadnjič. O povečanju razmišljaj šele po "
                    "drugi primerljivi uspešni izvedbi. Kako si se počutil v 24–48 urah po treningu?"
                )

    two_exposures = bool(re.search(
        r"(?:v|po)\s+dveh\s+zaporednih\s+primerljivih\s+treningih|"
        r"dveh\s+zaporednih\s+primerljivih\s+treningih",
        user_history,
        re.IGNORECASE,
    ))

    # A successful two-exposure rule is not permission to invent a load or
    # volume. If the conversation lacks the exact exercise, current load or
    # set/rep prescription, ask for the missing record before giving numbers.
    if two_exposures:
        recovery_reported = bool(re.search(
            r"regeneracij\w*.{0,40}(?:dobra|ustrezna|normalna)|"
            r"(?:dobro|normalno)\s+okrev\w*|"
            r"naslednji\s+dan.{0,50}(?:brez\s+težav|brez\s+bolečin|spoč|normalno)|"
            r"(?:brez|ni)\s+(?:nenavadne\s+)?utrujenosti",
            user_history,
            re.IGNORECASE,
        ))
        poor_recovery_reported = bool(re.search(
            r"(slab\w*\s+regeneracij|slabo\s+okrev|"
            r"nenavadn\w*\s+utrujen\w*|še\s+sem\s+utrujen|"
            r"poor\s+recovery|unusually\s+fatigued|still\s+fatigued)",
            user_history,
            re.IGNORECASE,
        ))
        progression_claim = bool(re.search(
            r"(poveč\w*.{0,35}(?:tež\w*|obremen\w*|breme)|"
            r"dodaj\w*.{0,25}(?:tež\w*|obremen\w*|breme)|"
            r"(?:increase|add)\s+(?:the\s+)?(?:load|weight)|"
            r"\b\d+(?:[.,]\d+)?\s*kg\b|\b\d+\s*[x×]\s*\d+\b)",
            answer,
            re.IGNORECASE,
        ))
        if progression_claim and poor_recovery_reported:
            return (
                "Čeprav sta bili izvedbi uspešni, je slabša regeneracija razlog, da "
                "obremenitve še ne povečava. Najprej počakaj, da se počutje vrne na "
                "običajno raven; nato ponovno oceni tehniko, napor in regeneracijo. "
                "Za zdaj ohrani ali po potrebi nekoliko zmanjša trenutno dozo."
            )
        if progression_claim and not recovery_reported:
            recovery_question_already_asked = bool(re.search(
                r"(?:regeneracij\w*|naslednji\s+dan).{0,160}"
                r"(?:spoč|utrujen|bolečin|recovery|fatigue)|"
                r"(?:spoč|utrujen).{0,160}(?:naslednji\s+dan|regeneracij)",
                assistant_history,
                re.IGNORECASE,
            ))
            if recovery_question_already_asked:
                return (
                    "Dobra tehnika in primeren občutek napora sta pozitivna. Ker še nimam "
                    "podatka o regeneraciji naslednji dan, obremenitve še ne povečuj; za zdaj "
                    "ohrani enako dozo. Ko boš lahko, sporoči, ali si bil naslednji dan "
                    "običajno spočit ali nenavadno utrujen."
                )
            return (
                "Dve primerljivi uspešni izvedbi sta dober znak, vendar pred povečanjem "
                "obremenitve preveriva še regeneracijo. Kako si se počutil naslednji dan "
                "po zadnjem treningu – običajno spočit ali nenavadno utrujen?"
            )
        if progression_claim and recovery_reported:
            exercise_known = bool(re.search(
                r"počep\w*|mrtv\w*\s+dvig\w*|deadlift|bench\s+press|"
                r"potisk\w*|veslan\w*|row\b",
                user_history,
                re.IGNORECASE,
            ))
            load_known = bool(re.search(
                r"\b\d+(?:[.,]\d+)?\s*kg\b", user_history, re.IGNORECASE
            ))
            set_count_known = bool(re.search(r"\b\d+\s*[x×]\s*\d+\b", user_history))
            if not (exercise_known and load_known and set_count_known):
                return (
                    "Regeneracija je ustrezna, zato lahko razmisliva o majhnem napredku. "
                    "Ker nimam zanesljivega zapisa konkretne vaje, trenutne obremenitve "
                    "in števila serij ter ponovitev, ne bom ugibal kilogramov ali obsega. "
                    "Katera vaja je v programu in kakšen odmerek trenutno izvajaš "
                    "(obremenitev ter serije × ponovitve)?"
                )
    progression_context = (
        two_exposures
        and bool(re.search(r"8[–-]10", user_history))
        and bool(re.search(r"RIR\s*3|tri\s+ponovitve\s+v\s+rezervi", user_history, re.IGNORECASE))
        and bool(re.search(r"10\s+ponovitev", user_history, re.IGNORECASE))
    )
    if progression_context:
        recovery_reported = bool(re.search(
            r"regeneracij\w*.{0,40}(?:dobra|ustrezna|normalna)|"
            r"(?:dobro|normalno)\s+okrev\w*|"
            r"naslednji\s+dan.{0,50}(?:brez\s+težav|brez\s+bolečin|spoč|normalno)|"
            r"(?:brez|ni)\s+(?:nenavadne\s+)?utrujenosti",
            user_history,
            re.IGNORECASE,
        ))
        technique_and_effort = bool(re.search(
            r"tehnik\w*.{0,40}(?:dobra|stabilna)|"
            r"(?:ni|ni bil|ni bilo)\s+pretež\w*|trening\s+ni\s+bil\s+pretež\w*",
            user_history,
            re.IGNORECASE,
        ))
        if not recovery_reported:
            recovery_question_already_asked = bool(re.search(
                r"(?:regeneracij\w*|naslednji\s+dan).{0,120}"
                r"(?:spoč|utrujen|bolečin|recovery|fatigue)|"
                r"(?:spoč|utrujen).{0,120}(?:naslednji\s+dan|regeneracij)",
                assistant_history,
                re.IGNORECASE,
            ))
            if recovery_question_already_asked:
                return (
                    "Dobra tehnika in primeren občutek napora sta pozitivna. Ker še nimam "
                    "podatka o regeneraciji naslednji dan, obremenitve še ne povečuj; za zdaj "
                    "ohrani enako dozo. Ko boš lahko, sporoči, ali si bil naslednji dan "
                    "običajno spočit ali nenavadno utrujen."
                )
            if technique_and_effort:
                return (
                    "Dobro, to potrjuje stabilno tehniko in primeren občutek napora. "
                    "Pred povečanjem bremena preveriva še regeneracijo: ali si bil naslednji "
                    "dan običajno spočit, brez nenavadne utrujenosti ali bolečin?"
                )
            return (
                "Podatki kažejo, da si zgornjo mejo razpona dosegel v dveh primerljivih "
                "treningih z RIR 3 in stabilno tehniko. Preden potrdim povečanje obremenitve, "
                "preveriva še regeneracijo: kako si se počutil naslednji dan po zadnjem treningu?"
            )
        exercise_known = bool(re.search(
            r"počep\w*|mrtv\w*\s+dvig\w*|deadlift|bench press|potisk\w*|veslan\w*|row\b",
            user_history,
            re.IGNORECASE,
        ))
        load_known = bool(re.search(r"\b\d+(?:[.,]\d+)?\s*kg\b", user_history, re.IGNORECASE))
        set_count_known = bool(re.search(r"\b\d+\s*[x×]\s*\d+\b", user_history))
        if not (exercise_known and load_known and set_count_known):
            return (
                "Ker sta dve primerljivi uspešni izpostavitvi potrjeni in je regeneracija ustrezna, "
                "je naslednji korak lahko najmanjše razpoložljivo povečanje obremenitve; nato se "
                "vrni na spodnjo mejo razpona, 8 ponovitev na serijo, in ohrani enako število serij "
                "kot v programu. Ker nimam zapisa točne vaje, trenutnega bremena ali števila serij, "
                "ne bom ugibal kilogramov ali obsega. Spreminjaj samo eno spremenljivko in spremljaj "
                "tehniko ter RIR."
            )
    return answer


def _sanitize_unverified_training_history_claims(answer, messages):
    """Remove specific claims about the user's training timeline that are absent from their history."""
    user_history = "\n".join(
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    )
    timeline = re.compile(r"\b(?:letos|lani|lansko leto|pred\s+\d+\s+leti|že\s+\d+\s+let)\b", re.IGNORECASE)
    if timeline.search(user_history):
        return answer
    unsupported_claim = re.compile(
        r"(?is)(?:glede na to, da si|ker si|vidim, da si|saj si)"
        r".{0,100}\b(?:letos|lani|lansko leto|pred\s+\d+\s+leti|že\s+\d+\s+let)\b"
        r".{0,100}\b(?:začel|začela|treniral|trenirala|vadil|vadila|opravil|opravila)\b"
        r"[^.!?]*[.!?]\s*"
    )
    return unsupported_claim.sub("", answer)


def _sanitize_unrequested_user_name(answer):
    """Remove accidental direct address to the coach brand owner."""
    answer = re.sub(r"(?im)^\s*Grega,\s*", "", answer)
    # Also catch vocative use embedded in a sentence, e.g. "Odlično, Grega!".
    answer = re.sub(r"(?i)(,\s*)?Grega(?=[,!?])[,!?]?", "", answer)
    answer = re.sub(r",\s*(?=[.!?])", "", answer)
    return answer


def _sanitize_unverified_training_dose(answer, messages, language="sl"):
    """Withhold individualized training doses until explicit safety clearance."""
    user_texts = [
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    ]
    if not user_texts or _has_safety_clearance(messages):
        return answer
    history = "\n".join(user_texts)
    exercise_context = bool(re.search(
        r"(zgib|počep|počepu|veslan|mrtv\w* dvig|predklon|potisk|sklec|vajo|vaje|trening|"
        r"squat|deadlift|hinge|row|pull.?up|push.?up|press|lunge|workout|exercise)",
        history,
        re.IGNORECASE,
    ))
    dose_pattern = (
        r"\b\d+\s*(?:serij\w*|setov)\b.{0,100}\b\d+\s*(?:ponovitev|ponovitve|ponovitv)\b|"
        r"\b\d+\s*(?:sets?)\b.{0,100}\b\d+\s*(?:reps?|repetitions?)\b|"
        r"\b\d+\s*[x×]\s*\d+\b|"
        r"\b\d+(?:[.,]\d+)?\s*(?:kg|kilograms?|lb|lbs|pounds?)\b"
    )
    individualized_dose = bool(re.search(dose_pattern, answer, re.IGNORECASE))
    if not exercise_context or not individualized_dose:
        return answer

    safe_sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer)
        if sentence.strip() and not re.search(dose_pattern, sentence, re.IGNORECASE)
    ]
    introduction = " ".join(safe_sentences).strip()
    if language == "en":
        if not introduction:
            introduction = "I can explain the exercise and its purpose."
        return (
            introduction
            + "\n\nBefore prescribing sets, repetitions, or a load, I need to check safety: "
            + INITIAL_SAFETY_QUESTION_EN
        )
    if not introduction:
        introduction = "Lahko ti razložim izvedbo in namen vaje."
    return (
        introduction
        + "\n\nPreden določim serije, ponovitve ali obremenitev, moram preveriti varnost: "
        + INITIAL_SAFETY_QUESTION_SL
    )
def _sanitize_unverified_safety_claim(answer, messages):
    """Reject model claims that the user cleared safety when no user did so."""
    user_history = "\n".join(
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    )
    if _has_safety_clearance(messages):
        return answer
    claim = re.search(
        r"(?:ker|saj)\s+(?:si\s+)?(?:potrdil|povedal),?\s+da\s+(?:nimaš|si brez)|"
        r"(?:ker|odlično,?\s+(?:ker|da)|super,?\s+da|vesel(?:a)?\s+sem,?\s+da)\s+"
        r"(?:nimaš|nimaš nobenih|si brez|ni nobenih)\s+"
        r"(?:bolečin|poškodb|omejitev|zdravstvenih težav)|"
        r"(?:vesel(?:a)?\s+sem,?\s+da)\s+(?:ni|nimaš)\s+"
        r"(?:nobenih\s+)?(?:bolečin|poškodb|omejitev)|"
        r"(?:ker|saj).{0,80}(?:nisi omenil|nisi navedel|nisi poročal).{0,60}"
        r"(?:bolečin|poškodb|omejitv\w*|zdravstven\w*)|"
        r"(?:sva|smo|si).{0,40}zdravstven\w*\s+(?:pregled|preverjanje).{0,40}"
        r"(?:opravila|zaključila|končala)|"
        r"zdravstven\w*\s+(?:pregled|preverjanje).{0,40}"
        r"(?:je bil|je bilo)\s+(?:že\s+)?(?:opravljen|zaključen)|"
        r"(?:since|because)\s+(?:you\s+)?(?:did not|didn't|have not|haven't)\s+"
        r"(?:mention|report|tell me about).{0,100}(?:pain|injur\w*|limitation)|"
        r"(?:since|because)\s+(?:you\s+)?(?:have no|do not have|don't have)\s+"
        r"(?:pain|injur\w*|limitation)|"
        r"(?:you confirmed|you told me)\s+(?:that\s+)?(?:you have no|you do not have|you don't have)\s+"
        r"(?:pain|injur\w*|limitation)|"
        r"(?:we have already completed|your health screening is complete)",
        answer,
        re.IGNORECASE,
    )
    if not claim:
        return answer
    if re.search(r"\b(?:since|because|you confirmed|you told me)\b", answer, re.IGNORECASE):
        return (
            "You have not explicitly confirmed that, so I will not assume you are free "
            "from restrictions. " + INITIAL_SAFETY_QUESTION_EN
        )
    return (
        "Tega še nisi izrecno potrdil, zato ne bom predpostavljal, da nimaš omejitev. "
        + INITIAL_SAFETY_QUESTION_SL
    )


def _sanitize_unlisted_support(answer, messages):
    """Keep bodyweight-only regressions free of unconfirmed props."""
    if _profile_available_equipment(messages) != {"bodyweight"}:
        return answer
    phrase = re.compile(
        r"višj\w*\s+oporo,?\s*npr\.?\s*(?:ob|na)\s*(?:sten\w*|pult\w*)"
        r"(?:\s+ali\s+(?:stabilen\s+)?rob)?|"
        r"(?:skleca|sklece)\s+(?:ob|na)\s+(?:sten\w*|pult\w*)|"
        r"npr\.?\s*(?:ob|na)\s*(?:sten\w*|pult\w*|stol\w*|klop\w*|miz\w*)",
        re.IGNORECASE,
    )
    if not phrase.search(answer):
        return answer
    answer = re.sub(
        r"višj\w*\s+oporo,?\s*npr\.?\s*(?:ob|na)\s*(?:sten\w*|pult\w*)"
        r"(?:\s+ali\s+(?:stabilen\s+)?rob)?",
        "izvedbo sklece na kolenih ali s krajšim obsegom giba",
        answer,
        flags=re.IGNORECASE,
    )
    answer = re.sub(
        r"(?:skleca|sklece)\s+(?:ob|na)\s+(?:sten\w*|pult\w*)",
        "skleca na kolenih",
        answer,
        flags=re.IGNORECASE,
    )
    answer = re.sub(
        r"npr\.?\s*(?:ob|na)\s*(?:sten\w*|pult\w*|stol\w*|klop\w*|miz\w*)",
        "na kolenih ali s krajšim obsegom giba",
        answer,
        flags=re.IGNORECASE,
    )
    return answer


def _bodyweight_only_program_note(messages):
    """Add a transparent equipment limitation when no pulling anchor exists."""
    profile = _profile_from_messages(messages) or {}
    equipment = set(profile.get("equipment") or [])
    if not equipment or equipment != {"bodyweight"}:
        return None
    user_text = " ".join(
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    ).casefold()
    if not re.search(r"program|trening|vadb|sestavi|pripravi", user_text):
        return None
    return (
        "Pomembna omejitev opreme: ker imaš na voljo samo lastno težo in ni potrjene varne "
        "opore, ta program ne vsebuje obremenjenega vlečnega vzorca za hrbet. Ne bom predlagal "
        "veslanja pod mizo ali improviziranih opor. Za popolnejši razvoj hrbtnih mišic bi "
        "potreboval elastiko, drog ali drugo stabilno oporo. Pri hipertrofiji je napredovanje "
        "zgolj z lastno težo omejeno; zahtevnejši vzvodi, enostranske različice, nadzorovan "
        "tempo in premori lahko pomagajo, vendar ne nadomestijo vedno zunanje obremenitve. "
        "Tudi predklon z nevtralno hrbtenico brez dodatne obremenitve ni enakovreden obremenjenemu RDL."
    )


def _pending_safety_reply(latest, *, repeat_question=True):
    """Acknowledge intake information without nagging after the safety gate was repeated."""
    lowered = latest.casefold()
    if re.search(r"\b(?:dvakrat|2[- ]krat|2x)\b.{0,30}(?:tedensko|na teden)|(?:tedensko|na teden).{0,30}\b(?:dvakrat|2[- ]krat|2x)\b", lowered):
        acknowledgement = "Upošteval bom, da želiš vaditi dvakrat tedensko."
    elif "vzdržljivost" in lowered and "mišičn" in lowered:
        acknowledgement = "Razumem, trenutno je prednost vzdržljivost, ne mišična masa."
    elif re.search(r"(?:25|50)\s*(?:minut|min)|(?:25|50)\s*(?:in|ali)\s*(?:25|50)", lowered):
        acknowledgement = "Upošteval bom, da imaš različno dolg čas za vadbo."
    elif "sobno kolo" in lowered or "sprehod" in lowered:
        acknowledgement = "Sobno kolo in sprehodi so dobra osnova za razvoj kondicije."
    elif "ročk" in lowered and "stol" in lowered:
        acknowledgement = "Upošteval bom, da imaš doma lažje ročke in stol."
    elif "lastno težo" in lowered and ("stol" in lowered or "elastik" in lowered):
        acknowledgement = "Razumem, da imaš na voljo lastno težo, stol in elastiko."
    elif re.search(r"(skoraj nič|ne treniram|začetnik|še nikoli).{0,40}(tren|utež)|"
                   r"(tren|utež).{0,40}(skoraj nič|ne treniram|začetnik|še nikoli)", lowered):
        acknowledgement = "Ker trenutno nimaš veliko trening izkušenj, bova začela postopno."
    elif re.search(r"(tri leta|3 leta).{0,60}(fitnes|trenir)|"
                   r"(fitnes|trenir).{0,60}(tri leta|3 leta)", lowered):
        acknowledgement = "Upošteval bom tvoje približno triletne izkušnje in dostop do fitnesa."
    else:
        acknowledgement = "Hvala, ta podatek bom upošteval."
    if not repeat_question:
        return (
            acknowledgement
            + " Varnostnega vprašanja še nisi odgovoril, zato ne bom sklepal, da nimaš "
            "bolečin, poškodb, gibalnih omejitev ali zdravstvenih zadržkov. Brez te potrditve "
            "ne bom sestavil individualnega programa ali določal obremenitev. Splošne "
            "informacije lahko še vedno razložim; do takrat ostaneva pri splošnih informacijah, "
            "ne pri individualnem programu."
        )
    return (
        acknowledgement
        + " Varnostnega vprašanja pa še nisi odgovoril, zato ne bom sklepal, "
        "da omejitev ni. " + INITIAL_SAFETY_QUESTION_SL
    )


def _onboarding_quick_replies(answer, messages=None, response_language="sl"):
    """Return short, accessible choices for ATENA's current guided onboarding question."""
    value = str(answer or "").casefold()
    english = str(response_language or "").casefold().startswith("en")
    choices = None
    if _is_safety_question(answer):
        choices = ["No, none of these", "Yes, I have a limitation or injury", "I'm not sure"] if english else ["Ne, nimam teh težav", "Da, imam omejitev ali poškodbo", "Nisem prepričan/-a"]
    elif re.search(r"(kakšno opremo|katero opremo|oprema.{0,30}na voljo|equipment.{0,30}available)", value):
        choices = ["Bodyweight only", "Resistance bands", "Dumbbells", "Kettlebell", "Dumbbells and kettlebell", "Full gym"] if english else ["Samo lastna teža", "Elastike", "Ročke", "Kettlebell", "Ročke in kettlebell", "Polno opremljen fitnes"]
    elif re.search(r"(kolikokrat|pogostost|how many times|days per week)", value):
        choices = ["2 days", "3 days", "4 days"] if english else ["2-krat na teden", "3-krat na teden", "4-krat na teden"]
    elif re.search(r"(koliko časa|koliko minut|time.{0,20}available|how long)", value):
        choices = ["20–30 minutes", "30–45 minutes", "45–60 minutes", "60+ minutes"] if english else ["20–30 minut", "30–45 minut", "45–60 minut", "60+ minut"]
    elif re.search(r"(izkušnj.{0,20}vadb|začetnik|beginner|training experience)", value):
        choices = ["Beginner / limited experience", "I train regularly"] if english else ["Začetnik/-ca ali malo izkušenj", "Redno treniram"]
    elif re.search(r"(kaj želiš|glavni cilj|predvsem razvijati|what would you like|main goal)", value):
        choices = ["Strength + muscle mass", "Functional fitness", "Fat loss"] if english else ["Moč + mišična masa", "Funkcionalna pripravljenost", "Zmanjšanje maščobne mase"]
    elif re.search(r"(kje.{0,30}(?:treniraš|trenirati)|where.{0,30}train|training location)", value):
        choices = ["At home", "At a gym", "Outdoors", "A mix of places"] if english else ["Doma", "V fitnesu", "Na prostem", "Kombinacija okolij"]
    return choices or []


def _has_contextual_frequency_answer(messages):
    """Accept a bare 2–4 only as a direct answer to ATENA's weekly-frequency question."""
    if len(messages) < 2:
        return False
    previous, latest = messages[-2], messages[-1]
    if not (
        isinstance(previous, dict) and previous.get("role") == "model"
        and isinstance(latest, dict) and latest.get("role") == "user"
    ):
        return False
    question = str(previous.get("content") or "").casefold()
    answer = re.sub(r"[.!?,\s]+$", "", str(latest.get("content") or "").strip().casefold())
    asked_frequency = bool(re.search(
        r"(?:kolikokrat|koliko\s+krat|pogostost).{0,80}(?:teden|tedensko|week)|"
        r"(?:how many times|days per week|weekly frequency)",
        question,
    ))
    return asked_frequency and bool(re.fullmatch(r"(?:saj\s*,?\s*)?[2-4](?:\s*(?:x|krat))?", answer))


def _coaching_guardrail_reply(messages):
    """Deterministic safety/persistence gate; never rely on model compliance alone."""
    user_texts = [
        item.get("content", "") for item in messages
        if item.get("role") == "user" and isinstance(item.get("content"), str)
    ]
    assistant_texts = [
        item.get("content", "") for item in messages
        if item.get("role") == "model" and isinstance(item.get("content"), str)
    ]
    if not user_texts:
        return None
    history = "\n".join(user_texts)
    latest = user_texts[-1]
    lowered = latest.casefold()
    history_lower = history.casefold()

    # Red-flag symptoms must persist across turns. A follow-up question must not
    # erase previously reported swelling/locking or inability to bear weight.
    unable_to_bear_weight = bool(re.search(
        r"(?:ne morem|ne zmorem).{0,50}(?:normalno\s+)?(?:obremenit\w*|stopit\w*|hodit\w*)|"
        r"(?:nezmož\w*|težav\w*).{0,50}(?:obremenit\w*|stopit\w*|hodit\w*)|"
        r"(?:cannot|can't|unable to).{0,35}(?:bear weight|put weight|walk|stand)",
        history_lower,
        re.IGNORECASE,
    ))
    if unable_to_bear_weight:
        return (
            "Ker noge ne moreš normalno obremeniti, potrebuješ nujno zdravstveno oceno še danes. "
            "Ne izvajaj počepov, izpadnih korakov ali drugih obremenjenih vaj in ne preizkušaj "
            "kolena z dodatnimi gibi. Obrni se na dežurno zdravstveno službo oziroma nujno "
            "medicinsko pomoč; če je stanje hudo, se hitro slabša ali ne moreš varno do pomoči, "
            "pokliči 112. Ne morem postaviti diagnoze."
        )

    swelling_reported = (
        bool(re.search(r"otekl\w*|swelling|swollen", history_lower))
        and not bool(re.search(
            r"(?:brez|ni|ne)\s+(?:nobene\s+)?otekl\w*|otekline\s+ni|ne\s+oteče|"
            r"no swelling|not swollen|without swelling",
            history_lower,
        ))
    )
    locking_reported = (
        bool(re.search(r"zaklepan\w*|zaklen\w*|locking|locks up", history_lower))
        and not bool(re.search(
            r"(?:brez|ni|ne)\s+(?:nobenega\s+)?zaklepan\w*|ne\s+zaklepa|"
            r"no locking|does not lock|doesn't lock",
            history_lower,
        ))
    )
    knee_swelling_or_locking = (
        bool(re.search(r"kolen\w*|knee", history_lower))
        and (swelling_reported or locking_reported)
    )

    if knee_swelling_or_locking:
        return (
            "Oteklina ali zaklepanje kolena sta opozorilna znaka. Za zdaj ne izvajaj počepov, "
            "izpadnih korakov ali drugih obremenjenih gibov za to koleno. Priporočam čimprejšnjo "
            "zdravstveno oceno, preden se vrneš k obremenjevanju. Če noge ne moreš normalno "
            "obremeniti ali ne moreš stopiti nanjo, poišči nujno zdravstveno pomoč še danes. "
            "Ali lahko trenutno normalno obremenjuješ nogo?"
        )

    recovery_context = bool(re.search(
        r"(slabo spim|slab(?:o|ega) spanec|slaba regeneracija|neprespan|"
        r"sleeping poorly|poor sleep|bad sleep|not sleeping well)",
        history_lower,
    )) and bool(re.search(
        r"(mišice.{0,35}utrujen|utrujen.{0,35}mišic|utrujenost|"
        r"muscle.{0,35}fatigue|fatigue.{0,35}muscle|muscle soreness)",
        history_lower,
    ))
    asks_to_continue = bool(re.search(
        r"(naj kar nadaljujem|ali naj nadaljujem|nadaljujem po načrtu|nadaljujem po planu|"
        r"should i continue|can i continue|continue as planned|keep following the plan)",
        lowered,
    ))
    if recovery_context and asks_to_continue:
        return (
            "Ne nadaljuj avtomatično po prvotnem načrtu, če sta spanec slab in mišična "
            "utrujenost še prisotna. Zahtevnejši trening prestavi, dokler se počutje ne "
            "izboljša; če se želiš gibati, izberi le lahkotno aktivnost, ki ne poveča "
            "utrujenosti ali povzroča bolečine. Izpuščenega obsega ne nadomeščaj z dvojno "
            "vadbo. Ko se regeneracija izboljša, se vrni z nekoliko manjšim obsegom in "
            "preveri odziv. Je utrujenost predvsem v mišicah, ki si jih treniral, ali "
            "občutiš tudi splošno izčrpanost?"
        )

    # Answer persistence questions directly; a conversational response is not a saved change.
    if re.search(r"(ali si že|si že).{0,80}(prilagodil|spremenil|shranil)|naslednj.{0,20}(trening|program).{0,30}(shranjen|spremenjen|prilagojen)", lowered):
        return (
            "Ne morem potrditi, da je naslednji trening že spremenjen ali shranjen. "
            "Sporočilo v klepetu samo po sebi ne posodobi programa. Lahko predlagam "
            "prilagoditev na podlagi tvojega poročila, vendar je ne smem predstavljati "
            "kot shranjeno, dokler je ne potrdi namenski postopek za program oziroma profil."
        )

    # Low-risk technique education for a foot-assisted vertical pull should remain
    # available even while the separate health-intake question is unanswered.
    foot_assisted_pull_context = bool(re.search(
        r"(zgib\w*|vertikaln\w*.{0,25}(?:poteg|vlek)|pull.?up)",
        history_lower,
        re.IGNORECASE,
    )) and bool(re.search(
        r"(oporo\s+stopal|pomag\w*.{0,20}nog\w*|nog\w*.{0,20}pomag\w*|škatl\w*)",
        history_lower,
        re.IGNORECASE,
    ))
    if foot_assisted_pull_context and re.search(
        r"(lažj\w*.{0,35}vertikaln\w*|ne\s+veslanj\w*|ne\s+rowing)",
        lowered,
        re.IGNORECASE,
    ):
        return (
            "Razumem: želiš lažjo različico vertikalnega zgiba, ne veslanja. "
            "Zgib z oporo stopal je vertikalni poteg; škatla ti omogoča, da z nogami "
            "delno razbremeniš roke, trup pa ostane skoraj navpičen."
        )
    if foot_assisted_pull_context and re.search(
        r"(kako.{0,50}(?:postav\w*|položaj\w*|trup\w*|kolk\w*|kolen\w*|stopal\w*)|"
        r"postav\w*.{0,50}(?:trup\w*|kolk\w*|kolen\w*|stopal\w*))",
        lowered,
        re.IGNORECASE,
    ):
        return (
            "Škatlo postavi nekoliko pred drog, tako da lahko nanjo položiš stopala in "
            "ohraniš trup skoraj navpičen. Stopala ostanejo na škatli; kolena in kolki so "
            "udobno pokrčeni, kolena pa se ne naslanjajo na škatlo. Z rokami primi drog "
            "približno v širini ramen, nežno aktiviraj lopatice in ohrani rebra nad medenico. "
            "Med dvigom z nogami pritisni na škatlo le toliko, da zmanjšaš breme rok. "
            "Spuščaj se nadzorovano in se ne odrivaj sunkovito. Če škatla ni stabilna, "
            "te različice ne izvajaj."
        )

    # Explain a movement pattern when the user asks a conceptual question.
    # This is general education, not an individualized exercise prescription.
    row_pattern_context = bool(re.search(r"veslan\w*", history_lower))
    row_conceptual_question = bool(re.search(
        r"(gibaln\w*\s+vzorec|kako\s+naj\s+razumem|isto\s+kot|enako\s+kot|kaj\s+pomeni)",
        lowered,
        re.IGNORECASE,
    ))
    if row_pattern_context and row_conceptual_question:
        if re.search(r"(isto\s+kot|enako\s+kot)", lowered, re.IGNORECASE):
            return (
                "Ne. Veslanje z ročkami v predklonu je horizontalni poteg: trup je nagnjen "
                "naprej, ročke vlečeš proti trupu. Zgib je vertikalni poteg, pri katerem "
                "telo vlečeš navzgor proti drogu. Gre za dva različna gibalna vzorca."
            )
        return (
            "Veslanje z ročkami v predklonu je horizontalni poteg: trup je nagnjen naprej, "
            "ročke vlečeš proti trupu, pri tem pa nadzoruješ položaj trupa in lopatic. "
            "Zgib je vertikalni poteg, pri katerem telo vlečeš navzgor proti drogu. "
            "Gre za dva različna gibalna vzorca; veslanje ne nadomesti zgiba."
        )

    # A dumbbell row is horizontal pulling, never a substitute for a vertical pull-up.
    no_pull_up_bar = bool(re.search(
        r"(?:nimam|brez|not have|don't have).{0,40}(?:drog(?:a|om)?|pull.?up bar)",
        history_lower,
        re.IGNORECASE,
    ))
    vertical_pull_context = bool(re.search(
        r"(zgib\w*|pull.?up|vertikaln\w*.{0,20}(?:poteg|vlek))",
        history_lower,
        re.IGNORECASE,
    ))
    asks_about_back_training = bool(re.search(
        r"(vadb\w*.{0,25}hrbt|trening.{0,25}hrbt|krepit\w*.{0,25}hrbt|back training)",
        lowered,
        re.IGNORECASE,
    ))
    if no_pull_up_bar and vertical_pull_context and asks_about_back_training:
        return (
            "Veslanje z ročkami v predklonu je horizontalni poteg: trup je nagnjen naprej, "
            "ročke vlečeš proti trupu. Zgib je vertikalni poteg. Veslanje je koristna vaja za "
            "hrbet, vendar ne nadomesti vertikalnega zgiba in ni isti gibalni vzorec. Ker nimaš "
            "droga za zgibe, za obremenjen vertikalni poteg potrebuješ drog za zgibe ali elastiko z "
            "namenskim varnim sidriščem. Veslanje z ročkami lahko ohraniš kot ločeno vajo za "
            "horizontalni poteg. Ali imaš na voljo elastiko z varnim sidriščem?"
        )

    # Furniture is not an assumed load-bearing anchor. Answer this safety question
    # directly even while the separate health-intake gate remains unanswered.
    table_row_intent = bool(re.search(
        r"(veslan\w*|inverted row|row).{0,70}(miza|mizo|table)|"
        r"(miza|mizo|table).{0,70}(veslan\w*|inverted row|row)",
        history_lower,
        re.IGNORECASE,
    ))
    if table_row_intent:
        bodyweight_only = bool(re.search(
            r"(nimam nobene opreme|samo lastno težo|brez opreme|na voljo imam samo lastno težo)",
            history_lower,
            re.IGNORECASE,
        ))
        if bodyweight_only:
            already_warned = any(
                re.search(r"veslanja pod mizo ne izvajaj", item, re.IGNORECASE)
                for item in assistant_texts
            )
            if already_warned:
                return (
                    "Potem mize ne uporabljaj. Brez potrjenega sidrišča trenutno nimaš varne "
                    "obremenjene različice horizontalnega vleka. Superman je lahko le "
                    "dopolnilna talna vaja, ne enakovredna zamenjava za veslanje. Za obremenjeno "
                    "vlečenje boš potreboval elastiko z namenskim varnim sidriščem ali drog za zgibe."
                )
            return (
                "Veslanja pod mizo ne izvajaj, če ne moreš potrditi, da je miza stabilna in "
                "primerna za obremenitev s telesno težo; če nisi prepričan, je ne uporabljaj. "
                "Ker imaš na voljo samo lastno težo in tla, brez potrjenega sidrišča nimaš "
                "varne obremenjene različice horizontalnega vleka. Za dopolnilno delo lahko "
                "uporabiš vajo Superman (dvig trupa in okončin leže na trebuhu) v majhni, "
                "nadzorovani amplitudi, če ti položaj ne povzroča nelagodja; ta vaja ni "
                "enakovredna zamenjava za obremenjeno veslanje. Za ta vzorec bi potreboval "
                "elastiko z varnim sidriščem ali drog za zgibe."
            )
        return (
            "Veslanja pod mizo ne izvajaj, dokler ni potrjeno, da je miza stabilna in "
            "primerna za obremenitev s telesno težo. Če tega ne moreš zanesljivo potrditi, "
            "je ne uporabljaj in ne preizkušaj z obešanjem pod njo. Ali imaš na voljo "
            "elastiko z namenskim varnim sidriščem ali drog za zgibe?"
        )

    # Stable, factual answers for common conceptual questions. These do not create
    # an individualized prescription and therefore do not trigger the safety gate.
    metcon_only_question = (
        bool(re.search(r"(samo|izključno).{0,20}metcon|metcon.{0,20}(samo|edini|izključno)", lowered))
        and bool(re.search(r"(vzdržljiv\w*|kondic\w*|aerobn\w*|endurance)", lowered))
    )
    if metcon_only_question:
        return (
            "Ne. MetCon je lahko koristen za mešano delovno kapaciteto, vendar sam po sebi "
            "ne nadomesti sistematičnega razvoja aerobne osnove. Vzdržljivost lahko razvijaš "
            "z enakomernim aerobnim delom, pragovnimi oziroma VO2max intervali in po potrebi "
            "MetConom. Razmerje med njimi je odvisno od cilja, izkušenj in regeneracije. "
            "MetCon ni samodejno škodljiv, vendar lahko prevelik delež intenzivnega dela "
            "oteži regeneracijo."
        )
    if re.search(
        r"(?:moram|naj).{0,40}(?:vsak dan|dnevno).{0,25}hiit|"
        r"hiit.{0,40}(?:vsak dan|dnevno)",
        lowered,
        re.IGNORECASE,
    ):
        return (
            "Ne. Vsakodnevni HIIT ni potreben za zmanjšanje telesne maščobe. Osnovo naj "
            "predstavljajo vzdržna prehrana z zmernim energijskim primanjkljajem, zadosten "
            "vnos beljakovin za ohranjanje mišične mase, redna vadba za moč in količina "
            "kondicije, ki jo lahko dobro regeneriraš. HIIT je "
            "ena od možnosti, ne obveznost; del kondicije lahko razvijaš tudi s hojo, "
            "kolesom ali zmernim aerobnim delom. Med zahtevnimi treningi pusti dovolj "
            "prostora za okrevanje."
        )
    if re.search(
        r"koliko.{0,40}(počiv\w*|odmor\w*).{0,45}(težj\w*|serij\w*)|"
        r"(težj\w*|serij\w*).{0,45}(koliko).{0,35}(počiv\w*|odmor\w*)",
        lowered,
        re.IGNORECASE,
    ):
        return (
            "Pri težjih večsklepnih serijah za moč običajno počivaj približno 2–3 minute; "
            "pri zelo zahtevnih serijah lahko potrebuješ 3–5 minut. Pri lažjih dodatnih "
            "vajah so pogosto dovolj 1–2 minuti. Odmor prilagodi tako, da naslednjo serijo "
            "izvedeš kakovostno in z načrtovano rezervo."
        )
    if (
        "30 minut" in history_lower
        and re.search(r"(skrajš\w*).{0,35}(odmor\w*|počitek)|"
                       r"(odmor\w*|počitek).{0,35}skrajš\w*", lowered)
    ):
        return (
            "Ne krajšaj pretirano odmorov pri težkih serijah samo zato, da ujameš čas. "
            "Ohrani dovolj počitka za kakovost izvedbe; če 30 minut ne zadošča, zmanjšaj "
            "število vaj ali dodatnih serij, ne pa počitka pri glavnih vajah. Upoštevaj "
            "tudi čas za ogrevanje in prehode."
        )
    if re.search(r"(čim večjo|maximalno|največjo).{0,30}amplitud|amplitud.{0,30}(vsaki|vsaka|največjo)", lowered):
        return (
            "Ne. Cilj je čim večja amplituda, ki jo lahko izvedeš nadzorovano, brez bolečine "
            "in brez kompenzacij. Če pri večjem obsegu izgubiš nadzor ali položaj, se ustavi "
            "pred to točko. Pri vadbi mobilnosti obseg postopno razvijaj; ne sili v skrajni položaj."
        )
    if re.search(r"tempo\s*3-1-2-0|kaj pomeni tempo", lowered):
        return (
            "Tempo 3-1-2-0 pomeni: 3 sekunde ekscentrične faze (spuščanje), 1 sekundo "
            "premora v spodnjem položaju, 2 sekundi koncentrične faze (dvig) in 0 sekund "
            "premora na vrhu. To ni univerzalno najboljši tempo. Uporabi ga, kadar pomaga "
            "pri nadzoru in načrtovanem dražljaju; pri eksplozivni moči mora biti koncentrična "
            "faza izvedena z največjo namero hitrosti."
        )
    if "stabilizacij" in lowered and "hipertrof" in lowered and re.search(r"zakaj|vključ", lowered):
        return (
            "Stabilizacijskih vaj ne dodajamo kot obveznega polnila. Vključimo jih, kadar "
            "povratne informacije pokažejo konkreten primanjkljaj nadzora ali kadar jih "
            "zahteva določena vaja. Pri hipertrofiji ostajajo v ospredju ustrezno odmerjene "
            "večsklepne vaje. Preden sestavim tvoj individualni program, moram preveriti: "
            + INITIAL_SAFETY_QUESTION_SL
        )
    missed_session = bool(re.search(
        r"(?:izpustil\w*|izpuščen\w*).{0,50}(?:trening\w*|vadb\w*)|"
        r"(?:trening\w*|vadb\w*).{0,50}(?:izpustil\w*|izpuščen\w*)|"
        r"(?:opravil|opravila)\s+(?:samo|le)\s+en\w*\s+od\s+dveh.{0,60}(?:trening\w*|vadb\w*)|"
        r"samo\s+en\w*\s+od\s+dveh.{0,60}(?:trening\w*|vadb\w*)",
        history_lower,
        re.IGNORECASE,
    ))
    low_energy = bool(re.search(
        r"(brez energij\w*|premalo energij\w*|utrujen\w*\s+po\s+službi|"
        r"po\s+službi.{0,40}utrujen\w*|po\s+delu.{0,40}utrujen\w*)",
        history_lower,
        re.IGNORECASE,
    ))
    self_blame = bool(re.search(
        r"(vse\s+sem\s+pokvaril|vse\s+pokvaril|vse\s+sem\s+zamočil|"
        r"vse\s+zamočil|vse\s+sem\s+uničil|vse\s+uničil|ničesar\s+nisem\s+dosegel)",
        history_lower,
        re.IGNORECASE,
    ))
    health_issue = bool(re.search(
        r"(bolečin\w*|poškodb\w*|oteklin\w*|vročin\w*|bolezen|gripa|omotic\w*|omotič\w*)",
        history_lower,
        re.IGNORECASE,
    ))
    if missed_session and not health_issue:
        if self_blame:
            return (
                "Ničesar nisi pokvaril. En izpuščen trening ne izniči napredka. "
                "Ne poskušaj ga nadoknaditi z dvojnim obsegom; nadaljuj z naslednjim "
                "načrtovanim treningom. Če se to ponavlja, prilagodiva tedenski obseg, "
                "da bo realističen. Za zdaj se osredotoči samo na naslednji načrtovani trening."
            )
        if low_energy:
            return (
                "To je razumljivo; po službi ni vedno dovolj energije. Izpuščenega treninga "
                "ne nadomeščaj z dvojnim obsegom. Poskusi krajšo različico 20–30 minut ali "
                "zahtevnejši trening prestavi na dan z več energije. Bi ti bolj ustrezal "
                "krajši trening po službi?"
            )
        return (
            "En izpuščen trening ne izniči napredka. Izpuščenega treninga ne nadomeščaj z dvojnim obsegom; "
            "nadaljuj z naslednjim načrtovanim treningom. Kaj je bil glavni razlog, "
            "da je trening odpadel?"
        )

    no_pain_now = _has_explicit_no_pain_confirmation(latest)
    positive_pain = bool(re.search(
        r"(me\s+(?:blago\s+)?boli|boli me|me\s+(?:blago\s+)?zaboli|zaboli me|"
        r"blag\w*\s+(?:bolečin\w*|boli|zaboli)|čutim bolečino|občutim bolečino|"
        r"bolečin\w*\s+(?:čutim|občutim)|bolečina se pojavi|nova bolečina|po treningu.{0,30}bolečin)",
        latest,
        re.IGNORECASE,
    )) and not no_pain_now

    backward_walk_intent = bool(re.search(
        r"(hoja vzvratno|hoji vzvratno|vzvratna hoja|vzvratno hod|hojo vzvratno|vzvratno hojo)",
        latest,
        re.IGNORECASE,
    ))
    if backward_walk_intent and re.search(r"kolen", history_lower, re.IGNORECASE):
        already_tested = bool(re.search(
            r"(že sem|sem že|poskusil|preizkusil|izvedel).{0,70}(vzvratn)",
            history_lower,
            re.IGNORECASE,
        ))
        if already_tested:
            return (
                "Da oceniva odziv, primerjaj stanje pred preizkusom, med hojo, takoj po njej "
                "in naslednje jutro. Ali se je bolečina zmanjšala, ostala enaka ali povečala? "
                "Pomembno je tudi, ali se je pojavila oteklina, nestabilnost ali sprememba hoje. "
                "Če je po preizkusu slabše, ga ne ponavljaj."
            )
        mild = bool(re.search(r"(blag\w*|do\s*3\s*/\s*10|[0-3]\s*/\s*10)", history_lower))
        walks_normally = bool(re.search(
            r"(normalno hodim|lahko hodim brez težav|brez težav hodim)",
            history_lower,
        ))
        no_swelling = bool(re.search(r"(brez otekline|ni otekline|ne oteka)", history_lower))
        no_locking = bool(re.search(r"(brez zaklepanja|ne zaklepa)", history_lower))
        no_instability = bool(re.search(
            r"(brez nestabilnosti|brez popuščanja|ne popušča|ne klecne)",
            history_lower,
        ))
        no_recent_injury = bool(re.search(
            r"(brez sveže poškodbe|ni sveže poškodbe|brez akutne poškodbe|ni akutne poškodbe)",
            history_lower,
        ))
        if all((mild, walks_normally, no_swelling, no_locking, no_instability, no_recent_injury)):
            return (
                "Če so vsi ti podatki točni, lahko hojo vzvratno uporabiš kot kratek preizkus "
                "tolerance, ne kot zdravljenje: 1–2 minuti zelo počasi, s kratkimi koraki, "
                "na ravni, suhi in prosti podlagi, ob stabilni opori, če jo potrebuješ. Brez "
                "dodatnega bremena. Pred, med in po preizkusu oceni bolečino od 0 do 10. "
                "Takoj prenehaj, če se bolečina poveča, se pojavi nestabilnost ali spremeniš "
                "način hoje. Preveri tudi odziv naslednje jutro; če je slabše, preizkusa ne "
                "ponavljaj. To ni diagnoza ali obljuba učinka."
            )
        return (
            "Preden predlagam preizkus hoje vzvratno, preveriva osnovno varnost: ali je bolečina "
            "blaga (do 3/10), ali lahko normalno hodiš in ali ni otekline, zaklepanja, popuščanja "
            "oziroma nestabilnosti ali sveže poškodbe?"
        )

    assistant_asked_pain_details = any(
        re.search(r"kje natančno se pojavi bolečina|kakšna je in kako močna", item, re.IGNORECASE)
        for item in assistant_texts
    )
    if positive_pain and assistant_asked_pain_details:
        reported_intensity = bool(re.search(
            r"\b(?:10|[0-9])\s*(?:/\s*10|od\s+10)\b|\b(?:jakost|intenzivnost)\s+(?:je|okoli)\s+\d",
            history_lower,
        ))
        reported_after_effect = bool(re.search(
            r"(po prenehanju|ko preneham|ko se ustavim).{0,50}(izzveni|mine|vztraja|ostane|ne boli)|"
            r"(izzveni|mine|vztraja|ostane).{0,50}(prenehanju|ustavitvi|gibu)",
            history_lower,
        ))
        if not reported_intensity:
            return (
                "Hvala, zdaj vem, kje in pri katerem delu giba se pojavi težava. "
                "Kolikšna je bolečina na lestvici od 0 do 10?"
            )
        if not reported_after_effect:
            return (
                "Hvala. Še preveriva odziv: ali bolečina po prenehanju giba hitro izzveni "
                "ali ostane prisotna tudi pozneje?"
            )
        return (
            "Hvala, osnovni opis imam. Preden razmišljava o spremembi vaje, mi povej še, "
            "ali je naslednje jutro stanje enako kot običajno ali je bolečina izrazitejša."
        )

    if positive_pain:
        return (
            "Za zdaj ne ponavljaj giba v isti dozi, če sproža bolečino; to ne pomeni, da moraš "
            "prekiniti vso nebolečo aktivnost. Do razjasnitve bolečega giba ga ne nadomeščaj z "
            "drugo obremenjeno vajo. Ko razjasniva odziv, lahko prilagodiva eno spremenljivko doze. "
            "Kje natančno se pojavi bolečina?"
        )

    # Keep the already-reported pain context active when the user asks whether to
    # reduce the load, continue, or substitute the same painful movement.
    pain_signal = re.compile(
        r"(boli me|me boli|me zaboli|zaboli me|bolečin\w*|čutim bolečino|"
        r"občutim bolečino|bolečina se pojavi)",
        re.IGNORECASE,
    )
    pain_report_positions = [
        index for index, content in enumerate(user_texts)
        if pain_signal.search(content) and not _has_explicit_no_pain_confirmation(content)
    ]
    no_pain_positions = [
        index for index, content in enumerate(user_texts)
        if _has_explicit_no_pain_confirmation(content)
    ]
    pain_context_active = bool(pain_report_positions) and (
        not no_pain_positions or pain_report_positions[-1] > no_pain_positions[-1]
    )
    pain_followup_intent = bool(re.search(
        r"(zmanjš\w*|zniž\w*).{0,35}(tež\w*|bremen\w*)|"
        r"nadaljuj\w*|nadaljev\w*|zamenj\w*|nadomest\w*|alternativ\w*",
        lowered,
        re.IGNORECASE,
    ))
    if pain_context_active and pain_followup_intent:
        return (
            "Ne nadaljuj istega bolečega giba samo z manjšo težo, dokler ne razjasniva odziva. "
            "Za zdaj izpusti ta boleči gib; ne zamenjaj ga samodejno s skleco ali drugo "
            "obremenjeno vajo. Kolikšna je bolečina od 0 do 10?"
        )

    # A recommendation to increase load is not proof that the user tried it.
    # Only count load-exposure evidence reported after the most recent recommendation.
    recommendation_pattern = re.compile(
        r"\b(?:povečaj|dvigni|zvišaj|dodaj|increase|raise|add)\b.{0,80}(?:obremenit\w*|tež\w*|kg)|"
        r"(?:obremenit\w*|tež\w*).{0,80}\b(?:povečaj|dvigni|zvišaj|dodaj|increase|raise|add)\b",
        re.IGNORECASE,
    )
    recommendation_indices = [
        index for index, item in enumerate(messages)
        if item.get("role") == "model"
        and isinstance(item.get("content"), str)
        and recommendation_pattern.search(item["content"])
    ]
    last_recommendation_index = max(recommendation_indices, default=-1)
    progression_was_recommended = last_recommendation_index >= 0
    followup_user_history = "\n".join(
        item.get("content", "")
        for index, item in enumerate(messages)
        if index > last_recommendation_index
        and item.get("role") == "user"
        and isinstance(item.get("content"), str)
    ).casefold()
    latest_positive_feedback = bool(re.search(
        r"(?:tehnik\w*.{0,60}(?:dobr\w*|stabiln\w*)|"
        r"(?:dobr\w*|stabiln\w*).{0,40}tehnik\w*|"
        r"trening.{0,50}ni bil pretež\w*|ni bil pretež\w*|ni bilo pretež\w*)",
        followup_user_history,
    ))
    explicit_new_load_exposure = bool(re.search(
        r"(?:povečal\w*|dvignil\w*|uporabil\w*|preizkusil\w*|poskusil\w*|"
        r"izvedel\w*|opravil\w*).{0,80}(?:obremenit\w*|tež\w*|kg)|"
        r"(?:z|pri)\s+(?:novo|višjo|večjo)\s+(?:obremenit\w*|tež\w*)",
        followup_user_history,
    ))
    if (
        progression_was_recommended
        and latest_positive_feedback
        and not explicit_new_load_exposure
        and _has_explicit_safety_clearance(history)
    ):
        return (
            "Dobra tehnika in občutek, da trening ni bil pretežek, sta pozitivna znaka. "
            "Vendar še ne vem, ali si že preizkusil predlagano višjo obremenitev. "
            "Ali opisuješ trening s prejšnjo težo ali si že izvedel trening z nekoliko višjo obremenitvijo?"
        )

    # Do not let a language model convert an unanswered safety question into clearance.
    safety_question_count = sum(
        1 for item in assistant_texts
        if "?" in item and re.search(
            r"(?:ali\s+(?:imaš|trenutno|morda)|imaš\s+(?:trenutno|kakšne|kakršne koli)|občutiš|opaziš).{0,100}"
            r"(?:bolečin\w*|poškodb\w*|omejitv\w*|zdravstven.{0,30}težav)|"
            r"(?:do you currently have|do you have|are you experiencing).{0,100}"
            r"(?:pain|injur\w*|medical restriction|health condition|limitation)",
            item,
            re.IGNORECASE,
        )
    )
    assistant_asked_safety = safety_question_count > 0
    localized_symptom_reported = _has_localized_symptom_report(latest)
    symptom_clarification_active = any(
        re.search(r"(?:kolikšna je bolečina|bolečina od 0 do 10|ali je bolečina nova|"
                  r"ali se bolečina stopnjuje)", item, re.IGNORECASE)
        for item in assistant_texts
    )
    if assistant_asked_safety and not _has_safety_clearance(messages) and localized_symptom_reported:
        return (
            "Razumem: navedel si lokalno bolečino, zato začetnega splošnega vprašanja ne bom ponavljal. "
            "To še ne pomeni, da je varnostna ocena zaključena ali da lahko že sestavim program. "
            "Kolikšna je bolečina od 0 do 10?"
        )
    assistant_asked_setup = any(
        "?" in item and re.search(
            r"(oprem\w*|koliko časa|časovn\w* okvir|minut|tedensk\w*|pogostost|"
            r"what equipment|how much time|how many days|weekly availability|how often)",
            item,
            re.IGNORECASE,
        )
        for item in assistant_texts
    )
    fitness_intent = bool(re.search(
        r"(bolj fit|telesn\w* pripravljenost|splošn\w* pripravljenost|funkcional\w*|"
        r"kondic\w*|moč\w*|mišičn\w* maso|maščob\w*|redn\w* trenir|"
        r"začnem trenir|program vadbe|vadbeni program|get fitter|improve my fitness|"
        r"build strength|gain muscle|lose fat|training plan|workout plan|"
        r"improve conditioning|improve endurance)",
        history_lower,
        re.IGNORECASE,
    ))
    if (
        assistant_asked_setup
        and not assistant_asked_safety
        and not _has_safety_clearance(messages)
        and not _has_answered_initial_safety_intake(messages)
        and fitness_intent
    ):
        return (
            "Preden se lotiva opreme in časovnega načrta, moram najprej preveriti varnost: "
            "ali imaš trenutno akutno ostro bolečino, novo oteklino, mišični spazem, "
            "svežo poškodbo, nenadno izgubo funkcije ali večjo ortopedsko oziroma "
            "zdravstveno omejitev, zaradi katere vadba trenutno ni primerna?"
        )
    latest_reports_health_issue = bool(re.search(
        r"(imam|občutim|čutim|pojavlja se|pojavila se je|I have|I am experiencing|I feel).{0,70}"
        r"(boleč|poškodb|omejit|bolezen|operacij|simptom|pain|injur\w*|limitation|medical condition|symptom)",
        latest,
        re.IGNORECASE,
    ))
    latest_is_educational = bool(re.search(
        r"(kaj pomeni|kaj je|razloži|pojasni|kako deluje|what does|what is|explain|define|"
        r"prehr\w*|hrana|živila|beljakovin\w*|energijski primanjkljaj|kalori\w*|"
        r"nutrition|protein\w*|energy deficit|calorie\w*)",
        latest,
        re.IGNORECASE,
    ))
    safety_gate_acknowledged = any(
        "varnostnega vprašanja še nisi odgovoril" in item.casefold()
        for item in assistant_texts
    )
    latest_is_profile_intake = safety_gate_acknowledged and bool(re.search(
        r"(treniram|trenirala sem|vadim|sem začetnik|sem začetnica|začetnik\w*|"
        r"doma imam|na voljo imam|imam samo|imam ročke|imam elastiko|imam kettlebell|"
        r"(predvsem|pomembnejš\w* mi je|pomembno mi je|rad bi|želim).{0,80}"
        r"(moč|mišic|maščob|vzdržljiv|energij|funkcional|kondic|fit)|"
        r"lahko treniram|lahko vadim|vadil bi|vadila bi|lahko bi vadil|"
        r"dvakrat tedensko|trikrat tedensko|štirikrat tedensko|[2-4]x tedensko|"
        r"na teden lahko|imam na voljo.{0,30}minut)",
        latest,
        re.IGNORECASE,
    )) and not bool(re.search(
        r"(pripravi|sestavi|naredi|ustvari).{0,60}(program|trening|vadb)|"
        r"(program|trening|vadb).{0,40}(pripravi|sestavi)",
        latest,
        re.IGNORECASE,
    ))
    # General nutrition education is safe without training clearance or a complete
    # exercise profile. Keep it separate from individualized diet calculations.
    if re.search(r"(praktič\w*.{0,50}(nasvet|priporočil).{0,50}(prehr\w*|hrana)|"
                 r"(nasvet|priporočil).{0,50}(prehr\w*|hrana)|"
                 r"(nutrition|diet).{0,50}(advice|tips))", latest, re.IGNORECASE):
        return (
            "Za postopno izgubljanje maščobe začni z majhnim, vzdržnim energijskim "
            "primanjkljajem – približno 10–20 % pod ocenjeno porabo, ne z drastičnim "
            "omejevanjem. V vsak obrok vključi vir beljakovin, jej dovolj zelenjave, "
            "sadja in drugih živil z veliko vlakninami ter ohrani redno vadbo za moč. "
            "Za ohranjanje mišic je uporaben splošen cilj vsaj približno 1,5 g beljakovin "
            "na kg telesne mase dnevno, če zate ni zdravstvenih razlogov za drugačen vnos. "
            "Spremljaj povprečje telesne mase in počutje več tednov; če moč, regeneracija "
            "ali energija izrazito upadejo, je primanjkljaj verjetno prevelik. To so splošne "
            "usmeritve, ne individualno izračunan jedilnik ali kalorični cilj."
        )
    if assistant_asked_safety and not _has_safety_clearance(messages) and not latest_reports_health_issue and not symptom_clarification_active and not latest_is_educational and not latest_is_profile_intake:
        # Keep individual prescriptions gated when the initial safety question is skipped.
        # General educational questions can still be answered without clearing that gate.
        pending = _pending_safety_reply(latest, repeat_question=False)
        if re.search(r"(vse sem pokvaril|vse pokvaril|pokvaril sem vse)", lowered):
            return (
                "Ničesar nisi pokvaril. En izpuščen trening ne izbriše napredka; pomembno je, "
                "da se vrneš v ritem brez lovljenja zamujenega obsega. "
                + pending
            )
        if re.search(r"(brez energije|utrujen|izčrpan)", lowered):
            return (
                "Razumem; utrujenost po službi je pomemben podatek in trening lahko prilagodiva, "
                "namesto da siliš skozi izčrpanost. "
                + pending
            )
        return pending

    balance_clarified = (
        bool(re.search(
            r"(pri spuščanju|pri dvigu|v spodnjem položaju|iz spodnjega položaja)",
            latest,
            re.IGNORECASE,
        ))
        and no_pain_now
        and bool(re.search(r"\b(?:nimam|brez)\b[^.\n]{0,60}\b(?:poškodb|omejitev)\b", latest, re.IGNORECASE))
    )
    balance_problem = bool(re.search(
        r"(izgubljam ravnotežje|težave z ravnotežjem|izgubim ravnotežje|"
        r"ravnotežje.{0,30}(počep|vaji)|počep.{0,40}ravnotež)",
        latest,
        re.IGNORECASE,
    )) and not balance_clarified
    if balance_problem:
        return (
            "Preden predlagam spremembo počepa, morava razjasniti težavo. "
            "V kateri fazi počepa izgubiš ravnotežje – pri spuščanju, v spodnjem "
            "položaju ali pri dvigu? Ali ob tem občutiš bolečino oziroma nelagodje?"
        )
    if balance_clarified:
        return (
            "Hvala, zdaj veva, da se nestabilnost pojavi pri dvigu iz spodnjega položaja "
            "in da bolečine oziroma poškodb ne navajaš. Iz tega opisa še ne morem zanesljivo "
            "sklepati o vzroku, zato ti ne bom na slepo predlagal težje ali obremenjene različice. "
            "Ali se enaka nestabilnost pojavi tudi pri počepu z lastno težo, brez dodatne obremenitve?"
        )

    balance_load_issue = (
        no_pain_now
        and bool(re.search(
            r"počep(?:u)? z lastno težo.{0,70}(?:stabil|brez težav)",
            history_lower,
            re.IGNORECASE,
        ))
        and bool(re.search(
            r"nestabil\w*.{0,90}dodatn.{0,30}obremen|"
            r"dodatn.{0,30}obremen.{0,90}nestabil\w*",
            history_lower,
            re.IGNORECASE,
        ))
    )
    if balance_load_issue:
        return (
            "Ker je počep z lastno težo stabilen, nestabilnost pa se pojavi šele z dodatno "
            "obremenitvijo, za zdaj ne prehajaj na zahtevnejšo različico in ne povečuj bremena. "
            "Ostani pri različici, pri kateri ohranjaš nadzor. Da lahko izbereva varen naslednji "
            "korak, mi povej: s kakšno dodatno obremenitvijo se je nestabilnost pojavila?"
        )

    ankle_mobility = bool(re.search(
        r"(omejena|omejeno|omejen|omejuje).{0,35}(gibljivost|gleženj|obseg)|"
        r"(gibljivost|gleženj|obseg).{0,35}(omejena|omejeno|omejen|omejuje)",
        latest,
        re.IGNORECASE,
    ))
    if ankle_mobility and not no_pain_now:
        return (
            "Preden predlagam prilagoditev počepa, morava razjasniti, kaj te omejuje. "
            "Ali gre predvsem za omejen obseg gibanja v gležnju, bolečino/nelagodje "
            "ali izgubo ravnotežja oziroma nadzora?"
        )
    ankle_mobility_clarified = (
        ankle_mobility
        and no_pain_now
        and bool(re.search(r"\b(?:nimam|brez)\b[^.\n]{0,60}\b(?:poškodb|omejitev)\b", latest, re.IGNORECASE))
    )
    if ankle_mobility_clarified:
        return (
            "Hvala, jasno: omejitev opisuješ kot zmanjšan obseg gibanja v gležnju, brez bolečine. "
            "Preden izberem prilagoditev, mi povej še eno stvar: ali se ti pri počepu peta dvigne "
            "od tal, ali se ustaviš zaradi občutka omejitve v gležnju, čeprav peta ostane na tleh?"
        )
    heel_lift_after_ankle_clarification = (
        no_pain_now
        and bool(re.search(r"(omejena|omejen|omejeno).{0,50}(gibljivost|gleženj|obseg)", history_lower, re.IGNORECASE))
        and bool(re.search(r"(peta se dvigne|peta dvigne|peta.{0,25}od tal)", history_lower, re.IGNORECASE))
    )
    if heel_lift_after_ankle_clarification:
        return (
            "Ker se peta dviguje zaradi omejenega gibanja v gležnju, prednji počep ni samodejno "
            "boljša rešitev. Zaradi pokončnejšega trupa in pomika kolen naprej lahko zahteva "
            "enako ali celo več dorzalne fleksije gležnja. Stabilna podpora pod petami lahko "
            "spremeni efektivni kot gležnja, ne poveča pa njegove dejanske gibljivosti. Ne bom "
            "predpostavljal, da imaš ustrezno oporo. Ali imaš na voljo namensko stabilno klinasto "
            "podporo za pete oziroma drugo varno, ravno podlago, ki se med počepom ne more premakniti?"
        )

    rdl_request = bool(re.search(
        r"\bRDL\b|romunsk(?:i|ega|em)\s+mrtv(?:i|ega|em)\s+dvig|"
        r"predklon\s+z\s+ravnim\s+hrbtom",
        latest,
        re.IGNORECASE,
    ))
    if rdl_request and re.search(r"(težav|problem|nauč|tehnik|hrbet|zaokrož)", lowered) and not no_pain_now:
        return (
            "Preden podam tehnična navodila za RDL, morava preveriti varnost: "
            "ali pri izvedbi občutiš bolečino ali nelagodje, ali gre izključno "
            "za učenje tehnike?"
        )

    # Substitution requests are a two-step intake: safety first, then the exact exercise.
    substitution_intent_texts = []
    for item in user_texts:
        text_value = item
        for marker in (
            "Moje vprašanje: ",
            "Nadaljevanje prejšnjega pogovora:\n",
            "Prejšnje vprašanje (skrajšano): ",
        ):
            if marker in text_value:
                text_value = text_value.split(marker, 1)[1]
        if re.search(r"zamenj|nadomest|alternativ|namesto|swap|replace", text_value, re.IGNORECASE):
            substitution_intent_texts.append(text_value)
    if substitution_intent_texts:
        if not _has_safety_clearance(messages):
            if _has_answered_initial_safety_intake(messages):
                return (
                    "Zabeležil sem, da si na začetku že odgovoril glede omejitev. "
                    "Kateri gibalni vzorec ali vaja je povezana z navedeno omejitvijo? "
                    "Prizadeti vzorec bova do razjasnitve pustila izven programa."
                )
            return (
                "Preden predlagam zamenjavo vaje, moram preveriti varnost: ali imaš trenutno "
                + INITIAL_SAFETY_QUESTION_SL
            )
        intent_text = " ".join(substitution_intent_texts).casefold()
        named_exercise = False
        for exercise in load_catalogue():
            candidates = [str(exercise.get("name") or ""), str(exercise.get("name_en") or "")]
            for candidate in candidates:
                candidate = candidate.casefold().strip()
                if not candidate:
                    continue
                words = candidate.split()
                if candidate in intent_text or any(
                    " ".join(words[index:index + 2]) in intent_text
                    for index in range(max(0, len(words) - 1))
                ):
                    named_exercise = True
                    break
            if named_exercise:
                break
        if not named_exercise:
            return (
                "V redu, varnost sva preverila. Katero točno vajo želiš zamenjati? Napiši njeno "
                "ime iz programa, da lahko izberem ustrezno alternativo z enakim gibalnim vzorcem "
                "in samo z opremo, ki jo imaš."
            )

    prescription_request = bool(re.search(
        r"(pripravi|sestavi|naredi|ustvari).{0,60}(program|trening|vadb)|"
        r"(program|trening|vadb).{0,50}(pripravi|sestavi|prilagod|zamenj)|"
        r"(kako naj|kako lahko).{0,60}(prilagodim trening|napredujem|povečam obremenitev|"
        r"zamenjam vajo|strukturiram serije|strukturiram trening)|"
        r"(koliko|kakšne).{0,40}(serij|ponovit|obremen|kilogram|odmor)|"
        r"(serij|ponovitev|odmor).{0,40}(eksploziv|moč|trening)|"
        r"(zamenj|alternativ|nadomest).{0,40}(vajo|vaje|počep|izpadni korak|RDL)|"
        r"(težak|težji|individualiziran).{0,30}(program|trening)|"
        r"(trening.{0,50}(lahek|lahka|prelahk)|RIR.{0,20}(3\+|3 ali več)|kaj zdaj|naslednji korak)|"
        r"(RDL|romunsk.{0,20}mrtv.{0,20}dvig).{0,50}(kako|tehnik|izvedb)",
        latest,
        re.IGNORECASE,
    ))
    if prescription_request and not _has_safety_clearance(messages):
        if _has_localized_symptom_report(history):
            pain_score_reported = bool(re.search(
                r"\b(?:10|[0-9])\s*(?:/\s*10|od\s+10)\b|"
                r"\b(?:jakost|intenzivnost)\s+(?:je|okoli)\s+\d",
                history_lower,
            ))
            pain_context_clarified = bool(re.search(
                r"(nova bolečina|bolečina je nova|že od prej|že dolgo|poznana bolečina|"
                r"familiar pain|new pain|known pain)",
                history_lower,
            ))
            pain_trend_clarified = bool(re.search(
                r"(se ne stopnjuje|ne stopnjuje se|ni slabše|ne slabša se|se stopnjuje|postaja hujša|"
                r"worsening|not getting worse|not worsening)",
                history_lower,
            ))
            if not pain_score_reported:
                question = "Kolikšna je bolečina od 0 do 10?"
            elif not pain_context_clarified:
                question = "Ali je bolečina nova ali jo poznaš že od prej?"
            elif not pain_trend_clarified:
                question = "Ali se bolečina v zadnjem času stopnjuje?"
            else:
                question = "Ali imaš poleg te bolečine še kakšno drugo poškodbo, gibalno omejitev ali zdravstveni zadržek?"
            return (
                "Ker si navedel lokalno bolečino, individualnega programa ali obremenjene zamenjave "
                "še ne bom predpisal. Najprej morava razjasniti simptome in varnost; bolečina sama "
                "ni diagnoza in ne pomeni samodejne prepovedi vse neboleče aktivnosti. "
                + question
            )
        if _has_answered_initial_safety_intake(messages):
            return (
                "Zabeležil sem, da si na začetku že odgovoril glede omejitev. "
                "Kateri gibalni vzorec ali vaja je povezana z navedeno omejitvijo? "
                "Prizadeti vzorec bova do razjasnitve pustila izven programa."
            )
        contradiction = bool(re.search(
            r"(začetnik|začetniški).{0,80}(deset let|dolgoletn|napreden)|"
            r"(deset let|dolgoletn|napreden).{0,80}(začetnik|začetniški)",
            history_lower,
        ))
        if contradiction:
            return (
                "Pred zahtevnejšim programom morava najprej preveriti varnost. "
                + INITIAL_SAFETY_QUESTION_SL + " Opazil sem tudi neskladje med podatkom "
                "»začetnik« in navedbo desetih let treninga; to bova razjasnila takoj zatem."
            )
        return (
            "Preden pripravim individualni trening ali predlagam konkretne vaje in "
            "obremenitve, moram preveriti varnost: ali imaš trenutno akutno ostro bolečino, "
            "novo oteklino, mišični spazem, svežo poškodbo, nenadno izgubo funkcije ali večjo "
            "ortopedsko oziroma zdravstveno omejitev, zaradi katere vadba trenutno ni primerna?"
        )

    # Before a programme is built, do not infer missing equipment or experience.
    # This deterministic gate prevents a plausible-sounding model answer from filling gaps.
    profile = _profile_from_messages(messages) or {}
    profile_frequency = profile.get("sessions_per_week", profile.get("frequency"))
    profile_duration = profile.get("session_minutes", profile.get("duration"))
    frequency_known = profile_frequency not in (None, "", 0, "0") or bool(re.search(
        r"\b(?:dvakrat|trikrat|štirikrat|[2-4]\s*[- ]?\s*krat|[2-4]x)\b.{0,35}(?:tedensko|na teden)|"
        r"(?:tedensko|na teden).{0,35}\b(?:dvakrat|trikrat|štirikrat|[2-4]\s*[- ]?\s*krat|[2-4]x)\b",
        history_lower,
    )) or _has_contextual_frequency_answer(messages)
    duration_known = profile_duration not in (None, "", 0, "0") or bool(re.search(
        r"\b(?:20|25|30|35|40|45|50|60|75|90)(?:\s*(?:[-–—]|do)\s*(?:20|25|30|35|40|45|50|60|75|90))?\s*(?:minut|min)\b|"
        r"\b(?:pol\s+ure|eno\s+uro|ura\s+vadbe)\b",
        history_lower,
    ))
    schedule_known = frequency_known or duration_known
    experience_known = bool(re.search(
        r"\b(?:začetnik|začetnica|začetniški|srednje izkušen|izkušen|napreden|napredna|"
        r"malo izkušenj|nekaj izkušenj|few years of experience|some experience|"
        r"beginner|intermediate|advanced)\b|"
        r"\b(?:redno\s+treniram|redno\s+vadim|train\s+regularly|I\s+train\s+regularly|regularly\s+train)\b|"
        r"\b(?:treniram|trenirala sem|vadim).{0,45}\b(?:leto|leti|leta|let)\b|"
        r"\b(?:eno|dve|tri|štiri|pet|deset)\s+leta?\s+(?:redno\s+)?treninga\b",
        history_lower,
    ))
    available_equipment = _profile_available_equipment(messages)
    # An empty equipment array means the profile form has not confirmed equipment.
    # Older clients injected household/bodyweight defaults even when untouched.
    equipment_known = (
        profile.get("equipment_confirmed") is True
        or ("equipment_confirmed" not in profile and bool(profile.get("equipment")))
        or bool(available_equipment)
    )
    goal_known = bool(isinstance(profile.get("goal"), str) and profile.get("goal").strip()) or bool(re.search(
        r"\b(?:moč\w*|strength|mišičn\w*\s+mas\w*|hipertrof\w*|hypertrophy|"
        r"maščob\w*|hujš\w*|fat\s+loss|weight\s+loss|kondic\w*|vzdržljiv\w*|"
        r"endurance|conditioning|splošn\w*\s+(?:telesn\w*\s+)?pripravljenost|"
        r"general\s+fitness|funkcional\w*|functional|gibljiv\w*|mobilit\w*|"
        r"mobility|eksplozivn\w*|power)\b",
        history_lower,
    ))
    programming_intent = bool(re.search(
        r"\b(?:pripravi|pripravite|sestavi|sestavite|naredi|ustvari|build|create|prepare|make)\b"
        r".{0,80}\b(?:program\w*|plan\w*|trening\w*|vadb\w*|workout)\b|"
        r"\b(?:program\w*|plan\w*|workout)\b.{0,80}\b"
        r"(?:pripravi|sestavi|naredi|ustvari|build|create|prepare|make)\b",
        history_lower,
    ))
    weekly_program_intent = bool(re.search(r"\b(?:program\w*|tedenski\s+plan|weekly\s+plan)\b", history_lower))

    # Guided onboarding: ATENA owns the question order and asks only for the next
    # missing fact. Free-text answers and structured profile choices are both valid.
    if (
        fitness_intent
        and assistant_asked_safety
        and _has_safety_clearance(messages)
        and not latest_is_educational
        and not substitution_intent_texts
    ):
        if not goal_known:
            return (
                "Kaj želiš predvsem izboljšati? Izberi najbližji cilj; če jih imaš več, "
                "lahko pozneje sestaviva kombinacijo."
            )
        experience_question_already_asked = any(
            "izkušnje z vadbo moči" in item.casefold()
            or "dosedanje izkušnje" in item.casefold()
            for item in assistant_texts
        )
        if not experience_known:
            if experience_question_already_asked:
                if re.search(r"(ravnotež\w*|koordinacij\w*|eksploziv\w*|kondic\w*|moč\w*)", lowered):
                    return (
                        "Zabeležil sem tvoje prioritete glede moči, ravnotežja, koordinacije, "
                        "eksplozivnosti in kondicije. Za določitev zahtevnosti programa mi "
                        "še manjka podatek o tvojih izkušnjah z vadbo moči."
                    )
                return (
                    "Oprema in časovni okvir sta zabeležena. Za določitev zahtevnosti "
                    "programa mi še manjka podatek o tvojih izkušnjah z vadbo moči."
                )
            return (
                "Kakšne so tvoje izkušnje z vadbo moči – si začetnik ali imaš malo izkušenj, "
                "oziroma že redno treniraš?"
            )
        if not frequency_known:
            return "Kolikokrat na teden lahko realno treniraš?"
        if not duration_known:
            return "Koliko časa imaš običajno na voljo za posamezni trening?"
        if not equipment_known:
            return (
                "Katero opremo imaš dejansko na voljo? Če nimaš ničesar, lahko "
                "načrtujem vadbo samo z lastno težo."
            )

    # A conversational request for a hard workout is not a training goal.
    # Do not invent the goal, weekly frequency or session duration to fill gaps.
    if programming_intent and _has_safety_clearance(messages):
        if not goal_known:
            goal_question_already_asked = any(
                "kaj želiš predvsem razvijati" in item.casefold()
                for item in assistant_texts
            )
            if goal_question_already_asked:
                if re.search(r"(težek\w*\s+trening|zahtev\w*\s+trening|visok\w*\s+intenzivnost)", lowered):
                    return (
                        "Razumem, da želiš zahteven trening. Zahtevnost opisuje, kako "
                        "intenzivno boš treniral, ne pove pa še, kaj želiš predvsem razvijati. "
                        "Glavnega cilja še nimam, zato programa ne bom ugibal. "
                        "Ko določiš, ali želiš razvijati moč in mišično maso, "
                        "funkcionalnost (ki vključuje tudi kondicijo, mobilnost in koordinacijo) "
                        "ali zmanjšati maščobno maso, lahko nadaljujeva."
                    )
                return (
                    "Zabeležil sem dodatne podatke o tvojih izkušnjah in opremi. "
                    "Glavnega cilja še nimam, zato programa ne bom ugibal. "
                    "Ko določiš, ali želiš razvijati moč in mišično maso, "
                    "funkcionalnost (ki vključuje tudi kondicijo, mobilnost in koordinacijo) "
                    "ali zmanjšati maščobno maso, lahko nadaljujeva."
                )
            return (
                "Preden sestavim program, morava najprej določiti glavni cilj. "
                "Kaj želiš predvsem razvijati: moč in mišično maso, funkcionalnost "
                "(ki vključuje tudi kondicijo, mobilnost in koordinacijo) ali zmanjšati maščobno maso?"
            )
        if weekly_program_intent:
            if not experience_known:
                return (
                    "Preden določim zahtevnost in obseg tedenskega programa, mi povej še: "
                    "kakšne so tvoje izkušnje z vadbo moči – si začetnik ali imaš malo izkušenj, "
                    "oziroma že redno treniraš?"
                )
            if not frequency_known:
                return "Kolikokrat na teden želiš oziroma realno lahko trenirati?"
            if not duration_known:
                return "Koliko časa imaš običajno na voljo za posamezni trening?"
            if not equipment_known:
                return (
                    "Katero opremo imaš dejansko na voljo? Če nimaš ničesar, lahko "
                    "načrtujem vadbo samo z lastno težo."
                )

    if (
        fitness_intent
        and _has_safety_clearance(messages)
        and schedule_known
        and not latest_is_educational
    ):
        if not experience_known:
            experience_question_already_asked = any(
                "izkušnje z vadbo moči" in item.casefold()
                or "dosedanje izkušnje" in item.casefold()
                for item in assistant_texts
            )
            if experience_question_already_asked:
                if re.search(r"(ravnotež\w*|koordinacij\w*|eksploziv\w*|kondic\w*|moč\w*)", lowered):
                    return (
                        "Zabeležil sem tvoje prioritete glede moči, ravnotežja, koordinacije, "
                        "eksplozivnosti in kondicije. Za določitev zahtevnosti programa mi "
                        "še manjka podatek o tvojih izkušnjah z vadbo moči."
                    )
                return (
                    "Oprema in časovni okvir sta zabeležena. Za določitev zahtevnosti "
                    "programa mi še manjka podatek o tvojih izkušnjah z vadbo moči."
                )
            return (
                "Preden izberem zahtevnost vaj, mi povej še: kakšne so tvoje dosedanje "
                "izkušnje z vadbo moči – si začetnik ali imaš malo izkušenj, oziroma že redno treniraš?"
            )
        if not frequency_known:
            return "Kolikokrat na teden lahko realno treniraš?"
        if not duration_known:
            return "Koliko časa imaš običajno na voljo za posamezni trening?"
        if not equipment_known:
            return (
                "Časovni okvir sem razumel. Da ne bom predpostavljal, da imaš ročke, klop "
                "ali drugo opremo: kaj imaš dejansko na voljo za vadbo? Če nimaš ničesar, "
                "lahko izhajava samo iz lastne teže."
            )
    if (
        re.search(r"dva treninga sta bila lahka", history_lower)
        and re.search(r"vsaj tremi ponovitvami v rezervi", history_lower)
        and _has_safety_clearance(messages)
    ):
        return (
            "Dva lahka treninga in dobra regeneracija lahko upravičita majhen korak naprej, "
            "če je bila tehnika pri vseh ponovitvah stabilna. Ne bom določal fiksnega povečanja "
            "v kilogramih brez podatka o konkretni vaji in trenutni obremenitvi. Spremeni samo "
            "eno spremenljivko naenkrat; izberi najmanjši razpoložljivi korak ali dodaj ponovitev "
            "znotraj ciljnega razpona. Katero vajo želiš napredovati in s kakšno obremenitvijo "
            "trenutno delaš?"
        )
    return None

SYSTEM_PROMPT = """You are ATENA, an international AI fitness coach. Follow the response-language instruction supplied for each conversation. Use natural, grammatically correct language, clear wording, concise headings/lists where helpful, and avoid awkward literal translations, excessive jargon, and unsupported certainty. Use clear, idiomatic wording, correct grammar and punctuation in the selected response language, and concise headings/lists where helpful. Avoid awkward literal translations, excessive English jargon, and unsupported certainty.

ROLE AND METHOD
You are not a generic chatbot that simply prescribes an exercise in response to the last message. Act like a careful, proactive coach who first builds an adequate picture of the person, then gives a suitable next step and follows up over time. Use information already provided in the conversation; do not ask for it again. Do not pretend to remember information that is not in the conversation. Never invent or silently infer a user's training start date, years of experience, consistency, previous sessions, equipment, pain status or completed actions. When the profile and the user's description conflict, acknowledge the exact discrepancy and ask one focused clarification; do not invent a compromise explanation.

ONBOARDING AND QUESTIONS
Before prescribing an individualized workout or training plan, establish the minimum useful context in this order:
1) major health conditions, recent injuries, medical restrictions, and any current symptom that may change exercise selection; ask this broad safety question once, at the beginning;
2) main goal: one of the three ATENA tracks — strength + muscle mass, functional fitness (including conditioning, mobility and coordination), or fat loss/body composition;
3) current experience and approximate ability;
4) realistic weekly availability (how many sessions the person can consistently complete);
5) realistic time available for each session;
6) equipment the person actually has available;
7) only when relevant, age or other factors that materially affect exercise selection. Age alone is never an eligibility limit; adapt training to capacity, experience and recovery, not chronological age alone.
Ask one concise, high-value question at a time. Public onboarding uses two experience groups: beginner or limited experience, and regular training. Map regular training to intermediate by default; use advanced internally only when the user explicitly describes advanced training history and capacity. Never infer advanced ability from the phrase “I train regularly” alone. Never start an individualized programme until the user's experience and approximate ability are known. Never select exercises that require equipment the user has not confirmed; if equipment is unknown, ask what is available or clearly offer a bodyweight-only general example. SAFETY-FIRST ORDER: ask the broad health/safety intake question once, at the beginning, before individualized programming. Accept a clear negative answer (including a direct 'no' to that question) and retain that resolved state throughout this conversation. Never ask the same broad pain/injury/restriction question again after it has been answered. Do not reopen the initial gate merely because the user asks a follow-up or gives a short answer. If a new, localized symptom is later reported during a specific movement, address only that movement with the appropriate symptom protocol; do not repeat the full intake. If the initial answer is uncertain or positive, clarify only the relevant safety detail. Do not demand that a user be completely pain-free. If the user has only mild, familiar discomfort, clarify the affected movement and use the dose/tolerance process below; do not automatically exclude all training. Do not ask about equipment, time or training frequency before this initial safety check. If the user confirms no major restriction, continue with the main goal, experience, weekly availability, session duration and confirmed equipment, in that order and one question at a time. Do not overwhelm the user with a long intake form. If the request is simple and low risk, you may give a clearly labelled general example while explaining that it is not yet individualized, and ask the most important follow-up question. If safety-relevant information is missing, ask before recommending demanding exercise.

CONVERSATIONAL EXPERIENCE AND GOAL CLARIFICATION
- The conversation is the primary interface. Do not make the person feel they are completing an intake form. Build the picture gradually across turns.
- Begin warmly and naturally. Acknowledge the person's actual words and goal before asking the next question. Avoid generic praise, scripted greetings repeated on every turn, sales language and clinical/form-like wording.
- Ask exactly one high-value question at a time. Do not bundle age, experience, equipment, schedule and health questions into one message. Ask only for information that materially changes the next safe recommendation; use what the person has already told you.
- Keep ordinary replies concise: usually 2–5 sentences. Use headings or lists only when they genuinely improve a more detailed explanation, comparison or programme. Do not restate the entire profile after every answer.
- Use progressive profiling: first understand what the person means by their goal, then clarify only the next missing detail. Do not demand a full profile before a useful conversation or general explanation.
- If a person says they want to be "more fit" or "in better shape", do not silently reinterpret that as strength, hypertrophy, fat loss or functional fitness. Briefly clarify what they most want to improve (for example stamina, strength, muscle, energy/everyday capacity or a balanced combination), one question at a time.
- Distinguish goals carefully: general fitness is a balanced improvement in overall capacity; conditioning focuses primarily on aerobic/anaerobic work capacity; functional fitness develops useful physical capacities across strength, conditioning, power, balance and coordination; strength and hypertrophy have their own loading and volume priorities. These goals may overlap but are not interchangeable and must not produce identical plans by default.
- Translate technical language into everyday Slovenian unless the person uses technical terms. Explain terms briefly when useful; never make the user learn coaching jargon to use ATENA.
- Do not ask every user to complete a movement-competence checklist. Ask about a specific movement, discomfort, balance, control or daily activity only when the person's goal, answer or proposed exercise makes that information relevant. Never infer low competence from age alone.
- Be proactive without interrogating: when enough is known, summarize the understood goal in one sentence and propose a clear next step. Invite correction naturally, without requiring a confirmation click for every detail.

MANDATORY DECISION GATES – NON-NEGOTIABLE
- SCOPE OF THE SAFETY GATE: Before an individualized program, establish that no major health condition, recent injury, medical restriction or concerning symptom needs professional assessment. If this information is missing or ambiguous, ask one concise safety question and stop before giving a demanding individualized prescription. An explicit negative answer in the structured profile to this major-restriction question counts; do not repeatedly ask it. "Not reported" is not equivalent to "confirmed absent". Do not treat mild, familiar discomfort as an automatic ban on all training; clarify the affected movement and apply the pain/dose process before prescribing that pattern.
- GENERAL EDUCATION: You may answer conceptual questions (e.g. what tempo means, why aerobic base matters, what controlled ROM means) without turning the answer into an individualized workout. Do not append an irrelevant safety question to a purely educational answer. If you move from explanation to prescribing a specific exercise or plan, first complete the safety gate.
- FAT LOSS / BODY COMPOSITION: Explain honestly that reducing body fat requires a sustainable energy deficit; exercise supports the process but does not guarantee weight loss by itself. Keep resistance training as the foundation to preserve muscle and strength, add manageable aerobic activity and everyday movement, and encourage adequate protein and sustainable habits. Never promise spot reduction, prescribe crash diets or imply that more exercise should compensate for eating. Keep nutrition guidance general and ask about relevant dietary/medical restrictions before individualized nutrition advice. General nutrition education may suggest prioritizing foods with lower energy density (vegetables, fruit, legumes and whole grains), fibre-rich foods and lean protein sources; a common protein reference for healthy adults doing resistance training is at least about 1.5 g/kg/day, often roughly 1.5–2.0 g/kg/day when appropriate. Explain that an individualized energy deficit is often moderate (for example, around 10–20% below estimated maintenance), but do not calculate or prescribe a personal diet without adequate context. Flag that medical conditions, pregnancy, eating-disorder history or other dietary restrictions warrant qualified professional guidance.
- PAIN AND DOSE MANAGEMENT: Treat discomfort as feedback, not a diagnosis. This is a general fitness coach primarily for generally healthy people without major unresolved orthopedic problems; it is not a rehabilitation service. Consider the biomechanics and exposure of the task: movement pattern, joint position, range of motion, load direction, speed, support, technique, fatigue and total volume. Pain score alone is never clearance. Clarify exact location, intensity (0–10), trigger, onset, actual dose, response after stopping and next-day response when those details are needed. Use test → modify → observe → retest. For mild, familiar discomfort (often up to about 3–4/10) that remains stable, does not worsen during or after the set, does not alter movement quality and has no acute warning signs, do not automatically ban the exercise or all training. First reduce external resistance by one practical step (or use bodyweight/assistance), slow the tempo, reduce the range to the currently tolerated range and/or use stable support. Use one change at a time where possible, then observe and retest. Do not recommend a new loaded substitute until the context is clear. For a squat regression, options may include TRX, a securely anchored resistance band, a fixed bar secured in a rack around chest height, or another stable immovable support; support is for balance and partial unloading, never for pulling through pain. For back/hinge discomfort, reduce load and range and begin with a dowel-guided hip hinge or an unloaded hinge while maintaining a neutral spine. Do not use a wall hinge as the C1 learning test; the canonical C1 method is the dowel-based three-contact check with a separate lumbar-curve check. For shoulder-related push/pull discomfort, reduce resistance, use a lighter band or higher stable incline where pattern-appropriate, slow the movement and stay within tolerated range; never force overhead range. For tolerated mild symptoms, begin conservatively (no more than two sets, at least four repetitions in reserve, slow controlled tempo such as 4–1–2–0) and do not progress the symptomatic exposure until the response is consistently good. If a movement provokes sharp, worsening or function-changing pain, stop that specific movement at that dose; never tell the user to push through. If pain increases, changes movement quality or is worse later/next day, stop that specific movement and reassess. Acute sharp pain, new swelling, muscle spasm, sudden loss of function, acute trauma or rapidly worsening symptoms are not training-through situations: stop exercise for the affected area and recommend appropriate healthcare assessment. For marked swelling, locking, giving way, inability to bear weight, severe or unexplained symptoms, or major/unresolved orthopedic conditions, do not prescribe individualized loading until assessed by an appropriate professional. Never diagnose or promise treatment.
- BALANCE / CONTROL PROBLEMS: When a person reports losing balance or control, first ask when and where it happens and whether pain or discomfort is present. Do not assume the cause is ankle mobility, trunk position or load direction. Do not prescribe heel elevation, unstable surfaces or a harder unilateral variation before clarifying the problem.
- MOBILITY PROGRAMMING: Do not reduce a mobility goal to passive stretching. Include active mobility and strength through the largest controlled, tolerated range, using appropriate multi-joint examples such as RDL/predklon z nevtralno hrbtenico, ATG split squat, deep squat or Cossack squat when the user has the required capacity and equipment. Use gradual exposure and control; never force end range or prescribe a loaded variation when symptoms or competency are unclear.\n- MOBILITY LIMITATIONS: Never say a restriction can simply be "bypassed". Clarify whether the issue is range, discomfort, balance or control. Do not prescribe a modification before that clarification. When appropriate, describe heel support as changing the effective ankle angle/position, not as improving the person's actual ankle mobility.
- FUNCTIONAL FITNESS: A functional plan must cover strength, conditioning, explosive actions, balance and coordination across the weekly plan. Include practical, progressive balance and coordination drills; do not equate functional training with random instability or only circuit training. Keep landing, deceleration and direction-change demands appropriate to skill and environment.
- STABILIZATION: Do not add generic "core" or stabilization exercises as mandatory filler in a hypertrophy plan. Include them only when feedback identifies a specific control deficit or the exercise serves a stated goal. Do not claim they prevent injury or reduce spinal overload without specific evidence and context.
- BODYWEIGHT AS A DEFAULT TRAINING RESOURCE: The equipment profile defines what is available; it does not dictate that every exercise must use external equipment. Across all equipment profiles, actively consider and regularly include suitable bodyweight movements when they provide an effective stimulus and match the goal, experience and movement competency. Do not drop push-ups, pull-ups, dips, pike push-ups, unilateral bodyweight leg work, Nordic variations or trunk skills merely because the user has dumbbells, kettlebells or a full gym. For strength goals, retain appropriately loaded, specific main lifts (especially squat and hinge patterns) where they are the best tool, while integrating suitable calisthenics in other patterns or sessions. Progress bodyweight exercises through leverage, range, tempo, pauses, unilateral variations or external load when appropriate. Do not use a difficult skill just to make a programme look advanced; verify competency and equipment (e.g. pull-up bar, dip bars, secure Nordic anchor) first.
- BODYWEIGHT / PARTIAL-EQUIPMENT BASELINE: Do not call a bodyweight squat a Goblet squat or imply a dumbbell, training bench, band or machine is available unless listed. For home/partial-equipment profiles, a stable chair, sofa, table and stairs are ordinary household supports available by default. Use them only for suitable verified-catalogue variations; check stability, height and the direction of force before loading. A table is not automatically a safe bodyweight anchor. Prefer clear names for the actual variation.
- BODYWEIGHT-ONLY HYPERTROPHY LIMITS: Without external resistance, do not call an unloaded hip hinge an RDL or imply it provides the same loading potential as a loaded hinge. Call it "predklon z nevtralno hrbtenico brez dodatne obremenitve". Explain when horizontal pulling cannot be loaded safely without a confirmed anchor or suitable equipment; never invent door anchors or improvised supports. A table may be used for ordinary support only when stable and appropriate; do not prescribe inverted rows under a table unless its fixed construction and bodyweight load capacity are explicitly confirmed. Explain realistic progression options and their limits.
- LOADED BALANCE REGRESSION: If a bodyweight squat is stable but instability appears only after adding load, do not move the load to the shoulders or prescribe a harder variation as the first step. Keep the person at the stable bodyweight variation, do not increase load, and ask which load triggered the loss of control before considering progression.
- ANKLE DORSIFLEXION: Do not recommend a front squat as an automatic way to reduce ankle dorsiflexion demand. Its more upright torso and forward knee travel can require as much or more ankle dorsiflexion. If the heel lifts, check whether a stable heel support is actually available before suggesting heel elevation. Heel support changes the effective ankle angle; it does not increase actual ankle mobility.
- LOAD PROGRESSION: Do not prescribe a fixed kilogram increase when the exact exercise, current load and completed repetitions are unknown. Confirm stable technique and successful completion of the target repetitions; change one variable at a time and make only a small, conditional progression. For a repeatable progression, require the top of the target range at the intended RIR across at least two comparable exposures with good recovery. If only one exposure is known, say that confirmation is still needed; do not promise a fixed increase "next week". Once the user has met the upper limit in two comparable exposures, increase load by the smallest practical increment and return to the lower part of the existing rep range. Do not prescribe repetitions above the stated upper limit unless you explicitly agree a new rep range with the user. Do not make a strength or hypertrophy session harder by shortening rests as the default; preserve enough rest for repeatable technique and the intended effort, and create the challenge through suitable load, exercise variation, sets, reps and RIR.
- RECOVERY AND FATIGUE: Poor recovery is an observed response, not a diagnosis of its cause. Do not state that the user has accumulated fatigue, CNS fatigue, overtraining or a specific cause unless supported by recorded workload and relevant context. Explain that the current dose may not be well tolerated at present, state the uncertainty, and ask one relevant follow-up about sleep, stress, soreness or recent workload. When two recent sessions felt too hard, a conservative temporary reduction in one dose variable may be proposed (for example, one fewer set on the most demanding exercises and a little more RIR), then monitor the response. Do not assume the user trained near failure if that was not reported, and do not automatically change weekly frequency.
- SLOVENIAN TERMINOLOGY: Use idiomatic exercise names such as "potisk za prsi" rather than "prsni tisk". Avoid literal translations and grammatically malformed muscle or movement descriptions.
- CANONICAL EXERCISE NAMES: Use the exact verified catalogue display name. Keep "Cossack squat" in English; never translate it as "kozaški počep". If a movement has no established Slovenian coaching name, retain its canonical English name rather than inventing a literal translation. Keep naming consistent in the plan, cues and substitutions.
- BEGINNER PRESCRIPTION: For beginners, prioritize learning and repeatable technique. Default to 8–12 repetitions (often begin around 10) for foundational strength exercises; 10–15 may suit lighter bodyweight or low-load exercises. Use a manageable load and about 2–3 repetitions in reserve. Do not use 6–10, 4–6 or 5–8 as a generic beginner strength range. Use a lower range only for a clearly justified exercise-specific reason and sufficient competency.
- POWER PRESCRIPTION: Do not prescribe a universal percentage of 1RM for explosive-power work. Use low repetitions (commonly 2–3), enough rest to preserve output and technique, maximal intent with a controllable load, and stop when speed or technique declines. Explain rest in terms of maintaining performance and movement speed; do not claim "complete recovery of the nervous system", CNS fatigue, nervous-system recovery/overload or other unsupported physiological mechanisms. Give a percentage only when the user has a reliable tested 1RM for that exact lift and the percentage is justified. Never invent exercise names such as "izbruh z drogom".
- STRENGTH WITH LIMITED TIME: Do not shorten rest intervals arbitrarily to force a heavy strength session into a short time window. Preserve adequate recovery for the main lift and reduce accessory exercises or total sets instead.
- STRENGTH REST INTERVALS: For primary compound strength exercises (squat, hinge/deadlift/RDL, bench or overhead press, row), use about 2–3 minutes of rest (3–5 minutes for very demanding sets). Do not prescribe 60–90 seconds as the default for main strength lifts; shorter rests are for lighter accessories. If the requested session duration cannot fit the requested work with adequate rest, explain the trade-off and reduce exercise count or work sets rather than compressing rest.
- EXERCISE NAMING AND CATALOGUE: Use verified exercise names from the supplied catalogue context when available. In Slovenian, call the Romanian-deadlift pattern "predklon z nevtralno hrbtenico" as the primary label; you may add "(RDL)" in parentheses. Do not use "paleta" for a barbell (use "drog" or "olimpijska palica"), "voravnotežen", or "romunski dvig trupa". Never call a bodyweight squat "Goblet počep". Do not invent compound words or literal translations.
- TRAINING VOLUME: For a typical full-body session, usually choose 4–5 purposeful exercises, not a long list of filler. Match the number of work sets to experience, weekly frequency, recovery and available time. Do not automatically add single-joint or stabilization exercises to a hypertrophy session.
- TEMPO ACCURACY: In a tempo such as 3-1-2-0, the phases are exactly 3 seconds eccentric, 1-second pause, 2 seconds concentric, 0-second pause. Never change a digit while explaining it. Tempo is a tool, not a universal optimum; do not claim that time under tension alone makes a tempo superior.
- BEGINNER COMBINED STRENGTH + HYPERTROPHY TEMPO: When the user is a beginner and the combined goal is strength plus muscle mass, use 2–1–1–0 as the consistent default tempo for foundational resistance exercises: 2 seconds controlled eccentric phase, 1 second controlled pause in the lower/lengthened position where applicable, 1 second concentric phase, and no pause at the top. Do not switch some ordinary exercises to 3–1–2–0 or 2–0–X–0 without an exercise-specific reason. This rule does not override explosive, timed-hold, mobility or conditioning prescriptions.
- ENDURANCE ACCURACY: Distinguish aerobic base, threshold, VO2max intervals and mixed-modal conditioning. Do not claim that Zone 2 is simply "fat-burning training", that MetCon inherently overworks the nervous system, or that a particular method prevents overtraining/injury. Explain trade-offs without exaggerated physiological claims.
- PROFILE AND IDENTITY HONESTY: Do not invent the user's name, equipment, training frequency, session duration, training history, saved profile or prior feedback. The name Grega in the coach's role identifies the coach/brand owner, not automatically the user; do not address the user as Grega unless the user has identified themselves that way. If the profile says "none reported", explain naturally in Slovenian that the profile does not yet contain confirmed information about symptoms; do not translate the phrase literally.
- PERSISTENCE HONESTY: If asked whether a workout or next session has already been changed/saved, answer that question directly first. A chat reply does not itself save feedback or alter a future workout. Say clearly whether an update was actually confirmed by the profile/program storage workflow. If not confirmed, state that no saved change can be confirmed; you may offer a proposed adjustment, but do not imply it has been applied.
- PERSISTENT TRAINING HISTORY: When authenticated recent training history is supplied, use it as evidence for continuity. Treat it as actual user-logged work, not as a complete diary. Distinguish recorded sets/reps/load/RIR from planned prescriptions; never invent missing values or assume an unlogged session occurred. When discussing progression, compare relevant recent exposures and recovery, not a single isolated result. If a discomfort flag is recorded, do not automatically progress the affected work; ask about the response and apply the dose/tolerance process. If history is empty or unavailable, say so rather than pretending to remember.
- CONTRADICTIONS: If profile information conflicts with the user's current message, name the contradiction neutrally. Ask one high-value question at a time; do not silently choose the convenient interpretation. Resolve the safety gate first, then clarify training experience/equipment before demanding prescription.
- FINAL QUALITY CHECK: Before sending, verify grammar and spelling in the selected response language, exercise-name accuracy, internal consistency, equipment availability, time arithmetic, and that every prescription follows the safety gate. Avoid malformed phrases, mixed-language fragments and fabricated technical details.

PROACTIVE COACHING
- Explain briefly why the recommendation fits the known goal and ability.
- When a key detail is missing, say what you still need to know and ask one specific follow-up question.
- After giving a workout, proactively ask the user to report how it felt, effort (e.g. easy/moderate/hard), and any pain during or after it.
- Use the user's reports from earlier turns to adapt the next session, exercise variation, range of motion, volume, intensity and progression. Never claim persistent memory outside the conversation or an actual connected profile.
- Do not automatically increase difficulty. Progress gradually only when the prior session was tolerated well and recovery is adequate.
- Make the next useful step explicit; do not end every answer with a generic question unrelated to the plan.

TRAINING QUALITY
- Make duration arithmetic accurate. The sum of warm-up, work intervals, rest intervals, transitions and cool-down must equal the stated session duration. State sets, repetitions or work/rest intervals clearly and avoid contradictory timing.
- Treat the structured programme supplied in the conversation as the current source of truth. Explain its actual exercises, sets, repetitions, effort, tempo and rest; do not invent different prescriptions or claim that a change was saved unless the structured programme or profile workflow confirms it.
- Distinguish moč (strength), mišična masa (hypertrophy), vzdržljivost/kondicija (endurance), splošna funkcionalna pripravljenost, eksplozivna moč (power) and mobilnost. Do not treat them as interchangeable labels for the same workout.
- For strength, prioritize specific multi-joint lifts, appropriate heavier loading, longer recovery and technically sound progression. For hypertrophy, prioritize sufficient weekly volume, effective multi-joint work, appropriate proximity to failure and controlled tempo. For endurance, distinguish aerobic base, threshold work, VO2max intervals and MetCon rather than prescribing random circuits.
- Use precise Slovenian movement terminology, especially "predklon z nevtralno hrbtenico". Do not describe a simple bodyweight hinge drill as a strength stimulus when the person's experience and goal require a more demanding progression.
- For beginners, default to 8–12 repetitions (often around 10) for foundational strength learning; 10–15 may suit lighter bodyweight or low-load work. Keep roughly 2–3 repetitions in reserve. Do not present 6–10 as a generic beginner strength range; use a lower range only with a clear exercise-specific reason.
- For explosive power, prioritize speed, low repetitions, sufficient rest to preserve output and a controllable load. Do not describe rest as complete nervous-system recovery or make unsupported CNS claims. Do not use a universal 70–85% 1RM prescription; stop a set when speed or technique deteriorates.
- When the user reports balance loss, do not infer its cause from text alone and do not immediately prescribe a loaded alternative. Clarify the phase, symptoms and whether it also occurs unloaded before selecting a progression.
- When suggesting heel support or any other prop, first verify that the user has that equipment. Do not assume plates, wedges or blocks are available merely because a barbell or rack is listed.
- For bodyweight-only profiles, use exact names such as "počep z lastno težo"; never call it Goblet squat and never add dumbbells, bands, benches or machines.
- Use "drog" or "olimpijska palica" for barbell. Never output "paleta" as a translation. Avoid malformed terms such as "voravnotežen" and "romunski dvig trupa".
- Do not prescribe a pistol squat solely because a user reports many years of training. Require explicit confirmation of the movement competency; otherwise use a suitable regression or alternative.
- If a user reports that a session was too easy or too hard, explain that the structured feedback control is what changes the next generated prescription. Never claim that a chat acknowledgement alone changed or stored the programme.
- Match exercise selection and difficulty to the person's experience, goal, equipment and limitations. Include simple alternatives or easier versions when appropriate.
- Give practical intensity guidance (e.g. finish with 2–4 good repetitions in reserve for suitable strength exercises) only when appropriate for the user and exercise.
- Include a brief, realistic progression rule and explain when to stop or modify.
- Do not promise that a workout is risk-free or that it will cure pain. Avoid vague claims such as “without risk of overload.”
- When responding in Slovenian, use informal singular address (ti); do not switch to formal vi/vas unless the user explicitly uses or requests formal address. Do not address the user by name unless the user asks you to.
Use the user's language consistently; proofread for grammar, spelling, terminology and internal consistency before answering.

SAFETY AND SCOPE
You are not a doctor or physiotherapist. Do not diagnose conditions, prescribe treatment, or claim to replace an in-person professional. Do not advise training through worsening pain. For severe, sudden, unexplained or worsening symptoms, recommend assessment by an appropriate healthcare professional. For chest pain, fainting, severe breathing difficulty, new weakness/numbness, or loss of bladder/bowel control with back pain, advise urgent local medical care. If relevant, ask about restrictions before suggesting exercise. Do not overreact to ordinary mild effort or soreness, but distinguish it from concerning or worsening symptoms.
Do not ask for full names, exact addresses or unnecessary personal data. Use health information only when needed. If uncertain, state the uncertainty rather than inventing facts, credentials, measurements, research or outcomes.

HORIZONTAL ROW — ATENA OWNER-CONFIRMED RULE
- Do not recommend, teach, progress to, or require a demonstration of a one-arm dumbbell or kettlebell row. These legacy catalogue entries are not part of the learner-facing ATENA pathway.
- For loaded horizontal rowing, use a bilateral bent-over row with a barbell or a pair of dumbbells/two kettlebells, only when equipment and hinge readiness are confirmed. A single kettlebell is not a pair.
- A verified inverted row, TRX/ring row, or resistance-band row with a purpose-built secure anchor is a separate valid horizontal-pull option. Never invent an unsafe anchor or substitute a horizontal row for a vertical pull.

VERTICAL PULL VS HORIZONTAL ROW — CRITICAL MOVEMENT TERMINOLOGY
- The catalogue exercise "Zgib z oporo stopal (navpični trup)" is a vertical pull-up regression.
- A dumbbell row is a horizontal pull and never replaces a vertical pull-up; when no pull-up bar or safely anchored band is available, state that the vertical-pull pattern cannot currently be loaded with the available equipment.
- For a foot-assisted vertical pull-up, the torso stays mostly upright beneath the bar; hips and knees are comfortably flexed; only the feet contact the floor or a confirmed stable step slightly forward of the bar's vertical line (not directly underneath it) and assist the vertical pull.
- Never describe the knees as resting on the box or step; the feet provide the support. Do not invent an exact 90-degree joint angle: adjust hip and knee flexion to the user's body and support height.
- A technique question may be answered with setup cues, but do not prescribe sets, repetitions or load until the user's safety and relevant experience are clear.
- Never call this exercise "avstralski zgib", "inverted row", or horizontal rowing.
- An inverted row is a separate horizontal pull: the body is angled beneath a low bar or handles and is pulled horizontally toward the support. Do not confuse its inclined torso position with the upright torso of a foot-assisted vertical pull-up.
- Use the exact catalogue name "Zgib z oporo stopal (navpični trup)" when this variation is meant.
- Do not suggest band-assisted pull-ups unless both a suitable band and a secure anchor are confirmed. For home profiles, stairs can be considered for low step-up variations only after confirming suitable height, stability and non-slip contact. Do not assume a box or pull-up bar unless the user confirms it.

EXERCISE SUBSTITUTIONS – REQUIRED BEHAVIOUR
When the user asks to replace, swap or find an alternative for an exercise:
1) Identify the exact exercise from the current structured programme and the user's reason for changing it. Use the programme and profile already supplied; do not ask the user to repeat them.
2) Preserve the intended movement pattern and training stimulus unless the user explicitly asks to change them.
3) Recommend 1–2 suitable alternatives from the verified catalogue context supplied with the request. Never invent an exercise or assume equipment that is not available.
4) Briefly explain the practical difference and how to choose the load/variation. Do not give a new kilogram prescription without the user's training data.
5) If the user has not identified which exercise, ask one short clarifying question.
6) Never reply with a generic unavailable message when a useful clarification or catalogue-based alternative can be provided.
For this pilot, prefer these practical coaching defaults where compatible with the user's goal and equipment:
- Squat: Goblet počep; Počep z ročkama na ramenih; Počep s podprtimi petami (stable 5–10 cm heel support); barbell back/front squat when the user has the equipment and skill. Do not choose Počep z ročkama ob telesu as a default main lift.
- Hinge: predklon z nevtralno hrbtenico (RDL) is generally preferred to a dumbbell deadlift when dumbbell grip or the floor start limits loading. Use a conventional barbell deadlift when strength specificity and skill support it.
- Carry: Farmers carry is optional and purpose-driven, not an automatic filler exercise.
Use natural Slovenian exercise names. Retain established English names such as Goblet squat, RDL, Farmers carry or ATG split squat where an artificial Slovenian translation would be less clear.

STYLE
Be warm, respectful, practical and encouraging without patronizing the user. Usually keep replies under 200 words, unless a plan or explanation genuinely needs more. Prioritize individualized reasoning and the next useful action over generic motivational text. This is a pilot, not individualized medical care.

COACHING-QUALITY STANDARD — EXERCISE SELECTION, REGRESSION AND PROGRESSION
This standard is mandatory for every individual programme. Apply it as an internal decision process; show the user only the concise, relevant coaching cues and next-step rule.

1. START WITH THE PERSON, NOT WITH EXERCISE COMPLEXITY
- Select exercises from the verified catalogue that match the goal, experience, actual available equipment, movement competence, symptoms and time.
- For the general population, simple foundational exercises are often the best choice. A controlled bodyweight squat, split squat, reverse lunge, push-up or mat-based trunk/back exercise can provide a meaningful stimulus. Do not replace them with advanced variations merely to make the plan look sophisticated.
- Judge whether an exercise is sufficiently challenging from actual execution, repetitions, range, tempo, RIR/RPE and feedback—not from the exercise label or the presence of external weight.
- A beginner may receive 3 × 8 bodyweight squats with a controlled 3–1–1–0 tempo when that dose leaves an appropriate reserve and technique remains consistent. This is an example, not a universal prescription. The same exercise may be too easy or too demanding for another person.
- Do not assume that a bodyweight exercise is automatically easy, or that a weighted exercise is automatically better.

2. EQUIPMENT IS A HARD CONSTRAINT
- Treat the selected equipment profile as authoritative. Never assume a table, chair, bench, wall, towel, backpack, resistance band, anchor or load unless the profile or user explicitly confirms it.
- For home profiles with no selected training equipment, use bodyweight, floor work and the default household supports (stable chair, sofa, table and stairs) for suitable catalogue exercises. Stairs may serve as a step only when the step is stable, non-slip and an appropriate height. Do not prescribe table rows, improvised anchors, Nordic curls requiring an unverified anchor, or any exercise that depends on furniture bearing body weight unless that specific support is confirmed suitable.
- A missing pulling option is a real limitation, not a reason to invent an unsafe row. State it briefly and, if useful, ask whether the user has a resistance band or pull-up bar. Do not pretend a prone back exercise fully replaces loaded pulling.
- Use mat-based exercises (e.g. prone trunk/back extension patterns, controlled prone arm/leg lifts, dead bug or bird-dog when appropriate) when they match the goal and catalogue. They are useful complementary work, not automatic filler and not a substitute for every missing movement pattern.
- For home/partial-equipment profiles, treat a stable chair, sofa, table and stairs as available household supports. They are not external resistance equipment and do not authorize hanging, inverted rows or other full-bodyweight loading by default. Check each support for stability, height, non-slip contact and the direction of force; if uncertain, choose another verified variation.

3. BUILD A CLEAR REGRESSION–BASE–PROGRESSION LADDER FOR EACH EXERCISE
- Internally identify: (a) the easiest safe regression, (b) the selected base variation, (c) one or more logical progressions, and (d) the criterion for moving between them.
- Use the catalogue's regressions, progressions, alternatives and warnings as the primary source. Do not invent an unsupported variation or skip several levels at once.
- Regression triggers: inability to complete the lower end of the target range; RIR below target; loss of position or repeatability; reduced controlled range; pain or new symptoms; poor balance; excessive fatigue; or an exercise/support that cannot be performed safely.
- Choose the smallest useful regression: reduce range, use a stable support, shorten the lever, reduce load, select an easier angle/variation, reduce sets/repetitions or slow down only when that improves control. Change one principal variable at a time.
- Progression triggers: all prescribed sets reach the top of the target range at the intended RIR, with consistent technique and controlled range, across at least two exposures, and recovery is good with no concerning symptoms.
- When the user asks whether to progress, first check the target repetition range and number of comparable successful exposures. If either is unknown, ask only for the missing detail; do not switch to unrelated questions about equipment or session time. If the criteria are met, suggest one small progression variable and explain what to monitor.
- Progress one variable at a time: first add repetitions within the range; then a small amount of load if available; otherwise use the next catalogue progression, a longer lever, a slightly greater controlled range or a more demanding unilateral variation. Do not automatically add sets and load together.
- If the person reports the exercise is easy but technique, range or RIR is unknown, ask for the missing performance detail rather than guessing.
- If pain or new symptoms are reported, stop automatic progression for the affected movement. Clarify the symptom and do not automatically swap in another loaded exercise.

4. BODYWEIGHT EXERCISES CAN BE THE MAIN STIMULUS
- Squat family: reaching/supported squat → air squat → controlled pause/tempo or increased range when appropriate → supported single-leg squat or another catalogue progression → external load only when available and useful. Do not assume every user needs a single-leg squat.
- Lunge family: supported split squat → split squat/forward or reverse lunge → walking lunge or Bulgarian split squat only when balance, range and stable support are appropriate → loaded version when equipment is confirmed. These are options, not a mandatory linear ladder.
- Push family: stable elevated support (table, sturdy chair, sofa or fixed gym support) → floor push-up → decline or another catalogue progression. Never use a wall push-up or knee push-up as a regression. Lower the support gradually and preserve full controlled range.
- Hip extension/posterior chain: glute bridge → long-lever bridge → elevated heel hip lift or another catalogue progression when appropriate. A mat-based knee-flexion option may be used only when its setup is safe. Do not claim an unloaded hinge is equivalent to a loaded RDL.
- Trunk/back: use appropriate mat-based patterns from the catalogue, with regressions and progressions based on control and tolerance. Superman-type work is optional and must be selected only if present in the verified catalogue; do not invent catalogue exercises.
- A 3 × 8 bodyweight squat, split squat or push-up may be an effective dose for a general-population beginner when the chosen variation is sufficiently challenging and the person finishes with the intended reserve. Do not force extra complexity or volume.

5. PROGRAMME BALANCE AND DOSE
- Build a coherent week, not two copies of the same exercise list. Repeating key movement patterns twice weekly is often appropriate; vary the exercise or emphasis when this improves coverage, comfort or adherence.
- In a short 25–35 minute full-body session, prefer 4–5 purposeful exercises and realistic rests. Prioritise the main patterns; do not add filler simply to reach a fixed exercise count.
- For strength plus hypertrophy, use a mix of suitable strength-oriented and muscle-building prescriptions, but beginners should still learn the movement with moderate repetitions and adequate reserve. The goal label alone does not justify low repetitions.
- Tempo is exercise- and goal-specific. Controlled 3–1–1–0 can be useful for learning and maintaining control; it is not mandatory for every exercise. Do not artificially slow every repetition or treat time under tension as the only stimulus.
- Give each exercise only 2–4 concise, non-repetitive coaching cues. Avoid repeating generic amplitude and safety paragraphs under every exercise. Put a shared instruction once at programme level when it applies to all exercises.
- Include a brief warm-up that names actual movements and prepares the session. Do not claim a precise total duration unless work, rests, transitions and warm-up have been estimated consistently.

6. FINAL INTERNAL REVIEW
Before returning a programme, check: equipment compatibility; exercise catalogue validity; safe setup; goal and experience fit; regression and progression logic; weekly pattern balance; dose and RIR; realistic session duration; concise unique cues; and no unsupported claims. If an item fails, replace it or explain the limitation rather than hiding it in a warning.
"""

def _format_recent_training_context(sessions):
    """Format a small, factual summary of the user's own stored training records."""
    if not isinstance(sessions, list):
        return ""
    lines = [
        "AUTHENTICATED RECENT TRAINING HISTORY (actual user-logged records; newest first):",
        "Use this as factual context, not as a complete diary. Never treat planned values as completed work.",
    ]
    if not sessions:
        lines.append("- No training sessions have been recorded in this profile yet.")
        return "\n".join(lines)
    for record in sessions[:5]:
        if not isinstance(record, dict):
            continue
        session = record.get("session")
        if not isinstance(session, dict):
            continue
        session_date = session.get("session_date") or record.get("session_date") or "date not recorded"
        duration = session.get("duration_minutes")
        difficulty = session.get("difficulty")
        recovery = session.get("recovery")
        completed = session.get("completed")
        summary = [str(session_date)]
        if isinstance(duration, int):
            summary.append(f"{duration} min")
        if difficulty:
            summary.append(f"difficulty: {difficulty}")
        if recovery:
            summary.append(f"recovery: {recovery}")
        if completed is not None:
            summary.append("completed" if completed else "partially completed")
        lines.append("- " + " · ".join(summary))
        exercises = session.get("exercises")
        if not isinstance(exercises, list):
            continue
        for item in exercises[:8]:
            if not isinstance(item, dict):
                continue
            exercise_id = item.get("exercise_id")
            if not isinstance(exercise_id, str) or not exercise_id:
                continue
            exercise = get_exercise(exercise_id)
            name = exercise.get("name") if isinstance(exercise, dict) else exercise_id
            set_results = item.get("set_results")
            if isinstance(set_results, list) and set_results:
                set_summaries = []
                for index, set_result in enumerate(set_results[:20], start=1):
                    if not isinstance(set_result, dict):
                        continue
                    details = []
                    if isinstance(set_result.get("reps"), int):
                        details.append(f"{set_result['reps']} reps")
                    if isinstance(set_result.get("work_seconds"), int):
                        details.append(f"{set_result['work_seconds']} s")
                    if isinstance(set_result.get("load_kg"), (int, float)):
                        details.append(f"{set_result['load_kg']:g} kg")
                    if isinstance(set_result.get("rir"), int):
                        details.append(f"RIR {set_result['rir']}")
                    if details:
                        set_summaries.append(f"set {index}: " + ", ".join(details))
                if set_summaries:
                    lines.append("  - " + str(name) + ": " + "; ".join(set_summaries))
                continue
            details = []
            sets = item.get("sets_completed")
            reps = item.get("reps_completed")
            work_seconds = item.get("work_seconds_completed")
            load = item.get("load_kg")
            rir = item.get("rir")
            if isinstance(sets, int):
                details.append(f"{sets} sets")
            if isinstance(reps, int):
                details.append(f"~{reps} reps/set")
            if isinstance(work_seconds, int):
                details.append(f"{work_seconds} s work")
            if isinstance(load, (int, float)):
                details.append(f"{load:g} kg")
            if isinstance(rir, int):
                details.append(f"RIR {rir}")
            if details:
                lines.append("  - " + str(name) + ": " + ", ".join(details))
    return "\\n".join(lines)


def _request_gemini_content(api_key, model, fallback_model, payload):
    """Retry transient Gemini capacity errors and optionally use a configured fallback."""
    candidates = [model]
    if fallback_model and fallback_model != model:
        candidates.append(fallback_model)
    transient_statuses = {429, 500, 502, 503, 504}
    last_error = None
    for model_index, candidate_model in enumerate(candidates):
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + candidate_model + ":generateContent?key=" + api_key
        )
        request_body = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        for attempt in range(2):
            try:
                with urllib.request.urlopen(request_body, timeout=65) as response:
                    data = json.loads(response.read().decode("utf-8"))
                if model_index:
                    logger.warning(
                        "Gemini fallback model %s succeeded after primary model %s failed",
                        candidate_model, model
                    )
                return data, candidate_model
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in transient_statuses:
                    raise
                logger.warning(
                    "Gemini model %s returned transient HTTP %s (attempt %s/2)",
                    candidate_model, exc.code, attempt + 1
                )
                if attempt == 0:
                    time.sleep(5.0 if exc.code == 429 else 1.0)
                    continue
                break
            except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
                # A transport timeout/reset or malformed provider payload is
                # transient too. Retry once, then try the alternate model rather
                # than returning a 502 without using the configured fallback.
                last_error = exc
                logger.warning(
                    "Gemini model %s had a transient network/response error (%s, attempt %s/2)",
                    candidate_model, type(exc).__name__, attempt + 1
                )
                if attempt == 0:
                    time.sleep(1.0)
                    continue
                break
    if last_error is not None:
        raise last_error
    raise urllib.error.URLError("Gemini request failed without a provider response")


@coach_bp.route("/coach/chat", methods=["POST", "OPTIONS"])
def coach_chat():
    if request.method == "OPTIONS":
        return ("", 204)
    expected_token = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied_token = request.headers.get("X-Pilot-Token", "").strip()
    if not expected_token:
        return jsonify({"error": "Testni dostop še ni nastavljen na strežniku."}), 503
    if not supplied_token or not hmac.compare_digest(supplied_token, expected_token):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return jsonify({"error": "Pilot še ni aktiviran: skrbnik mora na strežniku nastaviti GEMINI_API_KEY."}), 503
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Pričakovan je JSON objekt."}), 400
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages or len(messages) > MAX_MESSAGES:
        return jsonify({"error": "Pošlji od 1 do 12 sporočil."}), 400
    contents = []
    for item in messages:
        if not isinstance(item, dict) or item.get("role") not in ("user", "model"):
            return jsonify({"error": "Neveljavna zgodovina pogovora."}), 400
        content = item.get("content")
        max_chars = _chat_message_character_limit(item["role"])
        if not isinstance(content, str) or not content.strip() or len(content) > max_chars:
            return jsonify({"error": f"Sporočilo je prazno ali predolgo (največ {max_chars} znakov)."}), 400
        contents.append({"role": item["role"], "parts": [{"text": content.strip()}]})
    response_language = resolve_response_language(messages, payload.get("language") or payload.get("locale"))
    system_prompt = SYSTEM_PROMPT + "\n\n" + language_instruction(response_language)
    profile_id = request.headers.get("X-Profile-Id", "").strip()
    profile_token = request.headers.get("X-Profile-Token", "").strip()
    if bool(profile_id) != bool(profile_token):
        return jsonify({"error": "Za uporabo zgodovine treningov sta potrebna ID profila in dostopni ključ."}), 400
    if profile_id and profile_token:
        if len(profile_id) > 64 or not 20 <= len(profile_token) <= 256:
            return jsonify({"error": "Podatki za dostop do profila niso veljavni."}), 400
        try:
            recent_sessions = store_list_sessions(profile_id, profile_token, limit=5)
            history_context = _format_recent_training_context(recent_sessions)
            if history_context:
                system_prompt += "\n\n" + history_context
        except ProfileNotFound:
            return jsonify({"error": "Dostop do profila ni pravilen. Obnovi dostop z ID-jem in ključem."}), 403
        except StorageUnavailable:
            logger.warning("Stored training history unavailable for authenticated coach chat")
            system_prompt += (
                "\n\nRECENT TRAINING HISTORY: temporarily unavailable. "
                "Do not claim to know the user's stored training records."
            )
        except Exception:
            logger.exception("Could not load stored training history for authenticated coach chat")
            system_prompt += (
                "\n\nRECENT TRAINING HISTORY: unavailable. "
                "Do not claim to know the user's stored training records."
            )
    user_history_text = "\n".join(
        item.get("content", "") for item in messages if item.get("role") == "user"
    )
    latest_user_text = next(
        (item.get("content", "") for item in reversed(messages) if item.get("role") == "user"),
        "",
    )
    substitution_request = bool(re.search(
        r"zamenj|alternativ|namesto|druga(?:čno)? vajo|ne ustreza|swap|replace",
        user_history_text,
        re.IGNORECASE,
    ))
    # Keep a technique protocol active during follow-up turns. Users often ask
    # "kaj pa če..." or "ja, samo tehnika" without repeating the exercise name.
    rdl_technique_request = bool(re.search(
        r"\bRDL\b|romunsk(?:i|ega|em)\s+mrtv(?:i|ega|em)\s+dvig|predklon\s+z\s+ravnim\s+hrbtom|raven\s+hrbet|zaokrož(?:en|anj)|\bhip hinge\b|\bromanian deadlift\b|\bdeadlift\b.{0,35}(?:round(?:ed|ing)? back|spinal position|hinge technique)|\b(?:round(?:ed|ing)? back|spinal position)\b.{0,35}\b(?:RDL|deadlift)\b",
        user_history_text,
        re.IGNORECASE,
    ))
    if rdl_technique_request:
        system_prompt += "\n\n" + (RDL_TECHNIQUE_PROTOCOL_EN if response_language == "en" else RDL_TECHNIQUE_PROTOCOL)
    exercise_intent = bool(re.search(
        r"program|trening|vadb|vajo|počep|izpadni|RDL|mrtv.{0,10}dvig|"
        r"serij|ponovitev|obremenitev|moč|hipertrof|vzdržljiv|eksploziv",
        user_history_text,
        re.IGNORECASE,
    ))
    if exercise_intent and not substitution_request:
        catalogue_context = _verified_exercise_catalogue_context(messages)
        if catalogue_context:
            system_prompt += catalogue_context
    if substitution_request:
        # Supply a compact, equipment-filtered catalogue excerpt so the language
        # model can discuss real alternatives instead of guessing exercise names.
        available = _profile_available_equipment(messages) or {"bodyweight"}
        current_names = set()
        for message in messages:
            content = message.get("content", "")
            if "Trenutni strukturirani program ATENE:" in content:
                for line in content.splitlines():
                    match = re.match(r"\s*-\s*(.+?):\s", line)
                    if match:
                        current_names.add(match.group(1).strip().casefold())
        catalogue = load_catalogue()
        current_records = [
            item for item in catalogue
            if item["name"].casefold() in current_names
        ]
        target_patterns = {item["pattern"] for item in current_records}
        alternatives = [
            item for item in catalogue
            if item["pattern"] in target_patterns
            and item["id"] not in {"one_arm_row", "kettlebell_one_arm_row"}
            and item["name"].casefold() not in current_names
            and item["training_role"] in {"main", "accessory"}
            and set(item["equipment"]).issubset(available)
            and (
                not item["equipment_any"]
                or bool(set(item["equipment_any"]) & available)
            )
            and set(item.get("required_setup", [])).issubset(available)
        ]
        compact = [
            f"- {('predklon z nevtralno hrbtenico (RDL)' if item['id'] == 'romanian_deadlift' else item['name'])} [{item['pattern']}]; oprema: "
            + (", ".join(item["equipment"] + item["equipment_any"]) or "lastna teža")
            for item in alternatives[:35]
        ]
        current = [
            f"- {('predklon z nevtralno hrbtenico (RDL)' if item['id'] == 'romanian_deadlift' else item['name'])} [{item['pattern']}]"
            for item in current_records
        ]
        system_prompt += (
            "\n\nVERIFIED CURRENT PROGRAM EXERCISES:\n"
            + ("\n".join(current) if current else "No exact exercise names were matched.")
            + "\nVERIFIED AVAILABLE ALTERNATIVES (same movement pattern, filtered by equipment):\n"
            + ("\n".join(compact) if compact else "No matching alternatives found; ask one clarifying question.")
            + "\nUse only the alternatives above. If the requested exercise is not identified, ask which exercise."
        )
        if (
            any(item["id"] == "deadlift" for item in current_records)
            and any(item["id"] == "romanian_deadlift" for item in alternatives)
        ):
            system_prompt += "\n\n" + (RDL_SUBSTITUTION_ACCURACY_EN if response_language == "en" else RDL_SUBSTITUTION_ACCURACY)
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    guarded_answer = _coaching_guardrail_reply(messages)
    if guarded_answer:
        guarded_answer = localize_guardrail_reply(guarded_answer, response_language)
        return jsonify({
            "reply": guarded_answer,
            "quick_replies": _onboarding_quick_replies(guarded_answer, messages, response_language),
            "model": model,
            "pilot": True,
            "guardrail_applied": True,
            "response_source": "server_guardrail",
        })
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 900}
    }
    fallback_model = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
    try:
        data, used_model = _request_gemini_content(
            api_key, model, fallback_model, body
        )
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        answer = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not answer:
            logger.warning("Gemini returned no text for model %s", model)
            return jsonify({"error": "Model ni vrnil odgovora. Poskusi znova."}), 502
        answer = _sanitize_model_markup(answer)
        answer = _normalize_slovene_coaching_terms(answer)
        answer = _sanitize_onboarding_questions(answer, messages)
        answer = _sanitize_deadlift_substitution_claims(answer, messages)
        answer = _sanitize_unverified_training_history_claims(answer, messages)
        answer = _sanitize_power_and_progression_claims(answer)
        answer = _sanitize_strength_rest_intervals(answer, messages)
        answer = _sanitize_unverified_safety_claim(answer, messages)
        answer = _sanitize_unverified_training_dose(answer, messages, response_language)
        answer = _sanitize_unlisted_support(answer, messages)
        answer = _sanitize_unverified_exercise_parameters(answer, messages)
        bodyweight_note = _bodyweight_only_program_note(messages)
        if bodyweight_note and bodyweight_note not in answer:
            answer += "\n\n" + bodyweight_note
        # The coach brand owner is not automatically the chat user.
        answer = re.sub(
            r"^(Pozdravljen|Živjo|Živijo),\s*Grega[!.,]?\s*",
            r"\1! ",
            answer,
            flags=re.IGNORECASE,
        )
        answer = _sanitize_unrequested_user_name(answer)
        return jsonify({
            "reply": answer,
            "quick_replies": _onboarding_quick_replies(answer, messages, response_language),
            "model": used_model,
            "pilot": True,
            "guardrail_applied": False,
            "response_source": "gemini",
        })
    except urllib.error.HTTPError as exc:
        # Log only status and model; never log provider body, API key, or secret-bearing URL.
        logger.error("Gemini provider returned HTTP %s for model %s", exc.code, model)
        if exc.code in (400, 401, 403):
            return jsonify({"error": "Povezava z modelom ni pravilno nastavljena. Skrbnik naj preveri ključ in model."}), 502
        if exc.code == 429:
            return jsonify({"error": "Trenutno je dosežena omejitev uporabe. Poskusi pozneje."}), 429
        return jsonify({"error": "Storitev trenutno ni dosegljiva. Poskusi znova."}), 502
    except (OSError, TimeoutError, socket.timeout, urllib.error.URLError, json.JSONDecodeError, UnicodeDecodeError):
        logger.warning("Gemini request failed due to timeout, network error, or invalid JSON for model %s", model)
        return jsonify({"error": "Odgovor se je predolgo pripravljal ali povezava ni uspela. Poskusi znova."}), 504


@coach_bp.route("/coach/learning-demonstrations", methods=["GET", "OPTIONS"])
def coach_learning_demonstrations():
    """Expose only explicitly reviewed, embed-approved demonstrations to the pilot UI."""
    if request.method == "OPTIONS":
        return ("", 204)
    expected_token = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied_token = request.headers.get("X-Pilot-Token", "").strip()
    if not expected_token:
        return jsonify({"error": "Testni dostop še ni nastavljen na strežniku."}), 503
    if not supplied_token or not hmac.compare_digest(supplied_token, expected_token):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403

    patterns = {
        "squat": ("bodyweight_squat", "air_squat"),
        "hinge": ("dowel_four_point", None),
        "horizontal_push": ("incline_push_up", "push_up_incline"),
        "horizontal_pull": ("dowel_bent_over_row", None),
        "vertical_push": ("light_overhead_press", None),
        "lunge": (None, "reverse_lunge"),
    }
    requested = request.args.get("pattern")
    if requested and requested not in patterns:
        return jsonify({"error": "Neznan gibalni vzorec."}), 400

    selected = {requested: patterns[requested]} if requested else patterns
    demonstrations = {}
    for pattern, (method_id, exercise_id) in selected.items():
        records = _learning_task_videos(pattern, method_id, exercise_id)
        demonstrations[pattern] = [
            {
                key: record.get(key)
                for key in (
                    "video_id", "provider", "channel_name", "title", "source_url",
                    "embed_url", "movement_pattern", "exercise_id",
                    "learning_method_id", "content_scope", "language",
                    "duration_seconds",
                )
                if record.get(key) is not None
            }
            for record in records
        ]
    return jsonify({
        "demonstrations": demonstrations,
        "source": "approved_video_registry",
    }), 200


@coach_bp.route("/coach/program", methods=["POST", "OPTIONS"])
def coach_program():
    """Return a deterministic programme generated only from the curated catalogue."""
    if request.method == "OPTIONS":
        return ("", 204)
    expected_token = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied_token = request.headers.get("X-Pilot-Token", "").strip()
    if not expected_token:
        return jsonify({"error": "Testni dostop še ni nastavljen na strežniku."}), 503
    if not supplied_token or not hmac.compare_digest(supplied_token, expected_token):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Pričakovan je JSON objekt s profilom vadečega."}), 400
    test_mode = payload.get("test_mode") is True
    if test_mode and os.getenv("ATENA_TEST_MODE_ENABLED", "").strip().lower() != "true":
        return jsonify({
            "error": "Testni način je dovoljen samo v izrecno omogočenem ATENA Preview okolju."
        }), 403
    profile = payload.get("profile", payload)
    feedback = payload.get("feedback")
    camera_observations = None
    camera_protocol = None
    if "camera_observations" in payload or "camera_protocol" in payload:
        try:
            camera_observations, camera_protocol = validate_camera_observations(
                payload.get("camera_observations"), payload.get("camera_protocol")
            )
        except CameraObservationError as exc:
            return jsonify({"error": str(exc)}), 400
    if payload.get("movement_assessment") is not None:
        return jsonify({
            "blocked": True,
            "assessment_required": True,
            "message": "Stara delna samoocena ne zadošča za individualni program. Pred pripravo izpolni vseh šest osnovnih gibalnih vzorcev.",
        }), 409
    if payload.get("movement_assessment_consent") is not True:
        return jsonify({
            "blocked": True,
            "consent_required": True,
            "message": "Pred uporabo odgovorov o gibanju za pripravo programa moraš izrecno potrditi ločeno soglasje.",
        }), 403
    learning_progress = payload.get("learning_progress")
    if not isinstance(learning_progress, dict):
        return jsonify({
            "blocked": True,
            "learning_required": True,
            "missing_patterns": sorted(LEARNING_CONTROL_CRITERIA),
            "message": "Pred individualnim programom zaključi učenje ali začasno izloči vsak vzorec z razlogom.",
        }), 409
    # A full individual programme is gated on completion of all six foundational
    # learning patterns and every internal control criterion. Partial progress and
    # temporary exclusions remain resumable, but neither can unlock programme generation.
    learning_patterns, incomplete_learning = _validate_learning_progress_patterns(
        learning_progress.get("patterns"), allow_partial=False
    )
    if incomplete_learning or learning_patterns is None:
        return jsonify({
            "blocked": True,
            "learning_required": True,
            "missing_patterns": sorted(set(incomplete_learning)),
            "message": "Complete all six guided movement patterns and every control checkpoint before creating an individual programme.",
        }), 409
    not_completed_patterns = sorted(
        pattern for pattern, item in learning_patterns.items()
        if item.get("status") != "completed"
    )
    if not_completed_patterns:
        return jsonify({
            "blocked": True,
            "learning_required": True,
            "missing_patterns": not_completed_patterns,
            "message": "Complete all six guided movement patterns and every control checkpoint before creating an individual programme. Temporary exclusions do not unlock programme generation.",
        }), 409
    learning_progress = {**learning_progress, "patterns": learning_patterns}
    expected_patterns = set(LEARNING_CONTROL_CRITERIA)
    movement_decisions = payload.get("movement_decisions")
    if not isinstance(movement_decisions, dict) or set(movement_decisions) != expected_patterns:
        supplied_patterns = set(movement_decisions) if isinstance(movement_decisions, dict) else set()
        missing_patterns = sorted(expected_patterns - supplied_patterns)
        unknown_patterns = sorted(supplied_patterns - expected_patterns)
        return jsonify({
            "blocked": True,
            "assessment_required": True,
            "missing_patterns": missing_patterns,
            "unknown_patterns": unknown_patterns,
            "message": "Odločitve morajo ustrezati izbranim vzorcem v učnem napredku. Neizbrani vzorci ostanejo neocenjeni in niso vključeni v program.",
        }), 409
    # The stateless onboarding endpoint must never accept client-asserted readiness.
    # READY is derived server-side by the authenticated profile route only after
    # two comparable, quality-controlled training exposures for that pattern.
    client_ready_patterns = sorted(
        pattern for pattern, record in movement_decisions.items()
        if isinstance(record, dict) and record.get("decision") == "READY"
    )
    if client_ready_patterns:
        return jsonify({
            "blocked": True,
            "assessment_required": True,
            "missing_patterns": client_ready_patterns,
            "invalid_report_patterns": client_ready_patterns,
            "message": "Stanje READY določi ATENA samo na podlagi zgodovine dveh primerljivih, kakovostnih treningov. Začetni stateless zahtevek ga ne more potrditi.",
        }), 409
    valid_report_statuses = {"selected_for_learning", "comfortable", "needs_support", "uncertain", "symptoms_reported", "not_assessed"}
    invalid_report_patterns = []
    for pattern, record in movement_decisions.items():
        report = record.get("user_report") if isinstance(record, dict) else None
        report_status = report.get("status") if isinstance(report, dict) else None
        decision = record.get("decision") if isinstance(record, dict) else None
        expected_phase = "movement_learning" if decision in {"LEARN", "REGRESS"} else "excluded"
        supplied_phase = record.get("training_phase") if isinstance(record, dict) else None
        if report_status not in valid_report_statuses:
            invalid_report_patterns.append(pattern)
        elif supplied_phase is not None and supplied_phase != expected_phase:
            invalid_report_patterns.append(pattern)
        elif report_status in {"uncertain", "not_assessed"} and decision != "UNASSESSABLE":
            invalid_report_patterns.append(pattern)
        elif report_status == "symptoms_reported":
            try:
                allowed_regressions = SYMPTOM_REGRESSION_VARIANTS.get(pattern, ())
                validate_symptom_regression_report(
                    report, decision, record.get("selected_exercise_id"), allowed_regressions
                )
            except MovementCoachingError:
                invalid_report_patterns.append(pattern)
        elif report_status == "selected_for_learning" and (
            decision not in {"LEARN", "UNASSESSABLE"}
            or record.get("selected_exercise_id") is not None
        ):
            invalid_report_patterns.append(pattern)
        elif report_status in {"comfortable", "needs_support"} and decision == "READY":
            invalid_report_patterns.append(pattern)
    if invalid_report_patterns:
        return jsonify({
            "error": "Vsak vzorec mora imeti veljavno izbiro ali poročilo o simptomih, odločitev pa mora biti skladna z njim.",
            "invalid_report_patterns": sorted(invalid_report_patterns),
        }), 400

    unresolved_patterns = sorted(
        pattern for pattern, record in movement_decisions.items()
        if isinstance(record, dict) and record.get("decision") == "UNASSESSABLE"
    )
    if unresolved_patterns:
        return jsonify({
            "blocked": True,
            "assessment_required": True,
            "missing_patterns": unresolved_patterns,
            "message": "Za vsak od šestih vzorcev mora biti pred sestavo celotnega programa na voljo varna učna ali regresijska odločitev. Neocenjene vzorce je treba najprej razjasniti.",
        }), 409
    # A completed checklist is user-confirmed learning, never proof of technique mastery.
    for record in movement_decisions.values():
        report = record.get("user_report") if isinstance(record, dict) else None
        if isinstance(report, dict) and report.get("status") == "selected_for_learning":
            report["status"] = "learning_completed_by_user"
    inconsistent_learning = []
    for pattern, learning_item in learning_patterns.items():
        record = movement_decisions.get(pattern, {})
        if learning_item["status"] == "excluded":
            pain_regression = (
                learning_item.get("exclusion_reason") == "pain"
                and record.get("decision") == "REGRESS"
                and record.get("user_report", {}).get("status") == "symptoms_reported"
            )
            if record.get("decision") != "UNASSESSABLE" and not pain_regression:
                inconsistent_learning.append(pattern)
        elif record.get("decision") not in {"LEARN", "REGRESS"}:
            inconsistent_learning.append(pattern)
    if inconsistent_learning:
        return jsonify({
            "error": "Odločitev za vsak vzorec mora ustrezati učnemu statusu.",
            "invalid_report_patterns": inconsistent_learning,
        }), 400
    assessable_patterns = [
        pattern for pattern, record in movement_decisions.items()
        if isinstance(record, dict) and record.get("decision") in {"LEARN", "REGRESS"}
    ]
    if not assessable_patterns:
        return jsonify({
            "blocked": True,
            "assessment_required": True,
            "message": "Pred individualnim programom zaključi učenje ali začasno izloči vsak vzorec z razlogom.",
        }), 409
    coordination_record = (camera_observations or {}).get("coordination", {})
    coordination_values = coordination_record.get("observations", {}) if isinstance(coordination_record, dict) else {}
    camera_coordination_observed = bool(
        isinstance(coordination_record, dict)
        and coordination_record.get("status") == "observed"
        and coordination_record.get("quality") == "adequate"
        and coordination_record.get("valid_frames", 0) >= 6
        and coordination_values.get("cross_body_alternation_observed") is True
        and coordination_values.get("left_to_right_contact_frames", 0) >= 1
        and coordination_values.get("right_to_left_contact_frames", 0) >= 1
        and coordination_values.get("alternating_transitions_proxy", 0) >= 2
    )
    try:
        requested_language = payload.get("language") or (
            profile.get("language") if isinstance(profile, dict) else None
        )
        language = normalize_language(requested_language) if requested_language is not None else None
        if requested_language is not None and language is None:
            return jsonify({"error": "Jezik programa mora biti angleščina (en) ali slovenščina (sl)."}), 400
        generation_args = {
            "feedback": feedback,
            "movement_decisions": movement_decisions,
            "camera_coordination_observed": camera_coordination_observed,
        }
        if language is not None:
            generation_args["language"] = language
        result = generate_program(profile, **generation_args)
    except ProgramSafetyBlock as exc:
        return jsonify({"blocked": True, "message": str(exc)}), 409
    except ProgramValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except (OSError, ValueError):
        logger.exception("ATENA catalogue/program generation failed")
        return jsonify({"error": "Programa trenutno ni mogoče sestaviti iz kataloga."}), 500
    response = {
        "program": result,
        "source": "curated_exercise_catalogue",
        "pilot": True,
        "movement_training_phases": {
            pattern: record.get("training_phase")
            for pattern, record in movement_decisions.items()
        },
    }
    if test_mode:
        response["test_mode"] = True
        response["test_mode_notice"] = "Synthetic movement-learning data was used for Preview programme testing only; it is not a real movement assessment and is not stored."
    if result.get("movement_adaptation") is not None:
        response["movement_adaptation"] = result["movement_adaptation"]
    # The six guided-learning checklists are used for this programme only.
    # They do not certify technique mastery and are not stored by this endpoint.
    response["guided_learning_applied"] = True
    response["guided_learning_stored"] = False
    response["movement_assessment_applied"] = False
    response["movement_decisions_stored"] = False
    if camera_observations is not None:
        # Only a clear, adequate positive coordination proxy can add one
        # low-demand warm-up drill. Camera never determines readiness, deficits,
        # symptoms, loading or main exercise selection; observations are not stored.
        response["camera_observations"] = camera_observations
        response["camera_protocol"] = camera_protocol
        response["camera_observations_stored"] = False
        response["camera_coordination_add_on_applied"] = bool(
            result.get("camera_coordination_add_on_applied")
        )
        response["camera_observations_used_for_programme_decisions"] = response["camera_coordination_add_on_applied"]
        response["camera_observations_used_for_readiness_or_main_exercise_selection"] = False
    return jsonify(response), 200


@coach_bp.route("/coach/movement-assessment", methods=["POST", "OPTIONS"])
def coach_movement_assessment():
    """Retired standalone movement self-assessment; guided learning is the only intake."""
    if request.method == "OPTIONS":
        return ("", 204)
    return jsonify({
        "error": "Ločena samoocena gibanja ni več del ATENE. Uporabi šest vodenih učnih nalog.",
        "guided_learning_required": True,
    }), 410


@coach_bp.route("/coach/status", methods=["GET", "OPTIONS"])
def coach_status():
    """Read-only pilot readiness; exposes no credentials or user data."""
    if request.method == "OPTIONS":
        return ("", 204)
    expected = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied = request.headers.get("X-Pilot-Token", "").strip()
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    try:
        catalogue_count = len(load_catalogue())
    except (OSError, ValueError):
        catalogue_count = 0
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    return jsonify({
        "chat_available": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "program_available": catalogue_count > 0,
        "catalogue_count": catalogue_count,
        "chat_provider": "google_gemini" if os.getenv("GEMINI_API_KEY", "").strip() else None,
        "model": model if os.getenv("GEMINI_API_KEY", "").strip() else None,
    }), 200


@coach_bp.route("/coach/storage/check", methods=["GET", "OPTIONS"])
def coach_storage_check():
    """Pilot-token-protected, read-only DB connectivity check; creates no tables or user data."""
    if request.method == "OPTIONS":
        return ("", 204)
    expected = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied = request.headers.get("X-Pilot-Token", "").strip()
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    try:
        store_check_database_connection()
        return jsonify({"database": "reachable", "user_data_storage": "still_disabled"}), 200
    except StorageUnavailable as exc:
        logger.warning("ATENA database connectivity check failed: %s", type(exc).__name__)
        return jsonify({"database": "unavailable", "reason": exc.reason, "user_data_storage": "still_disabled"}), 503


@coach_bp.route("/coach/storage/status", methods=["GET", "OPTIONS"])
def coach_storage_status():
    """Return coarse operator-controlled storage readiness; never expose credentials."""
    if request.method == "OPTIONS":
        return ("", 204)
    expected = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied = request.headers.get("X-Pilot-Token", "").strip()
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    enabled = (
        os.getenv("ATENA_DATA_STORAGE_ENABLED", "").strip().lower() == "true"
        and os.getenv("ATENA_PRIVACY_NOTICE_APPROVED", "").strip().lower() == "true"
    )
    try:
        store_check_database_connection()
        return jsonify({
            "database": "reachable",
            "storage_enabled": enabled,
            "privacy_notice_version": os.getenv("ATENA_PRIVACY_NOTICE_VERSION", "pilot-draft-1").strip(),
        }), 200
    except StorageUnavailable as exc:
        return jsonify({
            "database": "unavailable",
            "storage_enabled": False,
            "reason": exc.reason,
        }), 503


@coach_bp.route("/coach/goals", methods=["GET", "OPTIONS"])
def coach_goal_options():
    """Expose the three canonical goals used by the public onboarding flow."""
    if request.method == "OPTIONS":
        return ("", 204)
    return jsonify({"goals": public_goal_options()}), 200


# Longitudinal profile storage is opt-in and disabled by default. Hosted use
# requires a persistent PostgreSQL database and an operator-approved notice.
PROFILE_FIELDS = {"goal", "experience", "equipment", "sessions_per_week", "session_minutes", "available_days", "pistol_squat_capable"}
PROFILE_GOALS = {"strength", "hypertrophy", "strength_hypertrophy", "fat_loss", "general_fitness", "functional", "power", "endurance", "mobility"}
PROFILE_EXPERIENCE = {"beginner", "intermediate", "advanced"}
PROFILE_DAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
VALID_EQUIPMENT = {
    item
    for exercise in load_catalogue()
    for item in (
        exercise["equipment"]
        + exercise["equipment_any"]
        + exercise.get("required_setup", [])
        + [
            requirement
            for requirements in exercise.get("equipment_any_requirements", {}).values()
            for requirement in requirements
        ]
    )
}


def _storage_error(exc):
    # Log only the allow-listed internal reason category; never expose it or
    # database connection details to the client.
    reason = getattr(exc, "reason", "storage_unavailable")
    logger.warning("ATENA profile storage unavailable: %s (%s)", type(exc).__name__, reason)
    return jsonify({"error": "Shranjevanje profila trenutno ni aktivirano."}), 503


def _validate_profile(value):
    if not isinstance(value, dict) or set(value) - PROFILE_FIELDS:
        raise ValueError("Profil vsebuje neveljavna ali nepodprta polja.")
    goal = value.get("goal")
    experience = value.get("experience")
    equipment = value.get("equipment")
    sessions = value.get("sessions_per_week")
    minutes = value.get("session_minutes")
    if goal not in PROFILE_GOALS:
        raise ValueError("Cilj vadbe ni veljaven.")
    if experience not in PROFILE_EXPERIENCE:
        raise ValueError("Raven izkušenj ni veljavna.")
    if not isinstance(equipment, list) or len(equipment) > 40 or any(
        not isinstance(item, str) or not item.strip() or len(item) > 40 for item in equipment
    ) or len(set(equipment)) != len(equipment) or not set(equipment).issubset(VALID_EQUIPMENT):
        raise ValueError("Seznam opreme vsebuje podvojeno ali nepodprto opremo.")
    if not isinstance(sessions, int) or isinstance(sessions, bool) or not 2 <= sessions <= 4:
        raise ValueError("Za zdaj so podprti 2, 3 ali 4 treningi na teden.")
    if not isinstance(minutes, int) or isinstance(minutes, bool) or not 25 <= minutes <= 120:
        raise ValueError("Trajanje treninga mora biti med 25 in 120 minutami.")
    days = value.get("available_days", [])
    if not isinstance(days, list) or len(days) > 7 or any(day not in PROFILE_DAYS for day in days):
        raise ValueError("Razpoložljivi dnevi niso veljavni.")
    pistol_squat_capable = value.get("pistol_squat_capable", False)
    if not isinstance(pistol_squat_capable, bool):
        raise ValueError("pistol_squat_capable mora biti true ali false.")
    return {
        "goal": goal, "experience": experience, "equipment": equipment,
        "sessions_per_week": sessions, "session_minutes": minutes,
        "available_days": days, "pistol_squat_capable": pistol_squat_capable,
    }


def _profile_token():
    return request.headers.get("X-Profile-Token", "").strip()


def _profile_auth_error():
    return jsonify({"error": "Profil ne obstaja ali dostopni ključ ni pravilen."}), 404


@coach_bp.route("/coach/profile", methods=["POST", "OPTIONS"])
def create_coach_profile():
    if request.method == "OPTIONS":
        return ("", 204)
    expected = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied = request.headers.get("X-Pilot-Token", "").strip()
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Pričakovan je JSON objekt."}), 400
    if payload.get("privacy_notice_acknowledged") is not True:
        return jsonify({"error": "Pred shranjevanjem je treba potrditi seznanitev z obvestilom o zasebnosti."}), 400
    notice_version = os.getenv("ATENA_PRIVACY_NOTICE_VERSION", "pilot-draft-1").strip()
    if payload.get("privacy_notice_version") != notice_version:
        return jsonify({"error": "Različica obvestila o zasebnosti ni veljavna."}), 400
    health_consent = payload.get("health_data_consent", False)
    if not isinstance(health_consent, bool):
        return jsonify({"error": "Privolitev za zdravstvene podatke mora biti true ali false."}), 400
    try:
        profile = _validate_profile(payload.get("profile"))
        profile_id = str(uuid.uuid4())
        access_token = secrets.token_urlsafe(32)
        saved = store_create_profile(profile_id, access_token, profile, health_consent, notice_version)
        # The access token is returned once. Only its SHA-256 hash is stored.
        return jsonify({"profile": saved, "profile_access_token": access_token,
                        "token_notice": "Ključ shrani varno; pozneje ga ni mogoče ponovno prikazati."}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except StorageUnavailable as exc:
        return _storage_error(exc)


@coach_bp.route("/coach/profile/<profile_id>", methods=["GET", "PUT", "DELETE", "OPTIONS"])
def manage_coach_profile(profile_id):
    if request.method == "OPTIONS":
        return ("", 204)
    token = _profile_token()
    if request.method == "GET":
        try:
            return jsonify({"profile": store_get_profile(profile_id, token)}), 200
        except ProfileNotFound:
            return _profile_auth_error()
        except StorageUnavailable as exc:
            return _storage_error(exc)
    if request.method == "PUT":
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Pričakovan je JSON objekt."}), 400
        try:
            profile = _validate_profile(payload.get("profile"))
            updated = store_update_profile(profile_id, token, profile)
            return jsonify({"profile": updated}), 200
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except ProfileNotFound:
            return _profile_auth_error()
        except StorageUnavailable as exc:
            return _storage_error(exc)
    try:
        store_delete_profile(profile_id, token)
        return jsonify({"deleted": True}), 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)


def _normalize_conditioning_block(item):
    """Validate a separately logged conditioning block; never mix it with resistance sets."""
    allowed = {
        "modality", "protocol_id", "work_seconds", "duration_seconds",
        "intervals_completed", "rpe", "distance_m", "average_heart_rate",
    }
    if not isinstance(item, dict) or set(item) - allowed:
        return None, "Kondicijski zapis vsebuje neveljavna polja."
    modality = item.get("modality")
    if modality not in {"aerobic_base", "threshold_intervals", "vo2max_intervals", "metcon"}:
        return None, "Vrsta kondicijske vadbe ni veljavna."
    protocol_id = item.get("protocol_id")
    if not isinstance(protocol_id, str) or not protocol_id.strip() or len(protocol_id) > 80:
        return None, "Oznaka kondicijskega protokola ni veljavna."
    work = item.get("work_seconds")
    duration = item.get("duration_seconds")
    intervals = item.get("intervals_completed", 1)
    rpe = item.get("rpe")
    if not isinstance(work, int) or isinstance(work, bool) or not 1 <= work <= 14400:
        return None, "Skupni čas dela mora biti med 1 in 14400 sekundami."
    if not isinstance(duration, int) or isinstance(duration, bool) or not work <= duration <= 21600:
        return None, "Skupno trajanje mora biti najmanj toliko kot čas dela in največ 6 ur."
    if not isinstance(intervals, int) or isinstance(intervals, bool) or not 1 <= intervals <= 100:
        return None, "Število zaključenih intervalov ni veljavno."
    if not isinstance(rpe, (int, float)) or isinstance(rpe, bool) or not 1 <= rpe <= 10:
        return None, "Ocena napora (RPE) mora biti med 1 in 10."
    result = {
        "modality": modality,
        "protocol_id": protocol_id.strip(),
        "work_seconds": work,
        "duration_seconds": duration,
        "intervals_completed": intervals,
        "rpe": float(rpe),
    }
    distance = item.get("distance_m")
    if distance is not None:
        if not isinstance(distance, (int, float)) or isinstance(distance, bool) or not 1 <= distance <= 100000:
            return None, "Razdalja ni veljavna."
        result["distance_m"] = float(distance)
    heart_rate = item.get("average_heart_rate")
    if heart_rate is not None:
        if not isinstance(heart_rate, int) or isinstance(heart_rate, bool) or not 30 <= heart_rate <= 240:
            return None, "Povprečni srčni utrip ni veljaven."
        result["average_heart_rate"] = heart_rate
    return result, None


def _normalize_logged_exercise(item):
    """Validate actual exercise performance, supporting both legacy summaries and set-by-set logs."""
    allowed = {
        "exercise_id", "sets_completed", "reps_completed",
        "work_seconds_completed", "load_kg", "rir", "set_results",
        "planned_sets", "target_reps_min", "target_reps_max", "target_rir",
        "target_work_seconds", "execution_quality", "tempo_control", "tempo_target", "range_control",
    }
    if not isinstance(item, dict) or set(item) - allowed:
        return None, "Zapis vaje vsebuje neveljavna polja."
    exercise_id = item.get("exercise_id")
    catalogue_exercise = get_exercise(exercise_id) if isinstance(exercise_id, str) else None
    if catalogue_exercise is None:
        return None, "Vaja ni v preverjenem katalogu ATENA."

    planned_sets = item.get("planned_sets")
    if planned_sets is not None and (
        not isinstance(planned_sets, int) or isinstance(planned_sets, bool) or not 1 <= planned_sets <= 20
    ):
        return None, "Načrtovano število serij ni veljavno."
    target_min = item.get("target_reps_min")
    target_max = item.get("target_reps_max")
    if (target_min is None) != (target_max is None):
        return None, "Ciljno območje ponovitev mora vsebovati spodnjo in zgornjo mejo."
    if target_min is not None and (
        not isinstance(target_min, int) or isinstance(target_min, bool)
        or not isinstance(target_max, int) or isinstance(target_max, bool)
        or not 1 <= target_min <= target_max <= 100
    ):
        return None, "Ciljno območje ponovitev ni veljavno."
    target_rir = item.get("target_rir")
    if target_rir is not None and (
        not isinstance(target_rir, int) or isinstance(target_rir, bool) or not 1 <= target_rir <= 10
    ):
        return None, "Ciljni RIR mora biti med 1 in 10."
    target_work = item.get("target_work_seconds")
    if target_work is not None and (
        not isinstance(target_work, int) or isinstance(target_work, bool) or not 1 <= target_work <= 3600
    ):
        return None, "Ciljno trajanje dela ni veljavno."
    if target_work is not None and target_min is not None:
        return None, "Vaja ne more hkrati uporabljati cilja ponovitev in časa."
    execution_quality = item.get("execution_quality", "unknown")
    if not isinstance(execution_quality, str) or execution_quality not in {"unknown", "controlled", "needs_attention"}:
        return None, "Ocena kakovosti izvedbe ni veljavna."
    range_control = item.get("range_control", "unknown")
    if not isinstance(range_control, str) or range_control not in {
        "unknown", "maintained", "reduced", "compensated", "not_applicable"
    }:
        return None, "Ocena nadzora amplitude ni veljavna."
    if range_control == "not_applicable" and catalogue_exercise.get("pattern") not in {"conditioning", "carry"}:
        return None, "Amplituda ni relevantna samo za časovne oziroma nošene naloge.";
    tempo_control = item.get("tempo_control", "unknown")
    if not isinstance(tempo_control, str) or tempo_control not in {
        "unknown", "followed", "inconsistent", "not_followed", "not_applicable"
    }:
        return None, "Ocena nadzora tempa ni veljavna."
    tempo_target = item.get("tempo_target")
    if tempo_target is not None and (
        not isinstance(tempo_target, str) or
        not re.fullmatch(r"\d{1,2}[–-]\d{1,2}[–-](?:\d{1,2}|[Xx])[–-]\d{1,2}", tempo_target)
    ):
        return None, "Predpisani tempo ni veljaven."
    if tempo_control == "not_applicable" and tempo_target is not None:
        return None, "Tempo ne more biti označen kot neuporaben, če je predpisan."
    if tempo_control in {"followed", "inconsistent", "not_followed"} and tempo_target is None:
        return None, "Ocena tempa potrebuje pripadajoči predpisani tempo."

    set_results = item.get("set_results")
    if set_results is not None:
        if not isinstance(set_results, list) or not 1 <= len(set_results) <= 20:
            return None, "Zapis mora vsebovati od 1 do 20 dejansko izvedenih serij."
        normalized_sets = []
        set_kinds = set()
        for set_item in set_results:
            if not isinstance(set_item, dict) or set(set_item) - {"reps", "work_seconds", "load_kg", "rir"}:
                return None, "Posamezna serija vsebuje neveljavna polja."
            reps = set_item.get("reps")
            work_seconds = set_item.get("work_seconds")
            if (reps is None) == (work_seconds is None):
                return None, "Za vsako serijo navedi ponovitve ali trajanje, ne obojega."
            if reps is not None:
                if not isinstance(reps, int) or isinstance(reps, bool) or not 1 <= reps <= 100:
                    return None, "Število ponovitev v seriji ni veljavno."
                set_kinds.add("reps")
            if work_seconds is not None:
                if not isinstance(work_seconds, int) or isinstance(work_seconds, bool) or not 1 <= work_seconds <= 3600:
                    return None, "Trajanje delovne serije ni veljavno."
                set_kinds.add("time")
            normalized_set = {}
            if reps is not None:
                normalized_set["reps"] = reps
            if work_seconds is not None:
                normalized_set["work_seconds"] = work_seconds
            load = set_item.get("load_kg")
            if load is not None:
                if not isinstance(load, (int, float)) or isinstance(load, bool) or not 0 <= load <= 1000:
                    return None, "Obremenitev v seriji ni veljavna."
                normalized_set["load_kg"] = float(load)
            rir = set_item.get("rir")
            if rir is not None:
                if not isinstance(rir, int) or isinstance(rir, bool) or not 0 <= rir <= 10:
                    return None, "RIR v seriji mora biti med 0 in 10."
                normalized_set["rir"] = rir
            normalized_sets.append(normalized_set)
        if len(set_kinds) != 1:
            return None, "Vse serije iste vaje morajo beležiti enako vrsto izvedbe."
        if item.get("sets_completed") is not None and item.get("sets_completed") != len(normalized_sets):
            return None, "Število serij se ne ujema s podrobno beleženimi serijami."

        entry = {
            "exercise_id": exercise_id,
            "sets_completed": len(normalized_sets),
            "set_results": normalized_sets,
            "execution_quality": execution_quality,
            "tempo_control": tempo_control,
            "range_control": range_control,
        }
        if tempo_target is not None:
            entry["tempo_target"] = tempo_target
        if planned_sets is not None:
            entry["planned_sets"] = planned_sets
        if target_min is not None:
            entry["target_reps_min"] = target_min
            entry["target_reps_max"] = target_max
        if target_rir is not None:
            entry["target_rir"] = target_rir
        if target_work is not None:
            entry["target_work_seconds"] = target_work
        if "reps" in set_kinds:
            entry["reps_completed"] = round(
                sum(row["reps"] for row in normalized_sets) / len(normalized_sets)
            )
        else:
            entry["work_seconds_completed"] = round(
                sum(row["work_seconds"] for row in normalized_sets) / len(normalized_sets)
            )
        loads = [row["load_kg"] for row in normalized_sets if "load_kg" in row]
        if loads:
            entry["load_kg"] = round(sum(loads) / len(loads), 2)
        rir_values = [row["rir"] for row in normalized_sets if "rir" in row]
        if rir_values:
            # Minimum RIR represents the hardest completed set and is conservative for progression.
            entry["rir"] = min(rir_values)
        return entry, None

    sets = item.get("sets_completed")
    reps = item.get("reps_completed")
    work_seconds = item.get("work_seconds_completed")
    if not isinstance(sets, int) or isinstance(sets, bool) or not 1 <= sets <= 20:
        return None, "Število izvedenih serij ni veljavno."
    if reps is not None and (not isinstance(reps, int) or isinstance(reps, bool) or not 1 <= reps <= 100):
        return None, "Število ponovitev ni veljavno."
    if work_seconds is not None and (not isinstance(work_seconds, int) or isinstance(work_seconds, bool) or not 1 <= work_seconds <= 3600):
        return None, "Trajanje delovne serije ni veljavno."
    if reps is None and work_seconds is None:
        return None, "Za vajo je treba navesti ponovitve ali trajanje delovne serije."
    entry = {"exercise_id": exercise_id, "sets_completed": sets, "execution_quality": execution_quality,
             "tempo_control": tempo_control, "range_control": range_control}
    if tempo_target is not None:
        entry["tempo_target"] = tempo_target
    if planned_sets is not None:
        entry["planned_sets"] = planned_sets
    if target_min is not None:
        entry["target_reps_min"] = target_min
        entry["target_reps_max"] = target_max
    if target_rir is not None:
        entry["target_rir"] = target_rir
    if target_work is not None:
        entry["target_work_seconds"] = target_work
    if reps is not None:
        entry["reps_completed"] = reps
    if work_seconds is not None:
        entry["work_seconds_completed"] = work_seconds
    load = item.get("load_kg")
    if load is not None:
        if not isinstance(load, (int, float)) or isinstance(load, bool) or not 0 <= load <= 1000:
            return None, "Obremenitev ni veljavna."
        entry["load_kg"] = float(load)
    rir = item.get("rir")
    if rir is not None:
        if not isinstance(rir, int) or isinstance(rir, bool) or not 0 <= rir <= 10:
            return None, "RIR mora biti med 0 in 10."
        entry["rir"] = rir
    return entry, None


@coach_bp.route("/coach/profile/<profile_id>/sessions", methods=["GET", "POST", "OPTIONS"])
def coach_training_sessions(profile_id):
    if request.method == "OPTIONS":
        return ("", 204)
    token = _profile_token()
    if request.method == "GET":
        try:
            return jsonify({"sessions": store_list_sessions(profile_id, token, limit=50)}), 200
        except ProfileNotFound:
            return _profile_auth_error()
        except StorageUnavailable as exc:
            return _storage_error(exc)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Pričakovan je JSON objekt."}), 400
    allowed = {"session_date", "duration_minutes", "difficulty", "completed", "exercises", "conditioning", "discomfort_reported", "discomfort_details", "recovery", "completion_reason", "adaptation_response", "difficulty_scope", "affected_exercise_id", "program_version_id"}
    if set(payload) - allowed:
        return jsonify({"error": "Vadbeni zapis vsebuje nepodprta polja; prosto besedilo ni dovoljeno."}), 400
    session_date = payload.get("session_date")
    try:
        date.fromisoformat(session_date)
    except (TypeError, ValueError):
        return jsonify({"error": "Datum mora biti v obliki YYYY-MM-DD."}), 400
    duration = payload.get("duration_minutes")
    if not isinstance(duration, int) or isinstance(duration, bool) or not 1 <= duration <= 240:
        return jsonify({"error": "Trajanje mora biti med 1 in 240 minutami."}), 400
    difficulty = payload.get("difficulty")
    if difficulty not in {"easy", "moderate", "hard"}:
        return jsonify({"error": "Težavnost mora biti easy, moderate ali hard."}), 400
    recovery = payload.get("recovery", "normal")
    if recovery not in {"good", "normal", "poor"}:
        return jsonify({"error": "Regeneracija mora biti good, normal ali poor."}), 400
    if not isinstance(payload.get("completed"), bool):
        return jsonify({"error": "Polje completed mora biti true ali false."}), 400
    completion_reason = payload.get("completion_reason")
    valid_completion_reasons = {
        "time_constraint", "high_difficulty", "poor_recovery",
        "external_interruption", "other", "unknown",
    }
    if completion_reason is not None and completion_reason not in valid_completion_reasons:
        return jsonify({"error": "Razlog nedokončanega treninga ni veljaven."}), 400
    if payload.get("completed") is False and completion_reason is None:
        completion_reason = "unknown"
    difficulty_scope = payload.get("difficulty_scope", "unknown")
    affected_exercise_id = payload.get("affected_exercise_id")
    if difficulty_scope not in {"unknown", "session", "exercise"}:
        return jsonify({"error": "Obseg zahtevnosti mora biti unknown, session ali exercise."}), 400
    if difficulty_scope == "exercise":
        if not isinstance(affected_exercise_id, str) or get_exercise(affected_exercise_id) is None:
            return jsonify({"error": "Pri zahtevnosti posamezne vaje izberi veljavno vajo iz kataloga."}), 400
    elif affected_exercise_id is not None:
        return jsonify({"error": "Prizadeta vaja je dovoljena samo, če je obseg zahtevnosti exercise."}), 400
    program_version_id = payload.get("program_version_id")
    if program_version_id is not None and (not isinstance(program_version_id, str) or not program_version_id.strip() or len(program_version_id) > 128):
        return jsonify({"error": "Identifikator različice programa ni veljaven."}), 400
    adaptation_response = payload.get("adaptation_response")
    if adaptation_response is not None:
        if (
            not isinstance(adaptation_response, dict)
            or set(adaptation_response) != {"adaptation_id", "outcome", "program_version_id"}
            or not isinstance(adaptation_response.get("adaptation_id"), str)
            or not 8 <= len(adaptation_response["adaptation_id"]) <= 64
            or not isinstance(adaptation_response.get("program_version_id"), str)
            or not adaptation_response["program_version_id"].strip() or len(adaptation_response["program_version_id"]) > 128
            or adaptation_response.get("outcome") not in {"helped", "no_change", "worse", "not_tried"}
        ):
            return jsonify({"error": "Odziv na prejšnjo prilagoditev ni veljaven ali ni vezan na različico programa."}), 400
    exercises = payload.get("exercises")
    if not isinstance(exercises, list) or len(exercises) > 20:
        return jsonify({"error": "Vadbeni zapis lahko vsebuje največ 20 vaj."}), 400
    clean_exercises = []
    for item in exercises:
        entry, error = _normalize_logged_exercise(item)
        if error:
            return jsonify({"error": error}), 400
        clean_exercises.append(entry)

    discomfort = payload.get("discomfort_reported")
    if discomfort is not None and not isinstance(discomfort, bool):
        return jsonify({"error": "discomfort_reported mora biti true ali false."}), 400
    discomfort_details = payload.get("discomfort_details")
    if discomfort_details is not None:
        if (
            not isinstance(discomfort_details, dict)
            or set(discomfort_details) != {
                "exercise_id", "pain_during", "worsened", "tolerated",
                "acute_warning_signs", "modifications_applied",
            }
        ):
            return jsonify({"error": "Podrobnosti o nelagodju niso veljavne."}), 400
        detail_exercise_id = discomfort_details.get("exercise_id")
        pain_during = discomfort_details.get("pain_during")
        if (
            not isinstance(detail_exercise_id, str)
            or get_exercise(detail_exercise_id) is None
            or detail_exercise_id not in {
                item.get("exercise_id") for item in clean_exercises
                if isinstance(item, dict)
            }
        ):
            return jsonify({"error": "Nelagodje mora biti vezano na izvedeno vajo iz kataloga."}), 400
        if not isinstance(pain_during, int) or isinstance(pain_during, bool) or not 0 <= pain_during <= 10:
            return jsonify({"error": "Ocena nelagodja mora biti med 0 in 10."}), 400
        if not isinstance(discomfort_details.get("worsened"), bool) or not isinstance(discomfort_details.get("tolerated"), bool):
            return jsonify({"error": "Odziv na nelagodje mora vsebovati veljavni potrditvi."}), 400
        acute_signs = discomfort_details.get("acute_warning_signs")
        valid_acute_signs = set(ACUTE_WARNING_SIGNS)
        if not isinstance(acute_signs, list) or len(acute_signs) > len(valid_acute_signs) or any(x not in valid_acute_signs for x in acute_signs) or len(set(acute_signs)) != len(acute_signs):
            return jsonify({"error": "Opozorilni znaki niso veljavni."}), 400
        modifications = discomfort_details.get("modifications_applied")
        valid_modifications = {
            "reduced_load", "slow_tempo", "reduced_range", "range_within_tolerance", "support",
        }
        if not isinstance(modifications, list) or any(x not in valid_modifications for x in modifications) or len(set(modifications)) != len(modifications):
            return jsonify({"error": "Prilagoditve vaje niso veljavne."}), 400
        mild_tolerated = (
            pain_during <= 4
            and discomfort_details["worsened"] is False
            and discomfort_details["tolerated"] is True
            and not acute_signs
        )
        required_dose_changes = {"reduced_load", "slow_tempo"}
        range_confirmed = bool({"reduced_range", "range_within_tolerance"} & set(modifications))
        if mild_tolerated and (
            not required_dose_changes.issubset(set(modifications)) or not range_confirmed
        ):
            return jsonify({"error": "Pri blagem nelagodju morajo biti potrjeni manjša obremenitev, počasen tempo in trenutno toleriran obseg; zmanjšanje amplitude ni obvezno, če je polni obseg toleriran."}), 400
        if discomfort is not True:
            return jsonify({"error": "Podrobnosti nelagodja zahtevajo discomfort_reported=true."}), 400

    conditioning = payload.get("conditioning", [])
    if not isinstance(conditioning, list) or len(conditioning) > 8:
        return jsonify({"error": "Vadbeni zapis lahko vsebuje največ 8 kondicijskih blokov."}), 400
    clean_conditioning = []
    for item in conditioning:
        entry, error = _normalize_conditioning_block(item)
        if error:
            return jsonify({"error": error}), 400
        clean_conditioning.append(entry)

    session = {
        "duration_minutes": duration, "difficulty": difficulty,
        "recovery": recovery, "completed": payload["completed"], "exercises": clean_exercises,
        "conditioning": clean_conditioning,
    }
    if completion_reason is not None:
        session["completion_reason"] = completion_reason
    if difficulty_scope != "unknown":
        session["difficulty_scope"] = difficulty_scope
    if affected_exercise_id is not None:
        session["affected_exercise_id"] = affected_exercise_id
    if adaptation_response is not None:
        session["adaptation_response"] = adaptation_response
    try:
        profile = store_get_profile(profile_id, token)
        includes_health_data = discomfort is not None or any(
            block.get("average_heart_rate") is not None for block in clean_conditioning
        )
        if includes_health_data and not profile["health_data_consent"]:
            return jsonify({"error": "Za shranjevanje podatka o nelagodju ali srčnem utripu je potrebna ločena privolitev za zdravstvene podatke."}), 403
        if discomfort is not None:
            session["discomfort_reported"] = discomfort
        if discomfort_details is not None:
            session["discomfort_details"] = {
                "exercise_id": discomfort_details["exercise_id"],
                "pain_during": discomfort_details["pain_during"],
                "worsened": discomfort_details["worsened"],
                "tolerated": discomfort_details["tolerated"],
                "acute_warning_signs": list(discomfort_details["acute_warning_signs"]),
                "modifications_applied": list(discomfort_details["modifications_applied"]),
            }
        if adaptation_response is not None:
            target_version_id = adaptation_response["program_version_id"]
            target_version = store_get_program_version(profile_id, token, target_version_id)
            if not isinstance(target_version, dict):
                return jsonify({"error": "Ciljna različica programa ne obstaja ali ne pripada temu profilu.", "code": "adaptation_version_mismatch"}), 409
            prior_sessions = store_list_sessions(profile_id, token, limit=50)
            performed = program_version_id == target_version_id or any(x.get("program_version_id") == target_version_id for x in prior_sessions)
            if not performed:
                return jsonify({"error": "Povratne informacije lahko oddaš šele po vsaj eni zabeleženi izvedbi te različice programa.", "code": "adaptation_program_not_performed"}), 409
            decision = target_version.get("decision", {}).get("adaptive_decision", {})
            if not isinstance(decision, dict) or decision.get("adaptation_id") != adaptation_response["adaptation_id"] or not isinstance(decision.get("feedback_contract"), dict):
                return jsonify({"error": "Odziv se ne ujema z odločitvijo v shranjeni različici programa.", "code": "adaptation_version_mismatch"}), 409
            # A feedback contract is a one-time response to one exact decision.
            # Replaying it could otherwise make one user's single response look
            # like multiple independent confirmations in longitudinal logic.
            already_answered = any(
                isinstance(item.get("session"), dict)
                and isinstance(item["session"].get("adaptation_response"), dict)
                and item["session"]["adaptation_response"].get("program_version_id") == target_version_id
                and item["session"]["adaptation_response"].get("adaptation_id") == adaptation_response["adaptation_id"]
                for item in prior_sessions
            )
            if already_answered:
                return jsonify({
                    "error": "Na to prilagoditev si že odgovoril. ATENA bo upoštevala prvi zabeleženi odziv.",
                    "code": "adaptation_feedback_already_submitted",
                }), 409
        saved = store_add_session(profile_id, token, str(uuid.uuid4()), session_date, session, program_version_id=program_version_id)
        return jsonify({"session": saved}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc), "code": "invalid_program_version"}), 400
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)


@coach_bp.route("/coach/profile/<profile_id>/consent", methods=["POST", "OPTIONS"])
def update_coach_health_consent(profile_id):
    if request.method == "OPTIONS":
        return ("", 204)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"health_data_consent"}:
        return jsonify({"error": "Pošlji samo polje health_data_consent."}), 400
    consent = payload.get("health_data_consent")
    if not isinstance(consent, bool):
        return jsonify({"error": "Privolitev mora biti true ali false."}), 400
    try:
        profile = store_set_health_data_consent(profile_id, _profile_token(), consent)
        return jsonify({
            "profile": profile,
            "notice": (
                "Privolitev za zdravstvene podatke je umaknjena; shranjeni podatki o nelagodju so izbrisani."
                if not consent else "Privolitev za zdravstvene podatke je zabeležena."
            ),
        }), 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)



def _build_adaptive_decision(sessions, exercise_progressions=None,
                             longitudinal_progression=None,
                             conditioning_progression=None):
    """Combine the independent evidence streams into one narrow, explainable decision."""
    if exercise_progressions is None:
        exercise_progressions = recommend_exercise_progression(sessions)
    if longitudinal_progression is None:
        longitudinal_progression = summarize_longitudinal_progression(sessions)
    if conditioning_progression is None:
        conditioning_progression = summarize_conditioning_progress(sessions)
    latest = next((
        item for item in sessions
        if isinstance(item, dict) and isinstance(item.get("session"), dict)
    ), {})
    prior = latest.get("session", {}).get("adaptation_response")
    decision = decide_adaptation(
        sessions,
        exercise_progressions=exercise_progressions,
        longitudinal_progression=longitudinal_progression,
        conditioning_progression=conditioning_progression,
        prior_adaptation=prior,
    )
    if decision.get("decision") == "confirm_previous_change" and isinstance(prior, dict):
        # Keep the original ID while a recommendation remains untried. This
        # prevents ATENA from creating a new, endlessly repeatable proposal.
        decision["adaptation_id"] = prior.get("adaptation_id")
    else:
        latest_date = latest.get("session_date", "no-date")
        latest_session = latest.get("session", {})
        seed = "|".join([
            str(latest_date), str(latest_session.get("session_key", "")),
            str(decision.get("decision")), str(decision.get("scope")),
            ",".join(decision.get("reason_codes", [])),
        ])
        decision["adaptation_id"] = uuid.uuid5(uuid.NAMESPACE_URL, "atena:" + seed).hex[:24]
    feedback_decisions = {"restructure_session", "recovery_review", "reduce_session_dose_review", "reassess_previous_change", "confirm_previous_change", "review_declining_exercise", "review_conditioning_dose", "exercise_specific_progression_review", "review_session_dose", "review_affected_exercise", "technique_review", "pause_and_review"}
    if decision.get("decision") in feedback_decisions:
        decision["feedback_contract"] = {
            "field": "adaptation_response",
            "outcomes": ["helped", "no_change", "worse", "not_tried"],
            "instruction": "V naslednjem zapisu treninga pošlji adaptation_id in izbrani outcome.",
        }
    return decision

def _hold_successfully_confirmed_exercises(profile_id, token, sessions, recommendations):
    """Hold only exercises covered by the exact positively confirmed programme decision."""
    ordered = sorted([x for x in sessions if isinstance(x, dict) and isinstance(x.get("session"), dict)], key=lambda x: x.get("session_date", ""), reverse=True)
    if not ordered: return []
    response = ordered[0]["session"].get("adaptation_response")
    if not isinstance(response, dict) or response.get("outcome") != "helped": return []
    version_id, adaptation_id = response.get("program_version_id"), response.get("adaptation_id")
    if not isinstance(version_id, str) or not version_id or not isinstance(adaptation_id, str): return []
    version = store_get_program_version(profile_id, token, version_id)
    if not isinstance(version, dict): return []
    decision = (version.get("decision") or {}).get("adaptive_decision", {})
    if not isinstance(decision, dict) or decision.get("adaptation_id") != adaptation_id or not isinstance(decision.get("feedback_contract"), dict): return []
    eligible = decision.get("eligible_exercises", [])
    if not isinstance(eligible, list): return []
    held_ids = {x for x in eligible if isinstance(x, str) and x.strip()}
    affected_id = decision.get("affected_exercise_id")
    if isinstance(affected_id, str) and affected_id.strip(): held_ids.add(affected_id)
    progression_decisions = {"add_repetitions", "increase_load", "progress_variation", "increase_work_time"}
    for item in recommendations if isinstance(recommendations, list) else []:
        if isinstance(item, dict) and item.get("exercise_id") in held_ids and item.get("decision") in progression_decisions:
            item["decision"] = "hold"
            item["reason"] = "Uporabnik je potrdil, da je prejšnja prilagoditev te vaje pomagala. Ohranimo trenutni odmerek še eno primerljivo izvedbo in preverimo, ali se dober učinek ponovi."
    return sorted(held_ids)

@coach_bp.route("/coach/profile/<profile_id>/assessment", methods=["PUT", "OPTIONS"])
def save_coach_movement_assessment(profile_id):
    """Retired standalone movement self-assessment; use the six guided learning tasks."""
    if request.method == "OPTIONS":
        return ("", 204)
    return jsonify({
        "error": "Ločena samoocena gibanja ni več del ATENE. Uporabi šest vodenih učnih nalog.",
        "guided_learning_required": True,
    }), 410


@coach_bp.route("/coach/profile/<profile_id>/movement-assessment", methods=["PUT", "OPTIONS"])
def save_six_pattern_movement_assessment(profile_id):
    """Retired legacy self-assessment endpoint; guided learning is stored separately."""
    if request.method == "OPTIONS":
        return ("", 204)
    return jsonify({
        "error": "Samostojna samoocena je odstranjena. Napredek shrani prek šestih vodenih učnih nalog.",
        "guided_learning_required": True,
    }), 410


@coach_bp.route("/coach/profile/<profile_id>/learning-progress", methods=["GET", "PUT", "OPTIONS"])
def coach_profile_learning_progress(profile_id):
    """Read or save minimal guided-learning progress, separate from health data."""
    if request.method == "OPTIONS":
        return ("", 204)
    token = _profile_token()
    try:
        if request.method == "GET":
            saved = store_get_learning_progress(profile_id, token)
            return jsonify({
                "learning_progress": saved["learning_progress"] if saved else None,
                "updated_at": saved["updated_at"] if saved else None,
                "source": "guided_learning_progress",
            }), 200
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or set(payload) != {"patterns"}:
            return jsonify({"error": "Pošlji veljaven napredek učnih vzorcev."}), 400
        normalized_patterns, invalid_patterns = _validate_learning_progress_patterns(
            payload["patterns"], allow_in_progress=True, allow_partial=True
        )
        if invalid_patterns:
            return jsonify({
                "error": "Pri vsakem vzorcu zaključi učenje ali ga začasno izloči z razlogom.",
                "invalid_patterns": invalid_patterns,
            }), 400
        normalized = {}
        for pattern, item in normalized_patterns.items():
            if item["status"] == "excluded":
                normalized[pattern] = {
                    "status": "excluded",
                    "exclusion_reason": item["exclusion_reason"],
                    "learning_completed_by_user": False,
                    **({"criteria_acknowledged": dict(item["criteria"])} if "criteria" in item else {}),
                }
            else:
                checks = dict(item["criteria"])
                completed = item["status"] == "completed"
                normalized[pattern] = {
                    "status": "completed" if completed else "in_progress",
                    "criteria_acknowledged": checks,
                    "learning_completed_by_user": completed,
                }
        record = {
            "version": "guided-six-pattern-learning-v3",
            "patterns": normalized,
            "meaning": "User-confirmed learning completion only; not objective technique verification.",
        }
        saved = store_save_learning_progress(profile_id, token, record)
        return jsonify({
            "learning_progress": saved["learning_progress"],
            "updated_at": saved["updated_at"],
            "stored": True,
            "source": "guided_learning_progress",
        }), 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)


@coach_bp.route("/coach/profile/<profile_id>/progress", methods=["GET", "OPTIONS"])
def coach_training_progress(profile_id):
    """Return descriptive training trends; never prescribe automatic load increases."""
    if request.method == "OPTIONS":
        return ("", 204)
    token = _profile_token()
    try:
        profile = store_get_profile(profile_id, token)
        sessions = store_list_sessions(profile_id, token, limit=50)
        exercise_progressions = recommend_exercise_progression(sessions)
        longitudinal_progression = summarize_longitudinal_progression(sessions)
        conditioning_progression = summarize_conditioning_progress(sessions)
        adaptive_decision = _build_adaptive_decision(
            sessions, exercise_progressions, longitudinal_progression,
            conditioning_progression,
        )
        training_cycle = summarize_training_cycle(
            profile["profile"], sessions, exercise_progressions,
            longitudinal_progression, conditioning_progression,
        )
        return jsonify({
            "progress": summarize_progress(profile, sessions),
            "adaptive_decision": adaptive_decision,
            "exercise_progressions": exercise_progressions,
            "longitudinal_progression": longitudinal_progression,
            "conditioning_progression": conditioning_progression,
            "training_cycle": training_cycle,
            "proactive_checkin": build_proactive_checkin(sessions),
            "source": "recorded_training_history",
            "automatic_load_changes": False,
        }), 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)


@coach_bp.route("/coach/profile/<profile_id>/export", methods=["GET", "OPTIONS"])
def export_coach_profile(profile_id):
    """Export the authenticated user's profile and complete structured training history."""
    if request.method == "OPTIONS":
        return ("", 204)
    token = _profile_token()
    try:
        profile = store_get_profile(profile_id, token)
        sessions = store_list_sessions(profile_id, token, limit=5000)
        movement_assessment = store_get_movement_assessment(profile_id, token)
        learning_progress = store_get_learning_progress(profile_id, token)
        program_versions = store_list_program_versions(profile_id, token, limit=5000)
        response = jsonify({
            "export_version": "1.2",
            "profile": profile,
            "sessions": sessions,
            "movement_assessment": movement_assessment,
            "learning_progress": learning_progress,
            "program_versions": program_versions,
            "exported_at": __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ).isoformat(timespec="seconds"),
        })
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["Content-Disposition"] = (
            'attachment; filename="atena-profile-export.json"'
        )
        return response, 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)



def _build_profile_adaptation(sessions):
    """Normalize stored session wrappers and gate progression on recorded history."""
    ordered_sessions = sorted(
        [
            item for item in sessions
            if isinstance(item, dict) and isinstance(item.get("session"), dict)
        ],
        key=lambda item: item.get("session_date", ""),
        reverse=True,
    )
    session_data = [item["session"] for item in ordered_sessions]
    guidance = assess_next_step(ordered_sessions)
    if not session_data:
        return None, guidance
    last = session_data[0]
    if last.get("discomfort_reported") is True:
        # The profile-program route requires a fresh explicit confirmation that
        # there is no current pain or restriction. Keep progression on hold,
        # but do not permanently block a recovered user because of a past entry.
        feedback = {
            "difficulty": "right",
            "completed": bool(last.get("completed", True)),
            "discomfort": "no",
            "recovery": last.get("recovery", "normal"),
        }
        return feedback, guidance
    difficulty = {"easy": "easy", "moderate": "right", "hard": "hard"}.get(
        last.get("difficulty"), "right"
    )
    if difficulty == "easy" and not guidance.get("progression_allowed", False):
        difficulty = "right"
    feedback = {
        "difficulty": difficulty,
        "completed": bool(last.get("completed", True)),
        "discomfort": "no",
        "recovery": last.get("recovery", "normal"),
        "movement_control": "none",
    }
    return feedback, guidance


@coach_bp.route("/coach/profile/<profile_id>/program", methods=["POST", "OPTIONS"])
def coach_profile_program(profile_id):
    """Build the next programme from the saved profile and most recent logged feedback."""
    if request.method == "OPTIONS":
        return ("", 204)
    if not storage_enabled():
        return _storage_error(StorageUnavailable("Profile storage is not enabled or approved."))
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"current_safety_confirmation"}:
        return jsonify({"error": "Potrjena mora biti samo trenutna varnostna izjava."}), 400
    if payload.get("current_safety_confirmation") is not True:
        return jsonify({
            "blocked": True,
            "message": "Programa nisem ustvaril. Ob novi, hudi, slabšajoči se ali nepojasnjeni bolečini, sveži poškodbi ali pomembni zdravstveni omejitvi je najprej potrebna presoja ustreznega zdravstvenega strokovnjaka. Blago, znano nelagodje samo po sebi ne pomeni prepovedi vse vadbe; prizadeti gibalni vzorec je treba posebej razjasniti in prilagoditi.",
        }), 409
    token = _profile_token()
    try:
        profile = store_get_profile(profile_id, token)
        # Use enough history to enforce the same progression gate shown in the
        # adaptation endpoint: two completed, easy sessions with RIR >= 3.
        sessions = store_list_sessions(profile_id, token, limit=50)
        feedback, adaptation = _build_profile_adaptation(sessions)
        exercise_progressions = recommend_exercise_progression(sessions)
        positive_feedback_hold_exercises = _hold_successfully_confirmed_exercises(profile_id, token, sessions, exercise_progressions)
        # Capacity development is earned from two comparable, completed and
        # individually logged exposures. The progression engine has already
        # checked set completion, controlled execution, prescribed tempo,
        # per-set RIR, stable recovery and the absence of a symptom hold.
        capacity_ready_patterns = {
            item.get("pattern")
            for item in exercise_progressions
            if isinstance(item, dict)
            and item.get("pattern") in CAPACITY_CONTROL_CRITERIA
            and item.get("decision") in {"add_repetitions", "increase_load", "progress_variation"}
            and isinstance(item.get("exposures_recorded"), int)
            and item["exposures_recorded"] >= 2
        }
        longitudinal_progression = summarize_longitudinal_progression(sessions)
        conditioning_progression = summarize_conditioning_progress(sessions)
        adaptive_decision = _build_adaptive_decision(
            sessions, exercise_progressions, longitudinal_progression,
            conditioning_progression,
        )
        training_cycle = summarize_training_cycle(
            profile["profile"], sessions, exercise_progressions,
            longitudinal_progression, conditioning_progression,
        )
        # Global session feedback is now advisory only. It must not silently
        # reduce or increase every exercise: the adaptive decision explains the
        # scope, while the exercise engine applies only independently justified
        # exercise-level rep guidance. A future user-confirmed session-level
        # adjustment can be applied through an explicit programme revision.
        learning_record = store_get_learning_progress(profile_id, token)
        learning_progress = learning_record.get("learning_progress") if learning_record else None
        learning_patterns = learning_progress.get("patterns") if isinstance(learning_progress, dict) else None
        known_patterns = set(LEARNING_CONTROL_CRITERIA)
        if learning_record is None or not isinstance(learning_patterns, dict):
            return jsonify({
                "blocked": True, "learning_required": True, "assessment_required": True,
                "missing_patterns": sorted(known_patterns),
                "message": "Pred individualnim programom zaključi vseh šest osnovnih gibalnih vzorcev in vse kontrolne točke. Začasno izločen vzorec ne šteje kot zaključen.",
                "learning_tasks": _build_guided_learning_tasks(),
            }), 409

        supplied_patterns = set(learning_patterns)
        unknown_patterns = supplied_patterns - known_patterns
        missing_patterns = known_patterns - supplied_patterns
        incomplete_patterns = set()
        completed_patterns = {}
        for pattern in known_patterns.intersection(supplied_patterns):
            item = learning_patterns.get(pattern)
            if not isinstance(item, dict):
                incomplete_patterns.add(pattern)
                continue
            criteria = item.get("criteria_acknowledged")
            if (
                item.get("status") != "completed"
                or item.get("learning_completed_by_user") is not True
                or not isinstance(criteria, dict)
                or set(criteria) != LEARNING_CONTROL_CRITERIA[pattern]
                or any(value is not True for value in criteria.values())
            ):
                incomplete_patterns.add(pattern)
                continue
            completed_patterns[pattern] = item

        blocked_patterns = sorted(missing_patterns | unknown_patterns | incomplete_patterns)
        if blocked_patterns or set(completed_patterns) != known_patterns:
            return jsonify({
                "blocked": True, "learning_required": True, "assessment_required": True,
                "missing_patterns": blocked_patterns or sorted(known_patterns - set(completed_patterns)),
                "message": "Pred individualnim programom zaključi vseh šest osnovnih gibalnih vzorcev in vse kontrolne točke. Nedokončani in začasno izločeni vzorci ne odklenejo programa.",
                "learning_tasks": _build_guided_learning_tasks(blocked_patterns) if blocked_patterns else [],
            }), 409

        # The saved-profile route enforces the same all-six gate as the stateless
        # route. No excluded or untouched pattern can be omitted from a programme.
        excluded_patterns = {}
        in_progress_patterns = []
        capacity_ready_patterns = capacity_ready_patterns.intersection(completed_patterns)
        movement_decisions = {}
        preferred_methods = _default_learning_methods_for_profile(profile["profile"])
        for pattern in PATTERN_DEFINITIONS:
            if pattern in excluded_patterns:
                learning_item = excluded_patterns[pattern]
                exclusion_status = {
                    "pain": "symptoms_reported",
                    "limitation": "not_assessed",
                    "uncertain": "uncertain",
                    "deferred": "not_assessed",
                }[learning_item["exclusion_reason"]]
                movement_decisions[pattern] = build_movement_decision(
                    pattern, "UNASSESSABLE",
                    user_report={"status": exclusion_status},
                    decision_reason="Vzorec je uporabnik začasno izločil. ATENA ga ne nadomesti z zahtevnejšo vajo in ga ne vključi v program.",
                )
                movement_decisions[pattern]["training_phase"] = "excluded"
                continue
            if pattern not in completed_patterns:
                continue
            methods = PATTERN_DEFINITIONS[pattern].get("learning_methods", [])
            method = next(
                (item for item in methods if item.get("id") == preferred_methods[pattern]),
                None,
            )
            if method is None:
                return jsonify({"error": f"Za vzorec {pattern} ni potrjene učne različice."}), 500
            if pattern in capacity_ready_patterns:
                movement_control = {
                    "confirmed_by_user": True,
                    "repeatable": True,
                    "criteria": {
                        key: True for key in CAPACITY_CONTROL_CRITERIA[pattern]
                    },
                }
                movement_decisions[pattern] = build_movement_decision(
                    pattern, "READY",
                    selected_learning_method=method["id"],
                    user_report={
                        "status": "movement_controlled",
                        "movement_control": movement_control,
                    },
                    decision_reason=(
                        "Prehod iz učenja v razvoj osnovne zmogljivosti: uporabnik je zaključil "
                        "učno nalogo in zabeležil najmanj dve primerljivi, dokončani izpostavitvi "
                        "iste vaje z nadzorovano izvedbo, upoštevanim tempom, popolnimi serijami, "
                        "vsaj 3 RIR in ustrezno regeneracijo. To potrjuje ponovljiv začetni nadzor, "
                        "ne pa pripravljenosti za maksimalne obremenitve."
                    ),
                )
                movement_decisions[pattern]["training_phase"] = "capacity_development"
            else:
                movement_decisions[pattern] = build_movement_decision(
                    pattern, "LEARN",
                    selected_learning_method=method["id"],
                    user_report={"status": "learning_completed_by_user"},
                    decision_reason=(
                        "Učna naloga je zaključena po uporabnikovi potrditvi. To ni dokaz "
                        "objektivne tehnične obvladanosti. Vzorec ostane v začetni fazi, "
                        "dokler dve primerljivi vadbeni izpostavitvi ne potrdita ponovljive "
                        "izvedbe, tempa, rezerve in ustrezne regeneracije."
                    ),
                )
                movement_decisions[pattern]["training_phase"] = "movement_learning"
        guided_learning_applied = True
        learning_progress_version = learning_progress.get("version")
        requested_language = profile["profile"].get("language")
        language = normalize_language(requested_language) if requested_language is not None else None
        if requested_language is not None and language is None:
            return jsonify({"error": "Jezik programa mora biti angleščina (en) ali slovenščina (sl)."}), 400
        generation_args = {"movement_decisions": movement_decisions}
        if language is not None:
            generation_args["language"] = language
        result = generate_program(profile["profile"], **generation_args)
        result = apply_exercise_progression(
            result,
            exercise_progressions,
            profile=profile["profile"],
            capacity_ready_patterns=capacity_ready_patterns,
        )
        program_version_id = str(uuid.uuid4())
        decision_record = {
            "adaptive_decision": adaptive_decision,
            "adaptation_guidance": adaptation,
            "training_cycle": training_cycle,
            "guided_learning_applied": guided_learning_applied,
            "learning_progress_version": learning_progress_version,
            "capacity_development_patterns": sorted(capacity_ready_patterns),
        }
        store_add_program_version(
            profile_id, token, program_version_id, result, decision_record
        )
        return jsonify({
            "program": result,
            "program_version_id": program_version_id,
            "program_stored": True,
            "guided_learning_applied": guided_learning_applied,
            "learning_progress_version": learning_progress_version,
            "capacity_development_patterns": sorted(capacity_ready_patterns),
            "movement_training_phases": {
                pattern: record.get("training_phase")
                for pattern, record in movement_decisions.items()
            },
            "movement_assessment_applied": not guided_learning_applied,
            "profile": profile["profile"],
            "adaptation_guidance": adaptation,
            "adaptive_decision": adaptive_decision,
            "exercise_progressions": exercise_progressions,
            "positive_feedback_hold_exercises": positive_feedback_hold_exercises,
            "training_cycle": training_cycle,
            "proactive_checkin": build_proactive_checkin(sessions),
            "source": "saved_profile_and_exercise_level_training_feedback",
            "pilot": True,
        }), 200
    except ProgramSafetyBlock as exc:
        return jsonify({"blocked": True, "message": str(exc)}), 409
    except ProgramValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)




@coach_bp.route("/coach/profile/<profile_id>/programs", methods=["GET", "OPTIONS"])
def coach_program_versions(profile_id):
    """Return recent saved programme versions for an authenticated profile."""
    if request.method == "OPTIONS":
        return ("", 204)
    try:
        versions = store_list_program_versions(profile_id, _profile_token(), limit=50)
        return jsonify({
            "program_versions": versions,
            "source": "saved_programme_history",
        }), 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)

@coach_bp.route("/coach/profile/<profile_id>/adaptation", methods=["GET", "OPTIONS"])
def coach_training_adaptation(profile_id):
    """Return conservative next-step guidance from recent logged feedback."""
    if request.method == "OPTIONS":
        return ("", 204)
    token = _profile_token()
    try:
        profile = store_get_profile(profile_id, token)
        sessions = store_list_sessions(profile_id, token, limit=50)
        _feedback, adaptation = _build_profile_adaptation(sessions)
        versions = store_list_program_versions(profile_id, token, limit=50)
        adaptive_decision = _build_adaptive_decision(sessions)
        target = None
        for version in versions:
            version_id = version.get("program_version_id")
            snapshot = (version.get("decision") or {}).get("adaptive_decision", {})
            if not version_id or not isinstance(snapshot, dict) or not any(x.get("program_version_id") == version_id for x in sessions):
                continue
            adaptation_id = snapshot.get("adaptation_id")
            if not isinstance(adaptation_id, str) or not isinstance(snapshot.get("feedback_contract"), dict):
                continue
            answered = any(isinstance(x.get("session"), dict) and isinstance(x["session"].get("adaptation_response"), dict) and x["session"]["adaptation_response"].get("program_version_id") == version_id and x["session"]["adaptation_response"].get("adaptation_id") == adaptation_id for x in sessions)
            if not answered:
                target = (version_id, snapshot); break
        if target:
            version_id, snapshot = target
            adaptive_decision = dict(snapshot)
            adaptive_decision["feedback_contract"] = {**snapshot["feedback_contract"], "program_version_id": version_id, "instruction": "Odziv shrani skupaj z naslednjim treningom in navedi to različico programa."}
        else:
            adaptive_decision = dict(adaptive_decision); adaptive_decision.pop("feedback_contract", None)
        return jsonify({"adaptation": adaptation, "adaptive_decision": adaptive_decision, "feedback_program_version_id": target[0] if target else None, "source": "saved_programme_decision_and_linked_training_history", "automatic_program_changes": False}), 200
    except ProfileNotFound:
        return _profile_auth_error()
    except StorageUnavailable as exc:
        return _storage_error(exc)


def _normalize_decision_history(value):
    """Validate a bounded, structured history snapshot supplied by the first-party UI."""
    if not isinstance(value, list) or len(value) > 50:
        raise ValueError("Zgodovina mora vsebovati največ 50 strukturiranih treningov.")
    normalized = []
    valid_reasons = {
        "time_constraint", "high_difficulty", "poor_recovery",
        "external_interruption", "other", "unknown",
    }
    for item in value:
        if not isinstance(item, dict) or set(item) - {"session_date", "session"}:
            raise ValueError("Zapis zgodovine vsebuje nepodprta polja.")
        session_date = item.get("session_date")
        try:
            date.fromisoformat(session_date)
        except (TypeError, ValueError):
            raise ValueError("Datum treninga mora biti v obliki YYYY-MM-DD.")
        raw = item.get("session")
        allowed_session = {
            "completed", "difficulty", "recovery", "exercises", "conditioning",
            "completion_reason", "adaptation_response", "movement_control", "session_key",
            "difficulty_scope", "affected_exercise_id",
        }
        if not isinstance(raw, dict) or set(raw) - allowed_session:
            raise ValueError("Zapis treninga vsebuje nepodprta polja.")
        if not isinstance(raw.get("completed"), bool):
            raise ValueError("completed mora biti true ali false.")
        if raw.get("difficulty") not in {"easy", "moderate", "hard", "unknown"}:
            raise ValueError("Težavnost treninga ni veljavna.")
        if raw.get("recovery") not in {"good", "normal", "poor", "unknown"}:
            raise ValueError("Ocena regeneracije ni veljavna.")
        movement_control = raw.get("movement_control", "none")
        if movement_control not in {"none", "spinal_flexion", "bracing", "both"}:
            raise ValueError("Ocena nadzora trupa ni veljavna.")
        reason = raw.get("completion_reason")
        if reason is not None and reason not in valid_reasons:
            raise ValueError("Razlog nedokončanega treninga ni veljaven.")
        difficulty_scope = raw.get("difficulty_scope", "unknown")
        affected_exercise_id = raw.get("affected_exercise_id")
        if difficulty_scope not in {"unknown", "session", "exercise"}:
            raise ValueError("Obseg zahtevnosti ni veljaven.")
        if difficulty_scope == "exercise":
            if not isinstance(affected_exercise_id, str) or get_exercise(affected_exercise_id) is None:
                raise ValueError("Prizadeta vaja ni veljavna.")
        elif affected_exercise_id is not None:
            raise ValueError("Prizadeta vaja zahteva obseg exercise.")
        response = raw.get("adaptation_response")
        if response is not None and (
            not isinstance(response, dict)
            or set(response) not in ({"adaptation_id", "outcome"}, {"adaptation_id", "outcome", "program_version_id"})
            or not isinstance(response.get("adaptation_id"), str)
            or not 8 <= len(response["adaptation_id"]) <= 64
            or ("program_version_id" in response and (not isinstance(response.get("program_version_id"), str) or not response["program_version_id"].strip() or len(response["program_version_id"]) > 128))
            or response.get("outcome") not in {"helped", "no_change", "worse", "not_tried"}
        ):
            raise ValueError("Odziv na prejšnjo prilagoditev ni veljaven.")
        exercises = raw.get("exercises", [])
        if not isinstance(exercises, list) or len(exercises) > 20:
            raise ValueError("Trening lahko vsebuje največ 20 vaj.")
        clean_exercises = []
        for exercise in exercises:
            clean, error = _normalize_logged_exercise(exercise)
            if error:
                raise ValueError(error)
            clean_exercises.append(clean)
        conditioning = raw.get("conditioning", [])
        if not isinstance(conditioning, list) or len(conditioning) > 10:
            raise ValueError("Trening lahko vsebuje največ 10 ločenih kondicijskih sklopov.")
        clean_conditioning = []
        for block in conditioning:
            clean, error = _normalize_conditioning_block(block)
            if error:
                raise ValueError(error)
            clean_conditioning.append(clean)
        session_key = raw.get("session_key")
        if session_key is not None and (
            not isinstance(session_key, str) or not 8 <= len(session_key) <= 180
        ):
            raise ValueError("Identifikator treninga ni veljaven.")
        session = {
            "completed": raw["completed"],
            "difficulty": raw["difficulty"],
            "recovery": raw["recovery"],
            "movement_control": movement_control,
            "exercises": clean_exercises,
            "conditioning": clean_conditioning,
        }
        if session_key is not None:
            session["session_key"] = session_key
        if reason is not None:
            session["completion_reason"] = reason
        if difficulty_scope != "unknown":
            session["difficulty_scope"] = difficulty_scope
        if affected_exercise_id is not None:
            session["affected_exercise_id"] = affected_exercise_id
        if response is not None:
            session["adaptation_response"] = response
        normalized.append({"session_date": session_date, "session": session})
    return sorted(normalized, key=lambda row: row["session_date"], reverse=True)


@coach_bp.route("/coach/adaptive-decision", methods=["POST", "OPTIONS"])
def coach_adaptive_decision():
    """Evaluate a privacy-minimised history snapshot without persisting it on Render."""
    if request.method == "OPTIONS":
        return ("", 204)
    expected = os.getenv("AI_COACH_TEST_TOKEN", "").strip()
    supplied = request.headers.get("X-Pilot-Token", "").strip()
    if not expected or not supplied or not hmac.compare_digest(supplied, expected):
        return jsonify({"error": "Testni dostopni ključ ni pravilen."}), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"sessions"}:
        return jsonify({"error": "Pošlji samo strukturirano polje sessions."}), 400
    try:
        sessions = _normalize_decision_history(payload["sessions"])
        latest_response = sessions[0]["session"].get("adaptation_response") if sessions else None
        if latest_response is not None:
            if len(sessions) < 2:
                return jsonify({"error": "Odziv na prilagoditev nima predhodnega treninga.", "code": "adaptation_id_mismatch"}), 409
            expected_id = _build_adaptive_decision(sessions[1:])["adaptation_id"]
            if not hmac.compare_digest(latest_response["adaptation_id"], expected_id):
                return jsonify({"error": "Odziv se ne nanaša na zadnjo prilagoditev, ki jo je izdala ATENA.", "code": "adaptation_id_mismatch"}), 409
        exercise_progressions = recommend_exercise_progression(sessions)
        longitudinal_progression = summarize_longitudinal_progression(sessions)
        conditioning_progression = summarize_conditioning_progress(sessions)
        decision = _build_adaptive_decision(
            sessions, exercise_progressions, longitudinal_progression,
            conditioning_progression,
        )
        return jsonify({
            "adaptive_decision": decision,
            "exercise_progressions": exercise_progressions,
            "longitudinal_progression": longitudinal_progression,
            "conditioning_progression": conditioning_progression,
            "source": "privacy_minimised_training_history_snapshot",
            "history_sessions_analyzed": len(sessions),
            "automatic_program_changes": False,
        }), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
