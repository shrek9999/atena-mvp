# ATENA — Master decisions and project source of truth

**Document status:** initial baseline  
**Last consolidated:** 2026-12-18  
**Repository:** `shrek9999/atena-mvp`  
**Working branch at consolidation:** `feat/strict-six-pattern-program-gate-20261203`

This document records decisions explicitly confirmed by the owner and the working rules for future ATENA work. It is intended to prevent repeated debate and loss of decisions when a conversation ends.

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
- **CONFIRMED — Cost constraint:** prefer free options and avoid introducing costs before revenue without the owner's explicit approval.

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

### 3.3 Loaded strength: important distinction

Do not apply a simplistic rule that every exercise in a strength plan must use external weights.

- A push-up can be a legitimate main horizontal-push work-set exercise. Its suitability depends on the user's capability, progression and program context; do not reject it automatically because the user selected kettlebell equipment.
- A glute bridge can be progressively loaded. Do not assume it is always an unloaded drill. Verify whether the generated prescription actually specifies a suitable load and whether the variation can be performed with the user's equipment.
- Conversely, an unloaded bridge or other low-load variation must not displace a suitable loaded hip-extension main exercise when the program requires one and an appropriate option is available.
- **CONFIRMED — External-load progression evidence:** for every exercise with `loading_mode=external_load`, progression requires an actual positive `load_kg` recorded for every set in both of the last two comparable exposures. Missing, partial or zero load means `collect_data`; it must never be interpreted as permission to progress to a bodyweight or harder variation. The two exposures must use the same per-set load. ATENA may recommend the smallest available load increment only when all other progression criteria are met; it must not invent or automatically apply kilograms.
- For every main strength slot, verify the actual variation and prescription, not just the exercise ID or its catalogue label.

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

## 8. Current technical baseline (must be rechecked before relying on it)

The following was the latest recorded state available when this document was consolidated. It is a snapshot, not a guarantee that the repository or deployment has not changed since.

- Repository: `shrek9999/atena-mvp` (private).
- Working / Preview branch last recorded: `feat/strict-six-pattern-program-gate-20261203`.
- Render Preview service: `atena-phase1-preview`.
- Preview URL last recorded: https://atena-phase1-preview.onrender.com/ai-trainer
- Root URL last recorded: https://atena-phase1-preview.onrender.com/
- Last recorded live commit: `367f3688d63dd949788ff3bcc8ea9aeed1665c08`.
- Last recorded deployment ID: `dep-dcielinb9u1s73d5vb50`.
- Last recorded CI / combined status for that commit: success.
- Last recorded PR: #182 (draft; not merged at the time of the check).

Before acting on this baseline, re-check the live branch, latest commit, open PRs, CI and Preview deployment. Do not assume this snapshot is still current.

## 9. Known verification gaps at consolidation

These are not approved behaviours; they are items that must be checked and closed with evidence.

- Complete end-to-end mapping and quality review of all 128 exercises.
- Confirm all six movement modules have final, owner-approved content visible in the UI.
- Verify every ATENA-owned demonstration video remains correctly mapped and plays as intended.
- Audit missing demonstrations and add only suitable supplementary FZS videos.
- Verify kettlebell strength prescriptions across all main movement patterns, especially horizontal pull, vertical push and hip extension, including the actual prescribed loading.
- Verify generator output for bodyweight-only and kettlebell users, beginner and regular recreational profiles, and consecutive sessions.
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
