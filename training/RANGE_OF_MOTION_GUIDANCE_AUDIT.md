# C1 – audit strukturiranih navodil za amplitudo

## Namen

Navodila za amplitudo morajo uporabniku povedati, kje se gib začne, do kod naj gre, po čem prepozna kakovostno končno točko in kako obseg prilagodi. Ne uporabljamo univerzalnih kotov ali obvezne maksimalne globine: amplituda je odvisna od telesnih proporcev, razpoložljive gibljivosti, nadzora in odziva posameznika.

## Podatkovni model

Vsaka pokrita vaja uporablja lokalizirano polje `range_of_motion_guidance_sl` z natanko štirimi obveznimi besedilnimi ključi:

- `start_position`: začetni položaj in izhodiščna postavitev;
- `target_range`: ciljna pot oziroma merilo končne točke;
- `control_criteria`: vidni/občuteni kriteriji, ki morajo ostati izpolnjeni;
- `adjustment`: kako obseg zmanjšati, povečati ali vajo prekiniti.

Obstoječe besedilno polje `range_of_motion` ostane kot združljiv povzetek za starejše odjemalce. Backend v odgovoru kataloga posreduje tudi strukturirano polje. Frontend ga mora v naslednjem integracijskem koraku prikazati brez izgube pomena; do takrat ostaja obstoječi povzetek.

## Pokritost prvega sklopa

Strukturirana slovenska navodila so dodana za 18 osnovnih vaj, ki pokrivajo šest dogovorjenih vzorcev:

| Vzorec | Vaje |
|---|---|
| Počep | `air_squat`, `squat_goblet`, `supported_squat` |
| Predklon / hinge | `wall_hip_hinge`, `bodyweight_hip_hinge`, `romanian_deadlift`, `kettlebell_lateral_deadlift` |
| Horizontalni potisk | `push_up`, `dumbbell_bench_press` |
| Horizontalni poteg | `band_row`, `one_arm_row`, `trx_row`, `inverted_row_table`, `kettlebell_one_arm_row` |
| Vertikalni potisk | `overhead_press`, `pike_push_up` |
| Izpadni vzorec | `split_squat`, `reverse_lunge` |

## Varnostna in vsebinska pravila

- Ne predpisujemo enake globine ali kota za vse uporabnike.
- Ne enačimo »polne amplitude« z največjo možno amplitudo za vsako ceno.
- Končna točka je omejena z nadzorom, stabilnostjo in odsotnostjo stopnjevanja simptomov.
- Regresija amplitude je legitimna prilagoditev, ne neuspeh.
- Napredovanje pomeni postopno širjenje obsega ob ohranjeni kakovosti izvedbe.
- Pri domači opremi (npr. miza ali opora) mora biti stabilnost konstrukcije potrjena; sicer vaja ni primerna.

## Omejitve in naslednji koraki

- Pokrit je prvi osnovni sklop, ne še vseh 128 vaj.
- Angleška strukturirana navodila še niso dodana; angleški izhod mora ostati zaprt, dokler ni opravljena strokovna lokalizacija.
- Frontend še ne prikazuje štirih strukturiranih elementov ločeno. To je treba preveriti in povezati v skupni razvojni različici v koraku 3.
- Pred formalnim zaključkom C1 je treba razširiti pokritost na preostale vaje, ki so dejansko vključene v pilotne programe, in potrditi vsak opis z vsebinskim pregledom.
