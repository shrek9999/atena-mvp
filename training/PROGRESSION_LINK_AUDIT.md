# C1 — progression-link audit

**Source:** `training/exercises.json` on `feat/strict-six-pattern-program-gate-20261203` (checked 18 Dec 2026)  
**Current snapshot:** 128 unique exercise IDs.

## Rules

- `progression_ids` is the only machine-readable path for changing to another catalogue exercise.
- A target must exist and remain within the same detailed movement pattern and compatible training role.
- A free-text `progressions` entry is coaching guidance only. It must not be interpreted as permission for an automatic exercise swap.
- Rep progression comes first: build through the prescribed range, then increase external load by the smallest safe increment and restart near the lower end of the range. Tempo is not used to manufacture progression.
- If a genuinely distinct variation is not in the catalogue, ATENA must not invent its ID or silently substitute a different movement.
- A learning, balance, stability or mobility drill must never become a progression target for the main loaded strength slot unless its role and loading metadata explicitly qualify it as a genuine work exercise.

## Verified catalogue state

- 128 total catalogue entries; 128 unique IDs.
- 61 entries have `training_role=main`.
- 31 explicit `progression_ids` links exist across 24 source records.
- 22 of the 61 main-role exercises have at least one explicit progression link; 39 do not.
- All 31 links resolve to an existing record and preserve movement pattern and training role. The catalogue validator also checks level direction and graph consistency.
- Free-text regressions/progressions/alternatives remain non-executable coaching text. Do not treat them as automatic swap permissions.

## Complete explicit progression map

| Source exercise | Target exercise | Pattern | Source role |
|---|---|---|---|
| `squat_goblet` | `front_squat` | squat | main |
| `squat_goblet` | `dumbbell_squat_front_rack` | squat | main |
| `split_squat` | `rear_foot_elevated_split_squat` | lunge | main |
| `supported_split_squat` | `split_squat` | lunge | main |
| `supported_split_squat` | `reverse_lunge` | lunge | main |
| `romanian_deadlift` | `deadlift` | hinge | main |
| `dumbbell_bench_press` | `barbell_bench_press` | horizontal_push | main |
| `pull_up` | `chin_up` | vertical_pull | main |
| `dumbbell_floor_press` | `dumbbell_bench_press` | horizontal_push | main |
| `dumbbell_deadlift` | `romanian_deadlift` | hinge | main |
| `supported_single_leg_rdl` | `single_leg_rdl` | hinge | stability |
| `air_squat` | `squat_goblet` | squat | main |
| `reaching_squat` | `air_squat` | squat | main |
| `dumbbell_squat_front_rack` | `front_squat` | squat | main |
| `dumbbell_squat_front_rack` | `back_squat` | squat | main |
| `foot_assisted_pull_up` | `band_assisted_pull_up` | vertical_pull | main |
| `foot_assisted_pull_up` | `pull_up` | vertical_pull | main |
| `band_overhead_press` | `plate_overhead_press` | vertical_push | main |
| `band_overhead_press` | `barbell_overhead_press` | vertical_push | main |
| `long_lever_glute_bridge` | `elevated_heel_hip_lift` | hip_extension | main |
| `single_leg_box_squat` | `pistol_squat` | squat | main |
| `band_assisted_pull_up` | `pull_up` | vertical_pull | main |
| `band_assisted_parallel_bar_dip` | `parallel_bar_dip` | vertical_push | main |
| `heel_elevated_squat` | `front_squat` | squat | main |
| `heel_elevated_squat` | `back_squat` | squat | main |
| `tuck_sit` | `l_sit` | trunk_stability | stability |
| `chair_sit_to_stand` | `air_squat` | squat | main |
| `kettlebell_lateral_deadlift` | `romanian_deadlift` | hinge | main |
| `kettlebell_lateral_deadlift` | `deadlift` | hinge | main |
| `plate_overhead_press` | `barbell_overhead_press` | vertical_push | main |
| `supported_squat` | `air_squat` | squat | main |

## Important selection boundaries

- `bodyweight_hip_hinge` remains a skill/learning exercise, not a loaded hinge work set.
- `supported_single_leg_rdl` and `single_leg_rdl` remain stability-role options; neither replaces a bilateral externally loaded hinge.
- `reaching_squat` progresses to `air_squat` only as a movement-quality progression. It does not qualify as a loaded strength work set.
- `air_squat` may be a foundational bodyweight work exercise only when the profile has no external resistance and the goal/purpose supports it. A LEARN decision keeps it in the learning task, not the main work set.
- `kettlebell_lateral_deadlift` is legacy-inactive and must not be selected by the default generator.
- An absent progression link means the generator must not invent a progression ID. C2 may use same-exercise dose progression (repetitions, then external load) without changing exercise identity.

## C2 implementation status

- Same-exercise rep-first progression is implemented in `training/exercise_progression.py`: two comparable, high-quality exposures are required before progression.
- External-load progression requires positive actual load for every set in both exposures, with the same per-set load. Missing or partial load evidence means `collect_data`.
- The engine evaluates reps, RIR, execution quality, tempo control, range control and recovery. It may recommend a small available load increment but never invents or automatically applies kilograms.
- Automatic variation changes use only explicit `progression_ids`, compatible equipment/experience and a READY capacity decision. Tempo is not altered merely to manufacture progression.
- The stateless `/coach/adaptive-decision` backend endpoint is available; the frontend Preview proxy `/api/adaptive-decision` is deployed. The proxy does not save profile or session data.
- The detailed set-by-set profile UI is present but its saved-profile workflow remains gated by the privacy-controlled storage setting. Do not enable storage as part of C2 without explicit privacy approval.

## Coaching-content completeness — checked 18 Dec 2026

- All 128 entries contain English cues, warnings and ROM text; all 128 Slovenian localization statuses remain `needs_review`.
- 64 records contain complete four-part Slovenian ROM guidance, including all 61 main-role exercises. These fields are present but not approved for display.
- All 128 entries contain `range_of_motion_en`; 122 are marked `draft` and 6 have no explicit ROM review status. None is explicitly approved. The UI therefore hides all unreviewed English ROM text.
- The frontend now displays English ROM text only when `range_of_motion_en_review_status=reviewed`, and structured Slovenian ROM only when `review_status_sl=reviewed`.
- Demonstration references remain separately audited. A progression link does not prove that the target exercise has an exact playable demonstration.
