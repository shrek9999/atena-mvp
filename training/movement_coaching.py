"""Six-pattern learning and exercise-option registry for ATENA.

The registry separates the movement pattern, the learning method and the
exercise variation. Candidate variations are options, not a mandatory linear
progression. This is a coaching aid, not a clinical screen or diagnosis.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from training.catalogue import get_exercise, load_catalogue

ASSESSMENT_VERSION = "six-pattern-coaching-v1"
VALID_DECISIONS = {"READY", "LEARN", "REGRESS", "UNASSESSABLE"}
LEVEL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2}

# Exercise IDs are intentionally explicit and verified against the live
# catalogue at runtime. The order is for presentation only, never a progression.
# C1 pilot: three practice repetitions per pattern; six internal criteria are grouped
# into four visible checkpoints by the frontend's canonical Slovenian module registry.
PATTERN_DEFINITIONS: dict[str, dict[str, Any]] = {
    "squat": {
        "label": "Počep",
        "task_id": "controlled_squat",
        "task": "Tri nadzorovane ponovitve počepa z lastno težo v tempu 3–1–1. Stopala ostanejo stabilna, kolena sledijo smeri stopal, trup in medenica ostaneta nadzorovana. Roke med spuščanjem naravno pomakni naprej.",
        "learning_protocol": {
            "repetitions": 3,
            "tempo": "3–1–1",
            "tempo_seconds": {"lowering": 3, "bottom_pause": 1, "rising": 1},
            "instruction": "Izvedi 3 počepe z lastno težo. Stopala postavi v udoben položaj in pritisk enakomerno razporedi prek treh opornih točk: pete, baze palca in baze mezinca. Hkrati pokrči kolena in kolke. Trup naj ostane čim bolj pokončen, kolikor dopuščata telesna zgradba in ravnotežje. Roke med spuščanjem naravno pomakni naprej. Tempo: 3 sekunde dol, 1 sekunda zadržek, 1 sekunda gor.",
            "how_to_perform": [
                "Stopala postavi v udoben položaj. Pritisk enakomerno razporedi prek treh opornih točk: pete, baze palca in baze mezinca.",
                "Hkrati pokrči kolena in kolke. Trup naj ostane čim bolj pokončen, kolikor dopuščata telesna zgradba in ravnotežje. Roke med spuščanjem naravno pomakni naprej.",
                "Tempo: 3 sekunde dol – 1 sekunda zadržek – 1 sekunda gor.",
                "Spusti se do globine, pri kateri ohraniš nadzor stopal, kolen, medenice in trupa. Zaželena je globina, pri kateri je zgornja površina stegna približno vzporedna s tlemi ali nekoliko nižje, če položaj ostane nadzorovan. Ne sili v globino, če se medenica spodvije ali se spodnji del hrbta zaokroži."
            ],
            "adaptations": {
                "heel_lift": "Če omejena dorzalna fleksija preprečuje stabilen počep, lahko začasno podložiš peti. Podpora je lahko tudi zavestna progresija za večji poudarek kvadricepsov; pri dvigu ohrani pokončen trup in ne dodajaj predklona.",
                "forefoot_lift": "Ob dvigu prstov ne podlagaj pet. Zmanjšaj globino in ponovno vzpostavi stik celotnega stopala s podlago.",
                "excessive_forward_lean": "Če je predklon trupa prekomeren, preveri omejitev dorzalne fleksije in ravnotežje. Po potrebi začasno podloži pete ali uporabi stabilno oporo. Če se spodnji del hrbta zaokroži, zmanjša globino.",
                "balance": "Če imaš težave z ravnotežjem, uporabi stabilno oporo ali začasno podloži pete. Po potrebi zmanjša globino.",
                "range": "Zmanjšaj globino in uporabi višjo tarčo. Reaching squat uporabi za učenje ravnotežja in stabilnosti."
            },
            "criteria": [
                {
                    "id": "tempo",
                    "label": "Tempo",
                    "success": "Tri ponovitve izvedem v enakomernem tempu 3–1–1.",
                    "adjustment": "Zmanjšaj globino in ponovi tri nadzorovane ponovitve v tempu 3–1–1."
                },
                {
                    "id": "balance",
                    "label": "Ravnotežje",
                    "success": "Ravnotežje ostane stabilno skozi vse tri ponovitve.",
                    "adjustment": "Uporabi stabilno oporo. Če je predklon trupa prekomeren ali imaš težave z ravnotežjem, začasno podloži pete."
                },
                {
                    "id": "foot_stability",
                    "label": "Stopala",
                    "success": "Stopala ostanejo v stiku s podlago prek pete, baze palca in baze mezinca.",
                    "adjustment": "Najprej zmanjša globino. Podpora pod petami je začasna možnost, kadar je predklon trupa prekomeren ali imaš težave z ravnotežjem; dvig pete sam po sebi ni razlog za podlaganje."
                },
                {
                    "id": "knee_control",
                    "label": "Kolena",
                    "success": "Kolena sledijo smeri stopal.",
                    "adjustment": "Zmanjšaj globino in usmeri kolena v smeri stopal."
                },
                {
                    "id": "trunk_control",
                    "label": "Trup in medenica",
                    "success": "Trup in medenica ostaneta nadzorovana; spodnji del hrbta se ne zaokroži.",
                    "adjustment": "Zmanjšaj globino ali uporabi višjo tarčo. Če je predklon trupa prekomeren, začasno podloži pete. Reaching squat uporabi za učenje ravnotežja in stabilnosti."
                },
                {
                    "id": "tolerated_rom",
                    "label": "Amplituda",
                    "success": "Uporabim ponovljivo globino, pri kateri ohranim nadzor stopal, kolen, medenice in trupa.",
                    "adjustment": "Zmanjšaj globino in jo postopoma povečuj šele, ko ohranjaš nadzor."
                }
            ]
        },
        "exercise_ids": [
            "supported_squat", "chair_sit_to_stand", "reaching_squat", "air_squat", "heel_elevated_squat", "squat_goblet", "loaded_deep_squat",
            "two_dumbbell_squat", "dumbbell_squat_side",
            "dumbbell_squat_front_rack", "back_squat", "front_squat",
        ],
        "learning_methods": [
            {
                "id": "bodyweight_squat",
                "label": "Počep z lastno težo",
                "description": "Tri ponovitve izvedi v tempu 3–1–1. Roke se gibljejo naravno: v stoji ob trupu, med spuščanjem v predročenje. Uporabi štiri vidne kontrolne točke in po potrebi ustrezno prilagoditev.",
                "exercise_id": "air_squat",
            },
            {
                "id": "supported_squat_assistance",
                "label": "Počep z oporo rok",
                "description": "Za razbremenitev in ravnotežje uporabi TRX, varno pritrjeno elastiko, fiksiran drog v racku približno v višini prsnega koša ali stabilno nepremično oporo. Z rokami si pomagaj toliko, da lahko noge še vedno nadzorovano izvajajo gib.",
                "exercise_id": "supported_squat",
            },
            {
                "id": "air_squat_counterweight",
                "label": "Počep z lahko protiutežjo (po potrebi)",
                "description": "Roke se pri počepu z lastno težo naravno premikajo. Če je za ravnotežje potrebna dodatna pomoč, vadeči pred telesom drži lahko utež (na primer ročko ali kolut 1–4 kg), ki deluje kot protiutež.",
                "exercise_id": "air_squat",
            },
            {
                "id": "target_squat",
                "label": "Počep do stabilne tarče",
                "description": "Višino tarče prilagodi tako, da posameznik lahko ponovi nadzorovan spust in vstajanje.",
                "exercise_id": "chair_sit_to_stand",
            },
        ],
    },
    "hinge": {
        "label": "Predklon z nevtralno hrbtenico",
        "task_id": "dowel_rdl_pattern",
        "task": "Izvedi 3 predklone s palico v tempu 3–1–1. Boke pomikaj nazaj, kolena naj ostanejo rahlo pokrčena, naravna ledvena krivina pa ohranjena.",
        "exercise_ids": [
            "bodyweight_hip_hinge", "dumbbell_deadlift",
            "romanian_deadlift", "deadlift", "kettlebell_lateral_deadlift", "supported_single_leg_rdl", "single_leg_rdl",
        ],
        "learning_methods": [
            {
                "id": "dowel_four_point",
                "learning_only": True,
                "equipment_free": True,
                "label": "Predklon s palico – tri stične točke",
                "description": (
                    "Palica ohranja stik na zadnjem delu glave, prsnem delu hrbtenice in "
                    "trtici oziroma križnici. Ohrani naravno ledveno krivino; palica je ne "
                    "sme izravnati. Boke pomikaj nazaj, trup pa se kot celota nagne naprej."
                ),
                "exercise_id": None,
            },
        ],
    },
    "horizontal_push": {
        "label": "Horizontalni potisk – skleca",
        "task_id": "push_up",
        "task": "Izvedi 3 sklece na stabilni, nepremični povišani opori v tempu 3–0–1. Ohrani nadzor trupa, lopatic, komolcev in zapestij.",
        "exercise_ids": [
            "push_up_incline", "push_up", "push_up_decline",
            "dumbbell_bench_press", "barbell_bench_press",
        ],
        "learning_methods": [
            {
                "id": "incline_push_up",
                "label": "Skleca na povišani opori",
                "description": "Višino stabilne opore izberi tako, da je celotna ponovitev nadzorovana.",
                "exercise_id": "push_up_incline",
            },
        ],
    },
    "horizontal_pull": {
        "label": "Horizontalni poteg – veslanje",
        "task_id": "bent_over_row",
        "task": "Izvedi 3 ponovitve veslanja v predklonu s palico ali metlo v tempu 1–1–2. Najprej vzpostavi predklon s tremi stičnimi točkami palice; nato z njo vadi pot komolcev in nadzor lopatic. Trup ostane stabilen. Palica je učni pripomoček brez dodatne obremenitve. TRX oziroma inverzno veslanje in veslanje z elastiko sta ločeni različici horizontalnega potega.",
        "exercise_ids": [
            "band_row", "trx_row", "ring_row", "one_arm_row",
            "kettlebell_one_arm_row", "dumbbell_bent_over_row", "barbell_bent_over_row",
        ],
        "learning_methods": [
            {
                "id": "dowel_bent_over_row",
                "learning_only": True,
                "equipment_free": True,
                "label": "Veslanje v predklonu s palico ali metlo",
                "description": (
                    "Najprej s palico ob hrbtu utrdi predklon in tri stične točke: zatilje, "
                    "zgornji del hrbta ter trtico oziroma križnico. Nato palico primi z obema "
                    "rokama in izvedi tri nadzorovane ponovitve gibalne poti veslanja v tempu "
                    "1–1–2. Komolce vodi nazaj, lopatici nadzorovano približaj in ju pri "
                    "vračanju razmakni. Trup ostane v istem položaju. Palica ali metla je "
                    "učni pripomoček brez dodatne obremenitve."
                ),
                "exercise_id": None,
            },
            {
                "id": "light_one_arm_hinge_row",
                "label": "Veslanje v predklonu z zelo lahkim bremenom",
                "description": (
                    "Najprej neposredno preveri tri nadzorovane ponovitve veslanja v predklonu "
                    "z zelo lahkim bremenom. Kot trupa ostane stabilen, brez zibanja ali "
                    "rotacije. Če položaj trupa ni stabilen, dodaj predklon s palico in nato "
                    "ponovi veslanje. Če je nadzor lopatic slab, dodaj približevanje in "
                    "odmikanje lopatic brez bremena; to je ciljana učna naloga, ne regresija "
                    "veslanja. Breme ne povečuj, dokler izvedba ni ponovljiva."
                ),
                "exercise_id": "one_arm_row",
            },
            {
                "id": "scapular_coordination",
                "learning_only": True,
                "label": "Približevanje in odmikanje lopatic brez bremena (po potrebi)",
                "description": (
                    "To nalogo dodaj samo, če pri začetnem preizkusu veslanja nadzor lopatic "
                    "ni ustrezen. Vadi nadzorovano približevanje in odmikanje lopatic brez "
                    "dvigovanja ramen, potiskanja prsnega koša naprej ali premikanja trupa. "
                    "Nato ponovno preveri dejansko veslanje."
                ),
                "exercise_id": None,
            },
            {
                "id": "light_barbell_row",
                "label": "Veslanje v predklonu z zelo lahko palico",
                "description": (
                    "Izvedi tri nadzorovane ponovitve z zelo lahko palico in ohrani stabilen "
                    "kot trupa. Če se trup premika, najprej utrdi predklon s palico; če je "
                    "nadzor lopatic slab, dodaj brezbremensko koordinacijo lopatic. Nato "
                    "ponovi veslanje. Breme povečuj šele ob ponovljivi izvedbi."
                ),
                "exercise_id": "barbell_bent_over_row",
            },
            {
                "id": "band_row",
                "label": "Veslanje z elastiko – ločena različica",
                "description": "Samostojna različica horizontalnega potega, ne regresija veslanja v predklonu. Uporabi jo le z varno potrjenim sidriščem.",
                "exercise_id": "band_row",
            },
        ],
    },
    "vertical_push": {
        "label": "Potisk nad glavo",
        "task_id": "overhead_press",
        "task": "Izvedi 3 potiske nad glavo z zelo lahkim bremenom v tempu 2–0–2. Ramen ne dviguj proti ušesom. Uporabi nadzorovano amplitudo.",
        "exercise_ids": [
            "overhead_press", "band_overhead_press", "plate_overhead_press", "barbell_overhead_press",
        ],
        "learning_methods": [
            {
                "id": "light_overhead_press",
                "learning_only": True,
                "equipment_free": True,
                "label": "Zelo lahek potisk nad glavo",
                "description": "Uporabi zelo lahko breme, na primer majhno plastenko vode, ali najlažje razpoložljivo primerno breme. Izvedi tri potiske v tempu 2–0–2. Zapestji naj bosta približno nad komolcema, obe roki naj se gibljeta usklajeno. Ramen ne dviguj proti ušesom. Rebra ohrani nad medenico in uporabi nadzorovano amplitudo. Ob bolečini, nestabilnosti ali izgubi nadzora prekini.",
                "exercise_id": None,
            },
        ],
    },
    "lunge": {
        "label": "Vzvratni izpadni korak",
        "task_id": "controlled_lunge",
        "task": "Izvedi 3 vzvratne izpadne korake na vsako nogo v tempu 3–1–1. Ohrani stabilno ravnotežje, položaj stopal ter nadzor kolen, medenice in trupa.",
        "exercise_ids": [
            "supported_split_squat", "split_squat", "reverse_lunge",
            "forward_lunge", "walking_lunge", "rear_foot_elevated_split_squat", "atg_split_squat",
        ],
        "learning_methods": [
            {
                "id": "reverse_lunge",
                "label": "Vzvratni izpadni korak",
                "description": (
                    "Začni stoje s stopali v širini bokov. Stopi z eno nogo nazaj, "
                    "spusti se samo v nadzorovan obseg, nato se vrni v začetni položaj. "
                    "Sprednje stopalo ostane stabilno, koleno sledi smeri stopala, "
                    "medenica in trup ostaneta nadzorovana. Izvedi tri ponovitve na "
                    "vsako stran v tempu 3–1–1."
                ),
                "exercise_id": "reverse_lunge",
            },
            {
                "id": "supported_split_squat",
                "label": "Izpadni počep na mestu z oporo",
                "description": "Opora je namenjena ravnotežju; posameznik se nanjo ne sme sunkovito vleči navzgor.",
                "exercise_id": "supported_split_squat",
            },
            {
                "id": "static_split_squat",
                "label": "Statični izpadni počep",
                "description": "Najprej utrdi položaj stopal in nadzor spuščanja, nato izberi dinamično različico.",
                "exercise_id": "split_squat",
            },
        ],
    },
}


class MovementCoachingError(ValueError):
    """Raised when movement coaching data is invalid or unsupported."""


ACUTE_WARNING_SIGNS = {
    "acute_sharp_pain",
    "new_swelling",
    "muscle_spasm",
    "sudden_loss_of_function",
    "rapidly_worsening_symptoms",
}


def validate_symptom_regression_report(
    user_report: dict,
    decision: str,
    selected_exercise_id: str | None,
    allowed_variants: tuple[str, ...],
) -> None:
    """Validate symptom response using tolerance, symptom behavior and acute warning signs."""
    if not isinstance(user_report, dict) or user_report.get("status") != "symptoms_reported":
        return
    report_flags = user_report.get("acute_warning_signs", [])
    if not isinstance(report_flags, list) or any(flag not in ACUTE_WARNING_SIGNS for flag in report_flags):
        raise MovementCoachingError("Seznam akutnih opozorilnih znakov ni veljaven.")
    test = user_report.get("regression_test")
    if report_flags:
        if decision != "UNASSESSABLE" or selected_exercise_id is not None or test is not None:
            raise MovementCoachingError("Ob akutnem opozorilnem znaku prizadeti vzorec ne sme biti vključen v program.")
        return
    if decision == "UNASSESSABLE":
        if selected_exercise_id is not None:
            raise MovementCoachingError("Neocenjen simptomatski vzorec ne sme imeti izbrane vaje.")
        if test is not None:
            if not isinstance(test, dict):
                raise MovementCoachingError("Ponovni preizkus mora biti objekt.")
            context = test.get("symptom_context")
            if context is not None and (
                not isinstance(context, dict)
                or set(context) != {"familiarity", "movement_quality_changed", "next_day_response"}
                or context.get("familiarity") not in {"familiar_stable", "new_or_worsening"}
                or not isinstance(context.get("movement_quality_changed"), bool)
                or context.get("next_day_response") not in {"same_or_better", "worse"}
            ):
                raise MovementCoachingError("Kontekst simptomov pri ponovnem preizkusu ni veljaven.")
            pain = test.get("pain_during")
            flags = test.get("acute_warning_signs", [])
            if (
                test.get("status") != "not_tolerated"
                or test.get("variation_id") not in allowed_variants
                or isinstance(pain, bool)
                or not isinstance(pain, (int, float))
                or not 0 <= pain <= 10
                or not isinstance(test.get("worsened"), bool)
                or not isinstance(flags, list)
                or any(flag not in ACUTE_WARNING_SIGNS for flag in flags)
                or (test.get("anchor_point_confirmed") is not None and not isinstance(test.get("anchor_point_confirmed"), bool))
            ):
                raise MovementCoachingError(
                    "Netoleriran preizkus mora vsebovati veljaven status, oceno bolečine in seznam opozorilnih znakov."
                )
        return

    if not isinstance(test, dict):
        raise MovementCoachingError("Za vključitev simptomatskega vzorca je potreben zabeležen ponovni preizkus.")
    pain = test.get("pain_during")
    flags = test.get("acute_warning_signs", [])
    context = test.get("symptom_context")
    support_method = test.get("support_method")
    valid_support_methods = {"trx", "band", "fixed_bar", "stable_support"}
    if support_method is not None and support_method not in valid_support_methods:
        raise MovementCoachingError("Neveljaven način opore pri regresijskem počepu.")
    if test.get("variation_id") == "supported_squat" and support_method not in valid_support_methods:
        raise MovementCoachingError(
            "Pri podprtem počepu mora biti navedena preverjena opora: TRX, elastika, fiksni drog ali stabilna opora."
        )
    if test.get("variation_id") in {"supported_squat", "band_overhead_press"} and support_method == "band" and test.get("anchor_point_confirmed") is not True:
        raise MovementCoachingError("Za uporabo elastike mora biti potrjeno varno, namensko sidrišče.")
    if (
        decision != "REGRESS"
        or test.get("status") != "tolerated"
        or not selected_exercise_id
        or selected_exercise_id not in allowed_variants
        or test.get("variation_id") != selected_exercise_id
        or isinstance(pain, bool)
        or not isinstance(pain, (int, float))
        or not 0 <= pain <= 4
        or test.get("worsened") is not False
        or not isinstance(flags, list)
        or flags
        or any(flag not in ACUTE_WARNING_SIGNS for flag in flags)
        or test.get("tempo") != "slow_controlled"
        or test.get("load_adjustment") not in {"reduced", "bodyweight_or_assisted"}
        or test.get("range_adjustment") != "within_tolerance"
        or not isinstance(context, dict)
        or set(context) != {"familiarity", "movement_quality_changed", "next_day_response"}
        or context.get("familiarity") != "familiar_stable"
        or context.get("movement_quality_changed") is not False
        or context.get("next_day_response") != "same_or_better"
    ):
        raise MovementCoachingError(
            "Blago nelagodje do 4/10 je mogoče tolerirati le, če se ne stopnjuje, "
            "ni opozorilnih znakov ter so breme, tempo in amplituda ustrezno prilagojeni. "
            "Akutna bolečina, nova oteklina ali spazem zahtevajo prekinitev vadbe prizadetega področja."
        )


def _catalogue_index() -> dict[str, dict]:
    return {item["id"]: item for item in load_catalogue()}


def validate_pattern_registry() -> dict:
    """Validate all configured exercise and learning-method IDs."""
    catalogue = _catalogue_index()
    problems: list[str] = []
    for pattern, definition in PATTERN_DEFINITIONS.items():
        for exercise_id in definition["exercise_ids"]:
            exercise = catalogue.get(exercise_id)
            if exercise is None:
                problems.append(f"{pattern}: manjka ID vaje {exercise_id}")
            elif exercise.get("pattern") != pattern:
                problems.append(
                    f"{pattern}: {exercise_id} pripada vzorcu {exercise.get('pattern')}"
                )
        for method in definition["learning_methods"]:
            exercise_id = method.get("exercise_id")
            if exercise_id is None:
                continue
            exercise = catalogue.get(exercise_id)
            if exercise is None:
                problems.append(f"{pattern}: učna metoda {method['id']} kaže na neobstoječ ID {exercise_id}")
            elif exercise.get("pattern") != pattern:
                problems.append(f"{pattern}: učna metoda {method['id']} kaže na napačen vzorec {exercise_id}")
    if problems:
        raise MovementCoachingError("Neveljaven register gibalnih vzorcev: " + "; ".join(problems))
    return {
        "version": ASSESSMENT_VERSION,
        "patterns": len(PATTERN_DEFINITIONS),
        "exercise_links_checked": sum(
            len(item["exercise_ids"]) + sum(m["exercise_id"] is not None for m in item["learning_methods"])
            for item in PATTERN_DEFINITIONS.values()
        ),
        "valid": True,
    }


def get_pattern_coaching(pattern: str) -> dict:
    """Return learning methods and exercise options for one movement pattern."""
    if pattern not in PATTERN_DEFINITIONS:
        raise MovementCoachingError(f"Nepodprt osnovni gibalni vzorec: {pattern}.")
    validate_pattern_registry()
    result = deepcopy(PATTERN_DEFINITIONS[pattern])
    result["pattern"] = pattern
    result["learning_methods"] = [
        {**method, "exercise": get_exercise(method["exercise_id"]) if method["exercise_id"] else None}
        for method in result["learning_methods"]
    ]
    result["exercise_options"] = [get_exercise(item) for item in result.pop("exercise_ids")]
    return result


def _goal_matches(goal: str | None, exercise: dict) -> bool:
    if not goal:
        return True
    purposes = set(exercise.get("goals", []))
    if goal == "strength_hypertrophy":
        return bool(purposes & {"strength", "hypertrophy"})
    aliases = {
        "functional": {"functional", "general_fitness"},
        "general_fitness": {"general_fitness", "functional"},
        "fat_loss": {"general_fitness", "hypertrophy", "strength", "functional"},
        "power": {"strength", "power"},
        "mobility": {"mobility", "general_fitness"},
    }
    return goal in purposes or bool(purposes & aliases.get(goal, set()))


def get_exercise_options(
    pattern: str,
    equipment: list[str] | None = None,
    experience: str = "beginner",
    goal: str | None = None,
) -> list[dict]:
    """Return compatible options, without implying a fixed progression ladder."""
    if pattern not in PATTERN_DEFINITIONS:
        raise MovementCoachingError(f"Nepodprt osnovni gibalni vzorec: {pattern}.")
    if experience not in LEVEL_RANK:
        raise MovementCoachingError("Izkušnje morajo biti beginner, intermediate ali advanced.")
    available = set(equipment or []) | {"bodyweight"}
    catalogue = _catalogue_index()
    options = []
    for exercise_id in PATTERN_DEFINITIONS[pattern]["exercise_ids"]:
        exercise = catalogue[exercise_id]
        if LEVEL_RANK[exercise["level"]] > LEVEL_RANK[experience]:
            continue
        required = set(exercise.get("equipment", []))
        optional = set(exercise.get("equipment_any", []))
        if not required.issubset(available):
            continue
        if optional and not (optional & available):
            continue
        if exercise_id == "supported_squat":
            # A band is only a support when anchored to a verified anchor point;
            # a fixed bar must be a stable rack, not an improvised loose bar.
            support_available = (
                "household_support" in available
                or "suspension_trainer" in available
                or {"resistance_band", "anchor_point"}.issubset(available)
                or "rack" in available
            )
            if not support_available:
                continue
        if not _goal_matches(goal, exercise):
            continue
        options.append(deepcopy(exercise))
    return options


def build_movement_decision(
    pattern: str,
    decision: str,
    *,
    observations: dict | None = None,
    equipment: list[str] | None = None,
    implement_variant: str | None = None,
    load: float | None = None,
    load_unit: str | None = None,
    camera_views: list[str] | None = None,
    capture_quality: str = "not_applicable",
    confidence: str = "not_assessed",
    limitations: list[str] | None = None,
    user_report: dict | None = None,
    selected_learning_method: str | None = None,
    selected_exercise_id: str | None = None,
    decision_reason: str = "",
) -> dict:
    """Build a versioned record while keeping symptoms separate from video evidence."""
    if pattern not in PATTERN_DEFINITIONS:
        raise MovementCoachingError(f"Nepodprt osnovni gibalni vzorec: {pattern}.")
    if decision not in VALID_DECISIONS:
        raise MovementCoachingError("Neveljavna odločitev za gibalni vzorec.")
    if not isinstance(decision_reason, str):
        raise MovementCoachingError("Razlog odločitve mora biti besedilo.")
    if load is not None and (isinstance(load, bool) or not isinstance(load, (int, float)) or load < 0):
        raise MovementCoachingError("Breme mora biti nenegativno število.")
    if selected_learning_method is not None and selected_learning_method not in {
        method["id"] for method in PATTERN_DEFINITIONS[pattern]["learning_methods"]
    }:
        raise MovementCoachingError("Izbrana učna metoda ne pripada temu vzorcu.")
    if selected_exercise_id is not None:
        exercise = get_exercise(selected_exercise_id)
        if exercise is None or exercise.get("pattern") != pattern:
            raise MovementCoachingError("Izbrana vaja ne obstaja ali ne pripada temu gibalnemu vzorcu.")
    if not isinstance(observations or {}, dict) or not isinstance(user_report or {}, dict):
        raise MovementCoachingError("Opažanja in uporabnikovo poročilo morata biti ločena objekta.")
    return {
        "assessment_version": ASSESSMENT_VERSION,
        "movement_pattern": pattern,
        "task_id": PATTERN_DEFINITIONS[pattern]["task_id"],
        "equipment": list(equipment or []),
        "implement_variant": implement_variant,
        "load": load,
        "load_unit": load_unit,
        "camera_views": list(camera_views or []),
        "capture_quality": capture_quality,
        "observations": deepcopy(observations or {}),
        "confidence": confidence,
        "limitations": list(limitations or []),
        "user_report": deepcopy(user_report or {}),
        "decision": decision,
        "selected_learning_method": selected_learning_method,
        "selected_exercise_id": selected_exercise_id,
        "decision_reason": decision_reason,
        "is_diagnosis": False,
    }
