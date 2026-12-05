# ATENA AI digi trener – backend integracijska pogodba

**Datum:** 4. december 2026  
**Status:** integracijski opis za Preview; ne odobrava produkcijske izdaje.

Ta dokument opisuje samo runtime mejo med Cloudflare Pages frontendom in Flask coach backendom. Ne nadomešča produktnega vira resnice, ki je v frontend repozitoriju `shrek9999/tiny-figolla-016703/docs/ATENA_SOURCE_OF_TRUTH.md`.

## 1. Odgovornosti

- Frontend repo `shrek9999/tiny-figolla-016703` upravlja uporabniški vmesnik, onboarding, prikaz C1, kamero v brskalniku in Cloudflare Pages Functions proxy.
- Ta repo `shrek9999/atena-mvp` gosti Flask coach API prek `coach_routes.py`, registriranega v `app.py`.
- Coach API upravlja strežniško validacijo, učenje, programiranje, gibalne ocene, demonstracije in profilne API-je.
- Ločeni `/decision` in agent/MCP funkcionalnosti so drug produktni vmesnik; niso nadomestilo za coach API in ne smejo obiti njegovih varnostnih pravil.

## 2. Aktivna Preview integracija

| Komponenta | Kanonična vrednost |
|---|---|
| Frontend repozitorij | `shrek9999/tiny-figolla-016703` |
| Frontend Preview veja | `feat/c1-demo-registry-ui-20261203` |
| Frontend PR | [#126](https://github.com/shrek9999/tiny-figolla-016703/pull/126) |
| Backend repozitorij | `shrek9999/atena-mvp` |
| Backend Preview veja | `feat/strict-six-pattern-program-gate-20261203` |
| Backend PR | [#182](https://github.com/shrek9999/atena-mvp/pull/182) |
| Render Preview storitev | `atena-phase1-preview` |
| Preview base URL | `https://atena-phase1-preview.onrender.com` |

Preview Pages mora uporabljati `ATENA_BACKEND_URL` z zgornjim URL-jem. Rezervni frontend fallback za vse hoste `atena-ai-trener.pages.dev` mora kazati na isto storitev. Produkcijski fallback je ločen in se ne sme uporabiti v Preview okolju.

## 3. API pot

| Cloudflare Pages Function | Flask coach endpoint |
|---|---|
| `POST /api/chat` | `POST /coach/chat` |
| `POST /api/plan` | `POST /coach/program` |
| `POST /api/movement-assessment` | `POST /coach/movement-assessment` |
| `GET /api/learning-demonstrations` | `GET /coach/learning-demonstrations` |
| `/api/profile/**` | `/coach/profile/**` |
| `GET /api/status` | `GET /coach/status` |
| `GET /api/profile/status` | `GET /coach/storage/status` |

Frontend proxy je edina predvidena brskalniška vstopna točka za zaščitene operacije. Backend mora še naprej samostojno validirati občutljive podatke in ne sme zaupati temu, da je zahtevo predhodno preveril frontend.

## 4. Avtentikacija in zasebnost

- `X-Pilot-Token` se posreduje samo iz strežniškega okolja.
- Profilne operacije dodatno zahtevajo `X-Profile-Token`.
- Ne vračaj skrivnosti, internih URL-jev ali podrobnosti omrežnih napak v uporabniških odgovorih.
- Profilna baza ostane izključena (`storage_enabled: false)), dokler ni ločeno odobrena zasebnost in konfiguracija.
- Razvojni testi uporabljajo sintetične podatke.

## 5. Pravilo šestih vzorcev

Backend je zadnja izvršilna varnostna meja za izdelavo individualnega programa. Program se zavrne, če katerikoli od šestih vzorcev manjka, ni zaključen, je začasno izločen ali nima vseh zahtevanih potrjenih kriterijev. Frontend in Cloudflare proxy to pravilo dodatno uveljavljata, vendar backend validacije ne sme opustiti.

Samoocena ali kamera nista klinična diagnoza, certifikacija tehnike ali samodejno dovoljenje za težko obremenitev.

## 6. Spremembe pogodbe

Vsaka sprememba endpointa, oblike zahtevka/odgovora, avtentikacije ali validacije zahteva:
1. usklajeno spremembo frontend proxyja;
2. spremembo backend endpointa;
3. regresijski test na obeh straneh;
4. uspešen Preview smoke test celotne poti;
5. dokumentirano spremembo pogodbe.

Ne ustvarjaj vzporedne veje ali drugega registra za isto funkcionalnost. Ne združuj kandidatnih PR-jev v `main` brez ločenega pregleda in odobritve.
