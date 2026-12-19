# ATENA exercise system — Phase 4

## Purpose

The catalogue is the source of truth for exercise selection. The generator must select an exercise because its movement pattern, training role, loading potential, available equipment and intended stimulus match the user's goal—not merely because the exercise name contains a familiar movement.

The catalogue currently contains 128 curated entries. It is a controlled pilot library, not an exhaustive encyclopaedia. New exercises should be added only with a defined purpose, equipment contract, coaching cues, common errors, regression, progression and safety notes.

For automatic variation changes, `progression_ids` is the canonical machine-readable path. Legacy `progressions` labels are guidance-only; resolve catalogue IDs to localized exercise names and never expose raw snake_case IDs in user-facing text.

**Owner-confirmed prescription rules (2026-12-19):** For general Strength + Muscle Mass, use approximately 8–15 repetitions as the normal working range. For beginners in Strength, Hypertrophy and combined Strength + Muscle Mass, retain the conservative baseline of 8–12 reps, approximately 3 RIR, 3 working sets for bilateral main exercises and 2 sets for unilateral exercises. For specific Strength, intermediate/advanced users use a focused pathway for suitable, ready, externally loaded main lifts; 5 × 5 is the representative protocol. When a reliable 1RM/training max exists, use approximately 80% or above. Without one, select a load that permits all five reps with about 2 RIR; ATENA must not invent a percentage or kilograms. Rest remains within the FZS 3–5 minute strength guidance: the current generator uses 4 minutes for squat/hinge and 3 minutes for pressing, with 3-minute primary-lift rests in 45-minute sessions. For Hypertrophy, approximately 6–30 reps can be effective; the key is sufficiently hard working sets close to muscular failure while preserving technical quality and recovery. Do not equate general Strength + Muscle Mass with maximal-strength specialization.


## Exercise naming policy

The catalogue `name` field is the canonical user-facing exercise name. Use an established Slovenian name only when it is genuinely used and unambiguous in coaching practice. If no established Slovenian name exists, retain the canonical English exercise name from `name_en`; do not create literal translations or improvised Slovenian labels. Keep the same canonical name in the programme, exercise instructions, alternatives and interface. In particular, the catalogue label is **Cossack squat**, not a translated label.

## Movement architecture

The structured semantic fields `movement_pattern`, `training_purposes`, `stability_role` and `stability_focus` are defined in [EXERCISE_TAXONOMY_V1.md](EXERCISE_TAXONOMY_V1.md). Keep foundational pattern, training purpose and stability contribution separate. The legacy `pattern` remains the detailed filter key.

| Pattern / family | Purpose and examples |
|---|---|
| Squat | Reaching squat, air squat, goblet squat, back squat, front squat, dumbbell squat, single-leg box squat |
| Lunge | Split squat, forward/reverse lunge, walking lunge, Bulgarian split squat, ATG split squat, lateral lunge, step-up |
| Hinge | Deadlift, Romanian deadlift, dumbbell deadlift, single-leg RDL; the learning task uses a dowel or broomstick to maintain three contact points and a neutral spine. No wall-supported forward-bend task. |
| Hip extension | Glute bridge, long-lever bridge, elevated heel hip lift, hip thrust |
| Knee flexion | Sliding leg curl, Nordic curl |
| Horizontal push | Stable elevated-support push-up (table, sturdy chair, sofa or fixed gym support) → floor push-up → decline push-up; no wall or knee push-up as a C1 regression. Also dumbbell press, parallel-bar dips and band-assisted dips where appropriate. |
| Vertical push | Pike push-up, dumbbell/barbell overhead press, band press |
| Horizontal pull | Main loaded work: bilateral bent-over row with a barbell, a pair of dumbbells or two kettlebells; approved suspension/ring rows and a resistance-band row where the anchor is safe. One-arm dumbbell/kettlebell rows remain internal-support options and must not fill the main loaded horizontal-pull slot. In particular, a one-arm kettlebell row does not require its own ATENA demo. The table-row record is legacy-inactive and is not selected by the default generator. |
| Vertical pull | Pull-up, chin-up, band-assisted and foot-assisted variants |
| Carry / trunk | Farmer carry, suitcase carry, front-rack carry, overhead carry, Pallof press, dead bug, Copenhagen plank |
| Locomotion / conditioning | Walk, run, cycle, row, SkiErg, air bike, jump rope, burpee, shuttle run, sled push and backward sled drag, step-up intervals, box-jump intervals, bear crawl |
| Mobility / loaded range / stretching | 90/90 transitions and hip IR isometrics, shinbox get-up, Cossack squat, ankle rocks, dead hang, crab reach, elevated pigeon hinge, straight-leg hip hinge, shoulder CARs, wall slides, wall butterfly, stick pass-through, couch and hamstring stretches, deep squat hold, loaded full-range squat |

The main movement patterns remain squat, lunge, hinge, push, pull, carry and locomotion. Mobility, conditioning, power and stability describe training roles or qualities and complement—not replace—the movement-pattern map. Joint targets (ankle, hip, shoulder, thoracic spine) and physiological targets (cardiorespiratory system) are stored separately from anatomical muscle groups.

## Goals are not interchangeable

- **General Strength + Muscle Mass:** for non-advanced users, develop general force production and muscle mass with approximately 8–15 reps as the normal working range; beginners use 8–12 reps and a conservative reserve. Do not default this pathway to maximal-strength loading.
- **Specific Strength:** for intermediate/advanced users with a ready movement pattern and a suitable external load, use focused 5 × 5 main-lift work with approximately 2 RIR. Use about 80% 1RM or above only when a reliable training-max basis exists; otherwise prescribe effort by RIR and never invent kilograms. Rest 3–5 minutes. Beginners remain on the 8–12 rep learning baseline.
- **Hypertrophy:** accumulate sufficient hard, repeatable work for the target musculature. Approximately 6–30 reps can be effective; proximity to muscular failure with technical quality and adequate recovery is more important than a narrow rep target. Compound movements are prioritised. Single-joint accessories are opt-in for advanced trainees and longer sessions. A low-load skill drill must not be used as the main stimulus when a more scalable option exists.
- **Endurance:** a distinct goal with aerobic locomotion and interval/mixed-modal conditioning. Aerobic work is primarily prescribed by duration and talk-test effort; intervals by work/rest, exercise type and repeatability. Box-jump intervals are an advanced optional modality, not the default conditioning choice. Muscular endurance can be supported by carries, lunges and circuits. “Kondicija” is a broad everyday term, not a precise physiological category. Endurance is a specific training quality; distinguish cardiorespiratory, local muscular and repeated high-intensity effort.
- **Mobility:** combines active range exploration, controlled articular movement, transitions, end-range strength, loaded exercises through the individual's available range and selected static stretches. Static stretches complement—but do not replace—active mobility and strength through range. It is not synonymous with passive stretching.
- **Power:** prioritises intent and movement quality. Stop sets when speed or landing quality materially deteriorates.
- **Functional / general fitness:** combine foundational movement patterns and physical qualities according to the person's context. “Functional” is not a separate anatomical movement pattern.

## Loading potential

Each exercise has a `loading_potential` value:

- `low`: useful for skill, preparation, accessible movement or mobility; not normally a strong primary hypertrophy option for a trained person.
- `moderate`: scalable through range, leverage, unilateral work, tempo, external load or exercise difficulty.
- `high`: readily loadable or progressively demanding when appropriate equipment and technique are available.

This is a selection aid, not a universal ranking. The same push-up or split squat can be too easy for one person and challenging for another. The coach must consider training age, actual performance, target RIR, range, leverage and feedback.

For hypertrophy without weights, ATENA should prefer challenging, controlled variants. Preserve the hip-extension/knee-flexion posterior-chain substitute when the available time is short; do not drop it as optional accessory work. For the posterior chain it can use long-lever/elevated hip extension or sliding/Nordic knee flexion when appropriate. The unloaded hip hinge remains available to teach the pattern, but is not selected as the primary hypertrophy hinge.

## Equipment semantics

“Without equipment” means **without dedicated weights or gym apparatus**, not without ordinary household supports.

- Universal: bodyweight, floor and wall.
- Common household support: a stable chair, couch, step, table, towel or light stick/broom handle.
- Household load: a securely closed backpack or another safely gripped object. This is an explicit optional profile choice; it is not assumed in the normal no-weights setting.
- Dedicated equipment: dumbbells, kettlebells, barbells, racks, pull-up bars, resistance bands, suspension trainers/TRX, gymnastic rings, dip bars, sleds and cardio machines.

Household items are not assumed to be safe anchors. Table rows, elevated heel bridges, Bulgarian split squats and dips are allowed only when the support is stable, non-slip and suitable for the direction of force. Do not improvise a pull-up or Nordic anchor. If the safety of a support cannot be established, select another exercise.

## Progression

Progression is goal-specific and is not synonymous with adding weight.

- Strength / hypertrophy: meet the target rep range at the intended RIR and with consistent technique; then add a small load when available or use a harder variation, longer lever, unilateral version or greater controlled range.
- Endurance: gradually increase duration or total work, then intensity or density; change one main variable at a time.
- Mobility: improve active control, tolerable range and force production in that range. Repetition-based drills stay rep-prescribed; sustained positions are time-prescribed. Do not force end positions.
- Power: preserve speed, coordination and landing quality; do not chase fatigue.

Tempo is chosen by purpose: controlled lowering for resistance work, fast intent for power, rhythmic pacing for endurance and slow active control for mobility.

## Stability and carries

Carries are valuable loaded tasks for grip, trunk control, gait and postural endurance. They are programmed as purposeful work, not as a generic filler in every hypertrophy session. Anti-rotation and trunk-control exercises are included when the goal or observed movement-control feedback supports them. Pain or new discomfort blocks automatic adaptation and requires clarification rather than an automatic exercise substitution.

## Safety and limitations

- The system does not diagnose injuries or prescribe rehabilitation as a medical treatment.
- “Full range” means the individual's largest controlled, tolerable range—not a forced universal depth.
- Pain, instability, unsafe equipment or loss of control override the planned progression.
- A missing movement pattern or equipment option should be reported honestly; the generator must not invent a safe anchor or substitute an unrelated exercise.
- Exercise selection still needs professional review and live testing with representative profiles before production use.


## Push-up scaling

The horizontal-push ladder is explicit: stable elevated support (table, sturdy chair, sofa or fixed gym equipment) → floor push-up → decline push-up. Never use a wall push-up or knee push-up as a C1 regression. The selected support must be stable and non-slip. Progress by lowering the hand support gradually while preserving trunk position and range.

## Carries and stability

Loaded carries are included in strength, general-fitness and functional plans when time and equipment permit. They train grip, trunk control and gait under load. Carries complement—not replace—direct trunk-control exercises. Specific trunk-control drills remain feedback-led when a movement-control issue is identified.


## Additional movement options

The library includes optional mobility work inspired by Strength Side's published mobility programme: 90/90 transitions and internal-rotation isometrics, deep squat practice, couch stretch, dead hangs, elevated pigeon hinge, straight-leg hinge, crab reach and wall butterfly. These are examples to adapt—not a fixed routine to copy. The new power options include bodyweight squat jumps and standing broad jumps, so power does not depend on a plyometric box. Their published programme pairs strength and mobility sessions and uses holds, repetitions and isometrics in one plan.

ATG-inspired additions include Patrick step, ATG split squat, tibialis and full-range calf work, reverse Nordic curl, loaded squat through an individual's controlled range, and backward sled drag. These are coaching choices and optional progressions, not universal requirements or claims of injury prevention. Backward sled work and knee-over-toes loading must be introduced at a tolerable level and only where equipment, surface and movement control are appropriate.

## Evidence versus coaching philosophy

The 2026 ACSM position stand summarizes 137 systematic reviews involving more than 30,000 participants. It supports progressive resistance training for strength, hypertrophy, power and physical function; highlights heavy loads and complete range of motion for strength, higher weekly volume for hypertrophy, and fast concentric intent for power. It also notes that momentary failure, equipment type and complex periodisation did not consistently change outcomes in the reviewed evidence. Evidence on the optimal ROM for hypertrophy was insufficient to establish a single universal answer. ATENA therefore uses individualised, controlled ROM rather than forcing a universal depth.

WHO describes aerobic activity as rhythmic movement of large muscle groups over a sustained period and equates this with endurance activity; it distinguishes this from brief high-intensity anaerobic efforts and muscle-strengthening activity.

Reference reading:
- ACSM 2026 Position Stand: https://pubmed.ncbi.nlm.nih.gov/41843416/
- ACSM official summary: https://acsm.org/resistance-training-guidelines-update-2026/
- WHO glossary: https://www.ncbi.nlm.nih.gov/books/NBK566047/
- Strength Side mobility programme: https://strengthside.com/pages/free-program
- Strength Side 90/90 and hip mobility example: https://www.youtube.com/watch?v=RhbUw_hiR3U
- ATG Knee Ability series: https://app.atgonlinecoaching.com/articles/article-knee-ability-series-2-of-10
- ATG backward-walking and sled-work discussion: https://www.atgonlinecoaching.com/articles/does-walking-backward-on-a-treadmill-work-for-knee-ability

The ATG and Strength Side materials are used as sources of exercise ideas and coaching philosophy, not as independent clinical proof. Their claims about pain relief or injury prevention are not adopted as ATENA guarantees.


The website profile exposes power as a separate goal. Household carries are only selected when the user explicitly indicates access to a backpack or another safe load; ordinary household supports alone do not imply a load-bearing object.


## Mandatory coaching-quality rules (bodyweight and general population)

Exercise complexity is not a proxy for training quality. For a general-population beginner, an air squat, split squat, reverse lunge, push-up or appropriate mat-based exercise may be the correct primary exercise. A controlled 3 × 8 bodyweight squat (for example tempo 3–1–1–0) can be a sufficient stimulus when the individual reaches the intended effort reserve with consistent technique and a suitable range. Do not automatically progress it to a harder unilateral exercise.

For every selected exercise, the coach must internally resolve:
1. A safe regression from the catalogue.
2. The selected base variation.
3. One or more catalogue-supported progressions.
4. Observable criteria for regression or progression.
5. Equipment and setup dependencies.

Progress only after the person completes all prescribed sets at the top of the rep range, at the intended RIR and with repeatable technique and controlled range across at least two exposures, with good recovery and no concerning symptoms. Change one variable at a time. Regress when the person cannot meet the lower rep target, loses control or range, has insufficient reserve, reports pain/new symptoms, or cannot safely set up the exercise. Pain pauses automatic progression and requires clarification.

No-equipment means no dedicated gym equipment; it does not authorize unsafe furniture-based pulling. Do not prescribe table rows or improvised anchors unless a safe, suitable support is explicitly confirmed. If no safe horizontal pull is available, report that limitation honestly and ask whether a band or pull-up bar is available. Mat-based trunk/back exercises are legitimate complementary options when present in the verified catalogue, but do not claim they fully replace loaded pulling.

Do not repeat generic cues under every exercise. Use 2–4 exercise-specific cues and put shared instructions once. Use short sessions intelligently: 4–5 purposeful exercises may be enough; do not add filler to meet a quota. Two weekly full-body sessions may repeat foundational patterns while varying the exercise or emphasis where useful.


## Hinge substitutions: conventional deadlift and RDL

The conventional deadlift and Romanian deadlift (RDL) share the broad hip-hinge movement pattern and can both train hip extension and the posterior chain, but they are not biomechanically identical.

- A conventional deadlift starts from the floor and generally uses more knee flexion during the initial lift.
- An RDL starts from standing, uses a smaller knee bend and emphasizes controlled hip flexion with the load kept close to the legs.
- Their range of motion, loading profile and distribution of muscular demands differ.

An RDL can preserve a related hinge/posterior-chain training intent when a barbell is unavailable, but do not describe it as completely mimicking a conventional deadlift or assume that the same load, repetitions or stimulus transfer directly.


## C2 — prescription and progression alignment (owner-confirmed 19 Dec 2026)

The owner has resolved the previous methodology question. Apply the confirmed distinctions above: general Strength + Muscle Mass uses approximately 8–15 reps; beginner baseline is 8–12 reps, approximately 3 RIR, 3 main work sets and 2 unilateral sets; specific Strength uses higher relative loading (normally 80% 1RM or above when reliably known) and lower reps (for example 5 × 5); Hypertrophy accepts approximately 6–30 reps when work sets are sufficiently close to muscular failure with technical quality and recovery.

The previous blanket 6–10 prescription for regular squat/hinge work is superseded for the combined general Strength + Muscle Mass pathway. Generator, adaptive progression, tests and user-facing explanations must reflect the distinctions. The implementation and regression verification remain OPEN until CI and generated-program checks pass.


## Adaptive progression and RIR contract (owner-confirmed, 2026-12-19)

- The prescribed target RIR is carried from the generated programme into the set-by-set workout log and stateless adaptive-decision request.
- The adaptive engine evaluates actual reps, load per set, actual RIR, execution quality, tempo control, range control and recovery against the prescribed target RIR for that exercise.
- Progression requires two comparable, successful quality exposures. A target-RIR mismatch, incomplete set data, poor execution, lost tempo/range control or insufficient recovery prevents automatic progression.
- Specific Strength 5 × 5 uses a target of about 2 RIR; beginner main work uses about 3 RIR. Target RIR 0 is rejected; this pathway does not prescribe muscular failure.
- Load recommendations use the smallest available increment only when supported by equipment/load data. ATENA never fabricates a kilogram value.
- Exercise-variation changes are restricted to explicit progression_ids, structurally compatible targets, available equipment, experience level and readiness. No new progression link is inferred.
