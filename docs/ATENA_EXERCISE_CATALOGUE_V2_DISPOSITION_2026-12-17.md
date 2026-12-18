# ATENA — Owner-approved exercise catalogue disposition

**Date:** 2026-12-17  
**Source:** `training/exercises.json` (128 records)  
**Implementation branch:** `feat/loaded-strength-selection-v2-20261217`  
**Status:** Owner-approved selection map; 118 records are active, 5 are hidden internal-support variants, and 5 are legacy-inactive.

## Rules

- The owner-approved list is the active selection target. Each source record now has `catalogue_status=active`, `internal_support` or `legacy_inactive`. The default selector exposes only active records; the generator may use internal-support variants only when no active option fits the user's equipment and experience. Legacy-inactive records are excluded from both. `get_exercise()` and `load_catalogue()` still resolve every ID for historical references. Do not delete or rename their IDs until stored plans, analytics, tests, video references and other dependencies are audited.
- A movement family is not an extra selectable exercise beside its variants.
- Learning, stability, balance, conditional and dose-template roles must remain explicit; they are not interchangeable with main loaded strength work.
- Preserve the six movement-learning modules and their exact assessment intent. The overhead-press learning task remains a very-light-load press, never an unloaded arm raise.
- No production data or deployments are changed by this disposition map.

## Owner-approved special decisions

1. `two_dumbbell_squat`: two dumbbells held at the shoulders.
2. `dumbbell_squat_front_rack`: one dumbbell or kettlebell in front-rack.
3. `loaded_deep_squat`: supported/elevated heels are mandatory.
4. `rear_foot_elevated_split_squat`: display name Bulgarian split squat; preserve ID.
5. `bodyweight_hip_hinge`: learning/skill only.
6. `supported_single_leg_rdl` and `single_leg_rdl`: balance/stability roles, not main loaded hinge work.
7. `glute_bridge`: bilateral/single-leg execution parameter.
8. `overhead_press`: canonical vertical-press family reference; implement-specific variants remain distinct.
9. TRX row and ring row share a suspension-row family but retain separate setup and exact demonstrations.
10. Interval format is prescription data. Step-up intervals reuse `step_up`; box-jump intervals reuse `box_jump`. Rowing, SkiErg and Air Bike remain distinct modalities.

## Complete ID-by-ID disposition

| Existing ID | Source English name | Current pattern | Owner-approved disposition |
|---|---|---|---|
| `squat_goblet` | Goblet squat | squat | ACTIVE |
| `back_squat` | Back squat | squat | ACTIVE |
| `front_squat` | Front squat | squat | ACTIVE |
| `split_squat` | Split squat | lunge | ACTIVE |
| `supported_split_squat` | Supported split squat | lunge | ACTIVE — support is an assistance parameter; do not auto-progress by removing support. |
| `reverse_lunge` | Reverse lunge | lunge | ACTIVE |
| `forward_lunge` | Forward lunge | lunge | ACTIVE |
| `rear_foot_elevated_split_squat` | Rear-foot elevated split squat | lunge | ACTIVE — user-facing name: Bulgarian split squat; preserve this ID. |
| `atg_split_squat` | ATG split squat | lunge | ACTIVE CONDITIONAL — long-ROM progression; individualized ROM/readiness. |
| `romanian_deadlift` | Romanian deadlift | hinge | ACTIVE |
| `deadlift` | Conventional deadlift | hinge | ACTIVE |
| `hip_thrust` | Hip thrust | hip_extension | ACTIVE |
| `push_up` | Push-up | horizontal_push | ACTIVE |
| `dumbbell_bench_press` | Dumbbell bench press | horizontal_push | ACTIVE |
| `barbell_bench_press` | Barbell bench press | horizontal_push | ACTIVE |
| `overhead_press` | Overhead press (barbell, dumbbell or kettlebell) | vertical_push | ACTIVE — canonical vertical-press family reference; must resolve the implement and must not be selected as a duplicate beside its specific variant. |
| `pull_up` | Pull-up | vertical_pull | ACTIVE |
| `one_arm_row` | Single-arm dumbbell row | horizontal_pull | INTERNAL SUPPORT — hidden from default picker; generator fallback for supported beginner horizontal pull only when no active option fits. |
| `farmer_carry` | Farmer's carry | carry | ACTIVE |
| `pallof_press` | Pallof press | anti_rotation | ACTIVE |
| `dead_bug` | Dead bug | trunk_stability | ACTIVE |
| `lateral_raise` | Dumbbell lateral raise | accessory | ACTIVE |
| `biceps_curl` | Dumbbell biceps curl | accessory | ACTIVE |
| `triceps_pressdown` | Cable triceps pressdown | accessory | ACTIVE |
| `box_jump` | Box jump | jump | ACTIVE CONDITIONAL — landing-readiness gate; not default aerobic work. |
| `kettlebell_swing` | Kettlebell swing | hinge_power | ACTIVE CONDITIONAL — ballistic hinge; technique prerequisite and exact demo. |
| `two_dumbbell_squat` | Dumbbell front squat | squat | ACTIVE — two dumbbells held at the shoulders; distinct from the one-implement front-rack squat. |
| `glute_bridge` | Glute bridge | hip_extension | ACTIVE — one exercise with bilateral or single-leg execution parameter. |
| `dumbbell_floor_press` | Dumbbell floor press | horizontal_push | ACTIVE |
| `band_row` | Resistance band row | horizontal_pull | ACTIVE |
| `dumbbell_bent_over_row` | Bent-over dumbbell row | horizontal_pull | ACTIVE |
| `band_lat_pulldown` | Band lat pulldown | vertical_pull | INTERNAL SUPPORT — hidden from default picker; generator fallback only with a secure band anchor and no active vertical-pull option. |
| `dumbbell_deadlift` | Dumbbell deadlift | hinge | ACTIVE |
| `bodyweight_hip_hinge` | Bodyweight hip hinge | hinge | ACTIVE — learning/skill only; never a main strength work set. |
| `supported_single_leg_rdl` | Supported single-leg hip hinge | hinge | ACTIVE — balance/stability role only; never a substitute for loaded bilateral hinge work. |
| `air_squat` | Air squat | squat | ACTIVE |
| `reaching_squat` | Reaching squat | squat | ACTIVE — functional/mobility learning only; excluded from strength, hypertrophy and fat-loss work-set selection. |
| `dumbbell_squat_side` | Dumbbell squat at sides | squat | LEGACY — excluded from default selection; retain record and ID until references/dependency migration is audited |
| `dumbbell_squat_front_rack` | Dumbbell front-rack squat | squat | ACTIVE — one dumbbell or one kettlebell in a front-rack position; distinct from the two-dumbbell version. |
| `walking_lunge` | Walking lunge | lunge | ACTIVE |
| `lateral_lunge` | Lateral lunge | lunge | LEGACY — excluded from default selection; retain record and ID until references/dependency migration is audited |
| `step_up` | Step-up | lunge | ACTIVE |
| `bench_dip` | Bench dip | horizontal_push | ACTIVE CONDITIONAL — not a default beginner choice; shoulder tolerance and ROM gate. |
| `parallel_bar_dip` | Parallel bar dip | vertical_push | ACTIVE CONDITIONAL — advanced prerequisite and shoulder-tolerance gate. |
| `trx_row` | Suspension trainer row | horizontal_pull | ACTIVE — suspension-row family; exact TRX setup/demo. |
| `ring_row` | Ring row | horizontal_pull | ACTIVE — suspension-row variant; retain exact ring setup/demo. |
| `inverted_row_table` | Inverted row under sturdy table | horizontal_pull | LEGACY — excluded from default selection; retain record and ID until references/dependency migration is audited |
| `kettlebell_one_arm_row` | Single-arm kettlebell row | horizontal_pull | INTERNAL SUPPORT — hidden from default picker; fallback for kettlebell-only profiles when no active row variant fits. |
| `chin_up` | Chin-up | vertical_pull | ACTIVE |
| `foot_assisted_pull_up` | Vertical foot-assisted pull-up | vertical_pull | ACTIVE |
| `barbell_overhead_press` | Barbell overhead press | vertical_push | ACTIVE — barbell-specific vertical-press variant. |
| `band_overhead_press` | Resistance band overhead press | vertical_push | ACTIVE — band-specific vertical-press variant with anchor requirements. |
| `single_leg_rdl` | Single-leg Romanian deadlift | hinge | ACTIVE — balance/stability role; may be used for appropriate unilateral accessory/functional work, not as the main loaded hinge. |
| `long_lever_glute_bridge` | Long-lever hamstring bridge | hip_extension | INTERNAL SUPPORT — hidden from default picker; retained for historical progression and explicit internal use. |
| `elevated_heel_hip_lift` | Elevated heel hamstring bridge | hip_extension | ACTIVE |
| `slider_leg_curl` | Sliding leg curl | knee_flexion | ACTIVE |
| `nordic_hamstring_curl` | Nordic hamstring curl | knee_flexion | ACTIVE CONDITIONAL — high eccentric demand and assistance/ROM gate. |
| `farmer_carry_bodyweight` | Loaded carry with household objects | carry | ACTIVE — household load source; load and object security must be explicit. |
| `suitcase_carry` | Suitcase carry | carry | ACTIVE |
| `running_easy` | Easy run | locomotion | ACTIVE |
| `brisk_walking` | Brisk walking | locomotion | ACTIVE |
| `cycling` | Cycling | locomotion | ACTIVE |
| `jump_rope` | Jump rope | conditioning | ACTIVE |
| `burpee` | Burpee | conditioning | ACTIVE |
| `sled_push` | Sled push | conditioning | ACTIVE |
| `rower_intervals` | Rowing ergometer intervals | conditioning | ACTIVE MODALITY — rowing ergometer; interval structure belongs to prescription. |
| `mountain_climber` | Mountain climber | conditioning | ACTIVE |
| `deep_squat_hold` | Deep squat hold | mobility | ACTIVE |
| `ankle_knee_to_wall` | Knee-to-wall ankle mobilization | mobility | ACTIVE |
| `cossack_squat` | Cossack squat | squat | ACTIVE |
| `pistol_squat` | Pistol squat | squat | ACTIVE CONDITIONAL — advanced unilateral skill, not a default choice. |
| `hip_90_90_switch` | 90/90 hip switches | mobility | ACTIVE |
| `shinbox_getup` | Shinbox get-up | mobility | ACTIVE |
| `thoracic_rotation_quadruped` | Quadruped thoracic rotation | mobility | ACTIVE |
| `shoulder_car` | Shoulder controlled articular rotations | mobility | ACTIVE |
| `loaded_deep_squat` | Loaded full-range squat | squat | ACTIVE — special loaded full-range drill; heels must be supported/elevated. |
| `calf_raise_full_rom` | Full range calf raise | accessory | ACTIVE |
| `tibialis_raise` | Tibialis raise | accessory | ACTIVE |
| `copenhagen_plank` | Copenhagen plank | trunk_stability | ACTIVE CONDITIONAL — advanced adductor/trunk isometric. |
| `dead_bug_band` | Banded dead bug | trunk_stability | ACTIVE — resistance/anchor parameter of dead bug. |
| `single_leg_box_squat` | Single-leg box squat | squat | INTERNAL SUPPORT — hidden from default picker; only available through an explicit readiness-based progression. |
| `pike_push_up` | Pike push-up | vertical_push | ACTIVE |
| `band_assisted_pull_up` | Band-assisted pull-up | vertical_pull | ACTIVE |
| `barbell_bent_over_row` | Barbell bent-over row | horizontal_pull | ACTIVE |
| `shoulder_pass_through_stick` | Shoulder pass-through with stick | mobility | ACTIVE |
| `wall_slide` | Wall slide | mobility | ACTIVE |
| `ski_erg_intervals` | SkiErg intervals | conditioning | ACTIVE MODALITY — SkiErg; interval structure belongs to prescription. |
| `air_bike_intervals` | Air bike intervals | conditioning | ACTIVE MODALITY — Air Bike; interval structure belongs to prescription. |
| `shuttle_run` | Shuttle run | conditioning | ACTIVE |
| `bear_crawl` | Bear crawl | locomotion | ACTIVE |
| `step_up_intervals` | Step-up intervals | conditioning | DOSE TEMPLATE — use step_up exercise identity with interval prescription. |
| `band_assisted_parallel_bar_dip` | Band-assisted parallel bar dip | vertical_push | ACTIVE CONDITIONAL — assistance variant; preserve secure band/anchor setup. |
| `box_jump_intervals` | Box jump intervals | conditioning | DOSE TEMPLATE — use box_jump exercise identity with advanced/high-impact gates and interval prescription. |
| `couch_stretch` | Couch stretch | mobility_stretch | ACTIVE |
| `supine_hamstring_stretch` | Supine hamstring stretch | mobility_stretch | ACTIVE |
| `doorway_pec_stretch` | Doorway pec stretch | mobility_stretch | ACTIVE |
| `calf_wall_stretch` | Wall calf stretch | mobility_stretch | ACTIVE |
| `push_up_incline` | Incline push-up | horizontal_push | ACTIVE — hand elevation is a regression parameter. |
| `push_up_decline` | Decline push-up | horizontal_push | LEGACY — excluded from default selection; retain record and ID until references/dependency migration is audited |
| `dead_hang` | Dead hang | mobility | ACTIVE |
| `hip_90_90_ir_isometric` | 90/90 hip internal-rotation isometric | mobility | ACTIVE |
| `crab_reach` | Crab reach | mobility | ACTIVE |
| `elevated_pigeon_hinge` | Elevated pigeon hinge | mobility | ACTIVE |
| `straight_leg_hip_hinge` | Straight-leg hip hinge | mobility | ACTIVE |
| `wall_butterfly` | Wall butterfly | mobility | ACTIVE |
| `patrick_step` | Patrick step | lunge | ACTIVE CONDITIONAL — targeted knee-control task; review purpose and prerequisites. |
| `reverse_nordic_curl` | Reverse Nordic curl | accessory | ACTIVE CONDITIONAL — advanced knee-extensor loading. |
| `sled_backward_drag` | Backward sled drag | conditioning | ACTIVE |
| `front_rack_carry` | Front rack carry | carry | ACTIVE |
| `overhead_carry` | Overhead carry | carry | ACTIVE CONDITIONAL — overhead stability and load prerequisites. |
| `squat_jump` | Squat jump | jump | ACTIVE CONDITIONAL — landing/readiness gate. |
| `standing_broad_jump` | Standing broad jump | jump | ACTIVE CONDITIONAL — landing/readiness gate. |
| `heel_elevated_squat` | Heel-elevated squat | squat | ACTIVE |
| `sissy_squat` | Sissy squat | accessory | ACTIVE CONDITIONAL — advanced knee-dominant accessory. |
| `l_sit` | L-sit | trunk_stability | ACTIVE CONDITIONAL — advanced skill; require prerequisites. |
| `single_leg_balance_reach` | Single-leg balance reach | balance | ACTIVE |
| `lateral_shuffle` | Lateral shuffle | coordination | ACTIVE |
| `seated_leg_lift` | Seated straight-leg lift | trunk_stability | ACTIVE |
| `tuck_sit` | Tuck sit | trunk_stability | ACTIVE PREREQUISITE — distinct prerequisite skill for L-sit. |
| `hollow_body_hold` | Hollow body hold | trunk_stability | ACTIVE |
| `controlled_lateral_step` | Controlled lateral step | coordination | ACTIVE |
| `chair_sit_to_stand` | Chair sit-to-stand | squat | ACTIVE |
| `superman` | Superman | trunk_stability | ACTIVE |
| `kettlebell_lateral_deadlift` | Lateral kettlebell deadlift | hinge | LEGACY — excluded from default selection; retain record and ID until references/dependency migration is audited |
| `plate_overhead_press` | Weight plate overhead press | vertical_push | ACTIVE — plate-specific light-load variant. |
| `supported_squat` | Supported squat with hand support | squat | ACTIVE |
| `barbell_thruster` | Barbell thruster | conditioning | ACTIVE |
| `jumping_jacks` | Jumping jacks | conditioning | ACTIVE |

## Universal loaded-strength work-set gate

For `strength`, `hypertrophy`, `strength_hypertrophy` and resistance work inside `fat_loss` programmes, all eight main resistance patterns are subject to one shared eligibility gate:

- squat
- hinge
- lunge
- horizontal push
- horizontal pull
- vertical push
- vertical pull
- hip extension

A candidate may fill a main work slot only when:
1. `training_role == "main"`;
2. `training_purposes` includes `strength` or `hypertrophy`;
3. `loading_mode` is a recognized resistance mode;
4. `loading_potential` is appropriate for the profile; low-potential bodyweight starting drills are allowed only for a bodyweight-only profile, while externally loaded low-potential options remain eligible when the exercise is explicitly a real loaded main exercise;
5. mandatory equipment, optional equipment and required setup are all compatible with the user's declared equipment.

A `LEARN` decision that resolves to a low-potential unloaded drill remains in the separate learning task. It is not a work set. A pattern marked `needs_support` is omitted from loaded work if no genuinely suitable supported main exercise exists. A valid loaded regression (for example a supported split squat with an external implement) can remain a work exercise.

The hinge slot has an additional strict rule: it must use a bilateral externally loaded hinge. The currently approved main hinge IDs are:

- `romanian_deadlift`
- `deadlift`
- `dumbbell_deadlift`

The generator must not use `bodyweight_hip_hinge`, `supported_single_leg_rdl`, `single_leg_rdl`, a bridge, a leg curl, or another balance/skill exercise to fill the main hinge slot. If suitable external resistance is unavailable, the hinge work slot is omitted and the limitation is reported. It is not silently replaced by another movement pattern.

For horizontal push, when a full-ROM external bench-press option is available and appropriate, the generator prefers it over a bodyweight push-up. If the required bench setup is unavailable, a sufficiently demanding push-up remains a valid bodyweight resistance exercise; a shortened floor press is not promoted solely because dumbbells are present.

If no eligible exercise exists for any required pattern, the slot is omitted with a clear reason. It is never backfilled with a learning, balance, stability, mobility, power or accessory drill. Explicit user-selected exercises are checked against the same role, loading and equipment rules.

## Implementation status

- [x] Owner's approved selection list transcribed and compared against all 128 source IDs.
- [x] All 128 records have explicit pattern, movement-pattern, movement-family, training-role, loading-mode, loading-potential and laterality mappings; catalogue validation enforces these fields.
- [x] Every current source ID assigned an active or legacy disposition.
- [x] Universal work-set eligibility gate added for all eight main resistance patterns; bilateral external hinge rule retained.
- [x] One-leg hinge variants moved to stability role; bodyweight hinge remains skill-only.
- [x] Misleading automatic RDL progression to single-leg RDL removed.
- [x] Enforce active/internal/legacy status in the default catalogue selector while preserving historical ID lookup.
- [x] Remove active progression/alternative references to the five legacy-inactive records.
- [x] Require explicit `stable_heel_support` setup before selecting `loaded_deep_squat`.
- [x] Complete movement-family mapping for all 128 catalogue records.
- [ ] Complete separate dose-template mappings for overhead press, suspension rows and conditioning intervals; these are not part of the exercise-ID mapping and remain a C2 task.
- [ ] Verify every selected exercise's exact demonstration in Preview.
- [ ] Run full offline test suite successfully and review generated programmes for all required profiles.
- [x] Review PR #208 opened; not merged or deployed.
- [ ] Complete English ROM guidance for the remaining 55 main exercises and verify exact demonstrations in Preview.
- [ ] Merge only after all CI checks pass and generated programmes are reviewed across the required equipment/profile matrix.
