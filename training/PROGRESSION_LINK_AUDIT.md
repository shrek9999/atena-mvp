# C1 — progression-link audit

**Scope:** the 128-entry exercise catalogue on the active C1 development branch.

## Rules

- progression_ids is the only machine-readable path for changing to another catalogue exercise.
- A target must exist, remain in the same detailed movement pattern and have a compatible training role.
- A free-text progressions entry is coaching guidance only. It must not be interpreted as permission for an automatic exercise swap.
- Load, repetitions, tempo, range, leverage and assistance changes within the same exercise are dose/variation parameters for C2, not missing exercise IDs.
- If a genuinely distinct variation is not in the catalogue, ATENA must not invent its ID or silently substitute a different movement.

## Verified catalogue state

- 128 total catalogue entries.
- 63 entries with training_role=main.
- 30 of those 63 main exercises now have at least one explicit progression_id.
- 47 explicit progression links exist across the catalogue.
- All explicit links resolve to an existing catalogue record and pass the pattern/role compatibility rules.
- 33 main exercises have no progression_id. This is not automatically a defect: most remaining notes describe load, tempo, range, assistance or leverage changes within the same exercise and are reserved for C2.

## Explicitly verified links added in C1

| Source | Verified target(s) |
|---|---|
| pull_up | chin_up |
| inverted_row_table | trx_row |
| single_leg_rdl | romanian_deadlift, dumbbell_deadlift |
| band_assisted_parallel_bar_dip | parallel_bar_dip |
| dumbbell_bench_press | barbell_bench_press |
| dumbbell_deadlift | romanian_deadlift |
| trx_row | one_arm_row |
| loaded_deep_squat | squat_goblet |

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

Implement load/repetition/tempo/range/leverage progression on the same exercise only when the recorded history and quality gates support it. Use the explicit progression_ids above only for verified exercise-variation changes. Do not convert the remaining free-text notes into automatic swaps.


## Coaching-content completeness findings

- All 128 entries currently contain Slovenian cues and warnings.
- Only 3 of 128 entries contain a dedicated range_of_motion field. The other entries may mention usable range inside their cues, but this is not consistently structured and must be audited before the catalogue can be called complete for amplitude guidance.
- No current catalogue entry has the explicit English cues_en, warnings_en or range_of_motion_en fields. The English programme gate therefore correctly fails closed; do not weaken it to publish incomplete coaching instructions.
- C1 must prioritize exercise-specific range guidance for the six foundational patterns and the no-equipment/kettlebell pilot set. English localization is a separate content-completion requirement before English programme generation is enabled.
