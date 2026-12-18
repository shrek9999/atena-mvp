# C1 — progression-link audit

**Source:** `training/exercises.json` on `feat/loaded-strength-selection-v2-20261217`  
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

## C2 hand-off

Implement rep-first progression on the same exercise: add repetitions within the range, then provide guidance for a small load increase and reset near the lower end of the range. Use explicit `progression_ids` only for verified exercise-variation changes. Do not manipulate tempo to manufacture progression or convert free-text notes into automatic swaps.

## Coaching-content completeness

- All 128 entries contain English cues, common errors, warnings, execution steps, technique guidance and safety guidance.
- All 128 English guidance records are marked reviewed; all 128 Slovenian localization records remain `needs_review`. Do not treat Slovenian text presence as owner-approved translation.
- 64 records contain complete four-part Slovenian ROM guidance; all 61 main-role exercises are covered.
- Only 6 records currently have `range_of_motion_en`. English amplitude guidance for the remaining main exercises is an open content task; do not silently reuse Slovenian text in English UI.
- Demonstration references remain separately audited. A progression link does not prove that the target exercise has an exact playable demonstration.
