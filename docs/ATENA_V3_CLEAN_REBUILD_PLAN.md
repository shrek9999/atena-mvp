# ATENA v3 — clean rebuild plan

Status: approved direction for isolated rebuild; no production changes.

## Why v2 is being frozen

The live pilot exposes a state-machine contradiction:

- Guided learning requires completion of six movement-pattern tasks.
- A completed learning task remains `LEARN` until two comparable training exposures establish repeatable capacity.
- The generator treats learning-only `LEARN` decisions as non-work and omits those patterns from resistance sessions.
- The short-session Quality Gate still requires at least three main work patterns and five work sets.

Consequently, a real beginner can complete onboarding and still receive a 14-minute, two-pattern plan that cannot pass the Quality Gate. Existing tests that force every pattern to `READY` do not represent this real pilot state.

The old app remains intact as a reference. Do not patch production to hide or weaken this failure.

## v3 scope

Rebuild the smallest reliable training-program core first. Preserve approved methodology, exercise catalogue, reviewed instructions and video registry where each item passes an explicit audit. Do not add product features during this work.

## Non-negotiable architecture

### 1. One canonical request contract

Define and validate one versioned profile schema shared by UI, API and generator:

- goal: `strength_hypertrophy`, `functional`, or `fat_loss`
- experience, weekly frequency and session duration
- equipment as explicit canonical IDs, including `two_implements`
- separate secure-installation confirmations for suspension trainer, rings, pull-up bar and anchored resistance band
- movement-pattern state and the evidence supporting that state

Reject unknown or contradictory equipment and state values. Do not infer pairs, anchors or secure installations from free text.

### 2. Explicit movement state machine

Use four states, never conflate learning completion with capacity readiness:

- `NOT_ASSESSED`: no loaded work; request the missing safe assessment/learning step.
- `LEARNING_INCOMPLETE`: learning task only; no work sets.
- `INTRO_EXPOSURE`: learning task is completed but two comparable exposures are not yet recorded. Prescribe only an approved, beginner-appropriate introductory exercise when safety criteria and equipment are satisfied. Use conservative dose, controlled tempo, high repetitions-in-reserve and no automatic load progression. Record the exposure separately; it does not mark the pattern capacity-ready.
- `CAPACITY_READY`: ordinary individualized work-set selection and progression are allowed.
- Pain, red flags or an unsafe setup remain explicit blockers and are never overridden by the state machine.

The transition from `INTRO_EXPOSURE` to `CAPACITY_READY` must be evidence-based and server-controlled.

### 3. Programme templates are explicit

For the confirmed two-day, 30-minute beginner strength/muscle-mass profile:

- Session A: squat + horizontal push + horizontal pull.
- Session B: hinge + unilateral knee-dominant strength + horizontal pull.

TRX row is a horizontal-pull option only when a secure suspension-trainer installation is explicitly confirmed and its approved shared inverted-row demonstration is available. Dumbbell bent-over row requires a pair and independently confirmed hinge readiness. Never substitute a one-arm row as the main bilateral pull.

If a required pattern is blocked by pain, an unsafe setup or missing assessment, explain the exact blocker and produce a safe learning-only path instead of fabricating a full strength workout.

### 4. Stage-aware dosing and Quality Gate

The Quality Gate must validate the actual programme stage and the actual generated items:

- distinguish work sets, learning tasks and warm-up
- count only valid main resistance exercises as work sets
- calculate realistic session duration from sets, reps, tempo, transitions and rest
- enforce the selected 30-minute target without filler or arbitrary time inflation
- validate pattern balance and safe pulling in each session
- explain which state or missing setup prevented a full programme

Never lower a gate merely to display a plan. Never count learning tasks as work sets.

## Required acceptance tests before any preview

1. Reproduce the real guided-learning API state, not only synthetic all-`READY` decisions.
2. Test the exact beginner profile: 30 minutes, two sessions, paired dumbbells and securely installed TRX.
3. Test all four movement states independently for squat, hinge, push and pull.
4. Verify the two sessions use the exact A/B pattern structure when safe and eligible.
5. Verify the pull is a demonstrated `trx_row` or an eligible bilateral dumbbell row only when hinge readiness permits it.
6. Verify a missing/unsafe TRX anchor never produces a TRX work set.
7. Verify incomplete learning never gets counted as a work set or as a capacity exposure.
8. Verify introductory exposures can be prescribed safely and recorded, allowing the user to earn capacity readiness without a deadlock.
9. Verify both sessions have realistic duration, adequate work volume for their stage and a passing stage-aware Quality Gate.
10. Run backend unit tests, API contract tests, frontend payload tests and Playwright end-to-end tests against the same committed build.
11. Publish a Preview only after all checks pass; then run the exact profile manually through the live UI and inspect both generated sessions.

## Delivery sequence

1. Freeze v2 Preview as a reference; no production deployment or deletion.
2. Implement the movement-state domain model and canonical request contract.
3. Implement the programme generator and stage-aware Quality Gate.
4. Add real API fixtures from the guided-learning flow and exact profile regression tests.
5. Connect the minimal Slovenian UI.
6. Run CI and end-to-end tests.
7. Publish an isolated v3 Preview and perform the real acceptance run.

## Completion criterion

ATENA v3 is accepted only when the exact beginner profile completes end-to-end and displays two coherent, safe, correctly demonstrated, realistically timed sessions with no Quality Gate errors. A green build alone is not acceptance.
