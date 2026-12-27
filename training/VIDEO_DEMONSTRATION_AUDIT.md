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


## Posodobitev registra in FZS dopolnitev – 18. 12. 2026

Vir preverjanja: `training/exercises.json`, `training/video_demonstrations.py`, `training/program.py` na kanonični Preview veji `feat/strict-six-pattern-program-gate-20261203`.

### Usklajeno stanje kataloga

- Katalog: 128 zapisov.
- Aktivni zapisi: 118; interni podporni zapisi: 5; neaktivni zgodovinski zapisi: 5.
- Aktivne glavne vaje (`catalogue_status=active` in `training_role=main`): **51**.
- Video register: 45 zapisov in 40 različnih video ID-jev.
- Register vsebuje 29 zapisov kanala ATENA (27 različnih ATENA ID-jev) in 10 potrjenih FZS video ID-jev. Poleg tega so ločeni pending/reference in še neklasificirani zapisi; ne štejejo se kot potrjene demonstracije.

### FZS posnetki, ki so že v registru

| Video ID | Kataloška povezava | Obseg | Uporaba |
|---|---|---|---|
| `mzD6t7Yo0Sw` | `kettlebell_lateral_deadlift` | natančna vaja | Ne prikazuj za aktivno glavno vajo: ID je legacy-inactive. |
| `SRGGZKWG5rI` | `reverse_lunge` | natančna vaja | Dopolnilna demonstracija; ATENA ostaja primarni vir. |
| `dxHdegoDGPM` | `squat_goblet` | natančna vaja | Dopolnilna demonstracija; ATENA ostaja primarni vir. |
| `rHUOqAQE_WE` | `heel_elevated_squat` | natančna vaja | Nova natančna pokritost aktivne glavne vaje. |
| `he_fE0HwGNw` | brez exercise ID | splošni hinge | Referenca za gibalni vzorec, ne demonstracija delovne vaje. |
| `D5RhXg7ahfI` | `barbell_overhead_press` | natančna vaja | Nova natančna pokritost aktivne glavne vaje. |
| `GrcA2Xh06x8` | `plate_overhead_press` | natančna vaja | Natančna demonstracija različice s kolutom. |
| `f6LSIpaDdSA` | `reaching_squat` / `air_squat_counterweight` | učna metoda | Samo učna demonstracija; ne nadomešča delovne vaje. |
| `4SXniOAEU5U` | `push_up` | natančna vaja | Dopolnilna demonstracija; C1 učna naloga sklece ostaja ATENA-only. |
| `2QuHyICgWPU` | `barbell_bent_over_row` | natančna vaja | Nova natančna pokritost aktivne glavne vaje. |

Vseh 10 potrjenih FZS ID-jev je v registru označenih kot `owner_approved` in `embed_allowed=true`. To potrjuje uredniško odobritev in dovoljenje za uporabo YouTubove vdelave, ne pa dejanskega predvajanja v Preview.

Poleg tega obstaja še en uporabnikov FZS počepni posnetek z ID-jem `CIwsqlgeNAs`, pri katerem je treba potrditi izvor kanala in natančno različico počepa. Ne šteje se med 10 potrjenih FZS ID-jev in ne sme biti uporabljen kot natančna demonstracija.

### Pokritost 51 aktivnih glavnih vaj

Strogo štetje natančnih demonstracij delovnih vaj daje **16 od 51**. Če se prištejejo še natančne demonstracije učnih metod, povezane z glavnimi ID-ji, se številka poveča na 19, vendar to ni enakovredno natančnemu videu delovne različice. V poročilih je treba ti kategoriji vedno ločiti. Prejšnje število 17 ni mogoče reproducirati iz trenutnega registra brez mešanja teh kategorij.

FZS trenutno doda štiri nove natančne pokritosti aktivnih glavnih različic, ki jih ne pokriva že natančen ATENA delovni posnetek: `heel_elevated_squat`, `barbell_overhead_press`, `plate_overhead_press` in `barbell_bent_over_row`. Pri goblet počepu, vzvratnem izpadnem koraku in skleci FZS zagotavlja dodatno možnost, ne nove pokritosti.

### Dodatni FZS kandidati, najdeni 18. 12. 2026

Ti posnetki so na uradnem kanalu Fitnes zveze Slovenije, vendar še niso dodani v register in se ne smejo prikazovati v programu, dokler ni potrjena natančna kataloška preslikava in pregled vsebine:

- [FZS – Goblet počep](https://www.youtube.com/watch?v=JqyoLdWKRY0): podvojena možnost za že pokrito vajo; ne zamenjuj obstoječega ATENA videa.
- [FZS – Potisk nad glavo z ročkami](https://www.youtube.com/watch?v=Ls-xuDkT1TQ): kandidat za implementno različico z ročkami; ne pripni generičnemu ID-ju, dokler prikaz in izbira implementa nista usklajena.
- [FZS – Mrtvi dvig s kettlebellom](https://www.youtube.com/watch?v=c14M_LX2oHo): kandidat za morebitno novo različico. Trenutni aktivni katalog nima natančnega `kettlebell_deadlift` ID-ja; ne preslikuj ga samodejno na `deadlift` (palica) ali `dumbbell_deadlift` (ročki).
- Na kanalu sta vidna tudi kratka prispevka »Pravilna izvedba predklona« in »Pravilno dvigovanje bremen«, vendar neposredni video ID še ni bil zanesljivo pridobljen. Ne dodajaj ugibanih povezav.

Uradni kanal: https://www.youtube.com/@fitneszvezaslovenijefzs2912

### Pravila prikaza ostanejo nespremenjena

- ATENA ostaja primarni vir; FZS je dopolnilni.
- Šest obveznih C1 učnih modulov uporablja samo ATENA demonstracije. FZS ali drug zunanji video se ne sme uporabiti kot samodejni nadomestek.
- Pri drugih delovnih vajah lahko program uporabi natančen, odobren FZS posnetek, pri čemer mora ohraniti atribucijo kanala in povezavo do izvirnika.
- Splošni hinge/squat posnetek ni natančna demonstracija konkretne delovne vaje.
- Noben posnetek se ne sme prikazati kot potrjen, če nima natančne preslikave, odobritve in dovoljenja za vdelavo.
- Pred zaključkom C1 je še vedno potreben praktični preizkus predvajanja v prijavljenem Preview okolju.

**Status:** FZS dopolnilni register je že vzpostavljen. Trije novi kandidati so najdeni, vendar namenoma niso vključeni v register, dokler njihova preslikava in vsebina nista potrjeni. C1 ostaja odprt do preverjanja dejanskega predvajanja v Preview.


## Natančen seznam 35 aktivnih glavnih vaj brez natančne delovne demonstracije

Spodnji seznam uporablja strogo merilo: aktivna glavna vaja mora imeti svoj odobren zapis z `content_scope=exact_exercise_demonstration`. Splošni gibalni vzorec in učna metoda se ne štejeta kot natančen video delovne vaje.

### Prednost 1 — obvezno pokriti zunanje obremenitve

| ID | Vaja | Vzorec |
|---|---|---|
| `hip_thrust` | Potisk bokov | hip_extension |
| `dumbbell_bench_press` | Potisk ročk na klopi | horizontal_push |
| `barbell_bench_press` | Potisk s prsi z drogom | horizontal_push |
| `dumbbell_floor_press` | Potisk ročk na tleh | horizontal_push |
| `overhead_press` | Potisk nad glavo | vertical_push |
| `two_dumbbell_squat` | Sprednji počep z dvema ročkama | squat |
| `dumbbell_squat_front_rack` | Enoročni sprednji počep z ročko/kettlebellom | squat |
| `loaded_deep_squat` | Obremenjeni globoki počep | squat |
| `dumbbell_bent_over_row` | Predklonjeno veslanje z ročkami/kettlebelli | horizontal_pull |
| `dumbbell_deadlift` | Mrtvi dvig z ročkama | hinge |

### Prednost 2 — ostale aktivne glavne vaje

| Vzorec | ID-ji |
|---|---|
| lunge | `supported_split_squat`, `forward_lunge`, `rear_foot_elevated_split_squat`, `atg_split_squat`, `patrick_step` |
| hip_extension | `glute_bridge`, `elevated_heel_hip_lift` |
| horizontal_push | `push_up_incline` |
| vertical_push | `parallel_bar_dip`, `band_overhead_press`, `pike_push_up`, `band_assisted_parallel_bar_dip` |
| squat | `air_squat`, `reaching_squat`, `pistol_squat`, `chair_sit_to_stand`, `supported_squat` |
| horizontal_pull | `band_row`, `trx_row`, `ring_row` |
| vertical_pull | `chin_up`, `foot_assisted_pull_up`, `band_assisted_pull_up` |
| knee_flexion | `slider_leg_curl`, `nordic_hamstring_curl` |

### Način zapiranja vrzeli

1. Najprej posneti ali pridobiti natančne demonstracije za vseh 10 zunanje obremenjenih vaj iz Prednosti 1. Pri `overhead_press` je FZS video z ročkami samo kandidat, dokler ni potrjena implementna preslikava.
2. Nato pokriti preostale aktivne glavne vaje po vzorcih, pri čemer se ne sme uporabiti splošnega videa za drugo različico vaje.
3. Vsak nov posnetek mora imeti stabilen video ID, natančen exercise ID, vir, status odobritve in dovoljenje za vdelavo.
4. Šest C1 učnih modulov ostaja ATENA-only; zunanje demonstracije se lahko uporabijo le kot dodatna demonstracija delovne vaje, kjer je preslikava natančna.

**Kontrola števila:** 10 zunanje obremenjenih + 25 ostalih = 35 aktivnih glavnih vaj brez natančnega delovnega videa. Po dodajanju FZS dopolnilnih posnetkov se štetje ne sme spreminjati, dokler nov posnetek ni potrjen kot natančna demonstracija konkretnega aktivnega ID-ja.


## Programska uskladitev registrov – 27. 12. 2026

Pregledano na vejah `feat/c1-demo-registry-ui-20261203` (frontend) in `feat/strict-six-pattern-program-gate-20261203` (backend), pred popravkom podvojene splošne demonstracije potiska nad glavo.

### Preverjeno stanje po odpravi podvojitve

- Katalog vaj: **128** zapisov; **51** aktivnih glavnih vaj.
- Frontend knjižnica: **27** zapisov in 27 različnih video ID-jev.
- Backend register po odstranitvi podvojene splošne demonstracije: **41** zapisov, **39** različnih video ID-jev in en zunanji referenčni zapis brez video ID-ja.
- Backend statusi: **38 owner_approved**, **2 pending**, **1 reference_only**.
- Vseh 27 frontend video ID-jev ima ustrezen backend zapis. Dodatnih 12 backend video ID-jev je namernih: 10 dopolnilnih FZS posnetkov in 2 čakajoča zunanja posnetka zgibov. Zunanji referenčni zapis za podprti zgib nima video ID-ja in ni vdelan.
- Isti posnetek STEP UP (`UdzT3ilGn5U`) se namerno uporablja za `step_up` in `step_up_intervals`; odmerjanje intervalne različice določa program, ne drug video.
- Natančno demonstracijo ima **16 od 51** aktivnih glavnih vaj. To je 16 različnih kataloških ID-jev in 19 odobrenih zapisov demonstracij; podvojene možnosti za isto vajo se ne štejejo kot dodatna pokritost.
- **35 aktivnih glavnih vaj** še nima lastne natančne, odobrene delovne demonstracije. Seznam ostaja v zgornjem razdelku tega dokumenta. Dve čakajoči demonstraciji zgibov in splošni posnetki se ne štejejo kot potrjena pokritost.

### Šest obveznih C1 učnih demonstracij

V obeh registrih so potrjene enake povezave, vse z `owner_approved` in `embed_allowed=true`:

| Gibalni vzorec | Učna metoda | Video ID |
|---|---|---|
| Počep | `bodyweight_squat` | `vGu9T3FFjmc` |
| Predklon | `dowel_four_point` | `8KhEVCDOkRk` |
| Vzvratni izpadni korak | `reverse_lunge` | `MYg8xEdmTGk` |
| Skleca na povišani opori | `incline_push_up` | `86n5otUHfMQ` |
| Veslanje s palico/metlo | `dowel_bent_over_row` | `MSV-lzGszlA` |
| Potisk nad glavo z lahkim bremenom | `light_overhead_press` | `TNiOG70LdxI` |

### Popravek registra

Backend je vseboval dva zapisa istega videa `_J1G7--TRus` z različnima obsegoma (`general_vertical_push_demonstration` in `general_multi_pattern_demonstration`). Odstranjen je bil odvečni drugi zapis; ohranjen je en splošni prikaz navpičnega potiska. Dodan je regresijski test, ki zahteva natanko en zapis za ta video ID. Posnetek ostaja splošen in ne nadomešča natančne učne demonstracije `light_overhead_press`.

### Omejitev in preostalo delo

To je programska revizija metapodatkov, ID-jev, statusov in preslikav. **Ni** dokaz, da so bili pregledani vsi video kadri ali da se vsi predvajalniki dejansko predvajajo v prijavljenem Preview okolju. Za to so še vedno potrebni praktični preizkus predvajanja in ročni vsebinski pregled. Do takrat ne spreminjamo statusov `pending`, ne izmišljamo nadomestnih videov in ne označujemo manjkajočih demonstracij kot potrjenih.
