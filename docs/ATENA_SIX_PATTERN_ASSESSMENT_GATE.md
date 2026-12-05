# ATENA — mandatory six-pattern learning gate

**Current rule (3 Dec 2026):** an individual programme can be generated only after the user completes all six foundational movement patterns and all six registered internal control criteria for each pattern.

## Required patterns

1. squat
2. hinge
3. lunge
4. horizontal_push
5. horizontal_pull
6. vertical_push

## Completion semantics

- Each pattern must be present and have status `completed`.
- Its criteria object must contain exactly the six registered criterion IDs, each with value `true`.
- `in_progress`, absent and `excluded` patterns block programme generation.
- A temporary exclusion is resumable navigation only. It never counts as completed and cannot unlock Finish, camera consent or programme generation.
- Partial progress may be retained for later continuation when persistence is explicitly enabled and approved.
- The four visible frontend checkpoints are grouped summaries of the six internal criteria; do not create six extra user-facing checkboxes.

## Enforcement

- The frontend disables final completion until all six patterns are completed.
- The Cloudflare Pages plan proxy validates all six patterns, all criteria and the exact six movement-decision keys.
- The Render backend independently validates the same contract before programme generation.
- Unknown, missing, partial, excluded or mismatched values fail closed.

## Methodological boundaries

- Learning completion is a prerequisite for programme generation, not clinical clearance or proof of mastery.
- The vertical-push learning task is a real overhead press using a very light, suitable load. An unloaded arm raise is camera context only and cannot replace the press.
- Camera feedback is optional, coarse and non-diagnostic; it cannot mark a learning criterion complete.
- The programme generator must still apply equipment, symptoms, movement tolerance, exercise-regression, load and recovery constraints.

## Canonical contract

The full request/response and acceptance-test contract is maintained in [ATENA_FRONTEND_BACKEND_GUIDED_LEARNING_CONTRACT.md](ATENA_FRONTEND_BACKEND_GUIDED_LEARNING_CONTRACT.md). Do not reintroduce the old selective one-pattern or subset-programme behaviour.