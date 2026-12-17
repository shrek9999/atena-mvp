# ATENA exercise catalogue v2 — complete 128-exercise mapping

**Source:** `training/exercises.json`  
**Working branch:** `feat/loaded-strength-selection-v2-20261217`  
**Snapshot:** 17 December 2026

This is a machine-derived inventory of all 128 unique catalogue records. It is the authoritative mapping of IDs and current machine-readable selection metadata; it is not, by itself, independent biomechanical approval of every exercise. English remains the canonical coaching language. Slovenian localization/review status is tracked separately.

## Coverage

- Total records: 128
- Unique exercise IDs: 128
- Required mapping metadata is present on every record: `pattern`, `training_role`, `catalogue_status`, `loading_mode`, `loading_potential`, `training_purposes`, `equipment` and `equipment_any`.
- Main-role records: 61
- Explicit progression links: 31 across 24 source records.
- Complete structured Slovenian ROM guidance: 64 records; all main-role records are covered.
- English `range_of_motion_en` is present on 6 records only; English ROM completion remains open.

### Training-role counts
- accessory: 10
- conditioning: 16
- main: 61
- mobility: 18
- power: 6
- skill: 1
- stability: 16

### Catalogue status counts
- active: 118
- internal_support: 5
- legacy_inactive: 5

### Loading-mode counts
- bodyweight_or_fixed_environment: 79
- external_load: 34
- mixed: 15

### Loading-potential counts
- high: 41
- low: 31
- moderate: 56

## Field interpretation

- `pattern`: generator grouping used for programme slots.
- `movement_pattern`: movement-assessment taxonomy field.
- `movement_family`: broader movement-family grouping.
- `training_role`: main, accessory, mobility, conditioning, stability, power or skill.
- `catalogue_status`: active, internal_support or legacy_inactive.
- `loading_mode`: external_load, mixed or bodyweight_or_fixed_environment.
- `loading_potential`: low, moderate or high; not a substitute for checking whether the selected exercise is genuinely externally loaded.
- `equipment`: mandatory equipment.
- `equipment_any`: at least one of these alternatives must be available; it must not be merged with mandatory equipment.
- `required_setup`: additional setup prerequisites.
- `unilateral`: explicit unilateral flag; “not specified” is not assumed to mean true.
- `goals` and `training_purposes`: retained separately because legacy goal tags and current purpose tags are not interchangeable.
- `progression_ids`: explicit machine-readable exercise progression links.
- `demonstration_reference_id`: exact demonstration pointer when populated; absence does not prove that no video exists in the separate video registry.

## Complete ID-by-ID mapping

| Exercise ID | Canonical English name | Pattern / movement pattern / family | Training role / catalogue status | Loading mode / potential | Level | Unilateral | Goals / training purposes | Mandatory equipment | Equipment alternatives | Required setup | Progression IDs | Demo reference |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `squat_goblet` | Goblet squat | squat / squat / knee_dominant | main / active | external_load / high | beginner | not specified | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness, cardiorespiratory_conditioning, muscular_endurance | — | dumbbell, kettlebell | — | front_squat, dumbbell_squat_front_rack | — |
| `back_squat` | Back squat | squat / squat / knee_dominant | main / active | external_load / high | intermediate | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | barbell, rack | — | — | — | — |
| `front_squat` | Front squat | squat / squat / knee_dominant | main / active | external_load / high | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | barbell, rack | — | — | — | — |
| `split_squat` | Split squat | lunge / lunge / single_leg_knee_dominant | main / active | mixed / high | beginner | true | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness, balance | — | bodyweight, dumbbell | — | rear_foot_elevated_split_squat | — |
| `supported_split_squat` | Supported split squat | lunge / lunge / single_leg_knee_dominant | main / active | mixed / moderate | beginner | true | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness, balance | household_support | bodyweight, dumbbell | — | split_squat, reverse_lunge | split_squat |
| `reverse_lunge` | Reverse lunge | lunge / lunge / single_leg_knee_dominant | main / active | mixed / high | beginner | true | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness, balance | — | bodyweight, dumbbell | — | — | — |
| `forward_lunge` | Forward lunge | lunge / lunge / single_leg_knee_dominant | main / active | mixed / high | intermediate | true | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness, balance | — | bodyweight, dumbbell | — | — | — |
| `rear_foot_elevated_split_squat` | Bulgarian split squat | lunge / lunge / single_leg_knee_dominant | main / active | mixed / high | intermediate | true | hypertrophy, strength, fat_loss / hypertrophy, strength, balance | household_support | bench, chair, bodyweight, dumbbell | — | — | — |
| `atg_split_squat` | ATG split squat | lunge / lunge / single_leg_knee_dominant | main / active | mixed / high | advanced | true | hypertrophy, strength, mobility, fat_loss / hypertrophy, strength, mobility, balance | — | bodyweight, dumbbell | — | — | — |
| `romanian_deadlift` | Romanian deadlift | hinge / hinge / hip_hinge | main / active | external_load / high | beginner | not specified | hypertrophy, strength, general_fitness, mobility, fat_loss / hypertrophy, strength, general_fitness, mobility | — | barbell, dumbbell, kettlebell | — | deadlift | — |
| `deadlift` | Conventional deadlift | hinge / hinge / hip_hinge | main / active | external_load / high | intermediate | not specified | strength, hypertrophy, fat_loss / strength, hypertrophy | barbell | — | — | — | — |
| `hip_thrust` | Hip thrust | hip_extension / hip_extension / hip_extension | main / active | external_load / high | beginner | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | bench | barbell | — | — | — |
| `push_up` | Push-up | horizontal_push / push / upper_push | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | bodyweight | — | — | — | — |
| `dumbbell_bench_press` | Dumbbell bench press | horizontal_push / push / upper_push | main / active | external_load / high | beginner | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | dumbbell, bench | — | — | barbell_bench_press | — |
| `barbell_bench_press` | Barbell bench press | horizontal_push / push / upper_push | main / active | external_load / high | intermediate | false | strength, hypertrophy, fat_loss / strength, hypertrophy | barbell, bench, rack | — | — | — | — |
| `overhead_press` | Overhead press (barbell, dumbbell or kettlebell) | vertical_push / push / upper_push | main / active | external_load / high | beginner | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | — | barbell, dumbbell, kettlebell | — | — | — |
| `pull_up` | Pull-up | vertical_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | pull_up_bar | — | — | chin_up | — |
| `one_arm_row` | Single-arm dumbbell row | horizontal_pull / pull / upper_pull | main / internal_support | external_load / high | beginner | true | hypertrophy, strength, fat_loss / hypertrophy, strength, balance | dumbbell | — | — | — | — |
| `farmer_carry` | Farmer's carry | carry / carry / loaded_carry | stability / active | external_load / high | beginner | not specified | strength, general_fitness, functional / strength, general_fitness, functional_fitness, stability, cardiorespiratory_conditioning, muscular_endurance | — | dumbbell, kettlebell | — | — | — |
| `pallof_press` | Pallof press | anti_rotation / trunk_control / trunk_control | stability / active | external_load / moderate | beginner | not specified | general_fitness, functional, strength, hypertrophy / general_fitness, functional_fitness, strength, stability | — | cable, resistance_band | — | — | — |
| `dead_bug` | Dead bug | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | general_fitness, functional, mobility, hypertrophy / general_fitness, functional_fitness, stability | bodyweight | — | — | — | — |
| `lateral_raise` | Dumbbell lateral raise | accessory / accessory / accessory | accessory / active | external_load / high | intermediate | not specified | hypertrophy / hypertrophy | dumbbell | — | — | — | — |
| `biceps_curl` | Dumbbell biceps curl | accessory / accessory / accessory | accessory / active | external_load / high | beginner | not specified | hypertrophy / hypertrophy | dumbbell | — | — | — | — |
| `triceps_pressdown` | Cable triceps pressdown | accessory / accessory / accessory | accessory / active | external_load / moderate | beginner | not specified | hypertrophy / hypertrophy | cable | — | — | — | — |
| `box_jump` | Box jump | jump / locomotion / power | power / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | power, functional, general_fitness / functional_fitness, general_fitness, power, cardiorespiratory_conditioning | box | — | — | — | — |
| `kettlebell_swing` | Kettlebell swing | hinge_power / hinge / power | power / active | external_load / high | intermediate | not specified | power, functional, general_fitness / functional_fitness, general_fitness, power, cardiorespiratory_conditioning | kettlebell | — | — | — | — |
| `two_dumbbell_squat` | Two-dumbbell front squat | squat / squat / knee_dominant | main / active | external_load / high | intermediate | not specified | strength, hypertrophy, general_fitness, fat_loss / strength, hypertrophy, general_fitness | — | dumbbell | — | — | — |
| `glute_bridge` | Glute bridge | hip_extension / hip_extension / hip_extension | main / active | mixed / high | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | — | bodyweight, dumbbell | — | — | — |
| `dumbbell_floor_press` | Dumbbell floor press | horizontal_push / push / upper_push | main / active | external_load / high | beginner | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | dumbbell | — | — | dumbbell_bench_press | — |
| `band_row` | Resistance band row | horizontal_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness | resistance_band, anchor_point | — | — | — | — |
| `dumbbell_bent_over_row` | Bent-over dumbbell/kettlebell row | horizontal_pull / pull / upper_pull | main / active | external_load / high | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | — | dumbbell, kettlebell | — | — | — |
| `band_lat_pulldown` | Band lat pulldown | vertical_pull / pull / upper_pull | main / internal_support | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | resistance_band, anchor_point | — | — | — | — |
| `dumbbell_deadlift` | Dumbbell deadlift | hinge / hinge / hip_hinge | main / active | external_load / high | beginner | false | strength, hypertrophy, general_fitness, fat_loss / strength, hypertrophy, general_fitness | dumbbell | — | — | romanian_deadlift | — |
| `bodyweight_hip_hinge` | Bodyweight hip hinge | hinge / hinge / hip_hinge | skill / active | bodyweight_or_fixed_environment / low | beginner | not specified | general_fitness, functional / skill, functional_fitness | bodyweight | — | — | — | — |
| `supported_single_leg_rdl` | Supported single-leg hip hinge | hinge / hinge / hip_hinge | stability / active | bodyweight_or_fixed_environment / moderate | beginner | true | functional / functional_fitness, balance | — | bodyweight | — | single_leg_rdl | — |
| `air_squat` | Air squat | squat / squat / knee_dominant | main / active | bodyweight_or_fixed_environment / low | beginner | not specified | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness, cardiorespiratory_conditioning, muscular_endurance | — | bodyweight, household_support | — | squat_goblet | — |
| `reaching_squat` | Reaching squat | squat / squat / knee_dominant | main / active | bodyweight_or_fixed_environment / low | beginner | not specified | functional, mobility / stability, trunk_bracing, balance, coordination, skill, mobility, functional_fitness | — | bodyweight, household_support, weight_plate | — | air_squat | — |
| `dumbbell_squat_side` | Dumbbell squat at sides | squat / squat / knee_dominant | main / legacy_inactive | external_load / high | beginner | not specified | general_fitness, fat_loss / general_fitness | — | dumbbell | — | — | — |
| `dumbbell_squat_front_rack` | Single-dumbbell or kettlebell front-rack squat | squat / squat / knee_dominant | main / active | external_load / high | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | — | dumbbell, kettlebell | — | front_squat, back_squat | — |
| `walking_lunge` | Walking lunge | lunge / lunge / single_leg_knee_dominant | main / active | mixed / moderate | intermediate | true | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness, balance, cardiorespiratory_conditioning, muscular_endurance | — | bodyweight, dumbbell | — | — | — |
| `lateral_lunge` | Lateral lunge | lunge / lunge / single_leg_knee_dominant | main / legacy_inactive | mixed / moderate | intermediate | true | hypertrophy, strength, mobility, functional, fat_loss / hypertrophy, strength, mobility, functional_fitness, balance | — | bodyweight, dumbbell | — | — | — |
| `step_up` | Step-up | lunge / lunge / single_leg_knee_dominant | main / active | mixed / moderate | beginner | true | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness, balance | step | bodyweight, dumbbell | — | — | — |
| `bench_dip` | Bench dip | horizontal_push / push / upper_push | accessory / active | bodyweight_or_fixed_environment / low | intermediate | not specified | strength, general_fitness / strength, general_fitness | chair | bodyweight | — | — | — |
| `parallel_bar_dip` | Parallel bar dip | vertical_push / push / upper_push | main / active | bodyweight_or_fixed_environment / high | advanced | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | dip_bars | bodyweight, resistance_band | — | — | — |
| `trx_row` | Suspension trainer row | horizontal_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness | suspension_trainer | bodyweight | — | — | — |
| `ring_row` | Ring row | horizontal_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, functional, fat_loss / hypertrophy, strength, functional_fitness | gymnastic_rings | bodyweight | — | — | — |
| `inverted_row_table` | Inverted row under sturdy table | horizontal_pull / pull / upper_pull | main / legacy_inactive | bodyweight_or_fixed_environment / moderate | intermediate | not specified | hypertrophy, strength, functional, fat_loss / hypertrophy, strength, functional_fitness | household_support | — | — | — | — |
| `kettlebell_one_arm_row` | Single-arm kettlebell row | horizontal_pull / pull / upper_pull | main / internal_support | external_load / high | beginner | true | hypertrophy, strength, fat_loss / hypertrophy, strength, balance | kettlebell | — | — | — | — |
| `chin_up` | Chin-up | vertical_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / high | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | pull_up_bar | bodyweight | — | — | — |
| `foot_assisted_pull_up` | Vertical foot-assisted pull-up | vertical_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | barbell, rack | — | — | band_assisted_pull_up, pull_up | — |
| `barbell_overhead_press` | Barbell overhead press | vertical_push / push / upper_push | main / active | external_load / high | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | barbell | — | — | — | — |
| `band_overhead_press` | Resistance band overhead press | vertical_push / push / upper_push | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | resistance_band | — | — | plate_overhead_press, barbell_overhead_press | — |
| `single_leg_rdl` | Single-leg Romanian deadlift | hinge / hinge / hip_hinge | stability / active | mixed / moderate | intermediate | true | mobility, functional / mobility, functional_fitness, balance | — | bodyweight, dumbbell, kettlebell | — | — | — |
| `long_lever_glute_bridge` | Long-lever hamstring bridge | hip_extension / hip_extension / hip_extension | main / internal_support | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | — | bodyweight | — | elevated_heel_hip_lift | — |
| `elevated_heel_hip_lift` | Elevated heel hamstring bridge | hip_extension / hip_extension / hip_extension | main / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | chair | bodyweight | — | — | — |
| `slider_leg_curl` | Sliding leg curl | knee_flexion / accessory / knee_flexion | main / active | bodyweight_or_fixed_environment / high | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | towel | bodyweight | — | — | — |
| `nordic_hamstring_curl` | Nordic hamstring curl | knee_flexion / accessory / knee_flexion | main / active | bodyweight_or_fixed_environment / high | advanced | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | secure_ankle_anchor | bodyweight, resistance_band | — | — | — |
| `farmer_carry_bodyweight` | Loaded carry with household objects | carry / carry / loaded_carry | stability / active | external_load / moderate | beginner | not specified | strength, hypertrophy, functional, general_fitness / strength, hypertrophy, functional_fitness, general_fitness, stability | — | household_load, backpack, dumbbell, kettlebell | — | — | — |
| `suitcase_carry` | Suitcase carry | carry / carry / loaded_carry | stability / active | external_load / high | beginner | not specified | strength, hypertrophy, functional / strength, hypertrophy, functional_fitness, stability | — | dumbbell, kettlebell, household_load | — | — | — |
| `running_easy` | Easy run | locomotion / locomotion / locomotion | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | — | bodyweight | — | — | — |
| `brisk_walking` | Brisk walking | locomotion / locomotion / locomotion | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, functional, mobility, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness, mobility | — | bodyweight | — | — | — |
| `cycling` | Cycling | locomotion / locomotion / locomotion | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, fat_loss / cardiorespiratory_conditioning, general_fitness | bicycle | — | — | — | — |
| `jump_rope` | Jump rope | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | endurance, general_fitness, power, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | jump_rope | — | — | — | — |
| `burpee` | Burpee | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | — | bodyweight | — | — | — |
| `sled_push` | Sled push | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / high | intermediate | not specified | endurance, strength, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, strength, general_fitness, functional_fitness, muscular_endurance | sled | — | — | — | — |
| `rower_intervals` | Rowing ergometer intervals | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, fat_loss / cardiorespiratory_conditioning, general_fitness | rowing_machine | — | — | — | — |
| `mountain_climber` | Mountain climber | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | — | bodyweight | — | — | — |
| `deep_squat_hold` | Deep squat hold | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional, general_fitness / mobility, general_fitness | — | bodyweight, household_support | — | — | — |
| `ankle_knee_to_wall` | Knee-to-wall ankle mobilization | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | — | wall | — | — | — |
| `cossack_squat` | Cossack squat | squat / squat / knee_dominant | main / active | mixed / moderate | intermediate | true | mobility, strength, hypertrophy, functional, fat_loss / mobility, strength, hypertrophy, functional_fitness, balance | — | bodyweight, dumbbell | — | — | — |
| `pistol_squat` | Pistol squat | squat / squat / knee_dominant | main / active | bodyweight_or_fixed_environment / high | advanced | true | strength, hypertrophy, functional, fat_loss / strength, hypertrophy, functional_fitness, balance | — | bodyweight | — | — | — |
| `hip_90_90_switch` | 90/90 hip switches | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `shinbox_getup` | Shinbox get-up | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `thoracic_rotation_quadruped` | Quadruped thoracic rotation | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `shoulder_car` | Shoulder controlled articular rotations | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `loaded_deep_squat` | Loaded full-range squat | squat / squat / knee_dominant | main / active | external_load / moderate | intermediate | not specified | mobility, strength, hypertrophy, fat_loss / mobility, strength, hypertrophy | — | dumbbell, kettlebell | stable_heel_support | — | — |
| `calf_raise_full_rom` | Full range calf raise | accessory / accessory / accessory | accessory / active | mixed / moderate | beginner | not specified | hypertrophy, strength, mobility / hypertrophy, strength, mobility | — | bodyweight, dumbbell | — | — | — |
| `tibialis_raise` | Tibialis raise | accessory / accessory / accessory | accessory / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, mobility / hypertrophy, strength, mobility | — | bodyweight | — | — | — |
| `copenhagen_plank` | Copenhagen plank | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / moderate | advanced | not specified | strength, functional, general_fitness / strength, functional_fitness, general_fitness, stability | household_support | bench, chair | — | — | — |
| `dead_bug_band` | Banded dead bug | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | strength, functional, general_fitness / strength, functional_fitness, general_fitness, stability | resistance_band, anchor_point | — | — | — | — |
| `single_leg_box_squat` | Single-leg box squat | squat / squat / knee_dominant | main / internal_support | mixed / moderate | intermediate | true | hypertrophy, strength, functional, fat_loss / hypertrophy, strength, functional_fitness, balance | chair | bodyweight, dumbbell | — | pistol_squat | — |
| `pike_push_up` | Pike push-up | vertical_push / push / upper_push | main / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | hypertrophy, strength, functional, fat_loss / hypertrophy, strength, functional_fitness | — | bodyweight | — | — | — |
| `band_assisted_pull_up` | Band-assisted pull-up | vertical_pull / pull / upper_pull | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | pull_up_bar, resistance_band | — | — | pull_up | — |
| `barbell_bent_over_row` | Barbell bent-over row | horizontal_pull / pull / upper_pull | main / active | external_load / high | intermediate | not specified | hypertrophy, strength, fat_loss / hypertrophy, strength | barbell | — | — | — | — |
| `shoulder_pass_through_stick` | Shoulder pass-through with stick | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | stick | — | — | — | — |
| `wall_slide` | Wall slide | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | wall | — | — | — | — |
| `ski_erg_intervals` | SkiErg intervals | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | ski_erg | — | — | — | — |
| `air_bike_intervals` | Air bike intervals | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | air_bike | — | — | — | — |
| `shuttle_run` | Shuttle run | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | — | bodyweight | — | — | — |
| `bear_crawl` | Bear crawl | locomotion / locomotion / locomotion | conditioning / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | — | bodyweight | — | — | — |
| `step_up_intervals` | Step-up intervals | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | step | bodyweight | — | — | — |
| `band_assisted_parallel_bar_dip` | Band-assisted parallel bar dip | vertical_push / push / upper_push | main / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | dip_bars, resistance_band | — | — | parallel_bar_dip | — |
| `box_jump_intervals` | Box jump intervals | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / moderate | advanced | not specified | endurance, general_fitness, power, fat_loss / cardiorespiratory_conditioning, general_fitness | box | — | — | — | — |
| `couch_stretch` | Couch stretch | mobility_stretch / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | true | mobility, functional / mobility | couch | — | — | — | — |
| `supine_hamstring_stretch` | Supine hamstring stretch | mobility_stretch / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | true | mobility, functional / mobility | — | bodyweight | — | — | — |
| `doorway_pec_stretch` | Doorway pec stretch | mobility_stretch / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | true | mobility, functional / mobility | wall | — | — | — | — |
| `calf_wall_stretch` | Wall calf stretch | mobility_stretch / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | true | mobility, functional / mobility | wall | — | — | — | — |
| `push_up_incline` | Incline push-up | horizontal_push / push / upper_push | main / active | bodyweight_or_fixed_environment / moderate | beginner | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | household_support | — | — | — | — |
| `push_up_decline` | Decline push-up | horizontal_push / push / upper_push | main / legacy_inactive | bodyweight_or_fixed_environment / moderate | intermediate | not specified | hypertrophy, strength, general_fitness, fat_loss / hypertrophy, strength, general_fitness | household_support | — | — | — | — |
| `dead_hang` | Dead hang | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | intermediate | not specified | mobility, functional / mobility | pull_up_bar | — | — | — | — |
| `hip_90_90_ir_isometric` | 90/90 hip internal-rotation isometric | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | intermediate | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `crab_reach` | Crab reach | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | intermediate | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `elevated_pigeon_hinge` | Elevated pigeon hinge | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | intermediate | not specified | mobility, functional / mobility | chair | bodyweight | — | — | — |
| `straight_leg_hip_hinge` | Straight-leg hip hinge | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | — | bodyweight | — | — | — |
| `wall_butterfly` | Wall butterfly | mobility / mobility / mobility | mobility / active | bodyweight_or_fixed_environment / low | beginner | not specified | mobility, functional / mobility | wall | — | — | — | — |
| `patrick_step` | Patrick step | lunge / lunge / single_leg_knee_dominant | main / active | mixed / moderate | intermediate | true | strength, hypertrophy, mobility, functional, fat_loss / strength, hypertrophy, mobility, functional_fitness, balance | step | bodyweight, dumbbell | — | — | — |
| `reverse_nordic_curl` | Reverse Nordic curl | accessory / accessory / accessory | accessory / active | bodyweight_or_fixed_environment / moderate | advanced | not specified | hypertrophy, strength / hypertrophy, strength | — | bodyweight, household_support | — | — | — |
| `sled_backward_drag` | Backward sled drag | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / high | intermediate | not specified | endurance, strength, functional, general_fitness, fat_loss / cardiorespiratory_conditioning, strength, functional_fitness, general_fitness | sled | — | — | — | — |
| `front_rack_carry` | Front rack carry | carry / carry / loaded_carry | stability / active | external_load / high | intermediate | not specified | strength, functional, general_fitness / strength, functional_fitness, general_fitness, stability | — | dumbbell, kettlebell | — | — | — |
| `overhead_carry` | Overhead carry | carry / carry / loaded_carry | stability / active | external_load / high | advanced | not specified | strength, functional, general_fitness / strength, functional_fitness, general_fitness, stability | — | dumbbell, kettlebell | — | — | — |
| `squat_jump` | Squat jump | jump / locomotion / power | power / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | power, functional, general_fitness / functional_fitness, general_fitness, power, cardiorespiratory_conditioning | — | bodyweight | — | — | — |
| `standing_broad_jump` | Standing broad jump | jump / locomotion / power | power / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | power, functional, general_fitness / functional_fitness, general_fitness, power | — | bodyweight | — | — | — |
| `heel_elevated_squat` | Heel-elevated squat | squat / squat / knee_dominant | main / active | external_load / high | beginner | false | strength, hypertrophy, general_fitness, functional, fat_loss / strength, hypertrophy, general_fitness, functional_fitness | — | weight_plate, heel_wedge, slant_board | — | front_squat, back_squat | — |
| `sissy_squat` | Sissy squat | accessory / accessory / accessory | accessory / active | bodyweight_or_fixed_environment / moderate | advanced | not specified | hypertrophy, strength / hypertrophy, strength | — | bodyweight, stable_support | — | — | — |
| `l_sit` | L-sit | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / moderate | advanced | not specified | functional / functional_fitness, stability | — | bodyweight, parallettes, dip_bars | — | — | — |
| `single_leg_balance_reach` | Single-leg balance reach | balance / balance / balance | stability / active | bodyweight_or_fixed_environment / low | beginner | not specified | functional, general_fitness, mobility / functional_fitness, general_fitness, mobility, balance, stability | — | bodyweight, stable_support | — | — | — |
| `lateral_shuffle` | Lateral shuffle | coordination / coordination / coordination | power / active | bodyweight_or_fixed_environment / moderate | intermediate | not specified | functional, general_fitness, conditioning, power / functional_fitness, general_fitness, coordination, skill | — | bodyweight | — | — | — |
| `seated_leg_lift` | Seated straight-leg lift | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / low | beginner | true | strength, hypertrophy, functional / strength, functional_fitness, stability | — | bodyweight | — | — | — |
| `tuck_sit` | Tuck sit | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / low | intermediate | not specified | functional / functional_fitness, stability | — | bodyweight, parallettes, dip_bars | — | l_sit | — |
| `hollow_body_hold` | Hollow body hold | trunk_stability / trunk_control / trunk_control | stability / active | bodyweight_or_fixed_environment / low | intermediate | not specified | functional / functional_fitness, stability | — | bodyweight | — | — | — |
| `controlled_lateral_step` | Controlled lateral step | coordination / coordination / coordination | accessory / active | bodyweight_or_fixed_environment / low | beginner | not specified | functional, general_fitness / functional_fitness, general_fitness, coordination, skill | — | bodyweight | — | — | — |
| `chair_sit_to_stand` | Chair sit-to-stand | squat / squat / knee_dominant | main / active | bodyweight_or_fixed_environment / low | beginner | not specified | strength, hypertrophy, general_fitness, functional, fat_loss / strength, hypertrophy, general_fitness, functional_fitness, skill | — | chair, household_support | — | air_squat | — |
| `superman` | Superman | trunk_stability / trunk_control / trunk_control | accessory / active | bodyweight_or_fixed_environment / low | beginner | not specified | general_fitness, functional, strength, hypertrophy / general_fitness, functional_fitness, stability | bodyweight | — | — | — | — |
| `kettlebell_lateral_deadlift` | Lateral kettlebell deadlift | hinge / hinge / hip_hinge | main / legacy_inactive | external_load / moderate | beginner | not specified | strength, hypertrophy, general_fitness, functional, fat_loss / strength, hypertrophy, general_fitness, functional_fitness | kettlebell | — | — | romanian_deadlift, deadlift | — |
| `plate_overhead_press` | Weight plate overhead press | vertical_push / push / upper_push | main / active | external_load / low | beginner | not specified | strength, hypertrophy, general_fitness, functional, fat_loss / strength, hypertrophy, general_fitness, functional_fitness | weight_plate | — | — | barbell_overhead_press | — |
| `supported_squat` | Supported squat with hand support | squat / squat / knee_dominant | main / active | bodyweight_or_fixed_environment / low | beginner | not specified | hypertrophy, strength, general_fitness, functional, fat_loss / hypertrophy, strength, general_fitness, functional_fitness | — | household_support, suspension_trainer, resistance_band, rack | — | air_squat | — |
| `barbell_thruster` | Barbell thruster | conditioning / conditioning / squat_to_press | power / active | external_load / high | advanced | not specified | functional, general_fitness, power / functional_fitness, general_fitness, power, stability, cardiorespiratory_conditioning | barbell, rack | — | — | — | — |
| `jumping_jacks` | Jumping jacks | conditioning / conditioning / conditioning | conditioning / active | bodyweight_or_fixed_environment / low | beginner | not specified | endurance, general_fitness, functional, fat_loss / cardiorespiratory_conditioning, general_fitness, functional_fitness | — | bodyweight | — | — | — |

## Generator contract for strength and resistance work

For `strength`, `hypertrophy`, `strength_hypertrophy` and resistance work inside `fat_loss` programmes, the eight main resistance patterns are filtered by a shared gate:

1. Candidate must have `training_role == "main"`.
2. Candidate must have `training_purposes` containing `strength` or `hypertrophy`.
3. Candidate must have a recognized loading mode and an appropriate loading potential.
4. A low-potential bodyweight drill is eligible only as a foundational main exercise when the user has no external resistance equipment. A low-potential externally loaded exercise may remain eligible if it is genuinely a main loaded exercise.
5. Mandatory equipment, one valid `equipment_any` option and all required setup must be available.
6. A LEARN decision resolving to a low-potential unloaded drill remains in the separate learning task; it is not a work set.
7. A `needs_support` finding does not authorize a weak balance/learning substitute. If no suitable supported main exercise exists, omit the work slot and explain why.

The hinge slot has an additional bilateral external-load gate. The approved IDs are `romanian_deadlift`, `deadlift` and `dumbbell_deadlift`. `bodyweight_hip_hinge`, `supported_single_leg_rdl` and `single_leg_rdl` cannot fill the main loaded hinge slot.

If no eligible exercise exists for a pattern, the generator must omit/block that slot. It must never backfill with a skill, balance, stability, mobility, power or accessory drill.

## Validation and release boundary

- This mapping is committed on the loaded-strength development branch.
- The catalogue and generator changes are under review in PR #208.
- No merge to `main`, production deployment, database mutation or user-data change is included.
- CI and realistic generated-programme checks must pass before merge.
