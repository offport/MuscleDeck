"""Build data/muscle-focus.json from the hand-authored specs.

Reads (never writes) the HEIM library (data/exercises.json, a copy of ../HEIM/data/exercises.json) plus the two saved sources.
Run:  py -3.14 build_muscle_focus.py
"""
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from focus_data import MUSCLES, PATTERNS, P, S, T, X  # noqa: E402
from focus_exercises import EXERCISES  # noqa: E402
from match_fedb import norm, score, HEIM, FEDB, WG  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "muscle-focus.json"

# fedb / workout-guide vocab -> our display groups, for automatic disagreement notes
FEDB_GROUP = {
    "quadriceps": "Quadriceps", "hamstrings": "Hamstrings", "glutes": "Glutes", "chest": "Chest", "shoulders": "Shoulders",
    "triceps": "Arms", "biceps": "Arms", "forearms": "Arms", "lats": "Back", "middle back": "Back", "lower back": "Back",
    "traps": "Back", "abdominals": "Core", "calves": "Calves", "adductors": "Hips", "abductors": "Glutes", "neck": "Neck",
}
WG_GROUP = {
    "Core": "Core", "Glutes": "Glutes", "Quads": "Quadriceps", "Chest": "Chest", "Shoulders": "Shoulders", "Back": "Back",
    "Triceps": "Arms", "Hamstrings": "Hamstrings", "Lats": "Back", "Legs": "Quadriceps", "Biceps": "Arms", "Upper Back": "Back",
    "Calves": "Calves", "Forearms": "Arms", "Rear Delts": "Shoulders", "Posterior Chain": "Glutes", "Mobility": None,
    "Lower Back": "Back", "Adductors": "Hips", "Hips": "Hips",
}


def apply_adj(template, adj):
    w = {m: float(v[0]) for m, v in template.items()}
    for m, v in adj.items():
        if m not in MUSCLES:
            raise KeyError(f"unknown muscle id in adj: {m}")
        if isinstance(v, str):
            base = w.get(m, 0.0)
            if v.startswith("x"):
                w[m] = base * float(v[1:])
            else:
                w[m] = base + float(v)
        else:
            w[m] = float(v)
    return {m: v for m, v in w.items() if v > 0}


def normalise(w):
    """Largest-remainder rounding to integers summing to 100; drops muscles that round to 0."""
    while True:
        total = sum(w.values())
        raw = {m: v / total * 100 for m, v in w.items()}
        floors = {m: int(v) for m, v in raw.items()}
        rem = 100 - sum(floors.values())
        order = sorted(raw, key=lambda m: (raw[m] - floors[m], raw[m]), reverse=True)
        for m in order[:rem]:
            floors[m] += 1
        zero = [m for m, v in floors.items() if v == 0]
        if not zero:
            return floors
        w = {m: v for m, v in w.items() if m not in zero}


def build_exercise(heim, spec, fedb_by_name, wg_by_slug):
    pname, template = PATTERNS[spec["pattern"]]
    is_stretch = bool(heim["stretch"])
    if spec["override"]:
        weights = {m: float(v[0]) for m, v in spec["override"].items()}
        roles = {m: v[1] for m, v in spec["override"].items()}
    else:
        weights = apply_adj(template, spec["adj"])
        roles = {m: v[1] for m, v in template.items()}
    roles.update(spec["roles"])
    for m in weights:
        if m not in MUSCLES:
            raise KeyError(f"{heim['id']}: unknown muscle {m}")
    pct = normalise(weights)
    muscles = []
    for m, p in sorted(pct.items(), key=lambda kv: (-kv[1], kv[0])):
        r = roles.get(m)
        if is_stretch:
            r = X
        elif r is None:
            r = S if p >= 8 else T
        muscles.append({"id": m, "pct": p, "role": r})
    if not is_stretch:
        muscles[0]["role"] = P  # the top-share muscle is always a primary mover
    # group-level view (quads/hams/chest are split into heads, so compare sources at group level)
    group_pct = Counter()
    for m in muscles:
        group_pct[MUSCLES[m["id"]][3]] += m["pct"]
    top_group = group_pct.most_common(1)[0][0]
    # sources ---------------------------------------------------------------------------
    notes = []
    if spec["note"]:
        notes.append(spec["note"])
    fedb_id, fedb_score, fedb_muscles = None, None, None
    if spec["fedb"]:
        fe = fedb_by_name.get(spec["fedb"])
        if fe is None:
            raise KeyError(f"{heim['id']}: fedb name not found: {spec['fedb']!r}")
        fedb_id = fe["id"]
        fedb_score = score(norm(heim["name"]), norm(fe["name"]))
        fedb_muscles = {"primary": fe["primaryMuscles"], "secondary": fe["secondaryMuscles"]}
        if not is_stretch:
            fe_groups = {FEDB_GROUP[m] for m in fe["primaryMuscles"]}
            if fe_groups and top_group not in fe_groups:
                notes.append(f"Source disagreement: fedb primary = {'/'.join(fe['primaryMuscles'])}; "
                             f"assigned top group is {top_group} ({group_pct[top_group]}%) on anatomical grounds.")
    wg = wg_by_slug[heim["id"]]
    wg_fields = {"primaryMuscle": wg["primaryMuscle"], "secondaryMuscles": wg["secondaryMuscles"]}
    if not is_stretch:
        wgg = WG_GROUP.get(wg["primaryMuscle"])
        if wgg and wgg != top_group and not (wgg == "Glutes" and top_group in ("Hamstrings", "Back")):
            notes.append(f"Source disagreement: workout-guide primary = {wg['primaryMuscle']}; "
                         f"assigned top group is {top_group} ({group_pct[top_group]}%).")
    if spec["staple"] is not None:
        staple = bool(spec["staple"])
    else:
        staple = spec["c"] >= 5 and not is_stretch
    out = {
        "name": heim["name"],
        "pattern": spec["pattern"],
        "commonness": spec["c"],
        "staple": staple,
        "muscles": muscles,
        "sources": {
            "fedb": fedb_id,
            "fedb_match": spec["m"] if fedb_id else None,
            "fedb_score": fedb_score,
            "fedb_muscles": fedb_muscles,
            "wg": wg_fields,
        },
    }
    if notes:
        out["note"] = " ".join(notes)
    return out


def main():
    heim = json.load(open(HEIM, encoding="utf-8"))
    fedb = json.load(open(FEDB, encoding="utf-8"))
    wg = json.load(open(WG, encoding="utf-8"))
    fedb_by_name = {e["name"]: e for e in fedb}
    wg_by_slug = {w["slug"]: w for w in wg}

    heim_ids = [h["id"] for h in heim]
    missing = [i for i in heim_ids if i not in EXERCISES]
    extra = [i for i in EXERCISES if i not in set(heim_ids)]
    if missing or extra:
        print("MISSING specs:", missing)
        print("EXTRA specs:", extra)
        sys.exit(1)

    exercises = {}
    warnings = []
    for h in heim:
        ex = build_exercise(h, EXERCISES[h["id"]], fedb_by_name, wg_by_slug)
        exercises[h["id"]] = ex
        prim = [m["pct"] for m in ex["muscles"] if m["role"] == P]
        sec = [m["pct"] for m in ex["muscles"] if m["role"] == S]
        if prim and sec and min(prim) < max(sec):
            warnings.append(f"{h['id']}: a secondary ({max(sec)}%) outranks a primary ({min(prim)}%)")

    patterns = {}
    for pid, (name, tmpl) in PATTERNS.items():
        total = sum(v[0] for v in tmpl.values())
        patterns[pid] = {"name": name, "template": {m: round(v[0] / total * 100, 1) for m, v in tmpl.items()},
                         "roles": {m: v[1] for m, v in tmpl.items()}}

    muscles = {mid: {"name": n, "latin": lat, "region": reg, "group": grp} for mid, (n, lat, reg, grp) in MUSCLES.items()}

    doc = {
        "version": 1,
        "generated": date.today().isoformat(),
        "about": "Share of each exercise's focus per functional muscle group (estimates, not EMG). "
                 "Built from movement-pattern templates plus per-exercise adjustments; cross-checked against "
                 "free-exercise-db (Unlicense) and the @bryllim/workout-guide manifest (MIT code / CC BY-SA 4.0 art). "
                 "See MUSCLE-FOCUS-NOTES.md.",
        "muscles": muscles,
        "patterns": patterns,
        "exercises": exercises,
    }
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"wrote {OUT} with {len(exercises)} exercises, {len(patterns)} patterns, {len(muscles)} muscles")
    print("\nPattern counts:")
    for pid, n in Counter(e["pattern"] for e in exercises.values()).most_common():
        print(f"  {pid:28s} {n}")
    matched = sum(1 for e in exercises.values() if e["sources"]["fedb"])
    exact = sum(1 for e in exercises.values() if e["sources"]["fedb_match"] == "exact")
    print(f"\nfedb matches: {matched}/302 ({exact} exact, {matched - exact} variant), {302 - matched} unmatched")
    print(f"notes recorded: {sum(1 for e in exercises.values() if e.get('note'))}")
    if warnings:
        print("\nRole-order warnings (informational):")
        for w in warnings:
            print("  " + w)


if __name__ == "__main__":
    main()
