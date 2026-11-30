"""Language selection and deterministic response localization for ATENA."""
from __future__ import annotations

import re

SUPPORTED_LANGUAGES = {"en", "sl"}


def normalize_language(value: object) -> str | None:
    """Normalize supported language tags; return None for unsupported values."""
    if not isinstance(value, str):
        return None
    value = value.strip().replace("_", "-").casefold()
    if not value:
        return None
    primary = value.split("-", 1)[0]
    return primary if primary in SUPPORTED_LANGUAGES else None


def _language_hint(text: str) -> str | None:
    """Return a language only when the text contains a useful language signal."""
    lowered = text.casefold()
    if re.search(r"[čćžšđ]", lowered) or re.search(
        r"\b(?:živjo|živijo|prosim|želim|rad bi|rada bi|imam|nimam|pripravi|pripravim|hipertrofija|hipertrofijo|program|vadbe|trening|vadba|počep|boli|koleno|mišice|moč|vzdržljivost|oprema|roke|hrbet)\b",
        lowered,
    ):
        return "sl"
    if re.search(
        r"\b(?:hello|hi|please|i want|i would like|i have|i don't|i do not|workout|training|fitness|strength|muscle|pain|injury|equipment|squat|knee)\b",
        lowered,
    ):
        return "en"
    return None


def resolve_response_language(messages: list[dict], requested_language: object = None) -> str:
    """Use an explicit locale, otherwise inherit the latest informative user language."""
    explicit = normalize_language(requested_language)
    if explicit:
        return explicit
    user_turns = [
        item.get("content", "") for item in messages
        if isinstance(item, dict) and item.get("role") == "user"
        and isinstance(item.get("content"), str)
    ]
    # A short reply such as 'no', 'ne', 'yes' or 'ok' has no reliable language
    # signal. Inherit the latest substantive user turn instead of defaulting to English.
    for turn in reversed(user_turns):
        hint = _language_hint(turn)
        if hint:
            return hint
    return "en"

def language_instruction(language: str) -> str:
    """Return a concise, explicit output-language contract for the model."""
    if language == "sl":
        return (
            "RESPONSE LANGUAGE: Slovenian (sl-SI). Reply entirely in natural, "
            "grammatically correct Slovenian. Keep standard exercise names or "
            "technical abbreviations in English only when they are commonly used; "
            "explain them briefly in Slovenian. Do not switch languages mid-answer."
        )
    return (
        "RESPONSE LANGUAGE: English (en). Reply entirely in natural, clear, "
        "grammatically correct international English. Use standard strength-and-"
        "conditioning terminology, explain specialist terms briefly when useful. Ignore Slovenian-only grammar and terminology instructions when replying in English; use canonical English exercise names and idiomatic English coaching language. Do not switch languages mid-answer."
    )


def localize_guardrail_reply(reply: str, language: str) -> str:
    """Localize high-priority deterministic safety/persistence replies without model calls."""
    if language != "en" or not isinstance(reply, str):
        return reply
    lowered = reply.casefold()
    if "ker noge ne moreš normalno obremeniti" in lowered:
        return (
            "Because you cannot bear weight normally on your leg, you need an urgent "
            "medical assessment today. Do not perform squats, lunges, or other loaded "
            "exercises, and do not test the knee with additional movements. Contact an "
            "urgent medical service; call 112 if the situation is severe, rapidly "
            "worsening, or you cannot get help safely. I cannot diagnose the cause."
        )
    if "oteklina ali zaklepanje kolena" in lowered:
        return (
            "Knee swelling or locking can be warning signs. For now, avoid squats, "
            "lunges, and other loaded movements involving that knee. Arrange a prompt "
            "medical assessment before loading it again. If you cannot bear weight "
            "normally, seek urgent medical care today. Can you currently put weight "
            "through that leg and walk normally?"
        )
    if "ne nadaljuj avtomatično" in lowered:
        return (
            "Do not automatically continue with the original plan while poor sleep and "
            "muscle fatigue are still present. Postpone demanding training until you "
            "feel better. If you want to stay active, choose only easy activity that "
            "does not increase fatigue or cause pain. Do not make up missed training "
            "by doubling the workload. Is the fatigue mainly in the muscles you trained, "
            "or do you also feel generally exhausted?"
        )
    if "ne morem potrditi" in lowered and "shranjen" in lowered:
        return (
            "I cannot confirm that your next workout has been changed or saved. A chat "
            "message alone does not update your programme. I can recommend an adjustment "
            "based on your feedback, but I must not describe it as saved until the "
            "dedicated programme or profile process confirms it."
        )
    if "preden pripravim individualni trening" in lowered or "varnostnega vprašanja" in lowered:
        return (
            "I can use the information you have shared, but I still need to clarify one "
            "safety point before prescribing an individualized programme or training "
            "loads. Do you currently have any pain, injury, movement limitation, or "
            "medical restriction I should take into account?"
        )
    # For an unrecognized guardrail, preserve the original deterministic wording.
    # A generic translation could accidentally remove a clinically important instruction.
    return reply

_CHAT_API_ERRORS_EN = {
    "Testni dostop še ni nastavljen na strežniku.": "Pilot access has not been configured on the server yet.",
    "Testni dostopni ključ ni pravilen.": "The pilot access token is invalid.",
    "Pilot še ni aktiviran: skrbnik mora na strežniku nastaviti GEMINI_API_KEY.": "The pilot is not active yet. The administrator must configure GEMINI_API_KEY on the server.",
    "Pričakovan je JSON objekt.": "A JSON object is required.",
    "Pošlji od 1 do 12 sporočil.": "Send between 1 and 12 messages.",
    "Neveljavna zgodovina pogovora.": "The conversation history is invalid.",
    "Za uporabo zgodovine treningov sta potrebna ID profila in dostopni ključ.": "A profile ID and access token are required to use training history.",
    "Podatki za dostop do profila niso veljavni.": "The profile access details are invalid.",
    "Dostop do profila ni pravilen. Obnovi dostop z ID-jem in ključem.": "Profile access was denied. Restore access using the profile ID and token.",
    "Model ni vrnil odgovora. Poskusi znova.": "The AI model did not return a response. Please try again.",
    "Povezava z modelom ni pravilno nastavljena. Skrbnik naj preveri ključ in model.": "The AI service is not configured correctly. The administrator should check the API key and model settings.",
    "Trenutno je dosežena omejitev uporabe. Poskusi pozneje.": "The service has reached its current usage limit. Please try again later.",
    "Storitev trenutno ni dosegljiva. Poskusi znova.": "The service is temporarily unavailable. Please try again.",
    "Odgovor se je predolgo pripravljal ali povezava ni uspela. Poskusi znova.": "The response timed out or the connection failed. Please try again.",
}


def localize_chat_api_error(message: str, language: str) -> str:
    """Localize known chat endpoint errors without changing their meaning."""
    if language != "en" or not isinstance(message, str):
        return message
    prefix = "Sporočilo je prazno ali predolgo (največ "
    suffix = " znakov)."
    if message.startswith(prefix) and message.endswith(suffix):
        limit = message[len(prefix):-len(suffix)]
        if limit.isdigit():
            return f"Message is empty or too long (maximum {limit} characters)."
    return _CHAT_API_ERRORS_EN.get(message, message)


_PROGRAM_API_ERRORS_EN = {
    "Testni dostop še ni nastavljen na strežniku.": "Pilot access has not been configured on the server yet.",
    "Testni dostopni ključ ni pravilen.": "The pilot access token is invalid.",
    "Pričakovan je JSON objekt s profilom vadečega.": "A JSON object containing the trainee profile is required.",
    "Stara delna samoocena ne zadošča za individualni program. Pred pripravo izpolni vseh šest osnovnih gibalnih vzorcev.": "The older partial self-assessment is not sufficient for an individual programme. Complete all six basic movement patterns before programme generation.",
    "Pred uporabo odgovorov o gibanju za pripravo programa moraš izrecno potrditi ločeno soglasje.": "You must explicitly confirm separate consent before your movement responses can be used to create a programme.",
    "Stara delna samoocena ni več podprta. Uporabi vodene učne naloge in pošlji odločitve le za vzorce, ki jih želiš vključiti; ostali lahko počakajo.": "The older partial self-assessment is no longer supported. Use the guided learning tasks and submit decisions only for the patterns you want to include; the others can wait.",
    "Pred pripravo programa potrdi, da nimaš novih, hudih, slabšajočih se ali nepojasnjenih simptomov, sveže poškodbe ali pomembne omejitve, ki zahteva strokovno zdravstveno presojo.": "Before the programme is created, confirm that you have no new, severe, worsening or unexplained symptoms, recent injury, or significant limitation requiring professional medical assessment.",
    "Izberi vsaj en gibalni vzorec za učenje ali ga ponovno preveri. Ostali vzorci lahko počakajo in bodo izpuščeni iz tega programa.": "Choose at least one movement pattern to learn or reassess. The remaining patterns can wait and will be left out of this programme.",
    "Gibalne odločitve vsebujejo neznane vzorce.": "The movement decisions contain unknown patterns.",
    "Vsak vzorec mora imeti veljavno samooceno, odločitev pa mora biti skladna z njo.": "Each pattern must have a valid self-report, and the decision must be consistent with it.",
    "Trenutno ni nobenega dovolj jasno ocenjenega vzorca. Pred programom izberi vsaj en vzorec za varno učenje.": "No movement pattern has been assessed clearly enough yet. Choose at least one pattern for guided learning before generating a programme.",
    "Za vsak od šestih gibalnih vzorcev izberi naslednji korak. Vzorce, ki se jih ne želiš učiti, preskoči; za individualni program izberi vsaj en vzorec za učenje ali prijavi simptome.": "Choose a next step for each of the six movement patterns. Skip patterns you do not want to learn; select at least one pattern for learning or report symptoms to create an individual programme.",
    "Vsak vzorec mora imeti veljavno izbiro ali poročilo o simptomih, odločitev pa mora biti skladna z njim.": "Each pattern must have a valid selection or symptom report, and the decision must be consistent with that report.",
    "Noben gibalni vzorec ni izbran za učenje ali potrjen po ustreznem ponovnem preizkusu. Izberi vsaj en vzorec za učenje oziroma razjasni prijavljene simptome.": "No movement pattern has been selected for learning or confirmed after an appropriate retest. Select at least one pattern to learn or clarify the reported symptoms.",
    "Programa trenutno ni mogoče sestaviti iz kataloga.": "The programme cannot currently be generated from the exercise catalogue.",
    "Ob bolečini ali novem nelagodju ne bom samodejno spreminjal programa. Prekini oziroma prilagodi vadbo; če so simptomi novi, izraziti ali vztrajajo, se posvetuj z ustreznim zdravstvenim strokovnjakom.": "I will not automatically change the programme when pain or new discomfort is reported. Stop or modify the session; if symptoms are new, significant or persistent, consult an appropriate healthcare professional.",
}


def localize_program_api_message(message: str, language: str) -> str:
    """Localize deterministic programme API messages without changing Slovenian responses."""
    if language != "en" or not isinstance(message, str):
        return message
    return _PROGRAM_API_ERRORS_EN.get(
        message,
        "The programme request could not be completed. Please review the profile and movement selections, then try again.",
    )
