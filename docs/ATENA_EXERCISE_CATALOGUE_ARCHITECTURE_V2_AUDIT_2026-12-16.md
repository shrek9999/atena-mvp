# ATENA — Exercise Catalogue Architecture v2.0
## Audit and canonicalization proposal (decision draft)

**Date:** 2026-12-16  
**Repository:** `shrek9999/atena-mvp`  
**Original audit source branch:** `feat/strict-six-pattern-program-gate-20261203`  
**Reconciled data snapshot:** `feat/loaded-strength-selection-v2-20261217`, 17 December 2026  
**Source file:** `training/exercises.json`  
**Source blob:** `f659b48c2c4b743206bf8cac0c6d7b67f5972e51`  
**Working branch:** `docs/exercise-catalogue-v2-audit-20261216`  
**Scope:** documentation and audit only. No application code, catalogue data, generator rules, deployments, or production resources changed.

---

## 1. Executive decision

The current catalogue contains **128 records**. The recommendation is to move from a catalogue of largely separately named exercise variants to a **canonical movement-family model**:

- a small, curated set of canonical exercise definitions;
- explicit, separately identified variants only where biomechanics, setup, equipment mechanics, skill demand, or safety materially differ;
- structured regressions and progressions;
- configurable execution parameters where the movement remains the same;
- demonstration references attached to the canonical exercise or a materially distinct variant;
- programming prescriptions (sets, reps, intervals, rest) kept separate from exercise identity.

**Do not delete or rename existing exercise IDs in this phase.** First map all current IDs to canonical families and define compatibility aliases. Existing IDs may be referenced by stored plans, tests, analytics, demonstrations, or user records.

The exact final number of active catalogue records is intentionally **not fixed yet**. It must result from the reviewed mapping and impact analysis, not from an arbitrary target.

## 2. Important verified findings

The source file contains 128 records, with the following distribution:

| Current pattern | Records |
|---|---:|
| squat | 15 |
| lunge | 10 |
| hinge | 7 |
| hip_extension | 4 |
| horizontal_push | 7 |
| vertical_push | 7 |
| vertical_pull | 5 |
| horizontal_pull | 8 |
| carry | 5 |
| anti_rotation | 1 |
| trunk_stability | 8 |
| accessory | 7 |
| jump | 3 |
| hinge_power | 1 |
| knee_flexion | 2 |
| locomotion | 4 |
| conditioning | 13 |
| mobility | 14 |
| mobility_stretch | 4 |
| balance | 1 |
| coordination | 2 |
| **Total** | **128** |

Additional verified facts:

- 61 records have `training_role=main`.
- All 128 records have explicit `movement_pattern`, `movement_family` and boolean `unilateral` metadata; 34 are marked unilateral/per-side and 94 bilateral/default.
- Catalogue validation now rejects missing or invalid program patterns, movement families, loading modes and laterality flags.
- 31 machine-readable `progression_ids` links exist across 24 source records.
- There are 155 free-text regression entries, 151 free-text progression entries and 68 free-text alternatives. These are not equivalent to validated machine-readable links.
- All 31 current progression IDs resolve to a record and remain within the same current `pattern` and training role; no missing IDs or pattern-crossing links were found in this pass.
- 64 records have all four structured Slovenian ROM guidance fields; all 61 main-role exercises are covered.
- As of 20 Dec 2026, all 128 records have English `range_of_motion_en` guidance and `range_of_motion_en_review_status=reviewed`; all 128 English ROM descriptions are unique. This is an internal editorial review, not independent clinical approval or owner/coach sign-off.
- All 128 records have English cue and warning fields. **All 128 still have Slovenian review status `needs_review`**. Do not treat presence of translated text as approved Slovenian content.
- One record (`supported_split_squat`) has a populated `demonstration_reference_id`; the broader demonstration registry remains separately maintained. This field alone does not prove that the linked video plays in Preview.
- The video audit dated 2026-12-10 records 27 ATENA video IDs in the frontend library, 41 backend registry records, and identifies specific exercises with no exact approved video. Registry consistency does not prove that videos play in Preview.

### Documentation conflicts to resolve

The existing audit documents are not fully synchronized with the current source:
- `PROGRESSION_LINK_AUDIT.md` has been reconciled to 128 records and 31 explicit progression links.
- `RANGE_OF_MOTION_GUIDANCE_AUDIT.md` has been reconciled to 64 structured Slovenian ROM records.
- The current JSON contains 128 records and 64 structured Slovenian ROM records.

The current JSON snapshot is the counting source for this audit. Historical audit documents must be reconciled before they are treated as authoritative.

## 3. Canonical model — proposed

### 3.1 Entity layers

1. **Movement family** — broad movement identity, e.g. squat, hinge, horizontal push.
2. **Canonical exercise** — the primary named movement definition used for coaching and selection.
3. **Exercise variant** — a materially distinct setup or movement execution that needs its own coaching, prerequisites, equipment rules or safety notes.
4. **Execution parameters** — adjustable values that do not change the movement identity.
5. **Prescription** — sets, reps, time, load target, rest, interval structure and progression policy. This is not part of the exercise definition.
6. **Demonstration asset** — exact exercise video, approved family-level demonstration, or explicit “no exact demo available” state.

### 3.2 Parameters that may be configurable

Only expose a parameter when its safe range and effect have been defined for that exercise:

- ROM: partial / controlled working range / full available controlled range; use exercise-specific criteria, not universal angles.
- Tempo: eccentric / pause / concentric / transition, using explicit notation and allowed ranges.
- External load: load type, amount, increment and position.
- Support or assistance: none / stable hand support / band assistance / foot assistance, with direction and amount where measurable.
- Incline or support height: actual height or normalized setting, where relevant.
- Stance and grip: only where the change does not create a materially different exercise.
- Leverage and body angle: e.g. row angle or push-up incline.
- Unilateral / bilateral mode: separate only if the stability, loading or coordination demand materially changes.

**Do not make every parameter universally available on every exercise.** Each canonical exercise must declare allowed parameters, safe bounds, dependencies, and what the app should do when the user cannot meet them.

### 3.3 Regression and progression rules

- Regression and progression are directional, explicit, and exercise-specific.
- A parameter change is preferred over an exercise swap when the movement identity and technical demands remain the same.
- A new exercise ID is required when the movement, loading mechanics, support strategy, skill requirement or safety profile materially changes.
- A regression is not simply a lower training level. It must identify what demand is reduced: ROM, load, leverage, balance, stability, assistance, or complexity.
- A progression requires readiness evidence. Repetition completion alone is insufficient; use technique quality, symptom response, tolerance and prior-session feedback.
- Never automatically remove an accommodation (e.g. heel elevation or support) without confirming that it is no longer needed.
- Free-text labels are coaching notes only. They must not be used by the generator as executable swap instructions.

### 3.4 Demonstration policy

- One exact primary demonstration per canonical exercise wherever possible.
- A variant gets a separate video only if its setup or execution cannot be accurately taught by the canonical demonstration plus concise parameter instructions.
- Family-level videos must be labelled as general references, never presented as exact demonstrations of a specific variant.
- Missing exact videos remain explicitly missing; do not silently substitute an inaccurate clip.
- A video asset is reusable across dose formats (e.g. ordinary step-up and step-up intervals) when the movement itself is identical.

## 4. Exercise-by-exercise disposition proposal

Legend:
- **KEEP** — retain as a distinct canonical exercise.
- **PARAMETERIZE** — absorb into a canonical exercise as an execution option, preserving its old ID as a compatibility alias until migration is safe.
- **VARIANT** — retain a separate variant because the difference is meaningful, but group it under a canonical family.
- **SPECIAL** — retain outside the default exercise pool; select only for a specific goal, profile, prerequisite or assessment.
- **DOSE TEMPLATE** — not a separate exercise; represent the interval or programming method in prescription logic.
- **REVIEW** — retain provisionally; do not auto-select until coaching, safety and purpose are reviewed.

### 4.1 Squat — 15 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `air_squat` | KEEP / canonical | Primary unloaded squat pattern. |
| `squat_goblet` | VARIANT | External load held anteriorly; useful default loaded squat. |
| `back_squat` | VARIANT | Barbell/rack setup and distinct loading demands. |
| `front_squat` | VARIANT | Distinct rack position, trunk and mobility demands. |
| `two_dumbbell_squat` | PARAMETERIZE | Dumbbell front-loaded squat option; assess overlap with front-rack DB squat. |
| `dumbbell_squat_front_rack` | PARAMETERIZE / merge candidate | Likely overlaps `two_dumbbell_squat`; compare execution and equipment metadata before choosing one canonical ID. |
| `dumbbell_squat_side` | VARIANT | Dumbbells at sides change load position and trunk demand; may be a load-position option if coaching remains equivalent. |
| `loaded_deep_squat` | PARAMETERIZE / merge candidate | Depth and load are likely parameters of a loaded squat, not a separate identity. Confirm exact execution. |
| `chair_sit_to_stand` | SPECIAL | Functional sit-to-stand regression/task; retain for beginner and functional profiles, not as the generic squat itself. |
| `supported_squat` | PARAMETERIZE / VARIANT | Support/assistance option; retain distinct if support materially changes execution or setup. |
| `heel_elevated_squat` | SPECIAL | Preserve as an intentional accommodation or quad-bias option. Never remove heel elevation automatically. |
| `reaching_squat` | SPECIAL | Movement-learning / counterbalance / trunk-bracing drill, not a loaded hypertrophy squat. |
| `cossack_squat` | KEEP | Distinct lateral squat and adductor/hip mobility demand. |
| `single_leg_box_squat` | VARIANT | Unilateral squat with target-height control; distinct balance and strength demand. |
| `pistol_squat` | SPECIAL | Advanced unilateral skill; exclude from default recreational selection. |

### 4.2 Lunge and step — 10 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `split_squat` | KEEP / canonical | Static split-stance knee-dominant pattern. |
| `supported_split_squat` | PARAMETERIZE | Support/assistance setting of split squat, if the same movement can be coached safely. Preserve alias. |
| `reverse_lunge` | KEEP | Distinct dynamic step-back pattern; also a core learning module. |
| `forward_lunge` | VARIANT | Different step direction and loading response. |
| `rear_foot_elevated_split_squat` | VARIANT | Distinct rear-foot elevation and balance demands. |
| `atg_split_squat` | SPECIAL | Specific long-ROM progression; requires prerequisites and individualized ROM. |
| `walking_lunge` | VARIANT | Continuous locomotor/unilateral pattern. |
| `lateral_lunge` | KEEP | Distinct frontal-plane pattern. |
| `step_up` | KEEP | Distinct step-height task; height and load are parameters. |
| `patrick_step` | SPECIAL / REVIEW | Retain for targeted knee-control programming, not generic strength selection; validate clinical/rehab wording and prerequisites. |

### 4.3 Hip hinge — 7 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `bodyweight_hip_hinge` | KEEP / skill canonical | Unloaded hinge learning drill; preserve ID for stored programme compatibility. |
| `dumbbell_deadlift` | PARAMETERIZE / VARIANT | Implement option of deadlift; assess whether start height and load path differ from barbell deadlift. |
| `romanian_deadlift` | KEEP / canonical | Hip-dominant hinge with distinct start/end range and hamstring loading. |
| `deadlift` | KEEP | Conventional deadlift remains distinct from RDL. |
| `supported_single_leg_rdl` | PARAMETERIZE | Support/assistance setting of single-leg RDL. |
| `single_leg_rdl` | VARIANT | Unilateral hinge with distinct balance demand. |
| `kettlebell_lateral_deadlift` | SPECIAL / REVIEW | Preserve lateral stance/load path if the movement is genuinely lateral; verify name, purpose and distinction from conventional hinge. |

### 4.4 Hip extension — 4 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `glute_bridge` | KEEP / canonical | Floor-based hip extension. |
| `hip_thrust` | VARIANT | Elevated upper-back support and greater loading potential; not merely a bridge load setting. |
| `long_lever_glute_bridge` | VARIANT | Longer lever shifts demand toward hamstrings; not interchangeable with glute bridge. |
| `elevated_heel_hip_lift` | VARIANT / SPECIAL | Hamstring-focused heel-elevated bridge; retain distinct. |

### 4.5 Horizontal push — 7 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `push_up` | KEEP / canonical | Main horizontal bodyweight push. |
| `push_up_incline` | PARAMETERIZE | Incline height is a regression parameter of the push-up when setup and execution remain the same. |
| `push_up_decline` | PARAMETERIZE / VARIANT | Foot elevation changes loading and shoulder angle; treat as a distinct advanced setting if parameter bounds are explicit. |
| `dumbbell_bench_press` | KEEP / canonical loaded press | DB pressing with independent arm loading. |
| `barbell_bench_press` | VARIANT | Barbell mechanics, grip and shared load differ from DB press. |
| `dumbbell_floor_press` | VARIANT | Floor limits ROM and changes shoulder extension; keep distinct. |
| `bench_dip` | SPECIAL / REVIEW | Remove from default pool pending explicit shoulder tolerance, setup and safety review; do not silently equate it with a push-up. |

### 4.6 Vertical push — 7 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `overhead_press` | KEEP / canonical family | Canonical vertical press with explicit implement choice only where mechanics are compatible. |
| `barbell_overhead_press` | VARIANT / alias candidate | Keep a distinct barbell-specific record if grip, rack, trunk or loading rules differ; otherwise alias to canonical overhead press. |
| `band_overhead_press` | VARIANT | Band resistance profile and anchor/setup differ. |
| `plate_overhead_press` | PARAMETERIZE / VARIANT | Plate is an implement option; keep distinct only if its grip and load path need separate coaching. |
| `pike_push_up` | KEEP | Bodyweight vertical push with a distinct inverted position and shoulder demand. |
| `parallel_bar_dip` | SPECIAL | Advanced closed-chain vertical push; requires prerequisites and shoulder tolerance. |
| `band_assisted_parallel_bar_dip` | PARAMETERIZE | Assistance setting of dip; preserve as a compatibility alias if merged. |

**Non-negotiable learning rule:** the overhead-press learning module remains a very-light-load overhead press. It must not be replaced by an unloaded arm raise.

### 4.7 Vertical pull — 5 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `band_lat_pulldown` | KEEP | Vertical pull option without a pull-up bar; anchor and band setup are essential. |
| `foot_assisted_pull_up` | PARAMETERIZE | Assistance method for pull-up; requires secure rack/bar setup. |
| `band_assisted_pull_up` | PARAMETERIZE | Assistance method for pull-up; band type/assistance must be explicit. |
| `pull_up` | KEEP / canonical | Main overhand vertical pull. |
| `chin_up` | VARIANT | Grip changes elbow-flexor contribution and may affect tolerance; retain as a named variant. |

### 4.8 Horizontal pull — 8 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `one_arm_row` | KEEP / canonical | Single-arm supported/free dumbbell row baseline. |
| `kettlebell_one_arm_row` | PARAMETERIZE | Kettlebell implement option if movement mechanics and coaching are equivalent. |
| `band_row` | VARIANT | Resistance-band line of pull and anchor are distinct. |
| `dumbbell_bent_over_row` | VARIANT | Unsupported bilateral hinge position and trunk demand. |
| `barbell_bent_over_row` | VARIANT | Barbell loading and grip differ; keep if coaching/setup differs materially. |
| `trx_row` | PARAMETERIZE / VARIANT | Body angle and suspension support are adjustable difficulty parameters. |
| `ring_row` | PARAMETERIZE / VARIANT | Similar to suspension row; merge only after confirming handle, stability and coaching equivalence. |
| `inverted_row_table` | SPECIAL / VARIANT | Household-table setup requires explicit structural safety; never recommend an unverified table. |

### 4.9 Carries — 5 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `farmer_carry` | KEEP / canonical | Bilateral carry with external load. |
| `farmer_carry_bodyweight` | PARAMETERIZE | Household-object/backpack load source; not a separate movement. |
| `suitcase_carry` | KEEP | Unilateral offset loading is a different trunk-control demand. |
| `front_rack_carry` | KEEP | Distinct load position and upper-body/trunk demand. |
| `overhead_carry` | SPECIAL | Advanced overhead stability; require shoulder control and load prerequisites. |

### 4.10 Trunk and anti-rotation — 9 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `pallof_press` | KEEP | Anti-rotation with band/cable; anchor and resistance are parameters. |
| `dead_bug` | KEEP / canonical | Supine trunk-control pattern. |
| `dead_bug_band` | PARAMETERIZE | Resistance option of dead bug. |
| `seated_leg_lift` | SPECIAL / REGRESSION | Retain as a low-complexity compression/hip-flexion drill where appropriate; do not mislabel it as equivalent to all trunk work. |
| `tuck_sit` | PARAMETERIZE / REGRESSION | Entry-level leverage setting for L-sit. |
| `l_sit` | SPECIAL | Advanced isometric skill; require prerequisites. |
| `hollow_body_hold` | KEEP | Distinct anti-extension body position. |
| `copenhagen_plank` | SPECIAL | Advanced adductor/trunk isometric; require progression and setup review. |
| `superman` | REVIEW / OPTIONAL | Keep out of default selection until purpose, coaching and benefit are reviewed against alternatives. |

### 4.11 Accessories — 7 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `lateral_raise` | KEEP / OPTIONAL | Accessory shoulder hypertrophy. |
| `biceps_curl` | KEEP / OPTIONAL | Accessory elbow flexion. |
| `triceps_pressdown` | KEEP / OPTIONAL | Accessory elbow extension; cable required. |
| `calf_raise_full_rom` | KEEP / OPTIONAL | Calf strength through controlled ROM. |
| `tibialis_raise` | KEEP / OPTIONAL | Anterior lower-leg accessory. |
| `reverse_nordic_curl` | SPECIAL / OPTIONAL | Advanced knee-extensor loading; prerequisite and tolerance controls. |
| `sissy_squat` | SPECIAL / OPTIONAL | Advanced knee-dominant accessory; explicit tolerance and support rules. |

### 4.12 Power, jumps and hinge power — 4 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `box_jump` | KEEP / SPECIAL | Power and landing skill; box height is a parameter but landing demand must remain appropriate. |
| `squat_jump` | KEEP / SPECIAL | Vertical jump from squat; not equivalent to box jump. |
| `standing_broad_jump` | KEEP / SPECIAL | Horizontal power vector; distinct from vertical jump. |
| `kettlebell_swing` | KEEP / SPECIAL | Ballistic hip hinge; requires technique prerequisites and exact demonstration. |

### 4.13 Knee flexion — 2 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `slider_leg_curl` | KEEP | Sliding knee-flexion loading with adjustable lever/ROM. |
| `nordic_hamstring_curl` | SPECIAL | High eccentric demand; use assistance and ROM as parameters, require prerequisites. |

### 4.14 Locomotion — 4 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `running_easy` | KEEP | Aerobic locomotion modality. |
| `brisk_walking` | KEEP | Low-impact aerobic modality; pace/grade/duration are prescription parameters. |
| `cycling` | KEEP | Distinct low-impact aerobic modality. |
| `bear_crawl` | SPECIAL | Whole-body locomotion/coordination; not a default Z2 substitute. |

### 4.15 Conditioning — 13 records

| Existing ID | Proposal | Rationale |
|---|---|---|
| `jump_rope` | KEEP | Conditioning modality/skill. |
| `burpee` | KEEP / SPECIAL | Composite movement; use controlled regressions and profile-specific eligibility. |
| `sled_push` | KEEP | Distinct resisted locomotion. |
| `rower_intervals` | DOSE TEMPLATE / modality | The rower is the modality; intervals belong in the prescription, not in a separate exercise identity. |
| `mountain_climber` | KEEP / SPECIAL | Dynamic trunk/conditioning movement. |
| `ski_erg_intervals` | DOSE TEMPLATE / modality | SkiErg is the modality; interval format is prescription data. |
| `air_bike_intervals` | DOSE TEMPLATE / modality | Air bike is the modality; interval format is prescription data. |
| `shuttle_run` | KEEP / SPECIAL | Change-of-direction running; requires space and appropriate readiness. |
| `step_up_intervals` | DOSE TEMPLATE | Reuse `step_up`; interval structure is prescription data. |
| `box_jump_intervals` | DOSE TEMPLATE | Reuse `box_jump`; interval structure is prescription data. |
| `sled_backward_drag` | KEEP | Distinct backward resisted locomotion; not interchangeable with sled push. |
| `barbell_thruster` | KEEP / SPECIAL | Distinct squat-to-press compound power exercise; advanced and requires barbell skill. |
| `jumping_jacks` | KEEP / REGRESSION OPTION | Low-complexity conditioning movement; step-out option can be parameterized if mechanically equivalent. |

### 4.16 Mobility — 18 records

Mobility work is not to be collapsed into strength-exercise variants merely to reduce record count. Preserve targeted movement identity; use dose and ROM parameters.

| Existing ID | Proposal |
|---|---|
| `deep_squat_hold` | KEEP / mobility position |
| `ankle_knee_to_wall` | KEEP |
| `hip_90_90_switch` | KEEP |
| `shinbox_getup` | KEEP |
| `thoracic_rotation_quadruped` | KEEP |
| `shoulder_car` | KEEP |
| `shoulder_pass_through_stick` | KEEP |
| `wall_slide` | KEEP |
| `dead_hang` | SPECIAL / prerequisite and shoulder tolerance |
| `hip_90_90_ir_isometric` | KEEP |
| `crab_reach` | KEEP |
| `elevated_pigeon_hinge` | KEEP |
| `straight_leg_hip_hinge` | KEEP / skill-mobility |
| `wall_butterfly` | KEEP |
| `couch_stretch` | KEEP |
| `supine_hamstring_stretch` | KEEP |
| `doorway_pec_stretch` | KEEP |
| `calf_wall_stretch` | KEEP |

### 4.17 Balance and coordination — 3 records

| Existing ID | Proposal |
|---|---|
| `single_leg_balance_reach` | KEEP; support/reach distance can be parameterized. |
| `lateral_shuffle` | KEEP / SPECIAL; speed and distance are dose parameters. |
| `controlled_lateral_step` | KEEP; distinct low-speed control task, not a synonym for lateral shuffle. |

---

## 5. Proposed active-selection tiers

Do not equate “kept in the catalogue” with “available to every programme”.

- **Tier 1 — foundational:** core squat, hinge, lunge, horizontal push/pull and vertical push/pull options; basic hip extension; basic trunk-control and mobility.
- **Tier 2 — goal-specific accessory:** carries, calf/tibialis, arms/shoulders, knee-flexion work, selected mobility and stability.
- **Tier 3 — conditional / advanced:** pistol squat, ATG split squat, dips, overhead carry, L-sit, Copenhagen plank, Nordic curl, sissy squat, jumps, kettlebell swing, thruster, shuttle run and other high-skill/high-impact movements.
- **Tier 4 — learning / assessment only:** bodyweight hinge drill, reaching squat, selected supported variants and movement-screening tasks. These must not be inserted as ordinary work sets unless the programme goal calls for them.

A programme must select from tiers using goal, profile, equipment, movement competency, session duration, symptoms/feedback and previous-session response.

## 6. Canonical schema requirements

The v2 schema should separate the following fields. This is a conceptual contract, not an instruction to implement immediately.

### Exercise identity
- `id` — immutable canonical ID.
- `family_id` — canonical movement family.
- `variant_of` — optional canonical parent.
- `legacy_ids` — old IDs retained as aliases during migration.
- `display_name_en`, `display_name_sl` — locale-specific names with independent review status.
- `selection_tier` — foundational / accessory / conditional / learning.

### Movement and selection
- `movement_pattern`, `movement_family`, `training_role`, `training_purposes`.
- `primary_muscles`, `secondary_muscles`.
- `unilateral`, `joint_type`, `skill_prerequisites`.
- `equipment_required`, `equipment_optional`, `setup_safety`.

### Parameter definitions
For each allowed parameter:
- parameter key and type;
- permitted values or minimum/maximum;
- default;
- progression direction;
- regression direction;
- safety constraints;
- dependencies (e.g. equipment, readiness, technique);
- user-facing instruction.

### Coaching and safety
- English canonical instructions, execution steps, tempo, ROM, control points, common errors and warnings.
- Slovenian reviewed translation, not auto-approved translation.
- ROM guidance with start position, target range, control criteria and adjustment.
- Explicit stop/modify criteria where appropriate.

### Progression graph
- `regression_ids` and `progression_ids` as validated IDs, not free text.
- `parameter_regressions` and `parameter_progressions` for within-exercise changes.
- Preconditions, readiness evidence and disallowed transitions.
- Graph validation: target exists, compatible family/pattern, equipment available, skill prerequisite met, no unsafe loop or automatic removal of an accommodation.

### Demonstration
- `demonstration_ref` to an approved registry entry.
- `demonstration_scope`: exact_variant / canonical_exercise / family_reference.
- `demo_status`: approved / pending / missing / playback_verified.
- Locale, owner approval and embed permission.
- Never infer exact demonstration coverage from a generic video title.

## 7. Non-negotiable constraints

1. Preserve all existing IDs until references and stored data have been migrated and verified.
2. Do not change the six movement-learning modules or their prescribed demonstrations as a side effect of catalogue consolidation.
3. The overhead-press learning test remains a light-load press, not an unloaded arm raise.
4. Do not weaken existing exercise selection, technique or safety gates to make tests pass.
5. Do not automatically progress a user from support, heel elevation, reduced ROM or assistance without evidence and confirmation where the accommodation may be intentional.
6. Do not substitute an exercise with a different movement pattern simply because it is available without equipment.
7. Do not use tempo as a substitute for load progression unless a separate, reviewed training rule explicitly allows it.
8. Keep conditioning interval dose separate from exercise identity.
9. Keep camera movement-assessment tasks separate from the training exercise catalogue where their purpose and execution differ.
10. No production writes, database migrations, destructive catalogue changes or deployment in this audit phase.

## 8. Required validation before implementation

- [ ] Review all 128 disposition proposals with exercise-level technical judgement.
- [ ] Resolve the overlap candidates identified above by comparing full coaching instructions, setup, loading mechanics, warnings and equipment.
- [ ] Confirm the canonical family and variant relationships.
- [ ] Map every legacy ID to exactly one canonical ID or explicitly mark it as a retired-but-resolvable record.
- [ ] Validate regression and progression directions with explicit preconditions.
- [x] Complete internal editorial review of English ROM guidance for all 128 catalogue records; all 128 have a specific ROM review status. Owner/coach sign-off remains a separate release approval.
- [ ] Reconcile Slovenian review status; all current Slovenian records are still `needs_review`.
- [x] Reconcile ROM audit documentation against the 64 structured entries in the current JSON.
- [ ] Reconcile backend and frontend demonstration registries; verify exact demo playback separately in Preview.
- [ ] Confirm all six learning modules and their video references remain unchanged.
- [ ] Run generator tests for no-equipment, kettlebell, beginner and regular recreational profiles.
- [ ] Test at least two consecutive sessions per profile to verify progression and recovery logic.
- [ ] Only after approval, create an implementation branch and migrate the catalogue with compatibility tests.

## 9. Recommended next action

The next review should focus on the **overlap and merge candidates**, not on adding more exercises. In particular:

1. squat: `two_dumbbell_squat` vs `dumbbell_squat_front_rack`; `loaded_deep_squat` vs loaded squat parameters;
2. lunge: `supported_split_squat` as support parameter;
3. hinge: `dumbbell_deadlift` and `supported_single_leg_rdl` as implement/support parameters;
4. push-up: incline and decline as incline/lever parameters;
5. overhead press: generic, barbell, plate and band implementations;
6. row: TRX, rings and table row as body-angle/support settings;
7. trunk: banded dead bug and tuck-sit/L-sit relationships;
8. conditioning: interval-only records as prescription templates.


## 10. Detailed resolution of the eight overlap groups

**Evidence base:** each decision below was checked against the full exercise objects in the source snapshot, including English execution cues, common errors, warnings, equipment, level, loading mode, ROM guidance and progression links. Source blob: `f659b48c2c4b743206bf8cac0c6d7b67f5972e51`. These are architecture decisions for review, not code changes.

### 10.1 Squat — two dumbbell records and loaded deep squat

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `dumbbell_squat_front_rack` | **Canonical dumbbell squat; parameterized load position** | Its instructions specify a secure front-rack position, elbow control and shoulder/wrist tolerance. Keep front-rack as the default named execution. |
| `two_dumbbell_squat` | **Compatibility alias / legacy record; do not keep as a second exercise** | Its English name says “Dumbbell front squat”, but its cues allow dumbbells either at shoulders or by sides, while its ROM text also mixes both positions. This is an internally ambiguous duplicate. Map front-rack use to the canonical record; expose “at sides” only as a distinct `load_position` option after its coaching and demo are explicitly validated. Preserve the old ID until references are migrated. |
| `loaded_deep_squat` | **SPECIAL — loaded squat-depth / counterbalance drill** | Its purpose and cues explicitly use a light load as counterbalance or resistance and emphasize the greatest individually controlled depth. Do not collapse it into a generic ROM slider on every loaded squat; keep it out of ordinary strength selection unless the goal calls for this specific drill. |

**Decision:** one ordinary dumbbell squat identity, with load position as a controlled parameter; retain loaded deep squat as a special drill. No ID deletion in this phase.

### 10.2 Split squat support

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `supported_split_squat` | **PARAMETERIZE under `split_squat`** | The same split stance, both legs actively contributing and same knee-dominant pattern are retained. The support is explicitly for balance, not pulling up. Add a `support_level` parameter (none / light hand contact / greater balance assistance) and preserve the stable-support warning and stop-if-symptomatic rule. |

**Decision:** not a separate movement identity. Its progression to unsupported split squat is a reduction in assistance, not an automatic level-up. The current record's progression link to `reverse_lunge` should not be treated as an automatic next step; reverse lunge changes the movement task.

### 10.3 Hinge — dumbbell deadlift and supported single-leg RDL

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `dumbbell_deadlift` | **VARIANT of deadlift; retain as distinct setup variant** | Dumbbells start outside the feet, require secure independent grip and may be awkward to pick up; the record warns that grip can limit loading and says it is not the default strength/muscle-building choice. This is more than changing the implement label. Start height and grip constraints must be explicit. Do not silently substitute it for RDL. |
| `supported_single_leg_rdl` | **PARAMETERIZE under `single_leg_rdl`** | It is the same unilateral hip hinge with the same pelvic-control criteria; the support is explicitly for balance, not pulling. Add support as an assistance parameter and preserve its regression path. |
| `single_leg_rdl` | **Canonical unilateral RDL** | Keep the unilateral balance and pelvic-control demands. Add optional light fingertip support rather than requiring a separate supported exercise record. |

**Decision:** dumbbell deadlift remains a named setup variant; supported single-leg RDL becomes a support setting of single-leg RDL. Do not link conventional deadlift and RDL as interchangeable merely because both are hinges.

### 10.4 Push-up — incline and decline

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `push_up` | **Canonical push-up** | Its coaching already says to adjust support height. |
| `push_up_incline` | **PARAMETERIZE** | Hands elevated on a stable support; height reduces difficulty. Add `hand_support_height` with safe stable-surface requirements. |
| `push_up_decline` | **PARAMETERIZE as a separate axis** | Feet elevated; higher foot support increases difficulty and changes shoulder demand. Add `foot_support_height`, with conservative bounds and an advanced-readiness gate. Do not confuse it with hand elevation. |

**Decision:** one push-up family and identity with two distinct setup parameters: hand elevation (regression) and foot elevation (advanced progression). Keep exact demo references for each setup if the canonical video does not show it accurately.

### 10.5 Overhead press — implement variants

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `overhead_press` | **Canonical vertical press family entry; split implementation options explicitly** | Current record groups barbell, dumbbell and kettlebell but includes a kettlebell-specific cue. The generic label is not sufficient as a complete coaching definition for all three implements. |
| `barbell_overhead_press` | **Keep as a named variant** | Requires barbell rack/start-position and safe return-to-rack instructions; bar path and balance over mid-foot are specific. |
| `plate_overhead_press` | **Keep as a light-load implement variant for now** | Two-handed plate grip and plate-control warning are materially specific. It can later be merged only if the canonical overhead-press definition supports this grip and has an exact demonstration. |
| `band_overhead_press` | **Keep as a distinct resistance variant** | Band anchor/condition, resistance profile and recoil risk are unique. Preserve its safety warning and explicit band setup. |

**Decision:** group all under one vertical-press family, but do not flatten them into one generic implementation yet. The canonical schema must include implement-specific setup, loading, safety and demonstration. Dumbbell and kettlebell execution still need separate verification because the current generic entry combines them. **The six-module overhead-press learning test remains a very-light-load press; never replace it with an unloaded arm raise.**

### 10.6 Horizontal row — suspension, rings and table

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `trx_row` | **Canonical suspension row** | Body angle is explicitly the difficulty control; requires purpose-built, secure straps and anchor. |
| `ring_row` | **PARAMETERIZE as a suspension-handle variant, pending demo check** | Same body-line row action and body-angle difficulty, but ring height, independent handles and anchor setup are distinct. Keep handle type and exact demonstration as variant metadata; do not claim the same demo is exact unless verified. |
| `inverted_row_table` | **SPECIAL — do not merge into generic suspension row** | The table is a household structure with a unique tipping/structural failure risk. The warning says not to perform if stability cannot be confirmed. Keep outside automatic no-equipment selection unless the user can verify a suitable structure; safer alternatives should be preferred. |

**Decision:** TRX and rings may share the suspension-row family with an explicit handle/setup parameter; table row remains a separate special setup with strict structural safety exclusion.

### 10.7 Trunk — banded dead bug and tuck-sit / L-sit

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `dead_bug` | **Canonical dead bug** | Supine trunk-control task; ROM is limited by pelvic/lumbar control. |
| `dead_bug_band` | **PARAMETERIZE** | Same movement and control criteria, with added band anchor and resistance. Make anchor location/direction and resistance explicit; preserve secure-anchor warning. |
| `tuck_sit` | **Keep as a distinct prerequisite exercise** | It is a support-based compression hold with active shoulder depression, wrist/shoulder tolerance and different body position. |
| `l_sit` | **SPECIAL advanced skill** | Straight-knee support hold with high shoulder and active hip-compression demands. Tuck sit is its regression/progression prerequisite, not simply a numeric ROM or tempo setting. |

**Decision:** merge banded dead bug as a resistance parameter. Keep tuck-sit and L-sit as separate linked skill levels; require prerequisite readiness and short, high-quality holds. Do not auto-progress on hold duration alone.

### 10.8 Conditioning — interval records

| Existing ID | Refined decision | Evidence and implementation rule |
|---|---|---|
| `rower_intervals` | **Legacy dose-template ID → rowing modality + interval prescription** | Keep rowing as a distinct modality with its own technique instructions. Store work/rest, duration, intensity and progression in prescription data. |
| `ski_erg_intervals` | **Legacy dose-template ID → SkiErg modality + interval prescription** | Keep distinct from rowing and air bike; movement mechanics and technique cues differ. |
| `air_bike_intervals` | **Legacy dose-template ID → air-bike modality + interval prescription** | Keep distinct modality; store interval dose separately. |
| `step_up_intervals` | **Legacy dose-template ID → `step_up` + interval prescription** | The movement itself is the existing step-up. Step height, leading-leg alternation and stable non-slip surface remain exercise/setup controls; intervals are dose only. |
| `box_jump_intervals` | **Legacy dose-template ID → `box_jump` + restricted interval prescription** | Do not create a second exercise identity. Preserve its advanced/high-impact gate, low box, quiet landing, step-down rule, adequate rest and stop-on-quality-loss rule as prescription constraints. It must not be used as default aerobic/Z2 work. |

**Decision:** interval format is never an exercise identity. Rowing, SkiErg and air bike remain three distinct conditioning modalities; only their interval structure is separated from the modality. Step-up and box-jump intervals reuse their underlying movement IDs with explicit dose templates. Preserve all old IDs as aliases until references and stored plans are migrated.

---

## 11. Consolidated result and remaining gates

The eight overlap groups now have a concrete proposed resolution:

- **Merge/parameterize:** supported split squat, push-up incline/decline, supported single-leg RDL, banded dead bug, ring row (with handle metadata), step-up intervals and box-jump intervals.
- **Retain as named variants:** dumbbell deadlift, barbell overhead press, plate overhead press, band overhead press; table row remains special.
- **Compatibility alias / duplicate cleanup candidate:** `two_dumbbell_squat` maps to the dumbbell front-rack squat, with its “by sides” instruction unresolved until separately coached and demonstrated.
- **Keep special:** loaded deep squat, tuck sit, L-sit, inverted table row.
- **Dose templates, not exercise identities:** all interval formats.

Before implementation, three source-data defects must be addressed in a separate approved change:
1. `two_dumbbell_squat` has conflicting load-position cues and must be clarified.
2. `overhead_press` combines several implements but its cue set is not complete for all of them; implement-specific instructions and demos must be explicit.
3. Several free-text progressions conflict with the refined model (notably supported split squat → reverse lunge); executable progression edges must be re-authored and validated rather than copied as-is.

No exercise ID, learning module, demonstration, generator rule, database record or deployment was changed by this audit. The catalogue remains a decision draft pending owner review, exact demo mapping, Slovenian translation review and compatibility analysis.



## 12. Owner-approved catalogue decisions — 2026-12-17

The owner reviewed the curated catalogue and explicitly approved the recommendations in the preceding review. This section supersedes any conflicting earlier proposal in this document. It records the approved target direction; it does not authorize immediate deletion of legacy IDs or changes to application code.

### 12.1 Approved exercise selection and naming

The owner-approved active selection is the curated list supplied on 2026-12-17, with these explicit clarifications:

- `two_dumbbell_squat`: **two dumbbells held at the shoulders**. This is a distinct two-dumbbell front-loaded squat.
- `dumbbell_squat_front_rack`: **one dumbbell or one kettlebell in a front-rack position**. This is a distinct unilateral/asymmetrically loaded squat. Do not merge it with the two-dumbbell squat.
- `loaded_deep_squat`: retain as a special loaded full-range squat drill; **heels must be supported/elevated** in its prescribed setup.
- `rear_foot_elevated_split_squat`: user-facing canonical name **Bulgarian split squat**. Preserve the existing ID.
- `dumbbell_deadlift`: user-facing name may state **dumbbell/kettlebell deadlift** only after the actual implement setup and coaching have been verified. Preserve the existing ID; do not create an ID containing a slash.
- `glute_bridge`: one exercise with an explicit execution parameter for bilateral or single-leg mode, subject to readiness and coaching.
- `bodyweight_hip_hinge`, `supported_single_leg_rdl`, and `single_leg_rdl`: move out of the ordinary loaded hinge/strength selection list and classify under learning, balance or stability roles as appropriate. They must not be used as automatic substitutes for loaded hinge work.
- The owner-approved list intentionally omits several records from the current 128-record source catalogue. These are not to be silently reintroduced into the active selection. Preserve their legacy records and IDs until a separate reference/dependency audit approves archival or deactivation.

### 12.2 Approved canonical family and variant rules

- A movement family groups related exercises; it is not itself an executable exercise and must not appear as a selectable duplicate beside its variants.
- A canonical exercise may have named variants when setup, loading mechanics, skill demand, coaching or safety materially differ.
- Parameterize only genuine within-exercise adjustments: support, assistance, hand/foot elevation, bilateral/unilateral bridge mode, load position where validated, and dose.
- TRX row and ring row may share a suspension-row family, but retain distinct setup metadata and exact demonstration mapping.
- Overhead press is the vertical-press family; barbell, band and plate implementations remain distinct named variants. Dumbbell and kettlebell implementations require explicit verification before being presented as supported options.
- Conditioning interval formats are prescription templates, not separate movement identities. Rowing, SkiErg and Air Bike remain distinct modalities.
- Keep existing IDs stable. No rename, delete, merge or alias migration until all code references, saved plans, tests, analytics and video mappings have been audited.

### 12.3 Critical programming rule — loaded strength work must remain loaded strength work

**This is a non-negotiable generator requirement.** When the user selects a strength or muscle-mass programme and a loaded working set is prescribed, ATENA must select an exercise that genuinely trains the intended strength pattern under an appropriate, progressive resistance. It must not fill a loaded strength slot with a balance, coordination, mobility or unloaded motor-learning drill.

Examples of prohibited substitutions:
- Do not replace a loaded hinge/deadlift working exercise with `bodyweight_hip_hinge`.
- Do not replace a loaded bilateral hinge with `single_leg_rdl` or `supported_single_leg_rdl` merely because those exercises are available or appear to be a progression.
- Do not replace a loaded squat, press or row with an unloaded movement-screening or balance exercise simply to complete the programme template.
- Do not treat a harder balance demand, longer tempo or more complex coordination task as equivalent to an increase in external resistance.

Required selection logic:
1. Identify the programme goal and the slot's intended movement pattern and training role (main strength/hypertrophy, accessory, skill/learning, stability/balance, mobility or conditioning).
2. For a main strength/hypertrophy slot, require a valid resistance-bearing exercise with an explicit loading mode and a dose that can be progressed (e.g. external weight, band resistance, machine/cable resistance, or a suitably scalable bodyweight resistance exercise when it genuinely meets the slot's intent).
3. Confirm that the user's available equipment supports the selected loading mode. The generator must not invent equipment or assume an anchor, rack, bench or safe household structure.
4. Prescribe an explicit starting load or resistance target where the exercise supports it, together with sets, reps, tempo/ROM as applicable, rest and a progression rule. “Use a comfortable load” alone is not a sufficient prescription.
5. Keep learning and stability drills in their own designated roles. They may precede, accompany or temporarily replace a loaded exercise only when a movement competency or safety gate requires it; explain the reason and do not represent the drill as equivalent strength work.
6. If no suitable loaded option exists for the selected equipment/profile, state the limitation and select the closest genuinely loadable alternative only if it preserves the intended pattern and goal. Otherwise ask for equipment or disclose that the requested loaded work cannot be prescribed safely. Never silently substitute a balance drill.
7. Validate that consecutive sessions progress through load, repetitions, sets, ROM or another goal-appropriate resistance variable while preserving technique and recovery. Do not use exercise complexity as a proxy for load progression.

Every exercise eligible for a main strength/hypertrophy slot must therefore expose validated metadata for:
- `training_role` and permitted programme goals;
- `loading_mode` (external load, band/cable resistance, scalable bodyweight resistance, or unloaded skill only);
- required/optional equipment and setup constraints;
- load prescription capability and increment guidance;
- rep/set/rest prescription bounds;
- prerequisites, stop criteria and progression variables.

**Hard exclusion:** exercises marked `unloaded_skill_only`, `balance_stability_only`, `mobility_only` or `coordination_only` cannot be selected to satisfy a main loaded strength/hypertrophy slot. A single-leg hinge may be selected for unilateral stability or accessory work when appropriate, but not as a substitute for the programme's loaded deadlift/hinge work.

### 12.4 Implementation and verification gates

Before code changes:
- [ ] Convert the owner-approved list into a complete ID-by-ID disposition map covering all 128 source records: active distinct exercise, parameterized variant, learning/stability-only, conditional/special, or inactive legacy record.
- [ ] Reconcile the list's explicit omissions against stored references; do not delete legacy records.
- [ ] Correct the squat mapping: two dumbbells at shoulders versus one dumbbell/kettlebell front rack.
- [ ] Verify Bulgarian split squat naming without changing its ID.
- [ ] Verify dumbbell/kettlebell deadlift equipment setup and preserve `dumbbell_deadlift`.
- [ ] Encode the loaded-strength selection gate and hard exclusions above.
- [ ] Verify all main strength/hypertrophy exercises have valid loading modes, equipment requirements and prescription fields.
- [ ] Verify generator output for no-equipment, kettlebell/dumbbell and fully equipped profiles; distinguish genuinely loadable bodyweight options from unloaded skill drills.
- [ ] Add regression tests proving that bodyweight hinge and single-leg balance/stability drills cannot fill a main loaded hinge slot.
- [ ] Review actual generated Strength & Muscle Mass programmes and at least two consecutive sessions per profile before implementation is considered complete.
- [ ] Preserve the six learning modules, including the very-light-load overhead-press test; do not replace it with an unloaded arm raise.

**Approval status:** owner-approved architecture and selection principles. **Implementation status:** not started by this document update. No application code, catalogue JSON, database, generator, deployment or production resource was changed.


## 13. Implementation phase 1 — 2026-12-17

Implementation work began on the isolated branch `feat/loaded-strength-selection-v2-20261217`; no production branch or deployment was changed.

Completed in this phase:
- Added `catalogue_status` to all 128 records: 118 owner-approved active records, 5 hidden internal-support variants and 5 legacy-inactive records.
- Default `get_exercises()` exposes only the 118 owner-approved active records. Generator internals can request the five hidden support variants as fallbacks when no active option fits equipment and experience; the five legacy-inactive records remain excluded. Historical lookup through `get_exercise()` and full audit through `load_catalogue()` still retain every original ID.
- Removed active progression/alternative references to the ten retired IDs.
- The strength/hypertrophy and fat-loss main hinge slot now accepts only bilateral, externally loaded `romanian_deadlift`, `deadlift` or `dumbbell_deadlift`; it cannot be filled by bodyweight hinge learning, supported/single-leg RDL, bridge or leg-curl substitutions.
- If the selected equipment cannot support a loaded bilateral hinge, the work slot is omitted and the limitation is reported. Other genuine work patterns may be added separately; they are never relabelled as a hinge substitute.
- `supported_single_leg_rdl` and `single_leg_rdl` now have a stability role; `bodyweight_hip_hinge` remains skill-only. Hidden internal support variants are available only as compatible fallbacks, not in the default picker.
- Clarified the two-dumbbell front squat versus one-dumbbell/kettlebell front-rack squat.
- Renamed the rear-foot-elevated split squat to Bulgarian split squat without changing its ID.
- Added mandatory stable heel-support setup metadata and a generator gate for `loaded_deep_squat`.
- Updated regression tests for the owner-approved active list and the loaded-hinge rule.

Still pending:
- Complete the canonical family/variant execution model for overhead press, suspension rows and conditioning dose templates.
- Implement and test the bilateral/single-leg execution parameter for glute bridge in the generator/UI.
- Verify all active exercise demonstration references and actual playback in Preview.
- Run the full offline suite and fix any failures without weakening the approved training methodology.
- Test actual generated programmes for no-equipment, dumbbell/kettlebell and full-gym profiles, including two consecutive sessions.
- No merge, production database write or deployment is authorized by this phase.

**Current implementation status:** phase 1 code and catalogue changes are on the isolated feature branch; CI is running. This section supersedes the earlier statement that implementation had not yet started.
