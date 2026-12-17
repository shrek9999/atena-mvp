# C1 — audit strukturiranih navodil za amplitudo

**Source:** `training/exercises.json` on `feat/loaded-strength-selection-v2-20261217`  
**Current snapshot:** 128 unique exercise records.

## Namen

Navodila za amplitudo morajo uporabniku povedati, kje se gib začne, do kod naj gre, po čem prepozna kakovostno končno točko in kako obseg prilagodi. Ne uporabljamo univerzalnih kotov ali obvezne maksimalne globine: amplituda je odvisna od telesnih proporcev, razpoložljive gibljivosti, nadzora in odziva posameznika.

## Podatkovni model

Vsaka pokrita vaja uporablja lokalizirano polje `range_of_motion_guidance_sl` s štirimi obveznimi besedilnimi ključi:

- `start_position`: začetni položaj in izhodiščna postavitev;
- `target_range`: ciljna pot oziroma merilo končne točke;
- `control_criteria`: vidni/občuteni kriteriji, ki morajo ostati izpolnjeni;
- `adjustment`: kako obseg zmanjšati, povečati ali vajo prekiniti.

Združljivo besedilno polje `range_of_motion` ostane za starejše odjemalce. Angleško polje `range_of_motion_en` je ločeno; slovensko besedilo se ne sme samodejno prikazati kot angleški prevod.

## Pokritost — preverjeno 17. 12. 2026

- 128 zapisov v katalogu, 128 enoličnih ID-jev.
- 64 zapisov ima popolna štiri polja v `range_of_motion_guidance_sl`.
- Vseh 61 vaj z vlogo `main` ima popolno strukturirano slovensko ROM-usmeritev in združljivo polje `range_of_motion`.
- 3 dodatni ne-glavni zapisi imajo popolno strukturirano slovensko ROM-usmeritev.
- 64 zapisov še nima popolne strukturirane slovenske ROM-usmeritve.
- Samo 6 zapisov ima trenutno `range_of_motion_en`; angleška amplitudna navodila manjkajo pri 55 od 61 glavnih vaj.
- Vseh 128 zapisov ima angleške cues, common errors, warnings, execution steps, technique guidance in safety guidance.
- Angleški vsebinski status je označen kot reviewed; slovenski lokalizacijski status je pri vseh 128 zapisih še vedno `needs_review`. Prisotnost slovenskega besedila ni dokaz potrjenega prevoda.

## Pokritost glavnih vzorcev

Vseh 61 glavnih vaj ima štiri strukturirane slovenske ROM-elemente. Pokritost vključuje počep, izpadni vzorec, hinge, hip extension, horizontalni/vertikalni potisk in poteg ter druge glavne vaje, ki so del kataloga.

Posebej dopolnjeno v tej fazi:
- `reaching_squat`: dodana je specifična ciljna amplituda, kontrolna merila, začetni položaj in prilagoditev. Lahek kolut je izrecno opredeljen kot protiutež, ne kot cilj obremenitve.
- `reaching_squat` ima tudi povezavo `progression_ids=["air_squat"]`; ta je gibalna progresija, ne dovoljenje, da se reaching squat uporabi kot glavna obremenjena vaja.

## Varnostna in vsebinska pravila

- Ne predpisujemo enake globine ali kota za vse uporabnike.
- Ne enačimo »polne amplitude« z največjo možno amplitudo za vsako ceno.
- Končna točka je omejena z nadzorom, stabilnostjo in odsotnostjo stopnjevanja simptomov.
- Regresija amplitude je legitimna prilagoditev, ne neuspeh.
- Napredovanje pomeni postopno širjenje obsega ob ohranjeni kakovosti izvedbe.
- Pri domači opremi (npr. miza, stol ali opora) mora biti stabilnost konstrukcije potrjena; sicer vaja ni primerna.
- Pri zahtevnejših različicah (npr. pistol squat, dips, step-up) mora program upoštevati predznanje in dejansko razpoložljivo opremo.
- Učna ali ravnotežna vaja ne sme zapolniti glavne obremenjene delovne serije samo zato, ker ima enak splošni gibalni vzorec.

## Odprte naloge

1. Dodati in strokovno pregledati `range_of_motion_en` za preostalih 55 glavnih vaj. Ne označiti jih kot reviewed, dokler ni opravljen vsebinski pregled.
2. Dopolniti strukturirana slovenska ROM-navodila za preostalih 64 ne-glavnih zapisov, kadar jih uporabniški prikaz ali generator dejansko potrebuje.
3. V angleškem uporabniškem vmesniku ne prikazovati slovenskega `range_of_motion` kot nadomestnega angleškega besedila.
4. Preveriti, da Preview prikazuje štiri elemente ločeno in da generator ohrani varnostne omejitve pri prilagajanju amplitude.
5. Pred formalnim zaključkom C1 opraviti vsebinsko potrditev in integracijske teste; ta dokument sam po sebi ni dokaz, da je ROM UI pravilno povezan.
