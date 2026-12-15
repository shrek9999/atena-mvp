# Revizija demonstracij – C1 (pilot)

Datum pregleda: 2026-12-03  
Vir: `training/video_demonstrations.py` na veji `feat/c1-video-registry-integration-20261203`, javni metapodatki izvornih strani in opisna vsebina referenčne strani.

## Obseg in omejitve pregleda

Pregled zajema vseh 16 zapisov registra, vključno z dvema demonstracijama z uporabnikovega YouTube kanala ATENA, ki sta bili potrjeni v predhodnem delu projekta. Preverjeni so bili identifikatorji, naslovi, povezave, deklarirani vzorec/vaja/učna metoda, statusi pregleda in razpoložljivi metapodatki izvornih strani.

**Pomembna omejitev:** dejanskih video-kadrov ni bilo mogoče pregledati v predvajalniku. Zato ta dokument ne potrjuje pravilnosti tehnike, vidnosti sklepov, kadra, trajanja ali primernosti za poučevanje. Metapodatki YouTube in prisotnost URL-ja za vdelavo ne dokazujejo pravice oziroma dovoljenja za vdelavo. Noben status odobritve ali dovoljenja ni bil spremenjen.

## Povzetek registra

- 16 zapisov skupaj: 15 YouTube videov in 1 zunanja referenčna stran.
- 14 zapisov je `pending`, 1 je `owner_approved`, 1 je `reference_only`.
- Dva videa z lastnega kanala ATENA sta bila dodana v register: potisk nad glavo (`TNiOG70LdxI`) in počep (`vGu9T3FFjmc`). Oba sta namerno še `pending`; lastništva kanala ne enačimo s potrditvijo vsebine ali nastavitve dovoljenja za vdelavo.
- Pri edinem vsebinsko odobrenem videu (`fzs_squat_ciwsqlgenas`) je `embed_allowed` še vedno `null`; zato ga sistem pravilno ne objavi.
- 14 od 15 YouTube strani je vrnilo naslovne metapodatke; pri `fzs_reaching_squat_f6lsipadds` je naslov prazen/neveljaven in kanonična stran kaže `/undefined`.
- Noben zapis ni potrjen za prikaz v učnem vmesniku, dokler niso izpolnjeni vsebinski, pravni in tehnični pogoji.

## Pregled posameznih zapisov

| `atena_overhead_press_tniog70ldxi` | vertical_push / ATENA kanal | Uporabnik je potrdil, da gre za ATENA demonstracijo; YouTube naslov je »Plate overhead press«; URL je bil prej uporabljen v učni kartici. | POMEMBNO: predhodna uporaba v kartici ni dokaz, da je bil video že vsebinsko pregledan. Preveriti dejansko izvedbo, ali gre za potisk s palico/ročkami/kolutom, položaj trupa in lopatic ter ali je to ista različica kot testna vaja. Do takrat brez natančne preslikave na `overhead_press`. |
| `atena_squat_vgu9t3ffjmc` | squat / ATENA kanal | Uporabnik je potrdil, da gre za ATENA demonstracijo; YouTube naslov je »Squat«; URL je bil prej uporabljen v učni kartici. | Predhodni dogovor: osnovni počep je primarna učna različica, reaching squat pa regresija za ravnotežje/stabilnost. Preveriti, ali video dejansko prikazuje osnovni počep ali reaching squat; ne zamenjati teh dveh učnih namenov. Do pregleda ostane splošni prikaz. |
| Registry ID | Vzorec / povezava | Kaj potrjujejo metapodatki | Vsebinski sklep / naslednji korak |
|---|---|---|---|
| `fzs_squat_ciwsqlgenas` | squat / splošni prikaz | Naslov »Počep«; v registru je navedeno približno 5 s; uporabnik ga je že vsebinsko odobril kot kratek prikaz giba. | Ohraniti kot splošni prikaz, ne pripisovati ga specifični različici počepa. Za objavo je še vedno potrebna ločena potrditev vdelave; kader in dejanski gib še nista neodvisno pregledana. |
| `fzs_goblet_squat_dxhdegodgpm` | squat / `squat_goblet` | Naslov »Goblet squat – počep z bremenom spredaj v dlaneh« se ujema z deklarirano vajo. | Ujemanje naslova je dobro; dejanska izvedba, varnostni namigi, kader in različica bremena čakajo na pregled posnetka. |
| `fzs_heel_elevated_squat_rhuoqaqe_we` | squat / `heel_elevated_squat` | Naslov »Počep s podprtimi petami« se ujema z deklarirano vajo. | Vaja ni del osnovnega pilotnega nabora; ne vključiti v pilot, dokler ni posebej potrjena metodika in amplituda ter pregledan posnetek. |
| `fzs_reaching_squat_f6lsipadds` | squat / `reaching_squat`, metoda `air_squat_counterweight` | Izvorna stran ni vrnila uporabnega naslova ali običajnih video metapodatkov. | BLOKIRANO: preveriti, ali je ID pravilen, video javen in povezava delujoča. Poleg tega metoda `air_squat_counterweight` ni privzeta učna metoda počepa (`bodyweight_squat`); ne sme se samodejno šteti kot prikaz privzete učne naloge. |
| `fzs_hip_hinge_he_fe0hwgnw` | hinge / splošni prikaz | Naslov »Predklon«. | Naslov je preveč splošen za potrditev konkretne tehnike. Lahko ostane samo splošna referenca; preveriti je treba nevtralno hrbtenico, gibanje iz kolkov, obseg kolen in kader. |
| `fzs_kettlebell_lateral_deadlift_mzd6t7yo0sw` | hinge / `kettlebell_lateral_deadlift` | Naslov »Mrtvi dvig kettlebell bočno« se ujema z deklarirano vajo. | Dobro ujemanje po naslovu; pregledati položaj bremena, kolkov, hrbtenice in ali je izvedba res bočna različica iz kataloga. |
| `fzs_reverse_lunge_srggzkwg5ri` | lunge / `reverse_lunge` | Naslov »Izpadni korak nazaj« se ujema z deklarirano vajo. | Dobro ujemanje po naslovu; preveriti stabilnost stopala/kolena, medenico, ravnotežje in obseg. |
| `fzs_push_up_4sxnioaeu5u` | horizontal_push / `push_up` | Naslov »Skleca bočno«; deklarirana vaja je skleca. | Ujemanje po naslovu je verjetno ustrezno. Ker je kamera bočna, preveriti, ali so vidni trup, medenica, komolci in celoten obseg; ne predpostavljati, da prikazuje lažjo učno različico `incline_push_up`. |
| `fzs_barbell_bent_over_row_2quhyicwgpu` | horizontal_pull / splošni prikaz | Naslov »Veslanje v predklonu«. | Naslov ne potrdi palice ali natančne različice. Ne pripisovati ga avtomatično vaji z ročko/palico ali specifični učni metodi; ostane splošna referenca do pregleda kadrov. |
| `fzs_barbell_overhead_press_d5rhxg7ahfi` | vertical_push / splošni prikaz | Naslov »Potisk nad glavo bočno«. | Naslov potrdi gibanje, ne pa vrste bremena ali natančne različice. Ne pripisovati ga samodejno potisku s palico; preveriti rebra/medenico, pot bremena in gibanje lopatic. |
| `fzs_plate_overhead_press_grcaxh06x8` | vertical_push / `plate_overhead_press` | Naslov »Potisk nad glavo s kolutom bočno« se ujema z deklarirano vajo. | Dobro ujemanje po naslovu; preveriti nadzor trupa, pot koluta, položaj zapestij in gibanje lopatic. |
| `pull_up_lkqw5ysf3za` | vertical_pull / `pull_up` | Naslov »How to Do a Pull-Up | Proper Form | SEQD« in opis potrjujeta splošni zgib. | Metapodatki ne potrjujejo prijema (nadhvat/podhvat), začetnega položaja ali obsega. Poleg tega vertikalni poteg ni eden od šestih obveznih učnih vzorcev C1; ne prikazovati v teh učnih korakih. |
| `band_assisted_pull_up_fzsc4e6rsz0` | vertical_pull / `band_assisted_pull_up` | Naslov »Banded Pull-Up: How To« potrjuje zgib z elastiko. | Ujemanje po naslovu je dobro; preveriti namestitev elastike, varno vpetje, pomoč in nadzor spuščanja. Ni del šestih obveznih učnih vzorcev C1. |
| `foot_assisted_vertical_pull_reference` | vertical_pull / zunanja referenca | Stran EVO opisuje podprti zgib z oporo na fiksni oziroma superfunctional palici, pokončnim trupom in pomočjo stopal. | Uporabna vsebinska referenca, ne kratek video in ne vaja brez opreme. Ohraniti kot `reference_only`; ne prikazovati kot video ali kot rešitev za horizontalni poteg brez opreme. |

## Sistemske ugotovitve

1. **Metapodatki niso vsebinski pregled.** Naslov, opis in sličica ne zadoščajo za potrditev biomehanske kakovosti. Pred končno odobritvijo je potreben pregled dejanskega posnetka.
2. **Odobritev vsebine in dovoljenje za vdelavo sta ločena.** Ne nastavljati `embed_allowed=true` samo zato, ker YouTube vrne običajni embed URL ali stran deluje.
3. **Prikaz mora biti vezan na dejansko učno nalogo.** Splošnega prikaza ne smemo pripeti specifični različici vaje, če je ne prikazuje.
4. **Šest obveznih vzorcev ostane ločenih od dodatnih spretnosti.** Zgibi/vertikalni poteg niso del šestih obveznih učnih korakov C1.
5. **Brez opreme ni varnega avtomatičnega nadomestka za horizontalni poteg.** Zunanja referenca za podprti zgib zahteva namensko fiksno konstrukcijo in ne zapolni te vrzeli.
6. **Kanal/avtor ni neodvisno potrjen.** Pri javno pridobljenih metapodatkih avtor ni bil izpisan; navedbe FZS oziroma drugih kanalov v registru je treba potrditi v samem YouTube kanalu.

## Potrebne odločitve pred vsebinsko odobritvijo

- Lastnik vsebine naj pregleda dejanske kadre vseh 15 YouTube videov, zlasti `fzs_reaching_squat_f6lsipadds`.
- Potrditi je treba točno izvedbo, namen (učenje ali delovna vaja), jezik, kader in ali prikaz ustreza uporabniku začetniku.
- Za vsak objavljeni video posebej potrditi pravno/tehnično možnost vdelave; status naj ostane nedoločen do izrecne potrditve.
- Po pregledu popraviti preslikave samo tam, kjer jih dejanski posnetek podpira.

**Stanje po reviziji:** metapodatkovni in taksonomski pregled opravljen; vizualni/tehnični pregled kadrov in potrditev pravic ostajata odprta. Dodani sta bili dve prej spregledani ATENA demonstraciji; noben status odobritve ali dovoljenja ni bil spremenjen.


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
