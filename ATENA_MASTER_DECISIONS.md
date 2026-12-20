# ATENA — Master decisions and project source of truth

**Document status:** initial baseline  
**Last consolidated:** 2026-12-18  
**Repository:** `shrek9999/atena-mvp`  
**Working branch at consolidation:** `feat/strict-six-pattern-program-gate-20261203`

This document records decisions explicitly confirmed by the owner and the working rules for future ATENA work. It is intended to prevent repeated debate and loss of decisions when a conversation ends.


- **CONFIRMED — External-load progression evidence:** for every exercise with `loading_mode=external_load`, actual positive `load_kg` must be recorded for every set in both of the last two comparable exposures. Missing, partial, zero or negative load means `collect_data`; it must never be treated as permission to progress to a bodyweight or harder variation. The two exposures must use the same per-set load. ATENA may recommend the smallest available load increment only when all other progression criteria are met; it must not invent or automatically apply kilograms.

## 1. How decisions are governed

### 1.1 Status labels

- **CONFIRMED** — owner-approved decision. It remains in force until the owner explicitly changes or revokes it.
- **OPEN** — unresolved question. Do not silently treat it as approved.
- **REJECTED** — a direction the owner has rejected. Do not propose or reintroduce it unless new evidence materially changes the situation; explain why before doing so.
- **IMPLEMENTATION / VERIFY** — an accepted requirement whose implementation or test evidence still needs checking. A requirement is not complete merely because code or a commit message claims it is.

### 1.2 Change control

1. Never silently overwrite a CONFIRMED decision.
2. If a new request appears to conflict with an existing decision, point out the conflict and ask only when the owner's intent is genuinely unclear.
3. When the owner explicitly changes a decision, update this document: mark the old wording as superseded, record the new decision and date, and identify affected code, tests, documentation and UI.
4. Distinguish clearly between **decided**, **implemented**, **tested**, **deployed** and **owner-approved**.
5. Do not claim completion without evidence from the relevant files, tests, preview or deployment.
6. Keep this document concise enough to consult at the start of every new work session. Link detailed specifications rather than duplicating them.

## 2. Product and business direction

- **CONFIRMED — Primary customer:** consumer.
- **CONFIRMED — Business objective:** both a sustainable consumer product and future business-to-business opportunities.
- **CONFIRMED — Product direction:** continue and improve the existing ATENA project, preserving sound work. Do not restart from zero without a documented audit showing that continuation is materially worse.
- **CONFIRMED — Core product:** an AI digital personal trainer that produces individualized, usable training plans and explains what to do, how to do it, with what load, how many repetitions and when to progress.
- **CONFIRMED — Communication and interface:** concise, clear Slovenian; minimal unnecessary text, repeated explanations and forms. The product should guide the user conversationally.
- **CONFIRMED — Cost constraint (reaffirmed 2026-12-20):** ATENA development must remain free until the product generates revenue. Do not use paid tools, paid browser automation, wallet top-ups, paid plans or new paid infrastructure before revenue. Use existing free tiers and local/offline verification. Revisit paid tooling only after revenue begins or the owner explicitly changes this decision.

## 3. Training methodology and programming rules

### 3.1 Core training goals

The current core goal categories are:

1. Strength and muscle mass (combined for non-advanced users).
2. Functional training.
3. Conditioning.
4. Fat loss.

### 3.2 Movement quality and exercise roles

- **CONFIRMED —** distinguish movement learning, preparation, balance/stability work and actual work-set exercises. A learning or balance drill must not be used to fill a main loaded strength slot.
- **CONFIRMED —** for strength-oriented plans, the generator must select an appropriate main exercise for the required movement pattern and available equipment. It must not fill the main loaded block with a low-load learning drill or balance exercise when an appropriate strength exercise is available.
- **CONFIRMED —** exercise selection must account for the user's equipment, goal, experience, movement capability, exercise role, loading mode and loading potential. Equipment availability alone is not enough to determine whether an exercise is appropriate.
- **CONFIRMED —** do not change training methodology merely to make tests pass. Tests must reflect the approved methodology.
- **CONFIRMED —** do not prescribe a squat pattern as normal training work until the user's squat pattern has been sufficiently established, according to the movement assessment rules.

### 3.3 Confirmed prescription distinction — general Strength, specific Strength and Hypertrophy (owner-confirmed 2026-12-19)

These rules are now the approved methodological source of truth for programming and C2 implementation.

- **CONFIRMED — General Strength + Muscle Mass (combined goal for non-advanced users):** use approximately **8–15 repetitions** as the normal working range. This is general resistance training intended to develop both general strength and muscle mass; do not program it as maximal-strength work by default.
- **CONFIRMED — Specific Strength:** use higher relative loading, normally **80% 1RM or above** where a reliable training max/load basis exists, and lower repetition ranges. A representative prescription is **5 × 5**. Do not infer a kilogram load when ATENA does not have reliable user-specific load data.
- **CONFIRMED — Hypertrophy:** a broad range of approximately **6–30 repetitions** is acceptable. The key stimulus is sufficiently hard working sets close to muscular failure, while maintaining technical quality and individual recovery. Repetition count alone does not define an effective hypertrophy prescription.
- **CONFIRMED — Beginners:** prioritize movement learning, control, consistency and gradual adaptation rather than high relative intensity or proximity to failure. Preserve the approved beginner baseline: **8–12 reps, approximately 3 RIR, 3 working sets for main exercises and 2 working sets for unilateral exercises**.
- **CONFIRMED — RIR and safety:** RIR is an effort target, not a substitute for movement quality. Do not prescribe failure where technique, readiness or safety does not support it. Power work remains separate and ends before visible fatigue reduces speed or quality.
- **CONFIRMED — Exercise-specific dosing:** the above are goal-level ranges, not an instruction to force every exercise into one range. Respect exercise role, loading mode, equipment, movement readiness, unilateral/bilateral nature, available evidence and the user's actual performance.
- **IMPLEMENTATION / VERIFY —** align generator, adaptive progression, EXERCISE_SYSTEM documentation, tests and user-facing explanations with these distinctions. Remove conflicting generic 10–15 or 6–10 overrides only where they contradict the selected goal and user level. Tests must encode these approved rules.

### 3.3 Loaded strength: important distinction

Do not apply a simplistic rule that every exercise in a strength plan must use external weights.

- A push-up can be a legitimate main horizontal-push work-set exercise. Its suitability depends on the user's capability, progression and program context; do not reject it automatically because the user selected kettlebell equipment.
- A glute bridge can be progressively loaded. Do not assume it is always an unloaded drill. Verify whether the generated prescription actually specifies a suitable load and whether the variation can be performed with the user's equipment.
- Conversely, an unloaded bridge or other low-load variation must not displace a suitable loaded hip-extension main exercise when the program requires one and an appropriate option is available.
- For every main strength slot, verify the actual variation and prescription, not just the exercise ID or its catalogue label.
- **CONFIRMED — CURRENT KETTLEBELL GAP:** the current `glute_bridge` record supports bodyweight/dumbbell, not kettlebell; `hip_thrust` requires a bench and barbell. A kettlebell-only strength/hypertrophy plan must not present the bodyweight bridge as a kettlebell-loaded hip-extension exercise.
- **IMPLEMENTED — 2026-12-18:** when no approved, equipment-compatible loaded hip-extension exercise exists for a kettlebell-only profile, ATENA omits that slot rather than mislabelling the bridge. If squat is READY or has already been selected as work in an earlier session, the generator adds another confirmed loaded squat to preserve a useful second session. It must not substitute a single-leg RDL or balance drill.
- Regression coverage verifies bodyweight, dumbbell, resistance-band and kettlebell eligibility, plus two consecutive kettlebell workouts. The full backend decision suite passed **1,706 tests** on 2026-12-18.

### 3.4 Movement assessment

The agreed coarse movement-screen set contains six tests:

1. Free squat (not sit-to-stand).
2. Hip hinge with a stick.
3. Reverse lunge.
4. Push-up.
5. Bent-over row with a stick.
6. Overhead press / overhead pressing test.

The overhead test is an **overhead press**, not merely an arm-raise test. Do not replace it without the owner's approval.

The assessment should identify meaningful limitations in movement quality, stability, coordination and range of motion. Do not overstate the importance of tiny asymmetries or micro-movements.

## 4. Exercise catalogue and generator

- **CONFIRMED —** the exercise catalogue and generator must use a consistent, explicit mapping of exercise IDs, movement patterns, training roles, loading modes, loading potential, equipment requirements and suitable variations.
- **CONFIRMED —** the 128-exercise catalogue requires a complete mapping and validation; a partial review is not completion.
- **CONFIRMED —** test all relevant profiles and equipment configurations, including bodyweight-only and kettlebell users, beginners and regular recreational trainees.
- **CONFIRMED —** validate more than one consecutive workout where relevant, to detect repetition and poor session balance.
- **IMPLEMENTATION / VERIFY —** explicitly test all main patterns for kettlebell strength plans, including squat, hinge, horizontal push, horizontal pull, vertical push and hip extension. Existing evidence previously identified gaps in test coverage for several of these slots.
- **IMPLEMENTATION / VERIFY —** verify that a generated strength plan does not substitute a learning, balance or insufficiently loaded exercise for a required main strength slot.
- **IMPLEMENTATION / VERIFY —** inspect the actual generated variation, equipment and prescribed load/reps/tempo/amplitude. Metadata alone does not prove that the prescription is correctly loaded.

## 5. Exercise demonstrations and video source hierarchy

This hierarchy is explicit and must be preserved.

1. **PRIMARY SOURCE — ATENA's own existing demonstration videos.** The current ATENA video register and the owner's existing videos are the default source. Preserve existing valid ATENA videos; do not replace or duplicate them casually.
2. **SECONDARY SOURCE — FZS videos.** Use these only as supplementary material, for missing demonstrations or as additional reference where appropriate.
3. Other sources are exceptional and require quality and suitability review.

Rules:
- Never reverse the priority and present FZS as the primary source.
- Audit the video register against all catalogue exercises.
- Check exercise-to-video mapping, title, actual movement demonstrated, URL validity and whether the video is available to the intended viewer (including unlisted-video access implications).
- Mark missing demonstrations separately from incorrect or unavailable links.
- Do not replace an existing ATENA video merely because another video is easier to find.
- FZS additions must be relevant to the exact exercise and technically appropriate.

## 6. Content quality and language

- **CONFIRMED —** technical exercise content must be accurate, specific to the exercise and consistent with the training methodology.
- **CONFIRMED —** each of the six movement modules must ultimately contain: instruction, execution, tempo, range of motion, four control points and adaptations.
- **CONFIRMED —** prepare and review the canonical technical content in English first, then translate it into Slovenian.
- **CONFIRMED —** keep user-facing Slovenian concise and avoid unnecessary repetition.
- **OPEN / OWNER REVIEW —** draft English exercise and range-of-motion wording is not owner-approved until explicitly reviewed. A draft status in the catalogue must not be described as reviewed or final.

## 7. Development workflow and quality gates

The agreed development priorities have included:

1. Complete C1 catalogue, exercise-role, equipment and demonstration consistency.
2. Complete C2 intelligent selection and individual dosing of variation, load, repetitions, tempo and range of motion.
3. Complete C3 concise Slovenian presentation and remove repetition.
4. Complete C4 validation of generated plans across the agreed user profiles and consecutive sessions.

The owner has also specified that C1 is **not complete** until the final content of all six modules is visible in the application UI.

Working rules:
- Finish and verify the current phase before declaring it complete or moving on.
- Review actual program output in Preview, not just source code.
- Check CI results, Preview deployment and relevant runtime behaviour.
- Align tests with approved methodology; do not weaken methodology to obtain green tests.
- Preserve useful existing work and avoid unnecessary rewrites.
- Do not change production as part of a Preview-only task.
- Report blockers and unverified items honestly.
- **Acceleration rule:** work on one verified backend Preview branch and one frontend Preview branch. Fix one concrete issue, run the full relevant CI, merge only into the active Preview branch, verify deployment/health, then take the next issue. Do not create parallel feature branches for work that belongs to the same phase.
- Backend decision CI must run on `feat/**`, `fix/**` and `integration/**` branches, not only on a single hard-coded branch.
- The Render service is the backend API. The user-facing `/ai-trainer` route belongs to the Cloudflare Pages frontend; do not append `/ai-trainer` to the Render API URL or add a backend redirect for it.
- Do not merge either Preview branch into `main`, change production settings, or enable user-data storage without explicit approval.

## 8. Current technical baseline (verified 2026-12-18)

### Backend
- Repository: `shrek9999/atena-mvp`. **GitHub currently reports this repository as public**, contrary to the earlier statement in this document that it was private. Visibility was not changed during this audit; owner must confirm whether public visibility is intentional.
- Active backend Preview branch: `feat/strict-six-pattern-program-gate-20261203`.
- Current Preview commit: `a5f540f4313688980a72e96a50726e6db2d3b82c`.
- Render service: `atena-phase1-preview`, tracking the active Preview branch, auto-deploy enabled, free plan.
- Backend URL: https://atena-phase1-preview.onrender.com
- Health check: `GET /health` returned HTTP 200 after the latest deployment.
- A request to `/` returns 404. This is expected for the API service; the frontend is hosted separately on Cloudflare Pages.
- Latest Render deployment: `dep-dcifote7bikc7397vfi0`, status `live`.
- Backend PR #182 remains Draft and targets `fix/atena-phase1-contract-tests-20261202`; do not merge it into `main`.
- PR #214 was merged into the active Preview branch on 2026-12-18. It contains the kettlebell hip-extension guard, session fallback and regression tests.
- Backend decision CI: **1,706 passed**, 0 failed on the merged change.

### Frontend
- Repository: `shrek9999/tiny-figolla-016703` (private).
- Active frontend Preview branch: `feat/c1-demo-registry-ui-20261203`.
- Latest checked frontend commit: `011fd7cffeb8f00e2cef6f6222407a98129f963e`.
- Frontend PR #126 remains Draft; do not merge it into `main`.
- Cloudflare Pages project: `atena-ai-trener`.
- Latest Preview deployment: `36d7a255-43bd-44da-8db6-4ee755d50cb4`, build and deploy succeeded.
- User-facing Preview route: https://feat-c1-demo-registry-ui-202.atena-ai-trener.pages.dev/ai-trainer
- Frontend tests: **338 passed**, plus **3 Playwright tests passed**.
- The separate Cloudflare Workers Builds check failed because its Wrangler build configuration is missing the required Preview configuration. This is distinct from the successful Cloudflare Pages deployment and must be resolved or retired separately.

### Production and data safeguards
- Cloudflare Pages production deployments are disabled.
- Production `AI_TRAINER_ENABLED=false`; the production branch remains `main`.
- No production code, deployment settings or database settings were changed in this audit.
- Supabase was previously checked as healthy with four ATENA tables, zero rows and RLS enabled. Environment-variable values controlling profile storage were not exposed in this review; do not enable storage or change privacy flags until the owner confirms the privacy review.


## 9. Known verification gaps at consolidation

These are not approved behaviours; they are items that must be checked and closed with evidence.

- Complete end-to-end mapping and quality review of all 128 exercises.
- Confirm all six movement modules have final, owner-approved content visible in the UI.
- **C1 code-level verification — 18 Dec:** the frontend contains all six modules, each with four teaching steps, four visible grouped checkpoints and Slovenian translations. The six learning demonstrations are owner-approved in the registry. Frontend CI passed 338 tests and 3 Playwright E2E tests; the Pages Preview deployment succeeded. The route is behind private access, so authenticated live UI review and actual playback of all six videos remain unverified. C1 is **not closed** until that smoke test passes.
- Verify every ATENA-owned demonstration video remains correctly mapped and plays as intended.
- Audit missing demonstrations and add only suitable supplementary FZS videos.
- Verify kettlebell strength prescriptions across all main movement patterns, including the actual prescribed loading. Hip-extension gap is now guarded by code; a dedicated, owner-approved kettlebell hip-extension exercise and matching ATENA demonstration are still absent.
- Review the kettlebell beginner horizontal-pull fallback (`kettlebell_one_arm_row`): it is currently an internal-support catalogue record and has no exact ATENA video mapping. Do not mark this exercise fully approved until technique, safety and demonstration are checked.
- Verify generator output for bodyweight-only and kettlebell users, beginner and regular recreational profiles, and consecutive sessions.
- **C4 automated verification — 18 Dec:** backend tests cover bodyweight-only and kettlebell-only profiles at beginner and regular levels, two consecutive sessions and equipment-safe exercise selection. The full backend decision suite passed 1,706 tests. Visual review of the generated programmes in the authenticated Pages Preview remains open.
- Confirm current database, privacy and persistence safeguards before enabling any user-data saving or other sensitive production behaviour.

## 10. Standard for every future progress report

Every report should separate:

- **Completed:** changes actually made.
- **Verified:** tests, Preview behaviour or other evidence that passed.
- **Not completed / blocked:** remaining work and the reason.
- **Next step:** the single next action in priority order.

Never label something complete solely because a code change was committed, a test was added, or a deployment succeeded.

## 11. Session handoff checklist

At the start of a new ATENA conversation:

1. Read this document first.
2. Check the latest repository state and current active branch; do not rely solely on this snapshot.
3. Read the relevant detailed specifications and inspect the relevant code/tests before making changes.
4. Treat CONFIRMED decisions as binding unless the owner explicitly changes them.
5. Continue from the latest verified project state; do not restart already completed work.
6. At the end of a work session, update this document if any decision, status, branch, deployment or priority changed.

---

**Owner authority:** The owner may change any decision at any time. Until then, CONFIRMED decisions in this document remain in force.


## 12. C1 closeout and C2 handoff — 18. 12. 2026

This addendum supersedes older C1 status notes above. Status is based on the active Preview branches and their verified deployments, not on the draft PR targeting production.

### C1 — CLOSED in Preview

- Backend Preview branch: `feat/strict-six-pattern-program-gate-20261203`; merge commit `d3e8fd754a3591ea5f74d7e5357cbe1738e5eb48`.
- Backend CI run `50354410861`: **1,718 passed**, 66.12 s.
- Render Preview deployment `dep-dcin73uq1p3s73drd5ag`: **live** on the merge commit.
- Frontend Preview branch: `feat/c1-demo-registry-ui-20261203`; C1 ROM review-gate merge commit `d7d77d35350225e5bc62fda9cf22eded0c6bceec`.
- Frontend CI run `50356519763`: **342/342 offline tests passed; 3/3 Playwright tests passed**.
- Cloudflare Pages Preview deployment `7d54fa7a`: **success** on the frontend merge commit.
- The owner confirmed that the demonstrations and real camera flow were already manually tested and work.
- Catalogue audit: 128 unique exercise IDs; all 128 contain the core movement pattern, movement role, loading mode/potential, training purpose, English cues, warnings and ROM text. Every record has an equipment mapping through `equipment` or `equipment_any`. The 61 main-role exercises are distinct from learning, stability, mobility and accessory roles.
- Video registry: 27 unique approved ATENA video records are present in both frontend and backend registries. Exact demonstrations are shown only where the registry explicitly maps one; no missing video is invented.
- Unreviewed exercise-specific ROM guidance is now hidden in the UI. English ROM text is displayed only with explicit `range_of_motion_en_review_status=reviewed`; Slovenian structured ROM is displayed only with explicit `review_status_sl=reviewed`.
- Backend row guard: a beginner can receive the bilateral dumbbell/two-kettlebell bent-over row only after hinge readiness is `READY`. Unilateral internal-support rows cannot fill the main loaded horizontal-pull slot. No kilogram is invented or changed automatically.
- Production was not changed. Frontend PR #126 remains Draft because it targets `main`; profile persistence remains behind the existing privacy gate.

### C2 — implementation audit and next phase

**Already present in code:**
- `training/exercise_progression.py` implements per-exercise rep-first progression, two-comparable-exposure checks, actual per-set load/reps/RIR evidence, execution-quality, tempo-control, range-control and recovery gates.
- Load progression provides guidance for the smallest available increment; it does not invent or automatically apply kilograms.
- Variation changes use only explicit `progression_ids`, compatible equipment/experience and readiness. Tempo is not changed to manufacture progression; range is reduced or held when control evidence requires it.
- `ai-trener-profile.js` contains set-by-set logging for reps/time, actual load, RIR, execution quality, tempo control and range control, plus progress/adaptation display.
- Backend `POST /coach/adaptive-decision` evaluates a supplied session snapshot without creating a saved profile or session.
- Frontend `POST /api/adaptive-decision` was added through PR #157 and deployed to Preview as `107602d1` (commit `8cda59d6ce8fccad5f3357015c98fa3676455855`). It is POST-only, Preview-gated and reuses server-side origin, rate-limit, body-size and pilot-token protections. It does not write profile/session data.

**Still open for C2:**
1. Connect the per-exercise workout log to the stateless endpoint without server-side persistence, or wait for explicit privacy approval before enabling the saved-profile flow. Do not enable profile storage as part of C2 by default.
2. Keep the 31 explicit progression links across 24 catalogue records (22 of 61 main-role exercises) as the only automatic variation graph. The remaining 39 main exercises have no explicit variation ID; same-exercise dose progression is allowed, but do not invent targets. Review each potential link individually.
3. Review the exercise-specific English ROM text before marking it approved. All 128 records currently have text, but 122 are marked draft and 6 have no explicit review status; none are explicitly approved. All 128 Slovenian localization statuses remain `needs_review`. The UI now hides unreviewed ROM text.
4. Reconcile the written rep-range guidance in `training/EXERCISE_SYSTEM.md` with the actual generator/test contract before changing programming. The document says beginners generally use 8–12 and regular trainees 6–10 for main squat/hinge, while current generator tests cover a different three-set rep-first prescription. Do not silently change either side.
5. Add an end-to-end C2 test for the authenticated workout-feedback/adaptation flow using synthetic data, while keeping production data storage disabled.

### C2 progress — local-first feedback path — 18. 12. 2026

**Implementation decision:** IndexedDB is the primary local-history store; JSON is only an optional export/backup, not the day-to-day workflow.

- Frontend implementation is in PR #158 (branch feat/c2-local-first-history-20261218): explicit local opt-in, IndexedDB history capped at 50 sessions, local export and deletion controls, and a connection from the existing set-by-set logger to the stateless adaptation endpoint.
- The user is told that browser data is not encrypted. For analysis, the recent structured snapshot is transmitted temporarily to the ATENA Preview backend; the endpoint does not persist it. Symptom/discomfort details are excluded from this local snapshot. Average heart rate remains behind the separate health-data consent.
- Backend PR #225 was merged to the active Render Preview branch as commit 54b9f9da0e018eb153a3dcc0d462d81875090d0f; Render deployment dep-dcinj4qjnfac73au2it0 is LIVE. The stateless snapshot now validates and preserves conditioning blocks using the existing conditioning validator. Backend CI: 1,721 tests passed.
- The frontend browser test exercises local IndexedDB storage and the stateless conditioning request with synthetic data. The local mode provides recommendations only; it does not automatically rewrite the current or next programme.
- Frontend PR #158 (runtime implementation), PR #159 (two-session browser test) and PR #160 (privacy/status copy) were merged to the active Preview branch; latest merge commit 64acc1f2aa721086ae3dcf288198b4923574d969. Cloudflare Pages Preview deployment 369942b8 completed successfully; stable Preview alias: https://feat-c1-demo-registry-ui-202.atena-ai-trener.pages.dev/ai-trainer. Frontend CI: 349/349 offline tests and 4/4 Playwright tests passed. The browser test saves two consecutive local sessions, verifies newest-first ordering and sends both in a mocked stateless conditioning request; it does not yet prove the authenticated live Preview endpoint or database non-persistence end to end.

**C2 is not yet closed.** Remaining gates:
1. Verify the complete local-history → stateless endpoint flow against the live, authenticated Preview using synthetic two-session histories; confirm no profile/session database writes.
2. Resolve the written 8–12 beginner / 6–10 regular prescription versus the generator's current three-set 10–15 contract. Do not silently change either.
3. Review exercise-specific English ROM guidance and Slovenian localization before marking content reviewed. None of the 128 English ROM records is currently approved; all Slovenian statuses remain needs_review.
4. Review the existing 31 explicit progression links individually. Do not invent variants for the remaining 39 main-role exercises.

### Next order
1. Complete the no-server-persistence C2 feedback path and verify it against synthetic two-session histories.
2. Review and reconcile exercise-specific progression and ROM content.
3. Proceed to C4: verify four representative profiles and two consecutive workouts in Preview.
4. Keep production release and persistent profile storage separate until privacy is explicitly approved.


### C2 implementation status — superseding update, 19. 12. 2026

The 18 December open-item list above is historical. The following owner-confirmed methodology and implementation supersede its earlier rep-range conflict.

**Owner-confirmed prescription contract**
- General Strength + Muscle Mass: 8–15 reps for regular/non-advanced trainees.
- Beginner Strength, Hypertrophy and combined Strength + Muscle Mass: 8–12 reps, approximately 3 RIR, three sets for bilateral main exercises and two sets for unilateral exercises. This baseline is protected from generic short-session set caps; remove lower-priority work rather than silently changing it.
- Specific Strength: intermediate/advanced only, focused loaded main-lift work, 5 × 5 at approximately 2 RIR. Use about 80% 1RM or above only with a reliable training-max basis; otherwise select load by RIR. Never infer kilograms or percentage. Rest is FZS-compliant 3–5 minutes (current generator: 4 minutes for squat/hinge and 3 minutes for pressing; 45-minute sessions use 3 minutes for primary 5 × 5 work).
- Hypertrophy: effective range approximately 6–30 reps; proximity to failure is subordinate to technique, tempo/range control and recovery.

**Implementation merged into the active Preview branch via PR #226**
- training/program.py now preserves the distinct general Strength + Muscle Mass, specific Strength and Hypertrophy prescriptions; uses focused specific-strength session templates; protects 5 × 5 from generic volume trimming; and keeps regular main resistance work at three sets where appropriate.
- Target RIR now flows from the prescription into the frontend set-by-set logger, local IndexedDB history and stateless adaptive-decision payload. Backend validation accepts only target RIR 1–10; RIR 0 is rejected.
- The progression engine compares actual set-by-set RIR with the exercise-specific target. Load progression still requires two comparable successful quality exposures, and variation changes remain restricted to explicit progression_ids, compatible pattern/role, equipment, experience and readiness.
- Specific-strength load guidance is visible in the UI: approximately 80%+ only when a reliable 1RM/training max exists; otherwise choose a load for 5 reps at about 2 RIR. No kilograms are fabricated.
- All 31 existing progression links were structurally audited: targets exist; pattern, role and goals are compatible; no level regression was found. Existing automated graph tests cover cycle/integrity rules. No links were invented for the remaining 39 main-role exercises.
- Backend CI for code head 4e1f4539087b0f430bff613fdd90c1c365584740: 1,725 tests passed. Documentation updates in this commit still require the final CI run.
- Frontend Preview includes target-RIR logging and has a successful Cloudflare Pages Preview deployment at https://feat-c1-demo-registry-ui-202.atena-ai-trener.pages.dev/ai-trainer. Frontend CI: 349/349 offline tests and 4/4 Playwright tests passed.
- PR #226 merged into feat/strict-six-pattern-program-gate-20261203 as commit a696fa3a98b7d22bf5251d232c537225d7d21e66. Render Preview deploy dep-dcj3h2bbc2fs73fjer4g is LIVE; service /health returned HTTP 200 in Render app logs after startup. Backend CI on the merge commit: 1,725 tests passed. Main/production was not changed; production flags and persistent profile storage remain unchanged/disabled.

**Remaining acceptance/release gates**
1. After PR #226 merges to the Preview branch and Render deploys, run a live authenticated Preview smoke test with synthetic two-session history and verify no profile/session database writes. The automated backend two-session API test and frontend two-session browser test pass, but the live authenticated check has not been performed because the preview secrets are not exposed through the connected account tools; do not request or print secret values.
2. ROM guidance review remains a separate content-release gate: unreviewed English ROM text and Slovenian localization stay hidden until reviewed. Do not mark any ROM record reviewed automatically.
3. Keep production release and persistent profile storage separate until privacy is explicitly approved.

**Status:** C2 prescription/progression implementation is merged and deployed in Preview. C2 acceptance remains open only for the live authenticated two-session Preview smoke test with explicit verification of no profile/session database writes. ROM text review remains a separate content-release gate.

### C2 final implementation follow-up — 19. 12. 2026

- Follow-up PR #227 fixes the exact-target boundary in adaptive progression: a valid target RIR of 1 no longer triggers dose reduction when actual RIR is exactly 1; dose reduction remains when actual RIR falls below the exercise-specific target. Validation feedback now correctly states that target RIR accepts 1–10; actual RIR 0 remains a possible logged outcome, but target RIR 0 is rejected.
- Regression test added for two comparable specific-strength 5×5 exposures at exactly 1 RIR.
- PR #227 merged to the active Preview branch as commit `b4b562851c01527c16c820dee5537844aa9176a1`.
- Backend CI: **1,726 tests passed**.
- Render Preview deployment `dep-dcj3ljc9v7es73c9bt60` is LIVE. Render health-check requests returned HTTP 200 on the new instance after deployment.
- No production branch, production flag, or persistent profile storage was changed.
- C2 prescription/progression implementation and Preview deployment are complete. The sole remaining acceptance check is a live authenticated two-session Preview request through the Pages proxy, followed by explicit verification that no profile/session rows are written. The connected tools do not expose the Preview secret values or an authenticated browser session, so this check has not been claimed as passed. Do not copy secrets into chat or enable profile persistence to work around this limitation.

### Generator progression guard — 20. 12. 2026

- **IMPLEMENTATION / VERIFY —** a single session-level `difficulty=easy` rating must not increase target repetitions or work duration in `training/program.py`. It does not contain exercise-specific set-by-set evidence and cannot prove that every set met the target RIR, range, tempo and technique.
- Per-exercise progression remains exclusively in `training/exercise_progression.py` and the adaptive-decision workflow. It requires two comparable exposures and checks completed sets, actual reps, per-set load where applicable, target RIR, execution quality, tempo, range and recovery. Load is guidance only; ATENA never invents or applies kilograms.
- A single easy rating now holds the generated dose pending sufficient history. Hard, incomplete or poorly recovered sessions retain their conservative dose-reduction path. Regression tests cover both behaviours.
- This change does not alter movement-readiness decisions, exercise eligibility, the approved beginner 8–12 / 3 RIR / 3 bilateral and 2 unilateral set baseline, or the deliberate use of repeatable exercises across two weekly beginner sessions. No demonstration work, persistence, production deployment or infrastructure change is included.

### Catalogue-driven exercise progression hardening — 20. 12. 2026

- Automatic exercise-variation targets must be publicly active and have reviewed/approved English guidance, technique and safety status. The catalogue validator rejects any automatic link to an internal/legacy or unreviewed target; the runtime selector independently fails closed on the same conditions.
- Programme output now describes progression capabilities per selected exercise: rep progression, an actually available external-load step, an explicit reviewed catalogue variant, or a parameterized execution step with its specific readiness condition. If none exists, ATENA must hold the current exercise rather than invent a harder variant.
- Glute bridge remains the canonical bilateral exercise by default. After two comparable high-quality exposures, the single-leg version may be suggested only as a manual next step; pelvic and trunk control through the full bilateral range must be explicitly confirmed. ATENA does not switch it automatically or silently mark it as per-side.
- The 39 main exercises without a non-empty `progression_ids` list are not automatically 39 defects: many have a same-exercise load progression or a descriptive/manual execution progression in the reviewed `progressions` field. Do not fabricate IDs to make the count look complete. Each such route must be classified from its actual catalog entry before any automatic transition is added.
- Existing movement-readiness, equipment, level, goal and user-approved exercise rules remain unchanged. No demonstration/video work, production changes, persistence or infrastructure changes are included.

### Progression range and manual-step safeguards — 20. 12. 2026

- Rep-first progression increases the prescribed lower bound by exactly one while preserving the upper bound. It must never collapse a range such as 12–20 or 6–8 into a single target.
- After a verified load increase, restart near 10 only when that target lies inside the exercise's current range; never prescribe below the current lower bound. ATENA still gives load guidance only and never invents or applies kilograms.
- Descriptive catalogue progressions are now kept separate from explicit exercise-to-exercise links. They may be shown only as manual suggestions after checking active status, reviewed English guidance/technique/safety, same pattern and compatible role, goal, experience level and equipment. They never trigger an automatic exercise swap.
- If no verified or manually confirmed next step exists, ATENA holds the current variation and tempo instead of suggesting an unverified load or leverage change. Actual changes include localized Slovenian and English explanations.
- Validation on the latest Preview branch candidate: **1,734 tests passed** (GitHub Actions run 50637542013). This is CI validation; live authenticated two-session Preview acceptance remains a separate check.

### Resistance-band progression semantics — 20. 12. 2026

- Resistance-band tension is not treated as a kilogram-based automatic load step because the current set log records `load_kg`, not band identity/tension. Band strength or lever changes remain catalogue-backed manual suggestions requiring confirmation; they are not reported as an automatically measurable load progression.
- Generated `coaching_logic.progression_capabilities` now distinguishes measurable external-load steps, verified catalogue variants, parameterized execution steps and manual catalogue steps. The progression order matches the actual available path for that exercise and selected equipment.
- Latest regression run on this implementation: **1,734 tests passed** (GitHub Actions run 50637805491). Live authenticated two-session Preview acceptance remains outstanding.
