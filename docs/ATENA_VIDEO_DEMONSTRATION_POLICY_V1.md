# ATENA — politika in register video demonstracij

**Status:** specifikacija za vključitev video demonstracij v zaprti pilot.

## 1. Namen

Video je kratka vizualna demonstracija določene vaje ali učne metode. Uporabniku pomaga razumeti začetni položaj, potek giba in izbrano različico. Video ni individualna ocena tehnike, diagnoza ali nadomestilo za povratno informacijo trenerja.

ATENA mora prikazati video, ki ustreza trenutno izbrani učni metodi ali vadbeni različici, ne zgolj splošnega videa za isti mišični sklop.

## 2. Prednostni viri

**Za šest osnovnih učnih modulov C1 je edini dovoljeni vir kanal ATENA.** V teh modulih ni samodejnega nadomestnega prikaza FZS ali drugega zunanjega vira. Če ustreznega ATENA posnetka ni ali je še v pregledu, aplikacija prikaže navodila brez videa.

Za druge vaje v katalogu lahko ostanejo ločeni zunanji viri, vendar se ne smejo samodejno prenesti v C1.

Uradni FZS kanal je lahko referenčni vir za interno strokovno primerjavo, ne pa vir demonstracij v šestih C1 modulih.

Uradni YouTube kanal, ki je povezan s spletne strani FZS:
https://www.youtube.com/@fitneszvezaslovenijefzs2912

## 3. Način vključitve

- Uporabi YouTube uradni embed za konkretni video ID.
- Ne prenašaj, ne izreži in ne nalagaj tujih videov na Atenin strežnik brez izrecnega dovoljenja nosilca pravic.
- Pred vdelavo preveri, da je video javen, da vdelava ni onemogočena in da vsebina dejansko prikazuje navedeno vajo.
- Kjer je mogoče, uporabi zasebnostno izboljšano domeno youtube-nocookie.com.
- Predvajalnik naloži šele po uporabnikovi izbiri oziroma kliku; začetni zaslon naj prikaže naslov, vir in gumb za predvajanje.
- Ohraniti je treba YouTubovo atribucijo in povezavo do izvirnika.
- Če video ni več dosegljiv ali je vdelava onemogočena, prikaži varno povezavo do izvirnika ali lastno demonstracijo. Ne prikazuj praznega predvajalnika.

## 4. Video ni enak gibalnemu vzorcu

En vzorec ima lahko več videov:
- osnovna učna metoda;
- lažja oziroma podprta različica;
- običajna vadbena različica;
- različica z drugo opremo;
- naprednejša različica.

Primer za počep:
- reaching squat s protiutežjo kot učna metoda;
- goblet squat;
- back squat;
- front squat.

ATENA ne sme samodejno prikazati videa back squata uporabniku, ki se šele uči osnovnega počepa. Izbira videa sledi izbrani vaji oziroma učni metodi.

## 5. Metapodatki registra

Vsak video zapis naj vsebuje:
- `video_id` oziroma preverjen YouTube ID;
- `provider` in `channel_name`;
- `source_url` in `embed_url`;
- `title`;
- `movement_pattern`;
- `exercise_id` ali `learning_method_id`;
- `equipment_variant`;
- `language`;
- `duration_seconds`, če je preverjena;
- `rights_status` (npr. public_youtube_embed, permission_confirmed, own_content);
- `embed_allowed`;
- `review_status` (pending, approved, rejected);
- `reviewed_at` in `reviewed_by`;
- `notes` o vsebinski ustreznosti in omejitvah.

Video brez potrjenega naslova, dejanskega prikaza vaje in preverjenega dovoljenja za vdelavo ne sme biti objavljen kot priporočena demonstracija. Splošna demonstracija predklona je lahko prikazana samo kot učna naloga, nikoli kot delovna vaja.

## 6. Uredniška merila

Pred odobritvijo preveri:
- ali je prikazana prava vaja in prava različica;
- ali so jasno vidni začetni položaj, izvedba in zaključek;
- ali demonstracija ustreza uporabniku prikazanim navodilom;
- ali video ne vsebuje zavajajočih univerzalnih trditev o eni sami pravilni tehniki za vse;
- ali je mogoče videti pomembne dele telesa in pripomoček;
- ali je posnetek dovolj kratek in razumljiv za uporabo v aplikaciji.

Za RDL s palico mora biti vsebina skladna z Atenino metodo treh stičnih točk in četrte kontrolne točke roke v ledveni krivini. Za počep mora biti jasno, ali gre za običajen kontroliran počep, reaching squat, goblet, back ali front squat.

## 7. Prva zbirka

Za začetno zbirko ciljamo na šest osnovnih vzorcev:
1. počep;
2. predklon z nevtralno hrbtenico;
3. skleca;
4. veslanje v predklonu;
5. potisk nad glavo;
6. izpadni korak.

Ne zahtevamo šestih videov na silo. Če za določen vzorec ni primernega in preverjenega FZS posnetka, ga označimo kot manjkajočega in uporabimo lastno demonstracijo ali pozneje odobren zunanji vir.

## 8. Trenutno stanje in začetni video

Uradni FZS kanal:
https://www.youtube.com/@fitneszvezaslovenijefzs2912

Uporabnik je posredoval in vsebinsko odobril kratek (približno 5 sekund) demonstracijski video počepa:
- Naslov: `Počep`
- URL: https://www.youtube.com/watch?v=CIwsqlgeNAs
- Video ID: `CIwsqlgeNAs`
- Uporabnikova uredniška ocena: zelo dober, kratek posnetek, ki prikazuje demonstracijo giba.

Video je dodan v `training/video_demonstrations.py` kot začetni zapis z `review_status=owner_approved`. Ker ni bilo mogoče neposredno pregledati vseh sličic, natančna različica počepa še ni pripisana določenemu `exercise_id` ali `learning_method_id`. YouTube metapodatki potrjujejo naslov in standardni embed URL, ne pa dokončne razpoložljivosti vdelave v vseh okoljih. Pred javnim prikazom mora aplikacija preveriti delovanje predvajalnika in ohraniti povezavo do izvirnika.

Naslednji videi se dodajo izključno iz konkretnih URL-jev, ki jih uporabnik posreduje ali ki so zanesljivo najdeni na FZS kanalu. Za osnovne vzorce ter poznejše funkcionalne veščine (burpee, box jump, wall ball ipd.) se uporabljajo enaka uredniška merila. Kategorije prihodnjih veščin so pripravljene v registru; nepreverjenih video ID-jev ni.


## 9. Dopolnitev začetne zbirke – 10 uporabniško posredovanih videov

V register je dodanih še deset URL-jev, ki jih je posredoval uporabnik. Naslovi YouTube strani so zdaj ločeno zabeleženi kot preverjeni metapodatki. Vsi posnetki razen začetnega počepa ostajajo `pending`, dokler ni pregledana dejanska izvedba in možnost vdelave. Naslov sam ne potrjuje tehnike ali opreme. Trajanje ni ugibano. Video posnetki z različico, ki še nima samostojnega kataloškega ID-ja (bočni mrtvi dvig s kettlebellom in potisk nad glavo s kolutom), so ohranjeni kot ločeni zapisi in niso napačno pripeti sorodni vaji.

| Video | Gibalni vzorec | Kataloška povezava |
|---|---|---|
| Mrtvi dvig s kettlebellom bočno | hinge | `kettlebell_lateral_deadlift` |
| Izpadni korak nazaj | lunge | reverse_lunge |
| Goblet squat | squat | squat_goblet |
| Počep s podprtimi petami | squat | heel_elevated_squat |
| Predklon | hinge | splošna učna demonstracija; ni delovna vaja |
| Potisk nad glavo bočno | vertical_push | splošna demonstracija vzorca; ne potrjuje izvedbe s palico |
| Potisk nad glavo s kolutom | vertical_push | `plate_overhead_press` |
| Reaching squat s kolutom v predročenju | squat | reaching_squat / reaching_counterbalance |
| Skleca | horizontal_push | push_up |
| Veslanje v predklonu | horizontal_pull | splošna demonstracija vzorca; oprema ni potrjena |

Opomba: različici mrtvega dviga s kettlebellom bočno in potiska nad glavo s kolutom imata zdaj ločena kataloška ID-ja (`kettlebell_lateral_deadlift` in `plate_overhead_press`). Video zapisa sta zato povezana z ustreznima različicama, vendar ostajata `pending` do vsebinskega pregleda in potrditve vdelave. Sam video zapis ni dovoljenje, da aplikacija izmisli ali zamenja vajo.


### Revizija naslovov in kataloških povezav – 3. 12. 2026

- Potrjeni naslovi strani so zapisani v polju `source_title`; to **ne** pomeni, da je vsebina tehnično odobrena.
- »Potisk nad glavo bočno« ne potrjuje uporabe palice, zato ni več napačno pripet vaji `barbell_overhead_press`.
- »Veslanje v predklonu« ne potrjuje uporabe palice, zato je zapis splošna demonstracija vzorca, ne demonstracija `barbell_bent_over_row`.
- Splošni video predklona ostaja samo demonstracija gibalnega vzorca in ni delovna vaja.
- Noben pending video ni prikazan kot priporočena demonstracija v programu; pred objavo sta potrebna pregled kadrov in preverjanje vdelave.


## 10. Avtoritativna zbirka ATENA – 8. 12. 2026

Trener je posredoval 27 povezav z naslovi iz lastnega kanala ATENA. Te povezave in naslovi so zapisani v `knowledge-base/video-library-v1.json` (frontend) in `training/video_demonstrations.py` (backend). To je trenutni seznam virov; starejši zapisi FZS ostanejo samo v registru za zgodovinsko sledljivost in niso dovoljeni kot C1 nadomestilo.

C1 uporablja samo ATENA posnetke:
- počep: **AIR SQUAT**;
- izpadni korak: **REVERSE LUNGE**;
- skleca: **INCLINE PUSH-UP** (povišana opora, ne stena).

Naslednji trije zapisi ostanejo `pending`, dokler pregled posnetka ne potrdi obvezne palice/metle:
- **HIP HINGE** – trener je potrdil lahko palico; povezan z metodo `dowel_four_point`.
- **BENTOVER ROW** – trener je potrdil olimpijsko palico; povezan z metodo `light_barbell_row` in vajo `barbell_bent_over_row`.
- **OVERHEAD PRESS** – trener je potrdil olimpijsko palico; povezan z metodo `light_overhead_press`.
- **PLATE OVERHEAD PRESS** – lahek kolut je ločena, lažja učna različica istega vzorca in je povezan z isto metodo `light_overhead_press`.

Pri učnih nalogah potiska nad glavo sta zato na voljo oba ATENA posnetka. Prednostna je lažja različica s kolutom, kadar uporabnik šele usvaja vzorec. To ni test moči in ne pomeni predpisovanja delovne obremenitve. YouTube predvajanje je treba še praktično preveriti v zasebnem Preview okolju.
