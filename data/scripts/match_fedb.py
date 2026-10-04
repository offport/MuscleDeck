"""Fuzzy-match HEIM exercises to free-exercise-db entries by normalized name.
Prints candidate table for review; writes nothing. Used by build_muscle_focus.py."""
import json, re, difflib, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEIM = Path(__file__).resolve().parents[1] / "exercises.json"   # the repo's copy of HEIM's library
FEDB = ROOT / "sources" / "free-exercise-db-exercises.json"
WG = ROOT / "sources" / "workout-guide-manifest.json"

SYN = {
    "bicep": "biceps", "tricep": "triceps", "pushup": "push up", "pushups": "push up",
    "push-up": "push up", "pullup": "pull up", "pullups": "pull up", "chinup": "chin up",
    "chinups": "chin up", "dumbbells": "dumbbell", "kettlebells": "kettlebell",
    "raises": "raise", "curls": "curl", "rows": "row", "lunges": "lunge", "squats": "squat",
    "presses": "press", "extensions": "extension", "pulldowns": "pulldown", "crunches": "crunch",
    "dips": "dip", "shrugs": "shrug", "swings": "swing", "twists": "twist", "kicks": "kick",
    "planks": "plank", "ups": "up", "flys": "fly", "flyes": "fly", "flies": "fly",
    "skullcrusher": "skull crusher", "skullcrushers": "skull crusher", "hyperextensions": "hyperextension",
    "deadlifts": "deadlift", "thrusts": "thrust", "bridges": "bridge", "walks": "walk",
    "climbers": "climber", "jacks": "jack", "burpees": "burpee", "carries": "carry",
    "hangs": "hang", "stretches": "stretch", "hops": "hop", "shuffles": "shuffle",
    "ez": "ez", "e-z": "ez", "t-bar": "t bar", "v-up": "v up", "l-sit": "l sit",
}

def norm(s: str) -> str:
    s = s.lower()
    s = s.replace("'", "").replace("\u2019", "")
    s = re.sub(r"[()/,:]", " ", s)
    # keep hyphenated tokens for synonym lookup first
    toks = []
    for t in s.split():
        t = SYN.get(t, t)
        toks.append(t)
    s = " ".join(toks)
    s = s.replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = [SYN.get(t, t) for t in s.split()]
    return " ".join(toks)

def score(a: str, b: str) -> float:
    ta, tb = set(a.split()), set(b.split())
    if not ta or not tb:
        return 0.0
    jacc = len(ta & tb) / len(ta | tb)
    seq = difflib.SequenceMatcher(None, a, b).ratio()
    # a contained entirely in b (b has extra qualifiers) counts for a lot
    contain = 1.0 if ta <= tb else (0.85 if tb <= ta else 0.0)
    return round(0.4 * jacc + 0.35 * seq + 0.25 * contain, 3)

def load():
    heim = json.load(open(HEIM, encoding="utf-8"))
    fedb = json.load(open(FEDB, encoding="utf-8"))
    wg = json.load(open(WG, encoding="utf-8"))
    return heim, fedb, wg

def candidates(heim, fedb, n=3):
    fn = [(e, norm(e["name"])) for e in fedb]
    out = {}
    for h in heim:
        hn = norm(h["name"])
        scored = sorted(((score(hn, en), e) for e, en in fn), key=lambda x: -x[0])
        out[h["id"]] = (hn, scored[:n])
    return out

if __name__ == "__main__":
    heim, fedb, wg = load()
    wgslugs = {w["slug"] for w in wg}
    print("WG slug == HEIM id for", sum(h["id"] in wgslugs for h in heim), "of", len(heim))
    cands = candidates(heim, fedb)
    for h in heim:
        hn, top = cands[h["id"]]
        line = f"{h['id']:40s} [{h['muscle']:10s}] "
        for sc, e in top:
            line += f" | {sc:.2f} {e['name']} ({'/'.join(e['primaryMuscles'])})"
        print(line)
