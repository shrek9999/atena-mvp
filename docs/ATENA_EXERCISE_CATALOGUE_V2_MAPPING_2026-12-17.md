# ATENA exercise catalogue v2 — complete mapping (2026-12-17)

Source: `training/exercises.json` on `feat/loaded-strength-selection-v2-20261217`.
This is a machine-derived inventory of all 128 catalogue records, not an independent biomechanical approval. English remains canonical. Slovenian localization/review status remains governed by each record.

## Coverage
- Total unique exercise IDs: 128
- Required mapping fields are present on every record: movement pattern, training role, loading mode, loading potential, training purposes and equipment.
- Main role: 61
- Other roles: stability 16; accessory 10; power 6; skill 1; conditioning 16; mobility 18

### Role counts
- accessory: 10
- conditioning: 16
- main: 61
- mobility: 18
- power: 6
- skill: 1
- stability: 16

### Loading mode counts
- bodyweight_or_fixed_environment: 79
- external_load: 34
- mixed: 15

### Loading potential counts
- high: 41
- low: 31
- moderate: 56

## Complete exercise mapping

| Exercise ID | Canonical English name | Pattern | Training role | Loading mode | Loading potential | Training purposes | Equipment |
|---|---|---|---|---|---|---|---|
| `squat_goblet` | Goblet squat | squat | main | external_load | high | hypertrophy, strength, general_fitness, functional_fitness, cardiorespiratory_conditioning, muscular_endurance | dumbbell, kettlebell |
| `back_squat` | Back squat | squat | main | external_load | high | hypertrophy, strength, general_fitness | barbell, rack |
| `front_squat` | Front squat | squat | main | external_load | high | hypertrophy, strength | barbell, rack |
| `split_squat` | Split squat | lunge | main | mixed | high | hypertrophy, strength, general_fitness, balance | bodyweight, dumbbell |
| `supported_split_squat` | Supported split squat | lunge | main | mixed | moderate | hypertrophy, strength, general_fitness, balance | household_support, bodyweight, dumbbell |
| `reverse_lunge` | Reverse lunge | lunge | main | mixed | high | hypertrophy, strength, general_fitness, balance | bodyweight, dumbbell |
| `forward_lunge` | Forward lunge | lunge | main | mixed | high | hypertrophy, strength, general_fitness, balance | bodyweight, dumbbell |
| `rear_foot_elevated_split_squat` | Bulgarian split squat | lunge | main | mixed | high | hypertrophy, strength, balance | household_support, bench, chair, bodyweight, dumbbell |
| `atg_split_squat` | ATG split squat | lunge | main | mixed | high | hypertrophy, strength, mobility, balance | bodyweight, dumbbell |
| `romanian_deadlift` | Romanian deadlift | hinge | main | external_load | high | hypertrophy, strength, general_fitness, mobility | barbell, dumbbell, kettlebell |
| `deadlift` | Conventional deadlift | hinge | main | external_load | high | strength, hypertrophy | barbell |
| `hip_thrust` | Hip thrust | hip_extension | main | external_load | high | hypertrophy, strength | bench, barbell |
| `push_up` | Push-up | horizontal_push | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | bodyweight |
| `dumbbell_bench_press` | Dumbbell bench press | horizontal_push | main | external_load | high | hypertrophy, strength | dumbbell, bench |
| `barbell_bench_press` | Barbell bench press | horizontal_push | main | external_load | high | strength, hypertrophy | barbell, bench, rack |
| `overhead_press` | Overhead press (barbell, dumbbell or kettlebell) | vertical_push | main | external_load | high | hypertrophy, strength | barbell, dumbbell, kettlebell |
| `pull_up` | Pull-up | vertical_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength | pull_up_bar |
| `one_arm_row` | Single-arm dumbbell row | horizontal_pull | main | external_load | high | hypertrophy, strength, balance | dumbbell |
| `farmer_carry` | Farmer's carry | carry | stability | external_load | high | strength, general_fitness, functional_fitness, stability, cardiorespiratory_conditioning, muscular_endurance | dumbbell, kettlebell |
| `pallof_press` | Pallof press | anti_rotation | stability | external_load | moderate | general_fitness, functional_fitness, strength, stability | cable, resistance_band |
| `dead_bug` | Dead bug | trunk_stability | stability | bodyweight_or_fixed_environment | moderate | general_fitness, functional_fitness, stability | bodyweight |
| `lateral_raise` | Dumbbell lateral raise | accessory | accessory | external_load | high | hypertrophy | dumbbell |
| `biceps_curl` | Dumbbell biceps curl | accessory | accessory | external_load | high | hypertrophy | dumbbell |
| `triceps_pressdown` | Cable triceps pressdown | accessory | accessory | external_load | moderate | hypertrophy | cable |
| `box_jump` | Box jump | jump | power | bodyweight_or_fixed_environment | moderate | functional_fitness, general_fitness, power, cardiorespiratory_conditioning | box |
| `kettlebell_swing` | Kettlebell swing | hinge_power | power | external_load | high | functional_fitness, general_fitness, power, cardiorespiratory_conditioning | kettlebell |
| `two_dumbbell_squat` | Two-dumbbell front squat | squat | main | external_load | high | strength, hypertrophy, general_fitness | dumbbell |
| `glute_bridge` | Glute bridge | hip_extension | main | mixed | high | hypertrophy, strength, general_fitness | bodyweight, dumbbell |
| `dumbbell_floor_press` | Dumbbell floor press | horizontal_push | main | external_load | high | hypertrophy, strength | dumbbell |
| `band_row` | Resistance band row | horizontal_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness, functional_fitness | resistance_band, anchor_point |
| `dumbbell_bent_over_row` | Bent-over dumbbell/kettlebell row | horizontal_pull | main | external_load | high | hypertrophy, strength | dumbbell, kettlebell |
| `band_lat_pulldown` | Band lat pulldown | vertical_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | resistance_band, anchor_point |
| `dumbbell_deadlift` | Dumbbell deadlift | hinge | main | external_load | high | strength, hypertrophy, general_fitness | dumbbell |
| `bodyweight_hip_hinge` | Bodyweight hip hinge | hinge | skill | bodyweight_or_fixed_environment | low | skill, functional_fitness | bodyweight |
| `supported_single_leg_rdl` | Supported single-leg hip hinge | hinge | stability | bodyweight_or_fixed_environment | moderate | functional_fitness, balance | bodyweight |
| `air_squat` | Air squat | squat | main | bodyweight_or_fixed_environment | low | hypertrophy, strength, general_fitness, functional_fitness, cardiorespiratory_conditioning, muscular_endurance | bodyweight, household_support |
| `reaching_squat` | Reaching squat | squat | main | bodyweight_or_fixed_environment | low | stability, trunk_bracing, balance, coordination, skill, mobility, functional_fitness | bodyweight, household_support, weight_plate |
| `dumbbell_squat_side` | Dumbbell squat at sides | squat | main | external_load | high | general_fitness | dumbbell |
| `dumbbell_squat_front_rack` | Single-dumbbell or kettlebell front-rack squat | squat | main | external_load | high | hypertrophy, strength, general_fitness | dumbbell, kettlebell |
| `walking_lunge` | Walking lunge | lunge | main | mixed | moderate | hypertrophy, strength, general_fitness, functional_fitness, balance, cardiorespiratory_conditioning, muscular_endurance | bodyweight, dumbbell |
| `lateral_lunge` | Lateral lunge | lunge | main | mixed | moderate | hypertrophy, strength, mobility, functional_fitness, balance | bodyweight, dumbbell |
| `step_up` | Step-up | lunge | main | mixed | moderate | hypertrophy, strength, general_fitness, functional_fitness, balance | step, bodyweight, dumbbell |
| `bench_dip` | Bench dip | horizontal_push | accessory | bodyweight_or_fixed_environment | low | strength, general_fitness | chair, bodyweight |
| `parallel_bar_dip` | Parallel bar dip | vertical_push | main | bodyweight_or_fixed_environment | high | hypertrophy, strength | dip_bars, bodyweight, resistance_band |
| `trx_row` | Suspension trainer row | horizontal_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness, functional_fitness | suspension_trainer, bodyweight |
| `ring_row` | Ring row | horizontal_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, functional_fitness | gymnastic_rings, bodyweight |
| `inverted_row_table` | Inverted row under sturdy table | horizontal_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, functional_fitness | household_support |
| `kettlebell_one_arm_row` | Single-arm kettlebell row | horizontal_pull | main | external_load | high | hypertrophy, strength, balance | kettlebell |
| `chin_up` | Chin-up | vertical_pull | main | bodyweight_or_fixed_environment | high | hypertrophy, strength | pull_up_bar, bodyweight |
| `foot_assisted_pull_up` | Vertical foot-assisted pull-up | vertical_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | barbell, rack |
| `barbell_overhead_press` | Barbell overhead press | vertical_push | main | external_load | high | hypertrophy, strength | barbell |
| `band_overhead_press` | Resistance band overhead press | vertical_push | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | resistance_band |
| `single_leg_rdl` | Single-leg Romanian deadlift | hinge | stability | mixed | moderate | mobility, functional_fitness, balance | bodyweight, dumbbell, kettlebell |
| `long_lever_glute_bridge` | Long-lever hamstring bridge | hip_extension | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | bodyweight |
| `elevated_heel_hip_lift` | Elevated heel hamstring bridge | hip_extension | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | chair, bodyweight |
| `slider_leg_curl` | Sliding leg curl | knee_flexion | main | bodyweight_or_fixed_environment | high | hypertrophy, strength | towel, bodyweight |
| `nordic_hamstring_curl` | Nordic hamstring curl | knee_flexion | main | bodyweight_or_fixed_environment | high | hypertrophy, strength | secure_ankle_anchor, bodyweight, resistance_band |
| `farmer_carry_bodyweight` | Loaded carry with household objects | carry | stability | external_load | moderate | strength, hypertrophy, functional_fitness, general_fitness, stability | household_load, backpack, dumbbell, kettlebell |
| `suitcase_carry` | Suitcase carry | carry | stability | external_load | high | strength, hypertrophy, functional_fitness, stability | dumbbell, kettlebell, household_load |
| `running_easy` | Easy run | locomotion | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | bodyweight |
| `brisk_walking` | Brisk walking | locomotion | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness, mobility | bodyweight |
| `cycling` | Cycling | locomotion | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness | bicycle |
| `jump_rope` | Jump rope | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | jump_rope |
| `burpee` | Burpee | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | bodyweight |
| `sled_push` | Sled push | conditioning | conditioning | bodyweight_or_fixed_environment | high | cardiorespiratory_conditioning, strength, general_fitness, functional_fitness, muscular_endurance | sled |
| `rower_intervals` | Rowing ergometer intervals | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness | rowing_machine |
| `mountain_climber` | Mountain climber | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | bodyweight |
| `deep_squat_hold` | Deep squat hold | mobility | mobility | bodyweight_or_fixed_environment | low | mobility, general_fitness | bodyweight, household_support |
| `ankle_knee_to_wall` | Knee-to-wall ankle mobilization | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | wall |
| `cossack_squat` | Cossack squat | squat | main | mixed | moderate | mobility, strength, hypertrophy, functional_fitness, balance | bodyweight, dumbbell |
| `pistol_squat` | Pistol squat | squat | main | bodyweight_or_fixed_environment | high | strength, hypertrophy, functional_fitness, balance | bodyweight |
| `hip_90_90_switch` | 90/90 hip switches | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `shinbox_getup` | Shinbox get-up | mobility | mobility | bodyweight_or_fixed_environment | moderate | mobility | bodyweight |
| `thoracic_rotation_quadruped` | Quadruped thoracic rotation | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `shoulder_car` | Shoulder controlled articular rotations | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `loaded_deep_squat` | Loaded full-range squat | squat | main | external_load | moderate | mobility, strength, hypertrophy | dumbbell, kettlebell |
| `calf_raise_full_rom` | Full range calf raise | accessory | accessory | mixed | moderate | hypertrophy, strength, mobility | bodyweight, dumbbell |
| `tibialis_raise` | Tibialis raise | accessory | accessory | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, mobility | bodyweight |
| `copenhagen_plank` | Copenhagen plank | trunk_stability | stability | bodyweight_or_fixed_environment | moderate | strength, functional_fitness, general_fitness, stability | household_support, bench, chair |
| `dead_bug_band` | Banded dead bug | trunk_stability | stability | bodyweight_or_fixed_environment | moderate | strength, functional_fitness, general_fitness, stability | resistance_band, anchor_point |
| `single_leg_box_squat` | Single-leg box squat | squat | main | mixed | moderate | hypertrophy, strength, functional_fitness, balance | chair, bodyweight, dumbbell |
| `pike_push_up` | Pike push-up | vertical_push | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, functional_fitness | bodyweight |
| `band_assisted_pull_up` | Band-assisted pull-up | vertical_pull | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | pull_up_bar, resistance_band |
| `barbell_bent_over_row` | Barbell bent-over row | horizontal_pull | main | external_load | high | hypertrophy, strength | barbell |
| `shoulder_pass_through_stick` | Shoulder pass-through with stick | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | stick |
| `wall_slide` | Wall slide | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | wall |
| `ski_erg_intervals` | SkiErg intervals | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | ski_erg |
| `air_bike_intervals` | Air bike intervals | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | air_bike |
| `shuttle_run` | Shuttle run | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | bodyweight |
| `bear_crawl` | Bear crawl | locomotion | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | bodyweight |
| `step_up_intervals` | Step-up intervals | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness, functional_fitness | step, bodyweight |
| `band_assisted_parallel_bar_dip` | Band-assisted parallel bar dip | vertical_push | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | dip_bars, resistance_band |
| `box_jump_intervals` | Box jump intervals | conditioning | conditioning | bodyweight_or_fixed_environment | moderate | cardiorespiratory_conditioning, general_fitness | box |
| `couch_stretch` | Couch stretch | mobility_stretch | mobility | bodyweight_or_fixed_environment | low | mobility | couch |
| `supine_hamstring_stretch` | Supine hamstring stretch | mobility_stretch | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `doorway_pec_stretch` | Doorway pec stretch | mobility_stretch | mobility | bodyweight_or_fixed_environment | low | mobility | wall |
| `calf_wall_stretch` | Wall calf stretch | mobility_stretch | mobility | bodyweight_or_fixed_environment | low | mobility | wall |
| `push_up_incline` | Incline push-up | horizontal_push | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | household_support |
| `push_up_decline` | Decline push-up | horizontal_push | main | bodyweight_or_fixed_environment | moderate | hypertrophy, strength, general_fitness | household_support |
| `dead_hang` | Dead hang | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | pull_up_bar |
| `hip_90_90_ir_isometric` | 90/90 hip internal-rotation isometric | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `crab_reach` | Crab reach | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `elevated_pigeon_hinge` | Elevated pigeon hinge | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | chair, bodyweight |
| `straight_leg_hip_hinge` | Straight-leg hip hinge | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | bodyweight |
| `wall_butterfly` | Wall butterfly | mobility | mobility | bodyweight_or_fixed_environment | low | mobility | wall |
| `patrick_step` | Patrick step | lunge | main | mixed | moderate | strength, hypertrophy, mobility, functional_fitness, balance | step, bodyweight, dumbbell |
| `reverse_nordic_curl` | Reverse Nordic curl | accessory | accessory | bodyweight_or_fixed_environment | moderate | hypertrophy, strength | bodyweight, household_support |
| `sled_backward_drag` | Backward sled drag | conditioning | conditioning | bodyweight_or_fixed_environment | high | cardiorespiratory_conditioning, strength, functional_fitness, general_fitness | sled |
| `front_rack_carry` | Front rack carry | carry | stability | external_load | high | strength, functional_fitness, general_fitness, stability | dumbbell, kettlebell |
| `overhead_carry` | Overhead carry | carry | stability | external_load | high | strength, functional_fitness, general_fitness, stability | dumbbell, kettlebell |
| `squat_jump` | Squat jump | jump | power | bodyweight_or_fixed_environment | moderate | functional_fitness, general_fitness, power, cardiorespiratory_conditioning | bodyweight |
| `standing_broad_jump` | Standing broad jump | jump | power | bodyweight_or_fixed_environment | moderate | functional_fitness, general_fitness, power | bodyweight |
| `heel_elevated_squat` | Heel-elevated squat | squat | main | external_load | high | strength, hypertrophy, general_fitness, functional_fitness | weight_plate, heel_wedge, slant_board |
| `sissy_squat` | Sissy squat | accessory | accessory | bodyweight_or_fixed_environment | moderate | hypertrophy, strength | bodyweight, stable_support |
| `l_sit` | L-sit | trunk_stability | stability | bodyweight_or_fixed_environment | moderate | functional_fitness, stability | bodyweight, parallettes, dip_bars |
| `single_leg_balance_reach` | Single-leg balance reach | balance | stability | bodyweight_or_fixed_environment | low | functional_fitness, general_fitness, mobility, balance, stability | bodyweight, stable_support |
| `lateral_shuffle` | Lateral shuffle | coordination | power | bodyweight_or_fixed_environment | moderate | functional_fitness, general_fitness, coordination, skill | bodyweight |
| `seated_leg_lift` | Seated straight-leg lift | trunk_stability | stability | bodyweight_or_fixed_environment | low | strength, functional_fitness, stability | bodyweight |
| `tuck_sit` | Tuck sit | trunk_stability | stability | bodyweight_or_fixed_environment | low | functional_fitness, stability | bodyweight, parallettes, dip_bars |
| `hollow_body_hold` | Hollow body hold | trunk_stability | stability | bodyweight_or_fixed_environment | low | functional_fitness, stability | bodyweight |
| `controlled_lateral_step` | Controlled lateral step | coordination | accessory | bodyweight_or_fixed_environment | low | functional_fitness, general_fitness, coordination, skill | bodyweight |
| `chair_sit_to_stand` | Chair sit-to-stand | squat | main | bodyweight_or_fixed_environment | low | strength, hypertrophy, general_fitness, functional_fitness, skill | chair, household_support |
| `superman` | Superman | trunk_stability | accessory | bodyweight_or_fixed_environment | low | general_fitness, functional_fitness, stability | bodyweight |
| `kettlebell_lateral_deadlift` | Lateral kettlebell deadlift | hinge | main | external_load | moderate | strength, hypertrophy, general_fitness, functional_fitness | kettlebell |
| `plate_overhead_press` | Weight plate overhead press | vertical_push | main | external_load | low | strength, hypertrophy, general_fitness, functional_fitness | weight_plate |
| `supported_squat` | Supported squat with hand support | squat | main | bodyweight_or_fixed_environment | low | hypertrophy, strength, general_fitness, functional_fitness | household_support, suspension_trainer, resistance_band, rack |
| `barbell_thruster` | Barbell thruster | conditioning | power | external_load | high | functional_fitness, general_fitness, power, stability, cardiorespiratory_conditioning | barbell, rack |
| `jumping_jacks` | Jumping jacks | conditioning | conditioning | bodyweight_or_fixed_environment | low | cardiorespiratory_conditioning, general_fitness, functional_fitness | bodyweight |

## Critical implementation findings

1. The generator currently has a dedicated hard filter for the hinge work slot: only approved bilateral, externally loaded hinge IDs can fill it. This is a useful safeguard, but it is pattern-specific.
2. The candidate pool can also receive stability-purpose exercises when explicit movement-control feedback requests stability. The main work selection path must still filter by training role and goal; otherwise a stability or mobility candidate can compete for a main slot.
3. The catalogue currently contains main-role, low-loading-potential records such as `air_squat`, `chair_sit_to_stand`, `supported_squat`, `reaching_squat` and `plate_overhead_press`. Main role alone is therefore not a sufficient guarantee of a suitable strength stimulus.
4. The catalogue validation must reject contradictory combinations: skill-only or balance/stability drills marked as main strength work; strength-purpose main exercises with low loading potential unless an explicit beginner/bodyweight exception is documented; and hinge main exercises without the approved external bilateral loading.
5. Bodyweight resistance exercises such as push-ups, pull-ups, dips and challenging unilateral leg work must not be blanket-excluded. They may qualify when their loading potential and progression path are adequate for the user and equipment profile.
6. If no eligible work exercise exists for a required pattern, the generator must omit/block that work slot and explain the equipment/readiness limitation. It must never backfill it with a learning, balance, mobility or warm-up drill.

## Required generator contract

For the strength / strength-and-muscle-mass main work block:
- Candidate must have `training_role == "main"`.
- Candidate must match the selected goal and available equipment.
- Candidate must have a suitable loading mode and loading potential for the user profile.
- Candidate must not be a learning-only, mobility, balance, stability or conditioning drill.
- Readiness and symptom decisions remain hard gates; a technically unready pattern cannot be loaded merely to fill the plan.
- Learning tasks remain in the separate learning section and do not count as work sets or working patterns.
- No eligible candidate means no substitution: return a clear omission/block reason.

## Branch note
This inventory is committed on the loaded-strength selection development branch only. It does not merge the branch, deploy Preview/Production, alter databases, or change user data.
