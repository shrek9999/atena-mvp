> **Current mandatory contract (3 Dec 2026):** every individual programme requires completion of all six foundational movement patterns and every registered control criterion. Temporary exclusions do not count as completion and never unlock programme generation. See [ATENA_SOURCE_OF_TRUTH.md](ATENA_SOURCE_OF_TRUTH.md).

# ATENA — Frontend/Backend contract for mandatory six-pattern learning

**Status:** binding implementation contract for the ATENA pilot.
**Applies to:** tiny-figolla-016703 (Cloudflare Pages frontend) and atena-mvp (Render coaching backend).

## 1. Six foundational patterns

The mandatory patterns are squat, hinge, lunge, horizontal_push, horizontal_pull and vertical_push.

- Squat: teach a controllable bodyweight squat; use a support or counterbalance regression when required.
- Hinge: teach a hip-led hinge with a neutral, controlled trunk using an appropriate unloaded method first.
- Lunge: teach a supported reverse lunge/split squat and verify control on both sides.
- Horizontal push: teach an incline push-up regression when needed.
- Horizontal pull: begin with scapular/arm coordination and progress to a suitable row only when the movement is controlled.
- Vertical push: the learning task is an actual light overhead press with an appropriate implement. An unloaded overhead arm raise is camera context only and never substitutes for the press.

## 2. User-facing checkpoints and internal criteria

- The UI shows four concise grouped checkpoints per pattern, one at a time.
- The backend retains six registered criterion IDs per pattern. Each ID maps to one visible group; do not expose six separate checkboxes.
- A criterion is complete only when the user explicitly confirms it after practice. This is a practice record, not objective technique certification.
- A camera observation cannot mark a criterion complete, diagnose a problem, certify readiness or independently unlock loaded training.

## 3. Mandatory completion gate

An individual programme is permitted only when all six patterns are present, each has status completed, and every registered criterion for every pattern is exactly true.

| Pattern state | Meaning | May unlock a programme? |
|---|---|---|
| in_progress | The user has started learning; one or more criteria remain incomplete | No |
| excluded | The user temporarily deferred the pattern with a valid reason | No |
| missing | The pattern has not been completed or submitted | No |
| completed | All registered criteria are confirmed true | Only when all six patterns are completed |

Temporary exclusion is a navigation aid only. It may let the user move to the next pattern and return later, but it does not count toward the six-pattern completion requirement. On the final pattern, Finish remains disabled until all six patterns are completed. The camera-consent block remains hidden until then.

## 4. Independent enforcement

The frontend must:
- show progress for all six patterns;
- allow temporary exclusion only as a resumable state;
- prevent Finish and final camera consent while any pattern is missing, in progress or excluded;
- prevent programme generation until all six are completed;
- preserve partial learning progress for later continuation.

The Cloudflare Pages plan proxy must independently validate:
- exactly the six required pattern keys;
- status completed for each pattern;
- exactly the registered criteria keys for each pattern, all true;
- exactly six corresponding movement decisions with matching pattern keys.

The Render backend must repeat the same validation before generating a programme. A client-side button state is never a security or correctness boundary.

Missing, unknown, partial, excluded or mismatched values must fail closed with a clear actionable response. Do not silently fill missing patterns from generic goal templates.

## 5. Persistence contract

- Learning progress is distinct from movement assessment and optional health-data consent.
- Partial learning progress may be saved and resumed when storage is explicitly enabled and approved.
- A full programme request contains all six completed patterns and exactly matching movement decisions.
- Until persistent storage is separately enabled and verified, do not claim that progress is durably saved across sessions.

## 6. Programme and readiness semantics

- Completion of the learning checklist is a prerequisite to programme generation, not proof of clinical readiness or mastery.
- A completed pattern begins in the learning/development stage; it does not automatically authorize heavy loading or maximal testing.
- Exercise selection still follows the canonical catalogue, equipment constraints, symptom/tolerance rules, technique and recovery feedback.
- A pattern-specific regression changes only the affected pattern and must pass its existing validation.

## 7. Acceptance scenarios

1. All six patterns completed with every criterion true: programme request may proceed.
2. One pattern absent: frontend, proxy and backend all block the request.
3. One pattern in_progress: all layers block the request and preserve resumable progress.
4. One pattern excluded: the learner may navigate onward, but Finish and programme generation remain blocked.
5. Five patterns completed and the sixth excluded: the learner can return to the excluded pattern; no programme is generated.
6. A pattern has one false or missing criterion: all layers block the request.
7. An unknown pattern or criterion is supplied: all layers reject it.
8. Six completed patterns with a movement_decisions key mismatch: backend rejects the request.
9. Vertical-push learning uses light_overhead_press; an unloaded arm raise cannot satisfy the learning task.
10. Camera observations remain non-diagnostic and cannot independently satisfy the checklist.

## 8. Release boundary

Before a release candidate is accepted:
- run the full frontend offline suite and Playwright desktop/mobile tests on the exact candidate commit;
- run the full backend suite on the exact backend candidate commit;
- run shared Preview smoke tests for the six-pattern gate, programme generation and demonstration endpoint;
- verify profile/learning persistence only after privacy approval and explicit storage enablement;
- do not deploy production or enable personal-data storage as part of ordinary code cleanup.