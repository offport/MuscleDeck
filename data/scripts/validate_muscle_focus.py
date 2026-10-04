"""Validate data/muscle-focus.json against the HEIM library and the canonical muscle list.

Checks: all 302 HEIM ids covered (and nothing extra), every muscle id canonical, percentages are ints summing to 100,
>= 3 muscles per exercise, roles valid, 'stretched' only on stretch exercises, top-pct muscle is primary (or stretched),
commonness 1-5, staple is bool, patterns referenced exist, pattern templates only use canonical muscles.
Run:  py -3.14 validate_muscle_focus.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEIM = Path(__file__).resolve().parents[1] / "exercises.json"   # the repo's copy of HEIM's library
FOCUS = ROOT / "muscle-focus.json"

CANON = [
    "pec_major_clavicular", "pec_major_sternal", "pec_minor", "delt_anterior", "delt_lateral", "delt_posterior", "rotator_cuff",
    "teres_major", "lats", "traps_upper", "traps_middle", "traps_lower", "rhomboids", "levator_scapulae", "serratus_anterior",
    "erector_spinae", "quadratus_lumborum", "biceps_brachii", "brachialis", "brachioradialis", "triceps_brachii", "forearm_flexors",
    "forearm_extensors", "rectus_abdominis", "obliques", "transversus_abdominis", "glute_max", "glute_med", "glute_min", "tfl",
    "hip_flexors", "rectus_femoris", "vastus_lateralis", "vastus_medialis", "vastus_intermedius", "adductors", "biceps_femoris",
    "semitendinosus", "semimembranosus", "gastrocnemius", "soleus", "tibialis_anterior", "sternocleidomastoid", "neck_extensors",
]
ROLES = {"primary", "secondary", "stabilizer", "stretched"}
REGIONS = {"chest", "shoulders", "arms", "back", "core", "hips", "legs", "neck"}


def main():
    heim = json.load(open(HEIM, encoding="utf-8"))
    doc = json.load(open(FOCUS, encoding="utf-8"))
    errors = []
    canon = set(CANON)

    # muscles block
    mus = doc["muscles"]
    if set(mus) != canon:
        errors.append(f"muscles block != canonical list: missing {canon - set(mus)}, extra {set(mus) - canon}")
    for mid, m in mus.items():
        for k in ("name", "latin", "region", "group"):
            if not m.get(k):
                errors.append(f"muscle {mid} missing {k}")
        if m.get("region") not in REGIONS:
            errors.append(f"muscle {mid} bad region {m.get('region')}")

    # patterns block
    for pid, p in doc["patterns"].items():
        bad = set(p["template"]) - canon
        if bad:
            errors.append(f"pattern {pid} uses non-canonical muscles {bad}")
        if len(p["template"]) < 3:
            errors.append(f"pattern {pid} has fewer than 3 muscles")

    # exercises block
    heim_ids = {h["id"]: h for h in heim}
    ex = doc["exercises"]
    missing = set(heim_ids) - set(ex)
    extra = set(ex) - set(heim_ids)
    if missing:
        errors.append(f"missing HEIM ids: {sorted(missing)}")
    if extra:
        errors.append(f"unknown exercise ids: {sorted(extra)}")

    used = set()
    for eid, e in ex.items():
        h = heim_ids.get(eid)
        if e["pattern"] not in doc["patterns"]:
            errors.append(f"{eid}: unknown pattern {e['pattern']}")
        if not (isinstance(e["commonness"], int) and 1 <= e["commonness"] <= 5):
            errors.append(f"{eid}: commonness out of range: {e['commonness']}")
        if not isinstance(e["staple"], bool):
            errors.append(f"{eid}: staple is not bool")
        ms = e["muscles"]
        if len(ms) < 3:
            errors.append(f"{eid}: only {len(ms)} muscles")
        ids = [m["id"] for m in ms]
        if len(ids) != len(set(ids)):
            errors.append(f"{eid}: duplicate muscle ids")
        for m in ms:
            used.add(m["id"])
            if m["id"] not in canon:
                errors.append(f"{eid}: non-canonical muscle {m['id']}")
            if not isinstance(m["pct"], int) or m["pct"] < 1:
                errors.append(f"{eid}: pct not a positive int for {m['id']}: {m['pct']!r}")
            if m["role"] not in ROLES:
                errors.append(f"{eid}: bad role {m['role']} for {m['id']}")
        total = sum(m["pct"] for m in ms)
        if total != 100:
            errors.append(f"{eid}: percentages sum to {total}")
        is_stretch = bool(h and h["stretch"])
        roles = {m["role"] for m in ms}
        if is_stretch and roles != {"stretched"}:
            errors.append(f"{eid}: stretch exercise has non-stretched roles {roles}")
        if not is_stretch and "stretched" in roles:
            errors.append(f"{eid}: non-stretch exercise uses role 'stretched'")
        top = max(ms, key=lambda m: m["pct"])
        expected = "stretched" if is_stretch else "primary"
        if top["role"] != expected:
            errors.append(f"{eid}: top muscle {top['id']} ({top['pct']}%) has role {top['role']}, expected {expected}")
        if not is_stretch and not any(m["role"] == "primary" for m in ms):
            errors.append(f"{eid}: no primary muscle")
        src = e.get("sources", {})
        if "fedb" not in src or "wg" not in src:
            errors.append(f"{eid}: sources missing fedb/wg keys")

    unused = canon - used
    print("=== muscle-focus.json validation ===")
    print(f"exercises: {len(ex)} (HEIM has {len(heim)})")
    print(f"patterns: {len(doc['patterns'])}, muscles: {len(mus)}, canonical ids used by at least one exercise: {len(used)}/{len(canon)}")
    if unused:
        print(f"canonical ids never used: {sorted(unused)}")
    print(f"stretch exercises: {sum(1 for h in heim if h['stretch'])}, staples: {sum(1 for e in ex.values() if e['staple'])}")
    print(f"fedb matched: {sum(1 for e in ex.values() if e['sources']['fedb'])}")
    if errors:
        print(f"\nFAILED with {len(errors)} error(s):")
        for er in errors:
            print("  - " + er)
        sys.exit(1)
    print("\nPASS: all 302 ids covered, all muscle ids canonical, all percentages sum to 100, roles valid, top muscle is primary/stretched.")


if __name__ == "__main__":
    main()
