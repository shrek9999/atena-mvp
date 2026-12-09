# C1 — progression-link audit

**Scope:** the 127-entry exercise catalogue on the Phase 1 development branch.

## Rules

- progression_ids is the only machine-readable path for changing to another catalogue exercise.
- A target must exist, remain in the same detailed movement pattern and have a compatible training role.
- A free-text progressions entry is coaching guidance only. It must not be interpreted as permission for an automatic exercise swap.
- Rep progression comes first: build through the prescribed range (normally 10–15 for general strength and muscle-building work), then increase external load by the smallest safe increment and restart near 10 reps. If load is unavailable, choose a verified variation. Tempo is not used as a progression variable.
- If a genuinely distinct variation is not in the catalogue, ATENA must not invent its ID or silently substitute a different movement.

## Verified catalogue state

- 127 total catalogue entries.
- 62 entries with training_role=main.
- 26 of those 62 main exercises have at least one explicit progression_id.
- 40 explicit progression links exist across 28 source exercises.
- All links resolve to an existing record, preserve movement pattern and compatible role, never move to a lower experience level, and form an acyclic graph.
- 36 main exercises have no progression_id. This is not automatically a defect: many remaining notes describe load, tempo, range, assistance or leverage changes within the same exercise and are reserved for C2.

## Explicitly verified links added in C1

| Source | Current automatic target(s) |
|---|---|
| squat_goblet | front_squat, dumbbell_squat_front_rack, loaded_deep_squat |
| split_squat | rear_foot_elevated_split_squat |
| supported_split_squat | split_squat, reverse_lunge |
| romanian_deadlift | single_leg_rdl, deadlift |
| push_up | push_up_decline |
| dumbbell_bench_press | barbell_bench_press |
| pull_up | chin_up |
| glute_bridge | long_lever_glute_bridge |
| dumbbell_floor_press | dumbbell_bench_press |
| dumbbell_deadlift | romanian_deadlift |
| supported_single_leg_rdl | single_leg_rdl |
| air_squat | squat_goblet, single_leg_box_squat |
| reaching_squat | air_squat, squat_goblet |
| dumbbell_squat_front_rack | front_squat, back_squat |
| trx_row | one_arm_row |
| foot_assisted_pull_up | band_assisted_pull_up, pull_up |
| band_overhead_press | plate_overhead_press, barbell_overhead_press |
| long_lever_glute_bridge | elevated_heel_hip_lift |
| single_leg_box_squat | pistol_squat |
| band_assisted_pull_up | pull_up | chin_up |
| pull_up |
| band_assisted_parallel_bar_dip | parallel_bar_dip |
| push_up_incline | push_up, push_up_decline |
| heel_elevated_squat | front_squat, back_squat |
| tuck_sit | l_sit |
| chair_sit_to_stand | air_squat |
| kettlebell_lateral_deadlift | romanian_deadlift, deadlift |
| plate_overhead_press | barbell_overhead_press |
| supported_squat | air_squat |

The assisted parallel-bar dip was also corrected from horizontal_push to vertical_push, matching its actual movement.

## Variations not yet represented as catalogue entries

Do not automatically switch to these until a complete catalogue record (equipment, coaching cues, errors, regressions, warnings and role/pattern metadata) is added and reviewed:

- overhead_press → push press (leg-drive overhead press)
- band_lat_pulldown → single-arm band lat pulldown
- ring_row → feet-elevated ring row
- pike_push_up → feet-elevated pike push-up
- elevated_heel_hip_lift → unilateral version

The existing elevated_heel_hip_lift text also mentions a sliding leg curl. That is a different knee-flexion exercise, not a direct progression of the hip-extension movement; keep it as a separate exercise option, not a progression ID.

## C2 hand-off

Implement rep-first progression on the same exercise: add repetitions within the range, then provide guidance for a small load increase and reset near 10 reps. Use explicit progression_ids only for verified exercise-variation changes. Do not manipulate tempo to manufacture progression or convert free-text notes into automatic swaps.


## Coaching-content completeness findings

- All 127 entries currently contain Slovenian cues and warnings.
- 63 of 127 entries contain a dedicated range_of_motion field and structured range_of_motion_guidance_sl. **All 62 main exercises now have both fields**, with start position, target range, control criteria and adjustment. The remaining 64 non-main entries still need an exercise-specific amplitude audit before the entire catalogue can be called complete.
- No current catalogue entry has the explicit English cues_en, warnings_en or range_of_motion_en fields. The English programme gate therefore correctly fails closed; do not weaken it to publish incomplete coaching instructions.
- C1 must prioritize exercise-specific range guidance for the six foundational patterns and the no-equipment/kettlebell pilot set. English localization is a separate content-completion requirement before English programme generation is enabled.
