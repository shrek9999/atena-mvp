# Revizija demonstracij C1 – Preview

Datum pregleda: 2026-12-10  
Viri: `training/video_demonstrations.py` in `knowledge-base/video-library-v1.json` v povezani veji ATENA Preview.

## Trenutno stanje registra

- Frontend katalog vsebuje **27 različnih ATENA video ID-jev**; vseh 27 je označenih `owner_approved` in `embed_allowed=true`.
- Frontend katalog ima 19 neposrednih povezav z vajami, 6 povezav z učnimi metodami in 6 splošnih demonstracij. Te skupine se delno prekrivajo.
- Backend register vsebuje 41 video zapisov: 27 različnih ATENA video ID-jev, 10 FZS video ID-jev, 2 čakajoča zunanja videa in 1 zunanjo referenčno stran brez video ID-ja. Isti ATENA video za step-up se uporablja tudi pri intervalni različici; zato je zapisov več kot različnih ATENA videov.
- Vseh 27 ATENA video ID-jev je prisotnih v obeh registrih. Preslikave vzorca, vaje in učne metode so usklajene.
- C1 ne uporablja FZS ali tretjih oseb kot nadomestne demonstracije za šest obveznih učnih modulov.

**Pomembna omejitev:** odobritev metapodatkov in nastavitev vdelave ne dokazujeta, da se video v uporabniškem vmesniku dejansko predvaja. V tem tehničnem pregledu niso bili pregledani vsi dejanski video-kadri ali opravljeni vsi predvajalni preizkusi v prijavljenem Preview okolju.

## Šest obveznih učnih modulov C1

| Gibalni vzorec | Privzeta učna metoda | ATENA demonstracija |
|---|---|---|
| Počep | `bodyweight_squat` | `vGu9T3FFjmc` |
| Predklon z nevtralno hrbtenico | `dowel_four_point` | `8KhEVCDOkRk` |
| Vzvratni izpadni korak | `reverse_lunge` | `MYg8xEdmTGk` |
| Skleca na povišani opori | `incline_push_up` | `86n5otUHfMQ` |
| Veslanje v predklonu s palico/metlo | `dowel_bent_over_row` | `MSV-lzGszlA` |
| Potisk nad glavo z zelo lahkim bremenom | `light_overhead_press` | `TNiOG70LdxI` |

Za potisk nad glavo je obvezna učna metoda **potisk z zelo lahkim bremenom**, ne dvig rok brez bremena. Video `_J1G7--TRus` je ločena splošna demonstracija navpičnega potiska in ne nadomešča natančne učne demonstracije `TNiOG70LdxI`.

## Dodatne uskladitve

- `4cQ3A5vP_uk` – THRUSTER je zdaj natančno povezan z `barbell_thruster` in vzorcem `conditioning`; ne ostaja več splošna več-vzorčna demonstracija.
- `_J1G7--TRus` – OVERHEAD PRESS ostaja splošna demonstracija navpičnega potiska brez pripisa specifični različici.
- `UdzT3ilGn5U` – isti prikaz step-up je uporabljen za osnovno vajo in intervalno različico; intervalno odmerjanje določa program.
- Interna opomba za `8KhEVCDOkRk` je popravljena: nanaša se na predklon s palico, ne na potisk nad glavo.

## Vaje brez natančne demonstracije

V trenutnem naboru ni neposredne ATENA demonstracije za:
- `glute_bridge`,
- `long_lever_glute_bridge`,
- `supported_split_squat`.

Vmesnik mora zato pošteno prikazati, da natančna potrjena demonstracija še ni na voljo. Splošnega videa ali druge različice ne smemo prikazati kot natančen prikaz te vaje.

## Odprti preizkusi pred zaključkom C1

1. V prijavljenem Preview okolju preveriti predvajanje vseh šestih demonstracij učnih modulov.
2. Preveriti, da se pri preklopu jezika povezave in videi ohranijo.
3. Preveriti, da se pri vajah brez natančne demonstracije ne prikaže napačen nadomestni video.
4. Izvesti fizični preizkus kamere: šest vzorcev, devet pogledov, dve počasni ponovitvi; posebej preveriti vzvratni izpadni korak in potisk nad glavo.

**Status:** registri in preslikave so tehnično usklajeni; avtomatizirani regresijski testi so dodani. C1 še ni zaključen, dokler niso opravljeni predvajalni in fizični preizkusi v Preview.


## MetCon exercise demonstration coverage (2026-12-11)

The canonical exercise catalogue now marks 10 core and 5 additional movements as eligible for MetCon selection. A video is considered covered only when its registry mapping identifies the same exercise or an explicitly approved learning/general method.

| MetCon movement | Current demonstration | Status |
|---|---|---|
| Air squat / goblet squat | AIR SQUAT / GOBLET SQUAT | Covered |
| Step-up / step-up intervals | STEP UP | Covered; interval dosing reuses the same movement demonstration |
| Box jump | BOX JUMP; JUMP AND LANDING is only a general landing reference | Covered |
| Burpee | BURPEE | Covered |
| Walking lunge | WALKING LUNGES | Covered |
| Barbell thruster | THRUSTER | Covered; frontend exercise_id reconciled to `barbell_thruster` |
| Jump rope | None in the approved library | Missing exact demonstration |
| Sled push | None in the approved library | Missing exact demonstration |
| Kettlebell swing | None in the approved library | Missing exact demonstration; kettlebell deadlift is not a swing |
| Farmer carry | None in the approved library | Missing exact demonstration |
| Mountain climber | None in the approved library | Missing exact demonstration |
| Shuttle run | None in the approved library | Missing exact demonstration |
| Squat jump | No exact demonstration; JUMP AND LANDING is general only | Missing exact demonstration |
| Jumping jacks | None in the approved library | Missing exact demonstration |

Registry reconciliation:
- The frontend ATENA library remains limited to its 27 user-supplied ATENA videos; FZS supplementary and pending records are not blindly copied into that library.
- The one frontend-only general OVERHEAD PRESS reference is now present in the backend registry with a general vertical-push scope and no exact exercise mapping.
- The STEP UP clip remains one video referenced by both the ordinary step-up and interval step-up backend entries.
- Two pending pull-up references remain pending and are not treated as approved demonstrations.

Owner approval in a registry does not prove that the video still embeds or plays in Preview. Preview playback remains a separate release check.


## Sinhronizacija registrov – preverjeno 2026-12-11

Primerjava je bila opravljena med `training/video_demonstrations.py` na backend veji in `knowledge-base/video-library-v1.json` na frontend veji `fix/metcon-video-registry-alignment-20261211`.

- **Frontend:** 27 zapisov, 27 različnih video ID-jev; vsi so `owner_approved` in `embed_allowed=true`.
- **Backend:** 41 zapisov: 38 `owner_approved`, 2 `pending` in 1 `reference_only`. Med 40 dejanskimi video zapisi je 39 različnih video ID-jev, ker je STEP UP isti posnetek uporabljen za `step_up` in `step_up_intervals`.
- **Ujemanje:** vseh 27 frontend video ID-jev ima ustrezen backend zapis z združljivo preslikavo vaje oziroma učne metode, obsegom, statusom pregleda in dovoljenjem za vdelavo. Frontend nima video ID-ja, ki bi manjkal v backendu.
- **Razlika med registri je namerna:** 12 backend video ID-jev ni v frontend knjižnici: 10 dodatnih odobrenih dopolnilnih posnetkov in 2 čakajoča posnetka zgibov. Dopolnilni/FZS in pending posnetki niso samodejno kopirani v ATENA frontend knjižnico.
- **THRUSTER:** frontend zapis `ATV-001` je zdaj pravilno vezan na `barbell_thruster`, enako kot backend. To je točna preslikava, ne samo splošna oznaka za kondicijo.
- **Demonstracije novih MetCon vaj:** farmer carry, mountain climber, shuttle run, squat jump in jumping jacks nimajo potrjene natančne demonstracije. Ne pripenjamo jim napačnega videa; ostanejo označene kot manjkajoče do prejema in pregleda ustreznega posnetka.

MetCon katalog ima 15 upravičenih vaj: 10 osnovnih in 5 dodatnih. Pet dodatnih vaj je vključenih v regresijski test; pri hujšanju easy MetCon ostane omejen na izbrani lažji nabor, brez shuttle run in squat jump. MetCon ni del cilja Moč in mišična masa.

**Omejitev preverjanja:** preslikave in metapodatki so primerjani programsko. Predvajanja videov v dejanskem Preview okolju v tem pregledu nisem mogel potrditi; to ostaja ločen tehnični release check.
