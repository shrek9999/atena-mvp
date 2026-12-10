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
