# MuscleDeck muscle-focus dataset

`muscle-focus.json` gives every exercise in the HEIM library (`data/exercises.json` (a copy of HEIM's `data/exercises.json`), 302 entries) a movement pattern and a per-muscle share of the exercise's focus, keyed to 44 canonical functional muscle ids that will later map to individual 3D meshes.

Generated 2026-10-04 by `scripts/build_muscle_focus.py`; checked by `scripts/validate_muscle_focus.py`. HEIM itself is read only and was not modified.

## What the numbers mean

Percentages are **share of the exercise's focus**: an estimate of how the training stimulus is distributed across muscles for a typical, well-executed rep. They are integers that sum to exactly 100 per exercise. They are **not EMG amplitudes**, not force contributions, and not hypertrophy predictions. A 10% share for the adductors in a squat means "about a tenth of what this exercise is doing is happening in the adductors", nothing more precise than that.

Each muscle entry carries a role:

| Role | Meaning |
|---|---|
| `primary` | main mover(s); the muscle(s) the exercise is for |
| `secondary` | synergist that does real dynamic work |
| `stabilizer` | mostly isometric: holds a joint, the spine or the scapula in place |
| `stretched` | tissue being lengthened (stretch / mobility exercises only) |

Rules the data obeys (enforced by the validator):

- all 302 HEIM ids present, nothing extra; every muscle id is one of the 44 canonical ids;
- integer percentages, each >= 1, summing to 100; at least 3 muscles per exercise;
- the highest-share muscle is always `primary` (or `stretched` for stretches); `stretched` appears only on HEIM `stretch: true` exercises and those use `stretched` for every entry.

Roles are functional, not rank-ordered by percentage. Because big groups are split into heads (quadriceps into 4 ids, hamstrings into 3, pec major into 2), a head of a primary group can sit below a secondary mover: in the bench press `pec_major_clavicular` is `primary` at 16% while `triceps_brachii` is `secondary` at 22%. For group-level displays sum `pct` by the muscle's `group`.

## Method

1. **Canonical muscles.** 44 ids, each with a common name, Latin name, `region` (chest, shoulders, arms, back, core, hips, legs, neck) and a display `group` (Chest, Shoulders, Arms, Back, Core, Glutes, Hips, Quadriceps, Hamstrings, Calves, Shins, Neck). Some ids bundle several anatomical muscles on purpose: `rotator_cuff` (4 muscles), `forearm_flexors` / `forearm_extensors`, `adductors` (5), `hip_flexors` (iliopsoas), `erector_spinae`, `neck_extensors`.
2. **Movement patterns.** 44 patterns, each with a canonical share template and a role per muscle (table below). Templates were written from functional anatomy and general exercise-science consensus about which muscles drive each pattern, then sanity-checked against the two upstream sources.
3. **Per-exercise specs** (`scripts/focus_exercises.py`). Every exercise gets a pattern plus optional adjustments: absolute overrides of individual template weights (0 removes a muscle), role overrides, or a full override when the template does not fit (cardio modalities, odd bodyweight drills, every stretch). Variants that share a template and have no meaningful anatomical difference (dumbbell vs barbell RDL, Smith vs barbell hip thrust) intentionally get identical numbers.
4. **Normalisation.** Weights are relative; the builder scales them to 100 with largest-remainder rounding and drops anything that rounds to 0. The top-share muscle is promoted to `primary` if the template had it lower (e.g. `glute_max` in the lunge template).
5. **Sources.** The workout-guide manifest's `primaryMuscle` / `secondaryMuscles` are stored verbatim per exercise (`sources.wg`); its slugs equal the HEIM ids for all 302 entries. free-exercise-db entries were matched by name (below) and their id, match type, match score and `primaryMuscles` / `secondaryMuscles` are stored (`sources.fedb*`). Where a source's primary group differs from the top group here, the builder appends a "Source disagreement" sentence to the exercise `note` so the choice is visible.
6. **Commonness and staple.** `commonness` 1-5 is a judgment of how often the exercise appears in general gym programming: 5 = universal staple (squat, bench, row, pull-up, plank...), 4 = very common, 3 = common, 2 = niche or a named variation, 1 = rare. `staple` is true for commonness-5 strength/conditioning exercises (44 of them); stretches are never staples.

## Pattern templates

Shares are the template defaults before per-exercise adjustment. P = primary, S = secondary, T = stabilizer, X = stretched.

| Pattern id | Name | Template (share, role: P primary / S secondary / T stabilizer / X stretched) |
|---|---|---|
| `horizontal_push_flat` | Horizontal push (flat) | pec_major_sternal 32% P, triceps_brachii 22% S, delt_anterior 18% S, pec_major_clavicular 16% P, serratus_anterior 4% T, rotator_cuff 3% T, pec_minor 3% T, forearm_flexors 2% T |
| `horizontal_push_incline` | Horizontal push (incline) | pec_major_clavicular 30% P, delt_anterior 26% S, triceps_brachii 18% S, pec_major_sternal 16% S, serratus_anterior 5% T, rotator_cuff 3% T, pec_minor 2% T |
| `horizontal_push_decline` | Horizontal push (decline) | pec_major_sternal 42% P, triceps_brachii 26% S, delt_anterior 12% S, pec_major_clavicular 8% S, serratus_anterior 4% T, rotator_cuff 3% T, pec_minor 3% T, forearm_flexors 2% T |
| `chest_fly` | Chest fly / shoulder adduction isolation | pec_major_sternal 45% P, pec_major_clavicular 25% P, delt_anterior 15% S, biceps_brachii 5% T, serratus_anterior 4% T, pec_minor 3% T, rotator_cuff 3% T |
| `dip` | Dip (vertical push, downward) | triceps_brachii 30% P, pec_major_sternal 28% P, delt_anterior 18% S, pec_major_clavicular 6% S, pec_minor 5% T, lats 4% T, serratus_anterior 3% T, rhomboids 2% T, rectus_abdominis 2% T, forearm_flexors 2% T |
| `vertical_push` | Vertical push (overhead press) | delt_anterior 32% P, triceps_brachii 24% S, delt_lateral 18% S, traps_upper 8% S, serratus_anterior 6% T, pec_major_clavicular 5% T, rotator_cuff 3% T, erector_spinae 2% T, traps_lower 2% T |
| `horizontal_pull` | Horizontal pull (row) | lats 24% P, rhomboids 14% P, traps_middle 14% P, delt_posterior 12% S, biceps_brachii 10% S, brachialis 5% S, forearm_flexors 5% T, erector_spinae 5% T, brachioradialis 4% S, traps_lower 4% T, teres_major 3% T |
| `vertical_pull` | Vertical pull (pull-up / pulldown) | lats 36% P, biceps_brachii 14% S, brachialis 8% S, traps_lower 8% S, teres_major 6% S, rhomboids 6% S, delt_posterior 6% S, forearm_flexors 6% T, brachioradialis 5% S, rectus_abdominis 3% T, pec_minor 2% T |
| `lat_pullover` | Straight-arm pulldown / pullover | lats 45% P, teres_major 10% S, triceps_brachii 10% S, pec_major_sternal 10% S, delt_posterior 8% S, traps_lower 5% T, serratus_anterior 5% T, rectus_abdominis 4% T, forearm_flexors 3% T |
| `scapular_control` | Scapular control (protraction / depression drills) | serratus_anterior 25% P, traps_lower 25% P, traps_middle 12% S, rhomboids 12% S, lats 10% S, delt_posterior 5% T, pec_minor 4% T, rotator_cuff 4% T, forearm_flexors 3% T |
| `squat` | Squat (bilateral knee-dominant) | glute_max 20% S, vastus_lateralis 16% P, vastus_medialis 14% P, vastus_intermedius 12% P, adductors 10% S, rectus_femoris 8% P, erector_spinae 8% T, biceps_femoris 3% T, semimembranosus 2% T, gastrocnemius 2% T, soleus 2% T, glute_med 2% T, rectus_abdominis 1% T |
| `hinge` | Hip hinge (deadlift / RDL family) | glute_max 22% P, erector_spinae 18% S, biceps_femoris 14% P, semitendinosus 9% P, semimembranosus 9% P, adductors 6% S, traps_upper 4% T, lats 4% T, forearm_flexors 4% T, vastus_lateralis 2% T, vastus_medialis 2% T, traps_middle 2% T, quadratus_lumborum 2% T, vastus_intermedius 1% T, gastrocnemius 1% T |
| `lunge` | Lunge / split stance (unilateral) | glute_max 22% S, vastus_lateralis 14% P, vastus_medialis 14% P, vastus_intermedius 9% P, glute_med 8% S, rectus_femoris 7% P, adductors 7% S, biceps_femoris 4% T, gastrocnemius 3% T, erector_spinae 3% T, semitendinosus 2% T, semimembranosus 2% T, soleus 2% T, glute_min 1% T, rectus_abdominis 1% T, obliques 1% T |
| `hip_thrust` | Hip thrust / bridge | glute_max 48% P, biceps_femoris 10% S, glute_med 8% S, semitendinosus 6% S, semimembranosus 6% S, adductors 6% S, erector_spinae 4% T, vastus_lateralis 3% T, vastus_medialis 3% T, rectus_abdominis 2% T, obliques 2% T, gastrocnemius 2% T |
| `hip_extension_isolation` | Hip extension isolation (kickback / reverse hyper) | glute_max 52% P, biceps_femoris 12% S, semitendinosus 8% S, semimembranosus 8% S, erector_spinae 8% T, glute_med 6% T, transversus_abdominis 3% T, obliques 3% T |
| `knee_flexion` | Knee flexion isolation (leg curl) | biceps_femoris 32% P, semitendinosus 24% P, semimembranosus 24% P, gastrocnemius 12% S, glute_max 3% T, adductors 3% T, erector_spinae 2% T |
| `knee_extension` | Knee extension isolation (leg extension) | vastus_lateralis 28% P, vastus_medialis 26% P, vastus_intermedius 22% P, rectus_femoris 20% P, tibialis_anterior 2% T, hip_flexors 2% T |
| `calf_raise_standing` | Calf raise (standing, knee extended) | gastrocnemius 60% P, soleus 32% S, tibialis_anterior 4% T, erector_spinae 2% T, glute_max 2% T |
| `calf_raise_seated` | Calf raise (seated, knee bent) | soleus 65% P, gastrocnemius 27% S, tibialis_anterior 5% T, forearm_flexors 3% T |
| `elbow_flexion` | Elbow flexion (curl) | biceps_brachii 52% P, brachialis 24% S, brachioradialis 12% S, forearm_flexors 7% T, delt_anterior 5% T |
| `elbow_extension` | Elbow extension (triceps isolation) | triceps_brachii 78% P, forearm_extensors 6% T, delt_anterior 4% T, delt_posterior 3% T, lats 3% T, forearm_flexors 3% T, rectus_abdominis 3% T |
| `wrist_flexion` | Wrist flexion (wrist curl) | forearm_flexors 84% P, forearm_extensors 8% T, brachioradialis 5% T, biceps_brachii 3% T |
| `wrist_extension` | Wrist extension (reverse wrist curl) | forearm_extensors 84% P, forearm_flexors 8% T, brachioradialis 6% T, triceps_brachii 2% T |
| `lateral_raise` | Lateral raise (shoulder abduction) | delt_lateral 55% P, traps_upper 14% S, delt_anterior 12% S, rotator_cuff 10% S, serratus_anterior 5% T, delt_posterior 4% T |
| `front_raise` | Front raise (shoulder flexion) | delt_anterior 50% P, pec_major_clavicular 16% S, delt_lateral 14% S, serratus_anterior 8% T, traps_upper 6% T, rotator_cuff 3% T, biceps_brachii 3% T |
| `rear_delt` | Rear delt / face pull (horizontal abduction, external rotation) | delt_posterior 40% P, rhomboids 16% S, traps_middle 16% S, rotator_cuff 12% S, traps_lower 6% S, traps_upper 4% T, teres_major 3% T, erector_spinae 3% T |
| `shrug` | Shrug (scapular elevation) | traps_upper 60% P, levator_scapulae 18% S, rhomboids 8% S, traps_middle 6% T, forearm_flexors 5% T, erector_spinae 3% T |
| `upright_row` | Upright row | delt_lateral 30% P, traps_upper 26% P, biceps_brachii 10% S, delt_anterior 8% S, rotator_cuff 8% S, brachialis 5% S, levator_scapulae 5% T, traps_middle 4% T, forearm_flexors 4% T |
| `trunk_flexion` | Trunk flexion (crunch / sit-up) | rectus_abdominis 58% P, obliques 22% S, hip_flexors 10% S, transversus_abdominis 6% T, sternocleidomastoid 2% T, rectus_femoris 2% T |
| `hip_flexion_abs` | Hip flexion abs (leg raise family) | rectus_abdominis 38% P, hip_flexors 28% P, obliques 12% S, rectus_femoris 8% S, transversus_abdominis 6% T, tfl 3% T, forearm_flexors 3% T, adductors 2% T |
| `anti_extension` | Anti-extension (plank family) | rectus_abdominis 36% P, transversus_abdominis 22% P, obliques 20% S, hip_flexors 6% T, serratus_anterior 5% T, delt_anterior 4% T, glute_max 3% T, rectus_femoris 2% T, erector_spinae 2% T |
| `rotation` | Rotation / anti-rotation | obliques 50% P, rectus_abdominis 18% S, transversus_abdominis 12% S, quadratus_lumborum 6% T, erector_spinae 5% T, glute_med 4% T, delt_anterior 3% T, serratus_anterior 2% T |
| `lateral_flexion` | Lateral flexion / anti-lateral-flexion (side plank, side bend) | obliques 44% P, quadratus_lumborum 24% P, transversus_abdominis 8% S, glute_med 8% S, rectus_abdominis 6% S, erector_spinae 5% T, delt_lateral 3% T, serratus_anterior 2% T |
| `hip_abduction` | Hip abduction | glute_med 46% P, glute_min 20% P, tfl 14% S, glute_max 12% S, obliques 4% T, quadratus_lumborum 4% T |
| `hip_adduction` | Hip adduction | adductors 72% P, glute_max 6% T, hip_flexors 6% T, vastus_medialis 6% T, obliques 4% T, rectus_abdominis 3% T, quadratus_lumborum 3% T |
| `back_extension` | Spinal extension (back extension / superman) | erector_spinae 44% P, glute_max 22% S, biceps_femoris 9% S, semitendinosus 6% S, semimembranosus 6% S, quadratus_lumborum 5% T, traps_middle 3% T, neck_extensors 3% T, delt_posterior 2% T |
| `carry` | Loaded carry | forearm_flexors 28% P, traps_upper 18% S, erector_spinae 10% S, obliques 8% S, quadratus_lumborum 6% S, glute_med 6% T, rectus_abdominis 4% T, transversus_abdominis 3% T, delt_lateral 3% T, rhomboids 3% T, gastrocnemius 3% T, soleus 2% T, vastus_lateralis 2% T, biceps_brachii 2% T, levator_scapulae 2% T |
| `hang` | Hang (grip / shoulder isometric) | forearm_flexors 40% P, lats 15% S, brachioradialis 8% S, traps_lower 8% S, biceps_brachii 6% T, rotator_cuff 6% T, rectus_abdominis 5% T, serratus_anterior 4% T, teres_major 3% T, brachialis 3% T, obliques 2% T |
| `crawl` | Quadruped locomotion (crawl / inchworm) | delt_anterior 14% P, rectus_abdominis 14% P, serratus_anterior 10% S, triceps_brachii 10% S, transversus_abdominis 10% S, obliques 10% S, hip_flexors 8% S, rectus_femoris 5% T, vastus_lateralis 4% T, glute_max 4% T, vastus_medialis 3% T, forearm_flexors 3% T, pec_major_sternal 3% T, erector_spinae 2% T |
| `cardio_lower` | Cardio, lower-body dominant (run / walk / cycle / stairs) | glute_max 14% P, gastrocnemius 10% S, vastus_lateralis 9% P, soleus 9% S, vastus_medialis 8% P, biceps_femoris 7% S, vastus_intermedius 6% P, rectus_femoris 6% P, hip_flexors 6% S, glute_med 5% T, semitendinosus 4% S, semimembranosus 4% S, tibialis_anterior 4% T, adductors 3% T, erector_spinae 3% T, rectus_abdominis 2% T |
| `cardio_full_body` | Cardio, whole body (row / swim / ski / bike-with-arms) | glute_max 10% P, lats 10% P, vastus_lateralis 6% P, vastus_medialis 5% P, erector_spinae 5% S, vastus_intermedius 4% P, rectus_femoris 4% P, biceps_femoris 4% S, gastrocnemius 4% S, delt_anterior 4% S, biceps_brachii 4% S, forearm_flexors 4% T, triceps_brachii 4% S, rectus_abdominis 4% S, soleus 3% S, traps_middle 3% S, rhomboids 3% S, delt_posterior 3% S, obliques 3% T, semitendinosus 2% S, semimembranosus 2% S, delt_lateral 2% T, brachialis 2% T, pec_major_sternal 2% T, transversus_abdominis 2% T, hip_flexors 1% T |
| `plyometric` | Jump / plyometric / agility | glute_max 16% P, gastrocnemius 12% S, vastus_lateralis 11% P, vastus_medialis 9% P, vastus_intermedius 7% P, rectus_femoris 7% P, soleus 7% S, biceps_femoris 5% S, hip_flexors 5% T, glute_med 5% T, semitendinosus 3% S, semimembranosus 3% S, adductors 3% T, erector_spinae 3% T, rectus_abdominis 2% T, tibialis_anterior 2% T |
| `burpee` | Burpee family (squat-thrust conditioning) | glute_max 12% P, vastus_lateralis 8% P, pec_major_sternal 8% S, rectus_abdominis 8% S, vastus_medialis 7% P, triceps_brachii 7% S, delt_anterior 6% S, hip_flexors 6% S, vastus_intermedius 5% P, rectus_femoris 5% P, gastrocnemius 5% T, biceps_femoris 4% T, pec_major_clavicular 3% S, soleus 3% T, erector_spinae 3% T, obliques 3% T, semitendinosus 2% T, semimembranosus 2% T, transversus_abdominis 2% T, serratus_anterior 1% T |
| `stretch` | Stretch / mobility (tissues being lengthened) | erector_spinae 50% X, biceps_femoris 25% X, hip_flexors 25% X |

The `stretch` template is a placeholder: every stretch exercise supplies its own full muscle list with role `stretched`.

## Source matching (free-exercise-db)

- Names were normalised (lower-case, punctuation stripped, plural/singular and spelling variants folded: pushups/push-up, bicep/biceps, flyes/fly, skullcrusher/skull crusher...) and scored against all 876 fedb names with a blend of token Jaccard, `difflib` sequence ratio and a containment bonus (`scripts/match_fedb.py`). The top three candidates for every HEIM exercise were then reviewed by hand; nothing was accepted automatically.
- Match types: `exact` = same exercise, possibly under a different name (fedb `Butterfly` = pec deck, `Air Bike` = bicycle crunch, `Jackknife Sit-Up` = V-up, `Groin and Back Stretch` = butterfly stretch, `Knee/Hip Raise On Parallel Bars` = captain's chair knee raise, `Natural Glute Ham Raise` = Nordic curl); `variant` = same movement with a different load, implement or limb count (dumbbell/kettlebell/landmine/Smith RDL -> `Romanian Deadlift`, banded glute bridge -> `Butt Lift (Bridge)`, lat pulldown -> `Wide-Grip Lat Pulldown`, dead hang -> `One Handed Hang`).
- Result: **226 / 302 matched** (160 exact, 66 variant), 76 unmatched. Unmatched are mostly things fedb does not carry: burpee family, bird dog, clamshell, fire hydrant, hollow body, Copenhagen plank, dragon flag, L-sit, bear/crab crawl, agility drills (high knees, lateral shuffle, fast feet), landmine press/squat, belt squat, Pendlay/Meadows row, pike push-ups, archer/typewriter/Hindu push-ups, swimming, SkiErg, assault bike, towel/doorway rows, prone Y/T raises and three of the stretches.
- `fedb_score` is the matcher's similarity between the HEIM name and the accepted fedb name (1.0 = identical after normalisation). Low scores on `exact` matches simply mean the two libraries use different names for the same thing.

## Where the sources disagree, and what was done

Anatomy was preferred over the sources. The builder detected 32 exercises whose top group here differs from a source's primary muscle; each carries the detail in its `note`. The recurring themes:

- **fedb labels many whole-body or lower-body-dominant drills "quadriceps"** (rowing, trap-bar deadlift, jump rope, mountain climber, cable hip adduction). Here they are assigned by what actually works: back/legs split for rowing, calves for jump rope, core and hip flexors for mountain climbers, adductors for adduction.
- **fedb "adductors" for Side Leg Raises** is an error; a side-lying leg raise is hip abduction (glute med/min). Kept as abduction and noted.
- **fedb "hamstrings" for hip-dominant glute work** (sumo deadlift, kettlebell swing, reverse hyperextension, single-leg RDL). Glutes lead here, with hamstrings close behind; the single-leg RDL is set to a near tie with hamstrings on top.
- **fedb "lower back" / "triceps" / "lats" for intent-defined exercises**: the glute-focused back extension is glute-led by design; dips, close-grip bench and diamond push-ups are triceps-led (as the sources say) with chest close behind; the dead hang is grip-led, not lat-led.
- **workout-guide "Biceps" for chin-ups**: the lats still dominate (about 49% back vs 33% arms), but biceps/brachialis are raised well above the pull-up values.
- **workout-guide "Core" for drills whose purpose is core but whose muscular work is elsewhere** (push-up shoulder tap, half burpee, squat thrust, Copenhagen plank). Assigned by muscular work: chest/triceps/delts, quads, and adductors respectively, with the core share still substantial.
- **Face pull**: workout-guide says Upper Back; here rear delts + rotator cuff (50%) sit just ahead of rhomboids/traps (40%). Reasonable people split this either way.
- **Flutter kick**: HEIM files it under abs (supine version); fedb's entry is the prone, glute-focused version. Supine abs version used.
- **Deficit reverse lunge** is deliberately glute-led (fedb's plain rear lunge is quad-led).

## Sources and licenses

| Source | Used for | License |
|---|---|---|
| `data/exercises.json` (a copy of HEIM's `data/exercises.json`) | exercise ids, names, coarse muscle, `stretch` flag | HEIM project; read only, not modified, not redistributed here |
| `sources/workout-guide-manifest.json` (`@bryllim/workout-guide@1.0.0`, jsDelivr) | `primaryMuscle` / `secondaryMuscles` per exercise (`sources.wg`), slug-to-id confirmation | Code MIT; artwork CC BY-SA 4.0 (Bryl Lim, derived from Everkinetic, CC BY-SA 4.0). Only the manifest's text fields are used; no artwork is copied or referenced by this dataset |
| `sources/free-exercise-db-exercises.json` (yuhonas/free-exercise-db, `dist/exercises.json`) | name matching, `primaryMuscles` / `secondaryMuscles` cross-check (`sources.fedb*`) | Public domain (Unlicense) |

The shares, roles, patterns, commonness and staple values in `muscle-focus.json` are original estimates produced for MuscleDeck; they are derived from anatomy knowledge, not copied from either source, so they carry no inherited license obligation. The copied source fields inside `sources.*` are public domain (fedb) or MIT-licensed text (workout-guide manifest); keep the MIT notice if that manifest is redistributed.

## Caveats

- **Estimates.** Nobody has EMG for 302 exercises across 44 muscle groups; these are informed judgments, tuned for plausibility and internal consistency. Expect +/- 5-10 points on any single muscle. Use them to drive a visualisation, not to make claims.
- **Head splitting lowers single-muscle shares.** In a squat the single top muscle is `glute_max` at 20% even though the four quadriceps ids total 50%. If the app ranks muscles, rank by `group` sums for a "what does this hit" view and by `id` for mesh colouring.
- **Grouping choices are UI-facing, not anatomical law.** `serratus_anterior` and `pec_minor` are grouped under Chest, `levator_scapulae` under Neck, `tibialis_anterior` under Shins, `tfl` / `adductors` / `hip_flexors` under Hips, `quadratus_lumborum` under Core, `erector_spinae` under Back. Regroup freely.
- **Bundled ids.** `rotator_cuff`, `forearm_flexors`, `forearm_extensors`, `adductors`, `hip_flexors`, `erector_spinae` and `neck_extensors` each stand for several muscles; when meshes are per muscle, split the share evenly or by a fixed internal ratio.
- **Stretches** use `stretched` for every entry. Dynamic mobility drills (arm circles, leg swings, cat-cow, torso twists, World's Greatest Stretch) are labelled the same way even though they mobilise rather than hold a static stretch, and the moving muscles are also working.
- **Cardio and conditioning** are whole-body guesses: swimming stroke, bike setup, treadmill incline, rowing technique and jumping style all shift the split materially.
- **Technique sensitivity.** Stance width, bar position, grip, torso angle, range of motion and tempo change the real distribution; the numbers describe a typical, textbook execution of the named variation.
- **Commonness** is a subjective rating of general gym programming (not of HEIM usage data) and is meant for sorting and defaults, not analytics.
- **Source fields are recorded as-is**, including their mistakes (see disagreements). They are context for the estimate, not ground truth.

## Files

- `muscle-focus.json` - the dataset (`version` 1).
- `MUSCLE-FOCUS-NOTES.md` - this file.
- `sources/workout-guide-manifest.json`, `sources/free-exercise-db-exercises.json` - raw upstream snapshots (fetched 2026-10-04).
- `scripts/focus_data.py` - canonical muscles, pattern templates, spec helpers.
- `scripts/focus_exercises.py` - the 302 per-exercise specs (pattern, commonness, fedb match, adjustments, notes).
- `scripts/match_fedb.py` - name normaliser and fuzzy scorer; run it to print the top-3 candidate table.
- `scripts/build_muscle_focus.py` - builds the JSON, prints pattern counts and match statistics.
- `scripts/validate_muscle_focus.py` - the validator described above.

Regenerate and check:

```
py -3.14 scripts\build_muscle_focus.py
py -3.14 scripts\validate_muscle_focus.py
```
