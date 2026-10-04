"""Hand-authored data for the MuscleDeck muscle-focus dataset.

MUSCLES   - canonical functional muscle groups (ids are fixed; they map to 3D meshes later)
PATTERNS  - movement patterns with a canonical share template {muscle: (weight, role)}
EXERCISES - per-HEIM-exercise spec: pattern, commonness, fedb match, adjustments, notes
            (defined in focus_exercises.py, which imports the helpers below)

Adjustment semantics (adj): {muscle_id: value}
  number        -> set that muscle weight (template units; 0 removes it)
  "x1.5"        -> multiply the template weight
  "+4" / "-3"   -> add to the template weight
`override` replaces the whole template with {muscle: (weight, role)}.
Weights are relative; the builder normalises to integer percentages summing to 100.
Roles: P=primary, S=secondary, T=stabilizer, X=stretched.
"""

P, S, T, X = "primary", "secondary", "stabilizer", "stretched"

# --------------------------------------------------------------------------------------
# Canonical muscles: id -> (common name, Latin, region, display group)
# --------------------------------------------------------------------------------------
MUSCLES = {
    "pec_major_clavicular": ("Upper chest", "Pectoralis major, pars clavicularis", "chest", "Chest"),
    "pec_major_sternal": ("Mid/lower chest", "Pectoralis major, pars sternocostalis", "chest", "Chest"),
    "pec_minor": ("Pec minor", "Pectoralis minor", "chest", "Chest"),
    "serratus_anterior": ("Serratus anterior", "Serratus anterior", "chest", "Chest"),
    "delt_anterior": ("Front delt", "Deltoideus, pars clavicularis", "shoulders", "Shoulders"),
    "delt_lateral": ("Side delt", "Deltoideus, pars acromialis", "shoulders", "Shoulders"),
    "delt_posterior": ("Rear delt", "Deltoideus, pars spinalis", "shoulders", "Shoulders"),
    "rotator_cuff": ("Rotator cuff", "Supraspinatus, infraspinatus, teres minor, subscapularis", "shoulders", "Shoulders"),
    "teres_major": ("Teres major", "Teres major", "back", "Back"),
    "lats": ("Lats", "Latissimus dorsi", "back", "Back"),
    "traps_upper": ("Upper traps", "Trapezius, pars descendens", "back", "Back"),
    "traps_middle": ("Mid traps", "Trapezius, pars transversa", "back", "Back"),
    "traps_lower": ("Lower traps", "Trapezius, pars ascendens", "back", "Back"),
    "rhomboids": ("Rhomboids", "Rhomboideus major et minor", "back", "Back"),
    "levator_scapulae": ("Levator scapulae", "Levator scapulae", "neck", "Neck"),
    "erector_spinae": ("Spinal erectors", "Erector spinae (iliocostalis, longissimus, spinalis)", "back", "Back"),
    "quadratus_lumborum": ("Quadratus lumborum", "Quadratus lumborum", "core", "Core"),
    "biceps_brachii": ("Biceps", "Biceps brachii", "arms", "Arms"),
    "brachialis": ("Brachialis", "Brachialis", "arms", "Arms"),
    "brachioradialis": ("Brachioradialis", "Brachioradialis", "arms", "Arms"),
    "triceps_brachii": ("Triceps", "Triceps brachii", "arms", "Arms"),
    "forearm_flexors": ("Forearm flexors", "Flexor carpi radialis/ulnaris, palmaris longus, flexor digitorum", "arms", "Arms"),
    "forearm_extensors": ("Forearm extensors", "Extensor carpi radialis/ulnaris, extensor digitorum", "arms", "Arms"),
    "rectus_abdominis": ("Abs", "Rectus abdominis", "core", "Core"),
    "obliques": ("Obliques", "Obliquus externus et internus abdominis", "core", "Core"),
    "transversus_abdominis": ("Deep core (TVA)", "Transversus abdominis", "core", "Core"),
    "glute_max": ("Glute max", "Gluteus maximus", "hips", "Glutes"),
    "glute_med": ("Glute med", "Gluteus medius", "hips", "Glutes"),
    "glute_min": ("Glute min", "Gluteus minimus", "hips", "Glutes"),
    "tfl": ("TFL", "Tensor fasciae latae", "hips", "Hips"),
    "hip_flexors": ("Hip flexors", "Iliopsoas (psoas major, iliacus)", "hips", "Hips"),
    "adductors": ("Adductors", "Adductor magnus/longus/brevis, gracilis, pectineus", "hips", "Hips"),
    "rectus_femoris": ("Rectus femoris", "Rectus femoris", "legs", "Quadriceps"),
    "vastus_lateralis": ("Outer quad", "Vastus lateralis", "legs", "Quadriceps"),
    "vastus_medialis": ("Inner quad (VMO)", "Vastus medialis", "legs", "Quadriceps"),
    "vastus_intermedius": ("Deep quad", "Vastus intermedius", "legs", "Quadriceps"),
    "biceps_femoris": ("Outer hamstring", "Biceps femoris", "legs", "Hamstrings"),
    "semitendinosus": ("Semitendinosus", "Semitendinosus", "legs", "Hamstrings"),
    "semimembranosus": ("Semimembranosus", "Semimembranosus", "legs", "Hamstrings"),
    "gastrocnemius": ("Gastrocnemius", "Gastrocnemius", "legs", "Calves"),
    "soleus": ("Soleus", "Soleus", "legs", "Calves"),
    "tibialis_anterior": ("Tibialis anterior", "Tibialis anterior", "legs", "Shins"),
    "sternocleidomastoid": ("Neck flexors (SCM)", "Sternocleidomastoideus", "neck", "Neck"),
    "neck_extensors": ("Neck extensors", "Splenius capitis/cervicis, semispinalis, suboccipitals", "neck", "Neck"),
}

# --------------------------------------------------------------------------------------
# Pattern templates. Weights roughly sum to 100 but are normalised anyway.
# --------------------------------------------------------------------------------------
PATTERNS = {
    "horizontal_push_flat": ("Horizontal push (flat)", {
        "pec_major_sternal": (32, P), "pec_major_clavicular": (16, P), "delt_anterior": (18, S),
        "triceps_brachii": (22, S), "serratus_anterior": (4, T), "rotator_cuff": (3, T),
        "pec_minor": (3, T), "forearm_flexors": (2, T)}),
    "horizontal_push_incline": ("Horizontal push (incline)", {
        "pec_major_clavicular": (30, P), "pec_major_sternal": (16, S), "delt_anterior": (26, S),
        "triceps_brachii": (18, S), "serratus_anterior": (5, T), "rotator_cuff": (3, T), "pec_minor": (2, T)}),
    "horizontal_push_decline": ("Horizontal push (decline)", {
        "pec_major_sternal": (42, P), "pec_major_clavicular": (8, S), "delt_anterior": (12, S),
        "triceps_brachii": (26, S), "serratus_anterior": (4, T), "rotator_cuff": (3, T),
        "pec_minor": (3, T), "forearm_flexors": (2, T)}),
    "chest_fly": ("Chest fly / shoulder adduction isolation", {
        "pec_major_sternal": (45, P), "pec_major_clavicular": (25, P), "delt_anterior": (15, S),
        "biceps_brachii": (5, T), "serratus_anterior": (4, T), "pec_minor": (3, T), "rotator_cuff": (3, T)}),
    "dip": ("Dip (vertical push, downward)", {
        "triceps_brachii": (30, P), "pec_major_sternal": (28, P), "delt_anterior": (18, S),
        "pec_major_clavicular": (6, S), "pec_minor": (5, T), "lats": (4, T), "serratus_anterior": (3, T),
        "rhomboids": (2, T), "rectus_abdominis": (2, T), "forearm_flexors": (2, T)}),
    "vertical_push": ("Vertical push (overhead press)", {
        "delt_anterior": (32, P), "delt_lateral": (18, S), "triceps_brachii": (24, S), "traps_upper": (8, S),
        "serratus_anterior": (6, T), "pec_major_clavicular": (5, T), "rotator_cuff": (3, T),
        "erector_spinae": (2, T), "traps_lower": (2, T)}),
    "horizontal_pull": ("Horizontal pull (row)", {
        "lats": (24, P), "rhomboids": (14, P), "traps_middle": (14, P), "delt_posterior": (12, S),
        "biceps_brachii": (10, S), "brachialis": (5, S), "brachioradialis": (4, S), "forearm_flexors": (5, T),
        "erector_spinae": (5, T), "traps_lower": (4, T), "teres_major": (3, T)}),
    "vertical_pull": ("Vertical pull (pull-up / pulldown)", {
        "lats": (36, P), "teres_major": (6, S), "biceps_brachii": (14, S), "brachialis": (8, S),
        "brachioradialis": (5, S), "traps_lower": (8, S), "rhomboids": (6, S), "delt_posterior": (6, S),
        "forearm_flexors": (6, T), "pec_minor": (2, T), "rectus_abdominis": (3, T)}),
    "lat_pullover": ("Straight-arm pulldown / pullover", {
        "lats": (45, P), "teres_major": (10, S), "triceps_brachii": (10, S), "pec_major_sternal": (10, S),
        "delt_posterior": (8, S), "traps_lower": (5, T), "serratus_anterior": (5, T),
        "rectus_abdominis": (4, T), "forearm_flexors": (3, T)}),
    "scapular_control": ("Scapular control (protraction / depression drills)", {
        "serratus_anterior": (25, P), "traps_lower": (25, P), "traps_middle": (12, S), "rhomboids": (12, S),
        "lats": (10, S), "delt_posterior": (5, T), "pec_minor": (4, T), "rotator_cuff": (4, T), "forearm_flexors": (3, T)}),
    "squat": ("Squat (bilateral knee-dominant)", {
        "vastus_lateralis": (16, P), "vastus_medialis": (14, P), "vastus_intermedius": (12, P), "rectus_femoris": (8, P),
        "glute_max": (20, S), "adductors": (10, S), "erector_spinae": (8, T), "biceps_femoris": (3, T),
        "semimembranosus": (2, T), "gastrocnemius": (2, T), "soleus": (2, T), "glute_med": (2, T), "rectus_abdominis": (1, T)}),
    "hinge": ("Hip hinge (deadlift / RDL family)", {
        "glute_max": (22, P), "biceps_femoris": (14, P), "semitendinosus": (9, P), "semimembranosus": (9, P),
        "erector_spinae": (18, S), "adductors": (6, S), "vastus_lateralis": (2, T), "vastus_medialis": (2, T),
        "vastus_intermedius": (1, T), "traps_upper": (4, T), "traps_middle": (2, T), "lats": (4, T),
        "forearm_flexors": (4, T), "quadratus_lumborum": (2, T), "gastrocnemius": (1, T)}),
    "lunge": ("Lunge / split stance (unilateral)", {
        "vastus_lateralis": (14, P), "vastus_medialis": (14, P), "vastus_intermedius": (9, P), "rectus_femoris": (7, P),
        "glute_max": (22, S), "glute_med": (8, S), "adductors": (7, S), "biceps_femoris": (4, T),
        "semitendinosus": (2, T), "semimembranosus": (2, T), "gastrocnemius": (3, T), "soleus": (2, T),
        "erector_spinae": (3, T), "glute_min": (1, T), "rectus_abdominis": (1, T), "obliques": (1, T)}),
    "hip_thrust": ("Hip thrust / bridge", {
        "glute_max": (48, P), "biceps_femoris": (10, S), "semitendinosus": (6, S), "semimembranosus": (6, S),
        "glute_med": (8, S), "adductors": (6, S), "vastus_lateralis": (3, T), "vastus_medialis": (3, T),
        "erector_spinae": (4, T), "rectus_abdominis": (2, T), "obliques": (2, T), "gastrocnemius": (2, T)}),
    "hip_extension_isolation": ("Hip extension isolation (kickback / reverse hyper)", {
        "glute_max": (52, P), "biceps_femoris": (12, S), "semitendinosus": (8, S), "semimembranosus": (8, S),
        "erector_spinae": (8, T), "glute_med": (6, T), "transversus_abdominis": (3, T), "obliques": (3, T)}),
    "knee_flexion": ("Knee flexion isolation (leg curl)", {
        "biceps_femoris": (32, P), "semitendinosus": (24, P), "semimembranosus": (24, P), "gastrocnemius": (12, S),
        "glute_max": (3, T), "adductors": (3, T), "erector_spinae": (2, T)}),
    "knee_extension": ("Knee extension isolation (leg extension)", {
        "vastus_lateralis": (28, P), "vastus_medialis": (26, P), "vastus_intermedius": (22, P), "rectus_femoris": (20, P),
        "tibialis_anterior": (2, T), "hip_flexors": (2, T)}),
    "calf_raise_standing": ("Calf raise (standing, knee extended)", {
        "gastrocnemius": (60, P), "soleus": (32, S), "tibialis_anterior": (4, T), "erector_spinae": (2, T), "glute_max": (2, T)}),
    "calf_raise_seated": ("Calf raise (seated, knee bent)", {
        "soleus": (65, P), "gastrocnemius": (27, S), "tibialis_anterior": (5, T), "forearm_flexors": (3, T)}),
    "elbow_flexion": ("Elbow flexion (curl)", {
        "biceps_brachii": (52, P), "brachialis": (24, S), "brachioradialis": (12, S), "forearm_flexors": (7, T), "delt_anterior": (5, T)}),
    "elbow_extension": ("Elbow extension (triceps isolation)", {
        "triceps_brachii": (78, P), "forearm_extensors": (6, T), "delt_anterior": (4, T), "delt_posterior": (3, T),
        "lats": (3, T), "forearm_flexors": (3, T), "rectus_abdominis": (3, T)}),
    "wrist_flexion": ("Wrist flexion (wrist curl)", {
        "forearm_flexors": (84, P), "forearm_extensors": (8, T), "brachioradialis": (5, T), "biceps_brachii": (3, T)}),
    "wrist_extension": ("Wrist extension (reverse wrist curl)", {
        "forearm_extensors": (84, P), "forearm_flexors": (8, T), "brachioradialis": (6, T), "triceps_brachii": (2, T)}),
    "lateral_raise": ("Lateral raise (shoulder abduction)", {
        "delt_lateral": (55, P), "delt_anterior": (12, S), "traps_upper": (14, S), "rotator_cuff": (10, S),
        "serratus_anterior": (5, T), "delt_posterior": (4, T)}),
    "front_raise": ("Front raise (shoulder flexion)", {
        "delt_anterior": (50, P), "pec_major_clavicular": (16, S), "delt_lateral": (14, S), "serratus_anterior": (8, T),
        "traps_upper": (6, T), "rotator_cuff": (3, T), "biceps_brachii": (3, T)}),
    "rear_delt": ("Rear delt / face pull (horizontal abduction, external rotation)", {
        "delt_posterior": (40, P), "rhomboids": (16, S), "traps_middle": (16, S), "rotator_cuff": (12, S),
        "traps_lower": (6, S), "teres_major": (3, T), "erector_spinae": (3, T), "traps_upper": (4, T)}),
    "shrug": ("Shrug (scapular elevation)", {
        "traps_upper": (60, P), "levator_scapulae": (18, S), "rhomboids": (8, S), "traps_middle": (6, T),
        "forearm_flexors": (5, T), "erector_spinae": (3, T)}),
    "upright_row": ("Upright row", {
        "delt_lateral": (30, P), "traps_upper": (26, P), "delt_anterior": (8, S), "biceps_brachii": (10, S),
        "brachialis": (5, S), "rotator_cuff": (8, S), "levator_scapulae": (5, T), "traps_middle": (4, T), "forearm_flexors": (4, T)}),
    "trunk_flexion": ("Trunk flexion (crunch / sit-up)", {
        "rectus_abdominis": (58, P), "obliques": (22, S), "hip_flexors": (10, S), "transversus_abdominis": (6, T),
        "sternocleidomastoid": (2, T), "rectus_femoris": (2, T)}),
    "hip_flexion_abs": ("Hip flexion abs (leg raise family)", {
        "rectus_abdominis": (38, P), "hip_flexors": (28, P), "obliques": (12, S), "rectus_femoris": (8, S),
        "transversus_abdominis": (6, T), "tfl": (3, T), "adductors": (2, T), "forearm_flexors": (3, T)}),
    "anti_extension": ("Anti-extension (plank family)", {
        "rectus_abdominis": (36, P), "transversus_abdominis": (22, P), "obliques": (20, S), "hip_flexors": (6, T),
        "serratus_anterior": (5, T), "delt_anterior": (4, T), "glute_max": (3, T), "rectus_femoris": (2, T), "erector_spinae": (2, T)}),
    "rotation": ("Rotation / anti-rotation", {
        "obliques": (50, P), "rectus_abdominis": (18, S), "transversus_abdominis": (12, S), "quadratus_lumborum": (6, T),
        "erector_spinae": (5, T), "glute_med": (4, T), "delt_anterior": (3, T), "serratus_anterior": (2, T)}),
    "lateral_flexion": ("Lateral flexion / anti-lateral-flexion (side plank, side bend)", {
        "obliques": (44, P), "quadratus_lumborum": (24, P), "transversus_abdominis": (8, S), "rectus_abdominis": (6, S),
        "glute_med": (8, S), "erector_spinae": (5, T), "delt_lateral": (3, T), "serratus_anterior": (2, T)}),
    "hip_abduction": ("Hip abduction", {
        "glute_med": (46, P), "glute_min": (20, P), "tfl": (14, S), "glute_max": (12, S), "obliques": (4, T), "quadratus_lumborum": (4, T)}),
    "hip_adduction": ("Hip adduction", {
        "adductors": (72, P), "glute_max": (6, T), "hip_flexors": (6, T), "vastus_medialis": (6, T), "obliques": (4, T),
        "rectus_abdominis": (3, T), "quadratus_lumborum": (3, T)}),
    "back_extension": ("Spinal extension (back extension / superman)", {
        "erector_spinae": (44, P), "glute_max": (22, S), "biceps_femoris": (9, S), "semitendinosus": (6, S), "semimembranosus": (6, S),
        "quadratus_lumborum": (5, T), "traps_middle": (3, T), "delt_posterior": (2, T), "neck_extensors": (3, T)}),
    "carry": ("Loaded carry", {
        "forearm_flexors": (28, P), "traps_upper": (18, S), "erector_spinae": (10, S), "obliques": (8, S), "quadratus_lumborum": (6, S),
        "rectus_abdominis": (4, T), "transversus_abdominis": (3, T), "glute_med": (6, T), "delt_lateral": (3, T), "rhomboids": (3, T),
        "gastrocnemius": (3, T), "soleus": (2, T), "vastus_lateralis": (2, T), "biceps_brachii": (2, T), "levator_scapulae": (2, T)}),
    "hang": ("Hang (grip / shoulder isometric)", {
        "forearm_flexors": (40, P), "lats": (15, S), "brachioradialis": (8, S), "traps_lower": (8, S), "biceps_brachii": (6, T),
        "rotator_cuff": (6, T), "serratus_anterior": (4, T), "rectus_abdominis": (5, T), "teres_major": (3, T), "brachialis": (3, T), "obliques": (2, T)}),
    "crawl": ("Quadruped locomotion (crawl / inchworm)", {
        "delt_anterior": (14, P), "rectus_abdominis": (14, P), "serratus_anterior": (10, S), "triceps_brachii": (10, S),
        "transversus_abdominis": (10, S), "obliques": (10, S), "hip_flexors": (8, S), "rectus_femoris": (5, T),
        "vastus_lateralis": (4, T), "vastus_medialis": (3, T), "glute_max": (4, T), "forearm_flexors": (3, T),
        "pec_major_sternal": (3, T), "erector_spinae": (2, T)}),
    "cardio_lower": ("Cardio, lower-body dominant (run / walk / cycle / stairs)", {
        "vastus_lateralis": (9, P), "vastus_medialis": (8, P), "vastus_intermedius": (6, P), "rectus_femoris": (6, P),
        "glute_max": (14, P), "gastrocnemius": (10, S), "soleus": (9, S), "biceps_femoris": (7, S), "semitendinosus": (4, S),
        "semimembranosus": (4, S), "hip_flexors": (6, S), "glute_med": (5, T), "tibialis_anterior": (4, T), "adductors": (3, T),
        "erector_spinae": (3, T), "rectus_abdominis": (2, T)}),
    "cardio_full_body": ("Cardio, whole body (row / swim / ski / bike-with-arms)", {
        "vastus_lateralis": (6, P), "vastus_medialis": (5, P), "vastus_intermedius": (4, P), "rectus_femoris": (4, P),
        "glute_max": (10, P), "biceps_femoris": (4, S), "semitendinosus": (2, S), "semimembranosus": (2, S),
        "gastrocnemius": (4, S), "soleus": (3, S), "lats": (10, P), "traps_middle": (3, S), "rhomboids": (3, S),
        "delt_posterior": (3, S), "delt_anterior": (4, S), "delt_lateral": (2, T), "biceps_brachii": (4, S), "brachialis": (2, T),
        "forearm_flexors": (4, T), "triceps_brachii": (4, S), "erector_spinae": (5, S), "rectus_abdominis": (4, S),
        "obliques": (3, T), "pec_major_sternal": (2, T), "hip_flexors": (1, T), "transversus_abdominis": (2, T)}),
    "plyometric": ("Jump / plyometric / agility", {
        "vastus_lateralis": (11, P), "vastus_medialis": (9, P), "vastus_intermedius": (7, P), "rectus_femoris": (7, P),
        "glute_max": (16, P), "gastrocnemius": (12, S), "soleus": (7, S), "biceps_femoris": (5, S), "semitendinosus": (3, S),
        "semimembranosus": (3, S), "hip_flexors": (5, T), "glute_med": (5, T), "adductors": (3, T), "erector_spinae": (3, T),
        "rectus_abdominis": (2, T), "tibialis_anterior": (2, T)}),
    "burpee": ("Burpee family (squat-thrust conditioning)", {
        "vastus_lateralis": (8, P), "vastus_medialis": (7, P), "vastus_intermedius": (5, P), "rectus_femoris": (5, P),
        "glute_max": (12, P), "pec_major_sternal": (8, S), "pec_major_clavicular": (3, S), "triceps_brachii": (7, S),
        "delt_anterior": (6, S), "rectus_abdominis": (8, S), "hip_flexors": (6, S), "gastrocnemius": (5, T), "soleus": (3, T),
        "biceps_femoris": (4, T), "semitendinosus": (2, T), "semimembranosus": (2, T), "erector_spinae": (3, T),
        "obliques": (3, T), "serratus_anterior": (1, T), "transversus_abdominis": (2, T)}),
    "stretch": ("Stretch / mobility (tissues being lengthened)", {
        # placeholder only: every stretch exercise supplies a full override with role 'stretched'
        "erector_spinae": (50, X), "biceps_femoris": (25, X), "hip_flexors": (25, X)}),
}


# --------------------------------------------------------------------------------------
# Helpers used by focus_exercises.py
# --------------------------------------------------------------------------------------
def Q(vl, vm, vi, rf):
    """Quadriceps shorthand: vastus lateralis / medialis / intermedius / rectus femoris."""
    return {"vastus_lateralis": vl, "vastus_medialis": vm, "vastus_intermedius": vi, "rectus_femoris": rf}


def H(bf, st, sm):
    """Hamstring shorthand: biceps femoris / semitendinosus / semimembranosus."""
    return {"biceps_femoris": bf, "semitendinosus": st, "semimembranosus": sm}


def E(pattern, c, fedb=None, m=None, adj=None, roles=None, note=None, override=None, staple=None):
    """Exercise spec.
    pattern  : PATTERNS key
    c        : commonness 1-5
    fedb     : free-exercise-db *name* of the matched entry (None = no confident match)
    m        : "exact" (same exercise) | "variant" (same movement, different load/equipment/limb count)
    adj      : adjustments dict (see module docstring)
    roles    : {muscle: role} role overrides (needed when adj adds a muscle not in the template)
    override : full {muscle: (weight, role)} replacing the template
    staple   : explicit staple flag; default is commonness == 5
    """
    if fedb is not None and m is None:
        m = "exact"
    return {"pattern": pattern, "c": c, "fedb": fedb, "m": m, "adj": adj or {}, "roles": roles or {},
            "note": note, "override": override, "staple": staple}
