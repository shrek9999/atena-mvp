# ATENA Pilot Readiness — Slovenian pilot catalogue

Status date: 2026-12-24

## Scope

The first Slovenian pilot uses a deliberately limited, explicitly reviewed subset of the canonical 128-exercise catalogue. The remaining records retain `review_status_sl=needs_review` and are excluded automatically by `get_exercises(language="sl")`.

The subset is not a new training methodology and does not replace the canonical catalogue. It is a controlled release gate for the first pilot.

## Slovenian exercise guidance approved for the pilot

The following 20 IDs have had their Slovenian cues, common errors, warnings, execution steps and available range-of-motion guidance checked for editorial consistency:

- Squat: `air_squat`, `squat_goblet`, `supported_squat`
- Lunge: `supported_split_squat`, `reverse_lunge`
- Hip hinge: `bodyweight_hip_hinge`, `romanian_deadlift`
- Horizontal push: `push_up_incline`, `push_up`, `dumbbell_floor_press`
- Horizontal pull: `band_row`, `dumbbell_bent_over_row`, `trx_row`, `barbell_bent_over_row`
- Vertical push: `band_overhead_press`, `overhead_press`, `plate_overhead_press`, `pike_push_up`
- Supporting work: `glute_bridge`
- Vertical pull: `pull_up`

`dead_bug` and `farmer_carry` remain in the canonical catalogue but are returned to `needs_review` for Slovenian use until exercise-specific range-of-motion guidance is added and reviewed. They are excluded from Slovenian generation. The English technique and safety review fields remain unchanged. This Slovenian review is an editorial language review; it is not a new clinical assessment or a claim of independent medical certification. Any future change to exercise technique, contraindications or loading requires a separate content review.

## Equipment and pulling safeguards

- A resistance-band row requires both a resistance band and a confirmed secure anchor.
- TRX rows require purpose-built straps and a securely installed anchor.
- Bilateral dumbbell/kettlebell bent-over rows require a confirmed pair of implements and an explicit six-pattern hinge decision of `READY`, regardless of experience level. A single kettlebell, general training experience or a completed learning checklist is not enough.
- Dumbbell floor press and farmer carry also require a confirmed pair of implements.
- Barbell rows require the appropriate barbell setup.
- A bodyweight-only profile, a chair or generic household support does not imply a safe horizontal pull. ATENA must not invent one.
- `inverted_row_table` remains legacy-inactive and is not part of this pilot.
- One-arm kettlebell rows are not part of the ATENA pathway and must not be used as a fallback or required demonstration.

## Six movement-learning modules and approved video coverage

The existing learning endpoint returns only owner-approved, embed-approved records from the curated video registry. The six module demonstrations are:

- Squat — bodyweight squat / air squat method.
- Hip hinge — dowel hip-hinge method.
- Horizontal push — incline push-up method.
- Horizontal pull — dowel bent-over-row learning method. This is an unloaded pattern-learning demonstration, not a loaded row demonstration.
- Vertical push — light overhead-press learning method. This is a light technique demonstration, not a prescription for a heavy press.
- Lunge — reverse-lunge method.

The video registry must continue to distinguish exact exercise demonstrations from general pattern demonstrations. A general demonstration must not be presented as an exact exercise video. Preview playback still requires a real browser check.

## Preview token alignment

The Preview API uses one shared pilot token across three locations:
- Render service: `AI_COACH_TEST_TOKEN`
- Cloudflare Pages Preview: `ATENA_PILOT_TOKEN` (preferred) or `AI_TRAINER_PREVIEW_TOKEN`
- GitHub Actions repository secret: `AI_COACH_TEST_TOKEN`

All active values must match because Cloudflare forwards the token as `X-Pilot-Token` and the backend validates it against Render's `AI_COACH_TEST_TOKEN`. The earlier token mismatch was resolved before the successful Preview smoke run. Secret values were not read or exposed. Keep them inside the relevant dashboards; never paste tokens into chat or commit them.

The Render Preview service now has `GEMINI_API_KEY` configured. The key is kept server-side and was not read or exposed during this verification. The live smoke confirmed `chat_available=true` without making a model inference request.

## Release gates still required

1. Run the four-profile, two-consecutive-session C4 matrix against this actual catalogue (no test-only blanket approval fixture).
2. Confirm all generated Slovenian programme exercises belong to the approved set.
3. Confirm bodyweight-only profiles do not receive an invented horizontal pull.
4. Confirm regular kettlebell profiles can use bilateral bent-over rows only with a confirmed pair and appropriate hinge readiness.
5. **PASS (2026-12-24):** Render Preview backend smoke — health, pilot access and Gemini configuration, six approved demonstrations, Slovenian programme generation and no-storage assertions.
6. Run live Cloudflare Pages → Render API smoke tests in Preview using the private preview session.
7. Verify all six learning demonstrations play in the browser. Gemini configuration is confirmed; an actual model inference and conversational quality check remain outstanding. The automated smoke does not make a model request.
8. Keep production deployment and personal-data persistence disabled until privacy and pilot acceptance are confirmed.

## Pilot release principle

Do not widen the Slovenian catalogue by changing a status alone. Each new exercise requires review of its Slovenian instructions, execution, tempo where applicable, range of motion, control points, adaptations, common errors and warnings. Keep technique/safety approval separate from translation review.


## Operational verification — 2026-12-24

- Render Preview deployment is live and `/health` returned HTTP 200.
- Backend CI passed on the active Preview baseline.
- Live smoke workflow run `51311202502` completed successfully: health, pilot token, Gemini chat configuration, storage disabled, all six approved demonstration records and a real Slovenian catalogue-backed two-session programme all passed.
- The smoke workflow did not invoke Gemini inference. A controlled conversational quality check remains a separate release gate.
- Persistent user-data storage remains disabled. No database writes, migrations or production deployments were performed.
- Backend tests now include an explicit `/coach/status` readiness contract: missing key fails closed, configured key reports provider/model without exposing the secret, and invalid pilot token is rejected.
