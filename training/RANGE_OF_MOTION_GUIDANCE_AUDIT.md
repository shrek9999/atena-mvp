# C1 — audit strukturiranih navodil za amplitudo

**Source:** `training/exercises.json` on `fix/rom-content-review-20261220` (checked 20 Dec 2026)  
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

## Pokritost — preverjeno 20. 12. 2026

- 128 zapisov v katalogu, 128 enoličnih ID-jev.
- 64 zapisov ima popolna štiri polja v `range_of_motion_guidance_sl`.
- Vseh 61 vaj z vlogo `main` ima popolno strukturirano slovensko ROM-usmeritev; 3 dodatni ne-glavni zapisi imajo prav tako popolna štiri polja.
- Vseh 128 zapisov ima besedilno polje `range_of_motion_en` in `range_of_motion_en_review_status=reviewed`.
- Vseh 61 glavnih vaj je bilo vsebinsko preoblikovanih ali ponovno preverjenih z navodili, ki so specifična za izvedbo posamezne vaje; angleški ROM-opisi so zdaj unikatni za vseh 128 zapisov (brez podvojenih celotnih besedil).
- `range_of_motion_en_review_note` beleži interni uredniški pregled z dne 20. 12. 2026. To ni neodvisna klinična potrditev ali podpis trenerja; pred javno uporabo je še potreben lastnikov/trenerjev končni pregled.
- Vseh 128 zapisov ima `review_status_sl=needs_review`. Prisotnost strukturiranega slovenskega besedila ni dokaz potrjenega prevoda.
- UI popravek PR #156 je združen v Preview: angleško ROM-besedilo se prikaže ob `range_of_motion_en_review_status=reviewed`; strukturirana slovenska ROM-usmeritev samo ob `review_status_sl=reviewed`. Po tem pregledu je angleški ROM na voljo za prikaz; slovenski ROM ostaja skrit kot nepotrjen prevod.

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

## Zaključek pregleda in preostala odobritev

1. **Zaključeno:** interni uredniški pregled angleškega ROM za vseh 128 vaj. Vseh 61 glavnih vaj ima specifična navodila; nobeno od 128 celotnih angleških ROM-besedil ni podvojeno.
2. **Odprto:** strokovni/lastnikov končni podpis angleške vsebine pred javno uporabo. Interni status `reviewed` ne pomeni klinične potrditve ali individualne medicinske primernosti.
3. **Odprto:** slovenski prevodi. Vseh 128 zapisov ostaja `review_status_sl=needs_review`; 64 zapisov ima strukturirana štiri slovenska polja, vključno z vsemi 61 glavnimi vajami. Ne prikazuj jih kot potrjene prevode.
4. Strukturirana štiri polja za ne-glavne vaje dopolnjujemo samo, kadar jih uporabniški prikaz ali generator dejansko potrebuje.
5. Ohraniti varnostna pravila pri prilagajanju amplitude: brez prisilne končne lege, brez hkratnega povečevanja amplitude in bremena ter brez napredovanja ob izgubi nadzora.
