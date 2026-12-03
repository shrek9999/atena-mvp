# C1 – audit strukturiranih navodil za amplitudo

## Namen

Navodila za amplitudo morajo uporabniku povedati, kje se gib začne, do kod naj gre, po čem prepozna kakovostno končno točko in kako obseg prilagodi. Ne uporabljamo univerzalnih kotov ali obvezne maksimalne globine: amplituda je odvisna od telesnih proporcev, razpoložljive gibljivosti, nadzora in odziva posameznika.

## Podatkovni model

Vsaka pokrita vaja uporablja lokalizirano polje `range_of_motion_guidance_sl` z natanko štirimi obveznimi besedilnimi ključi:

- `start_position`: začetni položaj in izhodiščna postavitev;
- `target_range`: ciljna pot oziroma merilo končne točke;
- `control_criteria`: vidni/občuteni kriteriji, ki morajo ostati izpolnjeni;
- `adjustment`: kako obseg zmanjšati, povečati ali vajo prekiniti.

Obstoječe besedilno polje `range_of_motion` ostane kot združljiv povzetek za starejše odjemalce. Backend v odgovoru kataloga posreduje tudi strukturirano polje.

## Pokritost

Na trenutni C1 veji je strukturirana slovenska amplitudna usmeritev dodana za **34 vaj** iz šestih osnovnih gibalnih vzorcev. To vključuje začetni sklop in dodatne pilotne različice brez opreme, z domačo oporo ter s kettlebellom.

Pokrite so med drugim:
- počepi: z lastno težo, goblet, z oporo, do stola, enonožne in globlje obremenjene različice;
- predklon/hinge: učna različica ob steni, lastna teža, RDL, enonožne različice in kettlebell deadlift/row kombinacije;
- horizontalni potisk: skleca, skleca ob steni, na povišani opori in z nogami na opori;
- horizontalni poteg: enoročno veslanje s kettlebellom, pod stabilno mizo, TRX in krogi;
- vertikalni potisk: potisk nad glavo in pike skleca;
- izpadni vzorec: izpadni počep, koraki naprej/nazaj, bolgarski in ATG izpadni počep, bočni ter hodni izpadni koraki.

Natančen seznam je mogoče preveriti neposredno v `training/exercises.json`; avtomatiziran test preverja vsa štiri polja za osnovni in razširjeni pilotni seznam.

## Varnostna in vsebinska pravila

- Ne predpisujemo enake globine ali kota za vse uporabnike.
- Ne enačimo »polne amplitude« z največjo možno amplitudo za vsako ceno.
- Končna točka je omejena z nadzorom, stabilnostjo in odsotnostjo stopnjevanja simptomov.
- Regresija amplitude je legitimna prilagoditev, ne neuspeh.
- Napredovanje pomeni postopno širjenje obsega ob ohranjeni kakovosti izvedbe.
- Pri domači opremi (npr. miza, stol ali opora) mora biti stabilnost konstrukcije potrjena; sicer vaja ni primerna.
- Pri zahtevnejših različicah (npr. pistol squat, dips, step-up) mora program upoštevati predznanje in dejansko razpoložljivo opremo.

## Izrecno izven osnovnega pilotnega nabora

Navodila še niso dodana za vaje, ki zahtevajo dodatno ali specializirano opremo oziroma so napredne in niso privzete v pilotu: počep z ročkama ob telesu, step-up, dips na bradlji, pistol squat, Patrick step in počep s podprtimi petami. Preden katera od teh vaj postane del pilotnega izbora, je treba dodati in vsebinsko pregledati njeno amplitudno navodilo.

## Omejitve in naslednji koraki

- Pokrit je osnovni pilotni nabor, ne vseh 128 vaj.
- Angleška strukturirana navodila še niso dodana; angleški izhod mora ostati zaprt.
- Frontend še ne prikazuje štirih strukturiranih elementov ločeno. To je treba povezati in preveriti v skupni razvojni različici.
- Pred formalnim zaključkom C1 je treba vse opise vsebinsko potrditi, preveriti dejanski izbor vaj, ki ga generira pilot, in opraviti integracijske ter uporabniške teste.
