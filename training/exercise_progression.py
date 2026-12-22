"""Exercise-by-exercise progression from recorded training performance.

Recommendations are deterministic, explainable and conservative. They do not
diagnose, estimate 1RM, or invent a load that the user did not record.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from training.catalogue import get_exercise


def _set_localized_field(prescription, key, sl_text, en_text):
    prescription[key] = sl_text
    prescription[f"{key}_sl"] = sl_text
    prescription[f"{key}_en"] = en_text


def _append_adjustment_note(prescription, sl_text, en_text):
    existing_sl = prescription.get("adjustment_note_sl") or prescription.get("adjustment_note") or ""
    existing_en = prescription.get("adjustment_note_en") or ""
    _set_localized_field(
        prescription,
        "adjustment_note",
        " ".join(value for value in (existing_sl, sl_text) if value).strip(),
        " ".join(value for value in (existing_en, en_text) if value).strip(),
    )


LEVEL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2}
GOAL_COMPATIBILITY = {
    "strength_hypertrophy": {"strength", "hypertrophy", "general_fitness"},
    "fat_loss": {"strength", "hypertrophy", "general_fitness", "functional"},
    "functional": {"functional", "general_fitness", "strength", "hypertrophy"},
    "strength": {"strength", "general_fitness"},
    "hypertrophy": {"hypertrophy", "general_fitness"},
}


def _next_progression_variant(exercise_id, profile, ready_patterns=None):
    """Choose one explicitly linked next variant that fits this user's actual equipment and level."""
    current = get_exercise(exercise_id)
    if not isinstance(current, dict) or not isinstance(profile, dict):
        return None
    # Heel elevation can be a necessary ankle-mobility accommodation or an
    # intentional quadriceps-bias choice. Never remove it automatically unless
    # the user explicitly confirms that the support is no longer needed.
    if (
        exercise_id == "heel_elevated_squat"
        and profile.get("heel_elevation_no_longer_needed") is not True
    ):
        return None
    equipment_value = profile.get("equipment")
    available = set(equipment_value) if isinstance(equipment_value, (list, tuple, set)) else set()
    available.add("bodyweight")
    experience = profile.get("experience", "beginner")
    level_rank = LEVEL_RANK.get(experience, 0)
    goal = profile.get("goal")
    compatible_goals = GOAL_COMPATIBILITY.get(goal, {goal} if isinstance(goal, str) else set())
    ready_patterns = set(ready_patterns or [])
    current_role = current.get("training_role")
    if current_role == "skill":
        return None
    allowed_target_roles = {current_role}
    if current_role == "mobility":
        allowed_target_roles.add("main")

    for target_id in current.get("progression_ids", []):
        # One-arm row variants are legacy-only and must never be surfaced as a
        # progression or demonstration dependency in ATENA.
        if target_id in {"one_arm_row", "kettlebell_one_arm_row"}:
            continue
        target = get_exercise(target_id)
        if not isinstance(target, dict):
            continue
        target_review = target.get("guidance_review", {}).get("en", {})
        if (
            target.get("catalogue_status") != "active"
            or target.get("review_status_en") not in {"reviewed", "approved"}
            or target.get("technique_review_status") not in {"reviewed", "approved"}
            or target.get("safety_review_status") not in {"reviewed", "approved"}
            or target_review.get("status") not in {"reviewed", "approved"}
        ):
            continue
        if target.get("training_role") not in allowed_target_roles or target.get("pattern") != current.get("pattern"):
            continue
        if compatible_goals and not (compatible_goals & set(target.get("goals", []))):
            continue
        if LEVEL_RANK.get(target.get("level"), 99) > level_rank:
            continue
        # A unilateral hinge adds a meaningful single-leg balance demand.
        # A unilateral/asymmetrically loaded squat (e.g. one-arm front-rack
        # squat) remains a squat progression and must not be blocked by an
        # unrelated lunge-readiness flag. The caller separately gates automatic
        # application on readiness for the current movement pattern.
        if target.get("unilateral") and target.get("pattern") == "hinge" and "lunge" not in ready_patterns:
            continue
        required = set(target.get("equipment", []))
        optional = set(target.get("equipment_any", []))
        required_setup = set(target.get("required_setup", []))
        if not required.issubset(available):
            continue
        if optional and not (optional & available):
            continue
        if not required_setup.issubset(available):
            continue
        return target
    return None


def _ordered_sessions(sessions):
    valid = []
    for item in sessions if isinstance(sessions, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("session"), dict):
            continue
        try:
            day = date.fromisoformat(item.get("session_date", ""))
        except (TypeError, ValueError):
            continue
        valid.append((day, item["session"]))
    return sorted(valid, key=lambda row: row[0], reverse=True)


def _exercise_observation(exercise, session, day):
    if not isinstance(exercise, dict) or not isinstance(exercise.get("exercise_id"), str):
        return None
    sets = exercise.get("set_results")
    if not isinstance(sets, list) or not sets:
        sets = []
    reps = []
    work = []
    loads = []
    rirs = []
    for item in sets:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("reps"), int) and not isinstance(item.get("reps"), bool):
            reps.append(item["reps"])
        if isinstance(item.get("work_seconds"), int) and not isinstance(item.get("work_seconds"), bool):
            work.append(item["work_seconds"])
        if isinstance(item.get("load_kg"), (int, float)) and not isinstance(item.get("load_kg"), bool):
            loads.append(float(item["load_kg"]))
        if isinstance(item.get("rir"), int) and not isinstance(item.get("rir"), bool):
            rirs.append(item["rir"])

    if not sets:
        if isinstance(exercise.get("reps_completed"), int):
            reps = [exercise["reps_completed"]]
        if isinstance(exercise.get("work_seconds_completed"), int):
            work = [exercise["work_seconds_completed"]]
        if isinstance(exercise.get("load_kg"), (int, float)):
            loads = [float(exercise["load_kg"])]
        if isinstance(exercise.get("rir"), int):
            rirs = [exercise["rir"]]

    catalogue_item = get_exercise(exercise["exercise_id"]) or {}
    effective_difficulty = session.get("difficulty", "unknown")
    if (
        session.get("difficulty_scope") == "exercise"
        and session.get("affected_exercise_id") != exercise["exercise_id"]
        and effective_difficulty == "hard"
    ):
        # A hard rating caused by one named exercise must not suppress
        # progression evidence for every other exercise in the same session.
        effective_difficulty = "moderate"
    return {
        "date": day.isoformat(),
        "exercise_id": exercise["exercise_id"],
        "pattern": catalogue_item.get("pattern"),
        "loading_mode": catalogue_item.get("loading_mode"),
        "reps": reps,
        "work_seconds": work,
        "loads": loads,
        "rirs": rirs,
        # Only set-by-set feedback is sufficient for individual progression.
        # Legacy session summaries cannot prove that every set met the target.
        "rir_complete": bool(sets) and len(rirs) == len(sets),
        "reps_complete": bool(sets) and len(reps) == len(sets),
        "loads_complete": bool(sets) and len(loads) == len(sets),
        "work_complete": bool(sets) and len(work) == len(sets),
        "sets_complete": (
            exercise.get("planned_sets") is None
            or (len(sets) if sets else exercise.get("sets_completed")) == exercise.get("planned_sets")
        ),
        "planned_sets": exercise.get("planned_sets"),
        "target_reps_min": exercise.get("target_reps_min"),
        "target_reps_max": exercise.get("target_reps_max"),
        "target_rir": (
            exercise.get("target_rir")
            if isinstance(exercise.get("target_rir"), int)
            and not isinstance(exercise.get("target_rir"), bool)
            and 1 <= exercise.get("target_rir") <= 10
            else 3
        ),
        "target_work_seconds": exercise.get("target_work_seconds"),
        "execution_quality": exercise.get("execution_quality", "unknown"),
        "tempo_control": exercise.get("tempo_control", "unknown"),
        "range_control": exercise.get("range_control", "unknown"),
        "tempo_target": exercise.get("tempo_target"),
        "difficulty": effective_difficulty,
        "recovery": session.get("recovery", "unknown"),
        "completed": session.get("completed") is True,
    }


def _valid_range(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _classify(history):
    latest = history[0]
    latest_rir = min(latest["rirs"]) if latest["rirs"] else None
    latest_reps = latest["reps"]
    latest_work = latest["work_seconds"]

    if latest["tempo_control"] == "not_followed":
        return "technique_review", "Predpisanega tempa nisi mogel ohraniti. Ne stopnjuj obremenitve; najprej izberi breme, pri katerem lahko nadzoruješ celoten predpisani tempo."
    if latest["tempo_control"] == "inconsistent":
        return "hold", "Tempo je bil v delu ponovitev neenakomeren. Ohrani trenutni odmerek in najprej utrdi predpisani ritem."
    if latest["tempo_control"] not in {"followed", "not_applicable"}:
        return "collect_data", "Nadzor predpisanega tempa še ni ocenjen. Pred progresijo zberi vsaj dve primerljivi izvedbi z zabeleženim tempom."
    if latest["execution_quality"] == "needs_attention":
        return "technique_review", "Tehnika oziroma nadzor izvedbe potrebuje pozornost. Za zdaj ne povečuj obremenitve; najprej utrdi kakovost izvedbe."
    if latest["execution_quality"] != "controlled":
        return "collect_data", "Kakovost izvedbe še ni bila potrjena kot nadzorovana. Pred progresijo zberi zanesljivo oceno izvedbe."
    if latest["range_control"] == "compensated":
        return "technique_review", "Pri zadnji izvedbi si izgubil nadzor amplitude ali uporabil kompenzacijo. Ne stopnjuj; najprej utrdi nadzorovan obseg."
    if latest["range_control"] == "reduced":
        return "hold", "Uporabil si manjšo amplitudo od načrtovane. Ohrani trenutno različico in najprej potrdi stabilen, načrtovan obseg."
    if latest["range_control"] not in {"maintained", "not_applicable"}:
        return "collect_data", "Nadzor amplitude še ni ocenjen. Pred progresijo zabeleži, ali si ohranil načrtovan obseg brez kompenzacij."
    if latest["difficulty"] == "hard" or latest["recovery"] == "poor":
        if (
            latest_rir is not None
            and latest_rir <= 1
            and latest_rir < latest.get("target_rir", 3)
        ):
            return "reduce_dose", "Zadnja izvedba je bila zahtevnejša od ciljnega RIR. Naslednjič ohrani vajo, vendar zmanjšaj obremenitev ali ciljne ponovitve za majhen korak."
        return "hold", "Zadnji trening ali regeneracija sta bila zahtevna. Ohrani odmerek te vaje in počakaj na boljši odziv."
    if (
        latest_rir is not None
        and latest_rir <= 1
        and latest_rir < latest.get("target_rir", 3)
    ):
        return "reduce_dose", "V vsaj eni seriji je bil dosežen manjši RIR od predpisanega cilja. Naslednjič zmanjšaj obremenitev ali ciljne ponovitve; serij še ne dodajaj."
    if len(history) < 2:
        return "collect_data", "Za individualno progresijo je za zdaj premalo primerljivih izvedb. Ohrani načrt in zabeleži še naslednji odziv."
    previous = history[1]
    if previous["tempo_control"] == "not_followed":
        return "technique_review", "V prejšnji izvedbi predpisan tempo ni bil ohranjen. Pred progresijo ga potrdi v naslednjem treningu."
    if previous["tempo_control"] == "inconsistent":
        return "hold", "V prejšnji izvedbi je bil tempo neenakomeren. Najprej potrdi dve zaporedni enakomerni izvedbi."
    if previous["tempo_control"] not in {"followed", "not_applicable"}:
        return "collect_data", "V prejšnji izvedbi manjka ocena nadzora tempa. Potrebna je še ena primerljiva, ocenjena izvedba."
    if latest["tempo_control"] != previous["tempo_control"] or latest["tempo_target"] != previous["tempo_target"]:
        return "hold", "Predpisani tempo se je med zadnjima izvedbama spremenil. Najprej zberi dve primerljivi izvedbi z enakim tempom."
    if previous["execution_quality"] == "needs_attention":
        return "technique_review", "Prejšnja izvedba je zahtevala več nadzora. Najprej potrdi kakovostno izvedbo, nato ponovno oceni progresijo."
    if previous["execution_quality"] != "controlled":
        return "collect_data", "V prejšnjem treningu kakovost izvedbe ni bila potrjena. Potrebna je še ena zanesljivo ocenjena izpostavitev."
    if previous["range_control"] == "compensated":
        return "technique_review", "Tudi prejšnja izvedba je vsebovala kompenzacijo amplitude. Pred progresijo ponovno utrdi nadzor."
    if previous["range_control"] == "reduced":
        return "hold", "V prejšnji izvedbi je bila uporabljena manjša amplituda od načrtovane. Najprej potrdi dve primerljivi izvedbi v načrtovanem obsegu."
    if previous["range_control"] not in {"maintained", "not_applicable"}:
        return "collect_data", "V prejšnji izvedbi manjka ocena nadzora amplitude."
    if latest["range_control"] != previous["range_control"]:
        return "hold", "Nadzor amplitude se je med zadnjima izvedbama razlikoval. Najprej zberi dve primerljivi izvedbi."
    if previous["difficulty"] == "hard" or previous["recovery"] == "poor":
        return "hold", "Prejšnji odziv ni bil dovolj stabilen za progresijo. Ohrani odmerek in preveri naslednjo kakovostno izvedbo."
    if (
        not latest["rirs"] or not previous["rirs"]
        or not latest["rir_complete"] or not previous["rir_complete"]
    ):
        return "collect_data", "Manjka zanesljiva ocena RIR za vsako serijo v obeh zadnjih izvedbah. Brez popolnih podatkov ne bom sklepal, da je progresija upravičena."
    if not isinstance(latest["planned_sets"], int) or isinstance(latest["planned_sets"], bool) or latest["planned_sets"] < 1:
        return "collect_data", "Manjka zanesljiv podatek o načrtovanem številu serij. Pred progresijo ga je treba potrditi."
    if not isinstance(previous["planned_sets"], int) or isinstance(previous["planned_sets"], bool) or previous["planned_sets"] < 1:
        return "collect_data", "V prejšnji izvedbi manjka podatek o načrtovanem številu serij. Potrebna je še ena primerljiva izvedba."
    if latest["planned_sets"] != previous["planned_sets"]:
        return "hold", "Načrtovano število serij se je med zadnjima izvedbama spremenilo. Najprej utrdi enak obseg v dveh primerljivih izvedbah."
    if not latest["sets_complete"] or not previous["sets_complete"]:
        return "hold", "V eni od zadnjih izvedb ni bilo zabeleženih vseh načrtovanih serij. Najprej preveri razlog in utrdi načrtovani odmerek."
    latest_target_rir = latest.get("target_rir", 3)
    previous_target_rir = previous.get("target_rir", 3)
    if latest_target_rir != previous_target_rir:
        return "hold", "Ciljna rezerva ponovitev se je med zadnjima izvedbama spremenila. Najprej zberi dve primerljivi izvedbi."
    required_rir = latest_target_rir
    if min(latest["rirs"]) < required_rir or min(previous["rirs"]) < required_rir:
        return "hold", (
            f"RIR mora biti v vsaki seriji najmanj {required_rir}; " 
            "v dveh primerljivih treningih. Ohrani trenutno obremenitev in obseg."
        )
    if latest["difficulty"] not in {"easy", "moderate"} or previous["difficulty"] not in {"easy", "moderate"}:
        return "hold", "Splošna zahtevnost treninga ne potrjuje še dveh stabilnih izpostavitev. Ohrani trenutno dozo."
    if latest["recovery"] == "poor" or previous["recovery"] == "poor":
        return "hold", "Regeneracija ni bila ustrezna v obeh zadnjih izpostavitvah. Progresijo zadrži."

    # Exercises that require external resistance cannot progress from reps
    # alone: without per-set load records, two sessions are not comparable.
    # Bodyweight/fixed-environment exercises may still use a rep-first path.
    if latest.get("loading_mode") == "external_load" and (
        not latest["loads"] or not previous["loads"]
        or not latest["loads_complete"] or not previous["loads_complete"]
        or any(load <= 0 for load in latest["loads"] + previous["loads"])
    ):
        return "collect_data", "Pri tej vaji mora biti uporabljeno breme pozitivno in zabeleženo za vsako serijo v obeh izvedbah. Manjkajoča ali ničelna teža ne omogoča zanesljive primerjave ali progresije."

    # Load must remain comparable for every rep-based progression, not only
    # when the user reaches the top of the rep range.
    if latest["loads"] or previous["loads"]:
        if not latest["loads_complete"] or not previous["loads_complete"]:
            return "collect_data", "Obremenitev ni zabeležena za vsako serijo v obeh izvedbah. Pred progresijo potrebujeva popolne podatke."
        if len(latest["loads"]) != len(previous["loads"]) or any(
            current != prior for current, prior in zip(latest["loads"], previous["loads"])
        ):
            return "hold", "Obremenitev v posameznih serijah se je spremenila. Najprej utrdi enako obremenitev v dveh primerljivih izvedbah."

    target_min = latest["target_reps_min"]
    target_max = latest["target_reps_max"]
    if target_min is not None and target_max is not None:
        if not latest["reps_complete"] or not previous["reps_complete"]:
            return "collect_data", "Manjkajo dejanske ponovitve za vsako serijo v eni od zadnjih izvedb."
        if (
            previous["target_reps_min"] != target_min
            or previous["target_reps_max"] != target_max
        ):
            return "hold", "Ciljno območje ponovitev se je med izvedbama spremenilo. Najprej zberi dve primerljivi izvedbi."
        previous_reps = previous["reps"]
        if not latest_reps or not previous_reps:
            return "collect_data", "Za primerjavo manjka dejansko število ponovitev v eni od zadnjih izvedb."
        if (
            not all(value >= target_min for value in previous_reps)
            or not all(value >= target_min for value in latest_reps)
        ):
            return "hold", "Spodnja meja načrtovanega območja še ni bila dosežena v obeh zadnjih izvedbah. Ohrani trenutni odmerek."
        latest_at_top = all(value >= target_max for value in latest_reps)
        previous_at_top = all(value >= target_max for value in previous_reps)
        if latest_at_top and not previous_at_top:
            return "hold", "Zgornjo mejo si dosegel šele v zadnji izvedbi. Pred dvigom obremenitve jo potrdi še enkrat."
        if latest_at_top and previous_at_top:
            if latest["loads"] and previous["loads"]:
                return "increase_load", "Zgornjo mejo ponovitev si dosegel v vseh serijah v dveh zaporednih izvedbah z zahtevano rezervo ponovitev. Naslednjič lahko poskusiš najmanjši razpoložljivi dvig obremenitve; serije in ponovitve ohrani."
            if not latest["loads"] and not previous["loads"]:
                return "progress_variation", "Zgornjo mejo ponovitev si dosegel v obeh izvedbah z ustrezno rezervo. Če zunanja obremenitev ni na voljo, izberi le majhen korak zahtevnejše različice."
            return "collect_data", "Za primerjavo obremenitve manjka podatek iz ene od zadnjih izvedb."
        if any(current < prior for current, prior in zip(latest_reps, previous_reps)):
            return "hold", "Ponovitve v zadnji izvedbi še niso bile stabilne glede na prejšnjo. Ohrani trenutni odmerek."
        return "add_repetitions", "Dve zaporedni kakovostni izvedbi z doseženo ciljno rezervo ponovitev in spodnjo mejo dopuščata majhen korak: naslednjič dodaj eno ponovitev na serijo, obremenitev in število serij pa ohrani."

    target_work = latest["target_work_seconds"]
    if target_work is not None:
        if latest["pattern"] not in {"mobility", "mobility_stretch", "trunk_stability", "anti_rotation", "balance"}:
            return "collect_data", "Časovni interval potrebuje še podatek o intenzivnosti oziroma tempu. Samo daljši čas ni dovolj za varno progresijo aerobne ali kondicijske naloge."
        if not latest["work_complete"] or not previous["work_complete"]:
            return "collect_data", "Manjka dejansko trajanje za vsako serijo v eni od zadnjih izvedb."
        if previous["target_work_seconds"] != target_work:
            return "hold", "Ciljno trajanje se je med izvedbama spremenilo. Najprej zberi dve primerljivi izvedbi."
        if (
            latest_work and previous["work_seconds"]
            and all(value >= target_work for value in latest_work)
            and all(value >= target_work for value in previous["work_seconds"])
        ):
            return "increase_work_time", "Načrtovano trajanje si dosegel v obeh izvedbah z ustrezno rezervo. Naslednjič podaljšaj delo za majhen korak, ostale spremenljivke ohrani."
        return "hold", "Načrtovano trajanje še ni bilo doseženo v obeh zadnjih izvedbah. Ohrani trenutni odmerek."
    return "collect_data", "Manjka primerljiv načrt ponovitev ali trajanja. Pred individualno progresijo zberi popolne podatke."


def recommend_exercise_progression(sessions):
    """Return one independently reasoned recommendation per exercise ID."""
    ordered = _ordered_sessions(sessions)
    # A complete mild/stable localized report affects only its named exercise.
    # Any legacy, incomplete or acute report retains the conservative global hold.
    symptom_details = []
    stop_symptomatic_ids = set()
    restoring_symptomatic_ids = set()
    seen_symptom_exercises = set()
    for event_index, (_, session) in enumerate(ordered[:3]):
        if session.get("discomfort_reported") is not True:
            continue
        detail = session.get("discomfort_details")
        complete = (
            isinstance(detail, dict)
            and isinstance(detail.get("exercise_id"), str)
            and isinstance(detail.get("pain_during"), int)
            and not isinstance(detail.get("pain_during"), bool)
            and 0 <= detail["pain_during"] <= 10
            and isinstance(detail.get("worsened"), bool)
            and isinstance(detail.get("tolerated"), bool)
            and isinstance(detail.get("acute_warning_signs"), list)
        )
        if not complete:
            affected_ids = {
                exercise["exercise_id"]
                for _, item in ordered[:3]
                for exercise in item.get("exercises", [])
                if isinstance(exercise, dict) and isinstance(exercise.get("exercise_id"), str)
            }
            return [{
                "exercise_id": exercise_id,
                "decision": "pause_and_review",
                "exposures_recorded": 0,
                "reason": "Poročilo o nelagodju ni popolno ali ga ni mogoče povezati z eno vajo. Pred progresijo je potrebna razjasnitev.",
            } for exercise_id in sorted(affected_ids)]

        exercise_id = detail["exercise_id"]
        # Only the newest symptom report for an exercise governs its current
        # adaptation state. Older reports must not override a newer recovery.
        if exercise_id in seen_symptom_exercises:
            continue
        seen_symptom_exercises.add(exercise_id)

        mild_tolerated = (
            detail["pain_during"] <= 4
            and detail["worsened"] is False
            and detail["tolerated"] is True
            and detail["acute_warning_signs"] == []
            and {"reduced_load", "slow_tempo"}.issubset(set(detail.get("modifications_applied", [])))
            and bool({"reduced_range", "range_within_tolerance"} & set(detail.get("modifications_applied", [])))
        )
        if mild_tolerated:
            # Two later completed exposures of this same exercise without a
            # renewed symptom report permit one controlled restoration step.
            symptom_free_followups = 0
            for _, newer_session in ordered[:event_index]:
                if newer_session.get("completed") is not True:
                    continue
                newer_exercises = newer_session.get("exercises", [])
                if not isinstance(newer_exercises, list):
                    continue
                performed = any(
                    isinstance(item, dict) and item.get("exercise_id") == exercise_id
                    for item in newer_exercises
                )
                if not performed:
                    continue
                newer_detail = newer_session.get("discomfort_details")
                if (
                    newer_session.get("discomfort_reported") is True
                    and isinstance(newer_detail, dict)
                    and newer_detail.get("exercise_id") == exercise_id
                ):
                    continue
                symptom_free_followups += 1
            if symptom_free_followups >= 2:
                restoring_symptomatic_ids.add(exercise_id)
            else:
                symptom_details.append(detail)
        else:
            stop_symptomatic_ids.add(exercise_id)

    symptomatic_ids = {detail["exercise_id"] for detail in symptom_details}

    targeted_difficulty_ids = {
        session.get("affected_exercise_id")
        for _, session in ordered[:3]
        if (
            session.get("difficulty") == "hard"
            and session.get("difficulty_scope") == "exercise"
            and isinstance(session.get("affected_exercise_id"), str)
        )
    }

    by_exercise = defaultdict(list)
    for day, session in ordered:
        if session.get("completed") is not True:
            continue
        exercises = session.get("exercises", [])
        if not isinstance(exercises, list):
            continue
        seen_in_session = set()
        for exercise in exercises:
            observation = _exercise_observation(exercise, session, day)
            if observation and observation["exercise_id"] not in seen_in_session:
                seen_in_session.add(observation["exercise_id"])
                by_exercise[observation["exercise_id"]].append(observation)

    recommendations = []
    for exercise_id, observations in sorted(by_exercise.items()):
        history = observations[:3]
        decision, reason = _classify(history)
        latest = history[0]
        recommendations.append({
            "exercise_id": exercise_id,
            "pattern": latest.get("pattern"),
            "decision": decision,
            "exposures_recorded": len(observations),
            "recent_rir_min": min(latest["rirs"]) if latest["rirs"] else None,
            "recent_load_kg": round(sum(latest["loads"]) / len(latest["loads"]), 2) if latest["loads"] else None,
            "recent_reps": latest["reps"],
            "recent_range_control": latest.get("range_control"),
            "recent_tempo_control": latest.get("tempo_control"),
            "recent_execution_quality": latest.get("execution_quality"),
            "recent_tempo_target": latest.get("tempo_target"),
            "reason": reason,
        })
    for item in recommendations:
        if item["exercise_id"] in stop_symptomatic_ids:
            item["decision"] = "stop_symptomatic_exposure"
            item["reason"] = (
                "Pri tej vaji so bili zabeleženi opozorilni, stopnjujoči se ali nesprejemljivi "
                "simptomi. Vajo izpusti do ustrezne razjasnitve; ob akutnih ali izrazitih znakih "
                "poišči strokovno oceno. Druge vaje se presojajo ločeno."
            )
        elif item["exercise_id"] in symptomatic_ids:
            item["decision"] = "modify_symptomatic_exposure"
            item["reason"] = (
                "Pri tej vaji je bilo zabeleženo blago, stabilno in sprejemljivo nelagodje. "
                "Naslednjič največ 2 seriji, najmanj 4 ponovitve v rezervi, tempo 4–1–2–0 "
                "in samo neboleč oziroma trenutno toleriran obseg. Breme zmanjšaj; ne stopnjuj."
            )
        elif item["exercise_id"] in restoring_symptomatic_ids:
            item["decision"] = "restore_symptomatic_exposure"
            item["reason"] = (
                "Po zadnjem blagem nelagodju sta sledili dve zaključeni izvedbi te vaje brez ponovnega poročila o simptomih. "
                "Postopno vrni običajni predpisani tempo, vendar za zdaj ohrani največ 2 seriji in najmanj 4 ponovitve v rezervi. "
                "Bremena ali amplitude še ne stopnjuj samodejno."
            )
        exercise = get_exercise(item["exercise_id"])
        item["exercise_name"] = exercise.get("name") if isinstance(exercise, dict) else item["exercise_id"]
        item["exercise_name_en"] = (
            exercise.get("name_en") or exercise.get("name") or item["exercise_id"]
            if isinstance(exercise, dict) else item["exercise_id"]
        )
        if item["exercise_id"] in targeted_difficulty_ids:
            item["decision"] = "hold"
            item["reason"] = (
                "V zadnjem obdobju je bila visoka zahtevnost pripisana tej vaji. "
                "Ne stopnjuj je, dokler ne preveriš izvedbe in ustreznega odmerka. "
                "Ostale vaje se presojajo ločeno."
            )
    return recommendations


def apply_exercise_progression(program, recommendations, *, profile=None, capacity_ready_patterns=None):
    """Apply exercise-specific progression, modification, or omission guidance.

    A variant is changed only when the profile, explicit catalogue link, equipment,
    experience level and two-exposure capacity gate all agree.
    """
    if not isinstance(program, dict) or not isinstance(program.get("sessions"), list):
        return program
    by_id = {
        item.get("exercise_id"): item
        for item in recommendations
        if isinstance(item, dict) and isinstance(item.get("exercise_id"), str)
    }
    for session in program["sessions"]:
        if not isinstance(session, dict) or not isinstance(session.get("exercises"), list):
            continue
        retained = []
        excluded = list(session.get("excluded_exercises", [])) if isinstance(session.get("excluded_exercises"), list) else []
        for exercise in session["exercises"]:
            if not isinstance(exercise, dict):
                retained.append(exercise)
                continue
            recommendation = by_id.get(exercise.get("exercise_id"))
            if not recommendation:
                retained.append(exercise)
                continue
            decision = recommendation.get("decision")
            note = recommendation.get("reason", "")
            if decision == "stop_symptomatic_exposure":
                excluded.append({
                    "exercise_id": exercise.get("exercise_id"),
                    "name": exercise.get("name") or recommendation.get("exercise_name") or exercise.get("exercise_id"),
                    "reason": note or "Vaja je začasno izpuščena do ustrezne razjasnitve simptomov.",
                })
                continue

            prescription = exercise.get("prescription")
            if not isinstance(prescription, dict):
                retained.append(exercise)
                continue
            if decision == "restore_symptomatic_exposure":
                # Restore one element of the normal prescription only after
                # two completed, symptom-free exposures. Keep volume capped
                # and effort submaximal; kilograms and ROM are never invented.
                if isinstance(prescription.get("sets"), int):
                    prescription["sets"] = min(2, prescription["sets"])
                prescription["rir"] = max(
                    4,
                    prescription.get("rir", 4) if isinstance(prescription.get("rir", 4), int) else 4,
                )
                _set_localized_field(
                    prescription, "load_guidance",
                    "Po dveh izvedbah brez ponovnega nelagodja se vrni na običajni predpisani tempo. Za zdaj ohrani največ 2 seriji, najmanj 4 ponovitve v rezervi in trenutno breme. Ne povečuj hkrati bremena, ponovitev ali serij.",
                    "After two exposures without recurring discomfort, return to the programme's prescribed tempo. For now, keep no more than 2 sets, at least 4 reps in reserve and the current load. Do not increase load, reps or sets together.",
                )
                _set_localized_field(
                    prescription, "symptom_range_guidance",
                    "Ohrani trenutno toleriran obseg gibanja. Amplitudo razširi šele, ko jo lahko ponovljivo nadzoruješ brez ponovnega nelagodja.",
                    "Keep the currently tolerated range of motion. Expand the range only when you can control it repeatedly without recurring discomfort.",
                )
            elif decision == "modify_symptomatic_exposure":
                if isinstance(prescription.get("sets"), int):
                    prescription["sets"] = min(2, prescription["sets"])
                elif isinstance(exercise.get("sets"), int):
                    exercise["sets"] = min(2, exercise["sets"])
                prescription["rir"] = max(
                    4,
                    prescription.get("rir", 4) if isinstance(prescription.get("rir", 4), int) else 4,
                )
                prescription["tempo"] = "4–1–2–0"
                _set_localized_field(
                    prescription, "load_guidance",
                    "Zmanjšaj breme glede na zadnjo izvedbo; izberi obremenitev, pri kateri ohraniš nadzor in najmanj 4 ponovitve v rezervi. ATENA kilogramov ne spreminja samodejno.",
                    "Reduce the load from the last session. Choose a weight that preserves control and leaves at least 4 reps in reserve. ATENA does not change kilograms automatically.",
                )
                _set_localized_field(
                    prescription, "symptom_range_guidance",
                    "Uporabi samo trenutno toleriran obseg gibanja; ob stopnjevanju ali nesprejemljivosti simptoma prekini vajo.",
                    "Use only the currently tolerated range of motion. Stop the exercise if symptoms increase or become unacceptable.",
                )
            elif decision in {"technique_review", "hold"} and recommendation.get("recent_tempo_control") in {
                "not_followed", "inconsistent"
            }:
                # A failed tempo is a dose-control signal, not a reason to
                # invent a new tempo. Keep the target and reduce external load
                # only as much as needed to regain the prescribed rhythm.
                _set_localized_field(
                    prescription, "load_guidance",
                    "Pri trenutnem bremenu tempa nisi mogel/-la zanesljivo ohraniti. Naslednjič nekoliko zmanjšaj breme in ohrani isti predpisani tempo ter amplitudo. Ne povečuj hkrati ponovitev ali serij. Če vaje brez zunanjega bremena še vedno ne moreš nadzorovati, izberi lažjo preverjeno različico istega gibalnega vzorca.",
                    "The current load did not allow you to maintain the prescribed tempo reliably. Reduce the load slightly next time while keeping the same tempo and range. Do not increase reps or sets at the same time. If a bodyweight exercise is still difficult to control, choose an easier verified variation of the same movement pattern.",
                )
            elif decision == "technique_review" and recommendation.get("recent_execution_quality") == "needs_attention":
                _set_localized_field(
                    prescription, "load_guidance",
                    "Kakovost izvedbe potrebuje dodatni nadzor. Ne stopnjuj. Najprej ohrani isti gibalni vzorec in tempo; po potrebi zmanjšaš breme za en majhen korak. Če nadzora ne moreš ponovno vzpostaviti, uporabi lažjo preverjeno različico.",
                    "Execution quality needs attention. Do not progress. Keep the same movement pattern and tempo; reduce the load by one small step if needed. If control is still not reliable, use an easier verified variation.",
                )
            elif decision == "add_repetitions":
                reps = prescription.get("reps", "")
                parts = [int(value) for value in str(reps).split("–") if value.isdigit()]
                if len(parts) == 2 and parts[0] < parts[1]:
                    # Advance the lower bound by exactly one rep while
                    # preserving the exercise's upper target. Never collapse
                    # a range (e.g. 12–20 or 6–8) into a single target.
                    next_min = min(parts[0] + 1, parts[1])
                    prescription["reps"] = f"{next_min}–{parts[1]}"
                    _append_adjustment_note(
                        prescription,
                        "V dveh primerljivih kakovostnih izvedbah si ohranil/-a predpisani RIR in nadzor. Spodnja meja se poveča za eno ponovitev na serijo; število serij, breme in tempo ostanejo nespremenjeni.",
                        "Across two comparable high-quality exposures, you maintained the target RIR and control. The lower rep target increases by one rep per set; sets, load and tempo remain unchanged.",
                    )
            elif decision == "reduce_dose":
                reps = prescription.get("reps", "")
                parts = [int(value) for value in str(reps).split("–") if value.isdigit()]
                if len(parts) == 2:
                    low, high = parts
                    prescription["reps"] = f"{max(1, low - 1)}–{max(1, high - 1)}"
                    if prescription.get("rir") is not None:
                        prescription["rir"] = max(3, prescription["rir"])
                    prescription["rest_seconds"] = min(300, prescription.get("rest_seconds", 0) + 30)
                    _append_adjustment_note(
                        prescription,
                        "Odziv je bil zahtevnejši od ciljnega. Naslednjič zmanjšaš cilj za eno ponovitev na serijo in podaljšaš odmor; serij ne dodajaj. Če je težava v bremenu, ga zmanjšaš za najmanjši razpoložljivi korak.",
                        "The response was harder than intended. Reduce the target by one rep per set and extend rest; do not add sets. If load contributed, reduce it by the smallest available increment.",
                    )
            elif decision == "increase_work_time" and isinstance(prescription.get("work_seconds"), int):
                current_seconds = prescription["work_seconds"]
                increment = max(5, int(round(current_seconds * 0.05)))
                prescription["work_seconds"] = min(1800, current_seconds + increment)
                _append_adjustment_note(
                    prescription,
                    "Po dveh primerljivih kakovostnih izpostavitvah se trajanje poveča za majhen korak. Intenzivnost, tehnika in druge spremenljivke ostanejo nespremenjene.",
                    "After two comparable high-quality exposures, work duration increases by a small step. Intensity, technique and all other variables remain unchanged.",
                )
            elif decision == "increase_load":
                current_load = recommendation.get("recent_load_kg")
                load_text = (
                    f"Zgornjo mejo ponovitev si dosegel/-la v dveh zaporednih kakovostnih izpostavitvah pri približno {current_load:g} kg. "
                    if isinstance(current_load, (int, float)) and not isinstance(current_load, bool)
                    else "Zgornjo mejo ponovitev si dosegel/-la v dveh zaporednih kakovostnih izpostavitvah. "
                )
                parts = [int(value) for value in str(prescription.get("reps", "")).split("–") if value.isdigit()]
                restart_guidance_sl = "Ohrani predpisani razpon ponovitev."
                restart_guidance_en = "Keep the prescribed repetition range."
                if len(parts) == 2:
                    # Restart near the lower end of this exercise's actual
                    # target range; never assume that every exercise uses 10–15.
                    current_low, high = parts
                    # Restart near 10 only when that value belongs to the
                    # current range. Never prescribe below the exercise's
                    # existing minimum or collapse a short range.
                    restart_floor = min(10, max(1, high - 2))
                    low = max(current_low, restart_floor)
                    prescription["reps"] = f"{low}–{high}"
                    restart_guidance_sl = (
                        f"Začni pri {low} ponovitvah v vsaki seriji in postopno gradi do {high}."
                    )
                    restart_guidance_en = (
                        f"Start at {low} reps per set and gradually build toward {high}."
                    )
                _set_localized_field(
                    prescription, "load_guidance",
                    load_text
                    + restart_guidance_sl + " "
                    + "Uporabi najmanjši razpoložljivi dvig bremena; ATENA kilogramov ne določa ali spreminja samodejno. "
                    + "Če bi najmanjši skok porušil tehniko ali predpisano rezervo, obdrži trenutno breme.",
                    "You reached the top of the rep range in two consecutive high-quality exposures. "
                    + restart_guidance_en + " "
                    + "Use the smallest available load increase; ATENA does not invent or automatically change kilograms. Keep the current load if the smallest jump compromises technique or the prescribed reserve.",
                )
                prescription["adjustment_note"] = (
                    (prescription.get("adjustment_note", "") + " ") + prescription["load_guidance"]
                ).strip()
            elif decision == "progress_variation":
                # Preserve localized tempo instructions on every progression
                # response, including paths without a verified next variant.
                tempo = prescription.get("tempo", "2–1–1–0")
                parts = [part.strip() for part in str(tempo).replace("-", "–").split("–")]
                if len(parts) == 4 and all(part.isdigit() for part in parts):
                    down, bottom, up, top = (int(part) for part in parts)
                    sl_tempo = (
                        f"Tempo {tempo}: {down} s spuščanje, {bottom} s nadzor v spodnjem položaju, "
                        f"{up} s dvig, {top} s premor na vrhu."
                    )
                    en_tempo = (
                        f"Tempo {tempo}: {down} s lowering, {bottom} s controlled pause at the bottom, "
                        f"{up} s lifting, {top} s pause at the top."
                    )
                    _set_localized_field(prescription, "tempo_description", sl_tempo, en_tempo)
                current_id = exercise.get("exercise_id")
                pattern = exercise.get("pattern")
                ready_patterns = set(capacity_ready_patterns or [])
                ready_to_apply = isinstance(profile, dict) and pattern in ready_patterns
                compatible_variant = (
                    _next_progression_variant(current_id, profile, ready_patterns)
                    if isinstance(profile, dict) else None
                )
                next_variant = compatible_variant if ready_to_apply else None
                selected_variant_id = None
                automatic_tempo_change = False
                if current_id == "glute_bridge":
                    # The catalogue defines single-leg work as an execution-parameter
                    # progression, not a separate public exercise. Keep the default
                    # bilateral until pelvic and trunk control are explicitly confirmed.
                    prescription["execution_parameter_progression"] = {
                        "parameter": "leg_mode",
                        "current": "bilateral",
                        "suggested": "single_leg",
                        "automatic": False,
                        "requires_user_confirmation": "pelvic_and_trunk_control",
                    }
                    _set_localized_field(
                        prescription, "variation_progression_guidance",
                        "Dve primerljivi kakovostni izvedbi dopuščata razmislek o naslednjem koraku: enonožni most. To ni samodejna sprememba. Pred prehodom moraš potrditi, da medenico in trup nadzoruješ stabilno skozi celoten obseg dvostranskega mostu. Če nadzora ne ohraniš, nadaljuj dvostransko; ne povečuj hkrati zahtevnosti in obsega.",
                        "Two comparable, high-quality exposures allow consideration of the next step: a single-leg glute bridge. This is not an automatic change. Before progressing, confirm that you can keep the pelvis and trunk stable through the full bilateral range. If control is not maintained, continue with the bilateral version; do not increase difficulty and range at the same time.",
                    )
                elif not ready_to_apply:
                    next_step_sl = compatible_variant.get("name") if compatible_variant else None
                    next_step_en = (
                        compatible_variant.get("name_en") or compatible_variant.get("name")
                        if compatible_variant else None
                    )
                    _set_localized_field(
                        prescription, "variation_progression_guidance",
                        "Dve kakovostni izpostavitvi sta pokazali možnost napredovanja. "
                        + (f"Možna naslednja različica, ki ustreza tvoji opremi: {next_step_sl}. " if next_step_sl else "Naslednja različica še ni potrjena za tvojo opremo in pripravljenost. ")
                        + "Ne dodajaj ponovitev v nedogled; ne spreminjaj sam/-a vzvoda, amplitude ali bremena. Predpisani tempo ostane nespremenjen. Spremeni samo eno glavno spremenljivko šele po potrditvi vseh kriterijev.",
                        "Two quality exposures suggest that progression may be appropriate. "
                        + (f"A possible next variation matching your equipment is: {next_step_en}. " if next_step_en else "A suitable next variation is not yet confirmed for your equipment and readiness. ")
                        + "Do not add repetitions indefinitely or change leverage, range or load on your own. Keep the prescribed tempo unchanged. Change only one main variable after all criteria are confirmed.",
                    )
                elif next_variant is not None:
                    selected_variant_id = next_variant["id"]
                    exercise["exercise_id"] = next_variant["id"]
                    exercise["name_sl"] = next_variant["name"]
                    exercise["name_en"] = next_variant.get("name_en", next_variant["name"])
                    # Copy only catalogue-owned exercise identity and coaching fields.
                    for field in (
                        "name", "pattern", "movement_pattern", "training_purposes",
                        "stability_role", "stability_focus", "joint_type", "loading_potential",
                        "loading_mode", "training_role", "primary_muscles", "secondary_muscles",
                        "equipment", "cues", "cues_en", "cues_sl", "range_of_motion",
                        "range_of_motion_en", "range_of_motion_sl", "warnings", "warnings_en",
                        "warnings_sl", "regressions", "progressions", "alternatives",
                        "time_based", "mobility_strength", "single_joint",
                    ):
                        if field in next_variant:
                            exercise[field] = next_variant[field]
                    equipment_value = profile.get("equipment")
                    available = set(equipment_value) if isinstance(equipment_value, (list, tuple, set)) else set()
                    available.add("bodyweight")
                    if not next_variant.get("equipment"):
                        matched = sorted(set(next_variant.get("equipment_any", [])) & available)
                        exercise["equipment"] = matched
                    unilateral = bool(next_variant.get("unilateral") or next_variant.get("reps_per_side"))
                    exercise["reps_per_side"] = unilateral
                    prescription["reps"] = "8–12" if unilateral or next_variant.get("loading_mode") == "external_load" else "10–15"
                    prescription["rir"] = max(3, prescription.get("rir", 3) if isinstance(prescription.get("rir", 3), int) else 3)
                    if next_variant.get("loading_mode") == "external_load":
                        _set_localized_field(
                            prescription, "load_guidance",
                            "Začni z lahkim razpoložljivim bremenom, pri katerem lahko izvedeš 8–12 ponovitev z najmanj 3 ponovitvami v rezervi. Zabeleži dejansko uporabljeno težo; ATENA je ne določa vnaprej.",
                            "Start with a light available load that allows 8–12 reps with at least 3 reps in reserve. Record the actual weight; ATENA does not prescribe an assumed kilogram value.",
                        )
                    _set_localized_field(
                        prescription, "variation_progression_guidance",
                        "Po dveh primerljivih, kakovostnih izpostavitvah je ATENA izbrala naslednjo preverjeno različico: "
                        + next_variant["name"]
                        + ". Izbira ustreza tvoji opremi, cilju in ravni izkušenj. Ohranjen je nadzor, predpisani tempo in najmanj 3 RIR.",
                        "After two comparable, high-quality exposures, ATENA selected the next verified variation: "
                        + next_variant.get("name_en", next_variant["name"])
                        + ". It matches your equipment, goal and experience. Maintain control, the prescribed tempo and at least 3 RIR.",
                    )
                else:
                    # Descriptive catalogue progressions are guidance only. They
                    # are never silently converted into a new exercise or load.
                    automatic_tempo_change = False
                    manual_steps = exercise.get("manual_progression_notes")
                    if isinstance(manual_steps, list):
                        manual_steps = [item for item in manual_steps if isinstance(item, str) and item.strip()]
                    else:
                        manual_steps = []
                    if manual_steps:
                        next_step = manual_steps[0]
                        _set_localized_field(
                            prescription, "variation_progression_guidance",
                            "Kataloški opis navaja možen naslednji korak: " + next_step + ". "
                            + "To je priporočilo za ročno potrditev, ne samodejna sprememba. Pred izvedbo potrdi ustrezno opremo, pripravljenost in nadzor tehnike; predpisani tempo ostane nespremenjen, spreminjaj samo eno glavno spremenljivko.",
                            "The catalogue lists a possible next step: " + next_step + ". "
                            + "This is a recommendation for manual confirmation, not an automatic change. Confirm equipment, readiness and technique control before using it; keep the prescribed tempo unchanged and change only one main variable.",
                        )
                    else:
                        _set_localized_field(
                            prescription, "variation_progression_guidance",
                            "Dosegel/-la si zgornjo mejo ponovitev, vendar za to vajo in tvojo trenutno opremo ni potrjena naslednja različica. "
                            + "Ne dodajaj ponovitev v nedogled in ne spreminjaj sam/-a vzvoda, amplitude ali bremena. Ohrani trenutno različico; predpisani tempo ostane nespremenjen. Naslednji korak mora trener potrditi ali pa ga je treba najprej dodati v strokovno pregledan katalog.",
                            "You reached the top of the rep range, but no next variation is verified for this exercise and your current equipment. "
                            + "Do not add repetitions indefinitely or change leverage, range or load on your own. Keep the current variation and prescribed tempo unchanged; a coach must confirm the next step or it must first be added to the reviewed catalogue.",
                        )
                prescription["adjustment_note"] = (
                    (prescription.get("adjustment_note", "") + " ") + prescription["variation_progression_guidance"]
                ).strip()
            else:
                selected_variant_id = None
                automatic_tempo_change = False
            if recommendation.get("recent_range_control") == "reduced":
                _set_localized_field(
                    prescription, "range_of_motion_guidance",
                    "Začasno ohrani manjšo amplitudo, v kateri lahko izvedeš gib brez kompenzacij. Ne povečuj hkrati obsega in bremena; amplitudo razširi postopno šele po ponovljivem nadzoru.",
                    "Temporarily use the smaller range you can perform without compensation. Do not increase range and load at the same time; expand the range gradually after repeatable control.",
                )
            elif recommendation.get("recent_range_control") == "compensated":
                _set_localized_field(
                    prescription, "range_of_motion_guidance",
                    "Zmanjšaj amplitudo do točke, kjer lahko ohraniš položaj in nadzor. Ne stopnjuj bremena; če kompenzacije vztrajajo, izberi lažjo različico in ponovno preveri tehniko.",
                    "Reduce the range to the point where you can maintain position and control. Do not increase load; if compensation persists, choose an easier variation and recheck technique.",
                )
            prescription["exercise_progression"] = {
                "decision": decision,
                "reason": note,
                "recent_load_kg": recommendation.get("recent_load_kg"),
                "recent_range_control": recommendation.get("recent_range_control"),
                "selected_variant_id": selected_variant_id if decision == "progress_variation" else None,
                "automatic_variant_change": bool(selected_variant_id) if decision == "progress_variation" else False,
                "automatic_tempo_change": automatic_tempo_change if decision == "progress_variation" else False,
                "automatic_load_change": False,
            }
            # Keep the recommendation reason in machine-readable metadata.
            # The frontend renders only the localized guidance fields above.
            retained.append(exercise)
        session["exercises"] = retained
        if excluded:
            session["excluded_exercises"] = excluded
    return program
