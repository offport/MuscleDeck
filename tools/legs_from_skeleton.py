#!/usr/bin/env python3
"""Derive two things from the exported assets/makehuman/skeleton.json, without the MakeHuman sources:

  assets/makehuman/legs.json   the leg chains (hip -> knee -> ankle per side, with summed subtree skin
                               weights), the same shape as arms.json, so body.js can pose the skin's
                               legs along the anatomy's femur and tibia the way it poses the arms
  assets/makehuman/body.json   gains "joints": the landmark joint cubes (head top, neck, shoulders,
                               hips, knees, ankles, pelvis...) so body.js can report where the skin's
                               joints are and scene.js can map the anatomy onto them band by band

export_mh.py writes the same when it runs with the sources; this is the offline rebuild.

    python tools/legs_from_skeleton.py
"""
import gzip
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MH = os.path.join(ROOT, "assets", "makehuman")

LANDMARKS = [
    "head____tail", "head____head", "neck01____head", "neck01____tail",
    "clavicle.L____tail", "clavicle.R____tail", "upperarm01.L____head", "upperarm01.R____head",
    "lowerarm01.L____head", "lowerarm01.R____head", "wrist.L____head", "wrist.R____head", "wrist.L____tail", "wrist.R____tail",
    "finger1-3.L____tail", "finger1-3.R____tail", "finger3-3.L____tail", "finger3-3.R____tail",   # thumb and middle fingertips
    "spine01____head", "root____tail", "upperleg01.L____head", "upperleg01.R____head",
    "lowerleg01.L____head", "lowerleg01.R____head", "foot.L____head", "foot.R____head", "foot.L____tail", "foot.R____tail",
]
LEG_STEPS = [  # per side, thigh first, then shin (with the foot) on the updated mesh - same scheme as arms.json
    {"side": "L", "segment": "upper", "pivot": "hip", "aim": "knee"},
    {"side": "L", "segment": "lower", "pivot": "knee", "aim": "ankle"},
    {"side": "R", "segment": "upper", "pivot": "hip", "aim": "knee"},
    {"side": "R", "segment": "lower", "pivot": "knee", "aim": "ankle"},
]


def load_json(path):
    gz = path + ".gz"
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    with gzip.open(gz, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, obj, compact=True):
    data = json.dumps(obj, separators=(",", ":") if compact else None, indent=None if compact else 1).encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(data)
    with open(path + ".gz", "wb") as fh:
        fh.write(gzip.compress(data, 9))
    return len(data)


def subtree(bones, root):
    out, stack = [], [root]
    while stack:
        b = stack.pop()
        out.append(b)
        stack.extend(sorted(n for n, e in bones.items() if e.get("parent") == b))
    return out


def subtree_weight(sk, root, n):
    w = [0.0] * n
    for b in subtree(sk["bones"], root):
        for i, x in sk["weights"].get(b, []):
            w[i] += x
    return [min(1.0, x) for x in w]


def legs_json(sk, n_verts):
    sides = {}
    for side in ("L", "R"):
        up, lo, ft = f"upperleg01.{side}", f"lowerleg01.{side}", f"foot.{side}"
        joints = {"hip": sk["bones"][up]["head"], "knee": sk["bones"][lo]["head"], "ankle": sk["bones"][ft]["head"]}
        entry = {name: {"joint": j, "idx": [int(i) for i in sk["joints"][j]]} for name, j in joints.items()}
        for seg, bone in (("upper", up), ("lower", lo)):
            w = subtree_weight(sk, bone, n_verts)
            idx = [i for i, x in enumerate(w) if x > 0]
            entry[seg] = {"bone": bone, "bones": subtree(sk["bones"], bone), "count": len(idx), "idx": idx, "w": [round(w[i], 6) for i in idx]}
        sides[side] = entry
    return {
        "format": "muscledeck.mhbody/1/legs",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "generator": "tools/legs_from_skeleton.py",
        "units": "dm",
        "indexing": "export vertex indexing of body.json (body 0..n_body-1, then the joint cubes); positions must be the MORPHED mesh",
        "down": [0.0, -1.0, 0.0],
        "steps": LEG_STEPS,
        "recipe": [
            "Same recipe as arms.json: for each step a = mean of sides[side][pivot].idx, b = mean of sides[side][aim].idx on the CURRENT positions;",
            "R = minimal rotation taking unit(b - a) onto the target direction (default 'down'); p_i <- p_i + w_i * (R (p_i - a) + a - p_i).",
            "The lower segment's weights include the foot and toes, so the foot travels rigidly with the shin.",
            "MakeHuman's base mesh stands with the legs splayed (knees ~15 cm, ankles ~20 cm off the midline); the anatomy stands feet together, so MuscleDeck aims each leg along the anatomy's femur and tibia.",
        ],
        "sides": sides,
    }


HAND_STEPS = [{"side": "L", "segment": "hand", "pivot": "wrist", "aim": "tip"}, {"side": "R", "segment": "hand", "pivot": "wrist", "aim": "tip"}]


def hands_json(sk, n_verts):
    """One-segment chain per hand: wrist joint -> middle fingertip, weights = the wrist bone's subtree (metacarpals, fingers)."""
    sides = {}
    for side in ("L", "R"):
        wr = f"wrist.{side}"
        entry = {"wrist": {"joint": sk["bones"][wr]["head"], "idx": [int(i) for i in sk["joints"][sk["bones"][wr]["head"]]]},
                 "tip": {"joint": f"finger3-3.{side}____tail", "idx": [int(i) for i in sk["joints"][f"finger3-3.{side}____tail"]]}}
        w = subtree_weight(sk, wr, n_verts)
        idx = [i for i, x in enumerate(w) if x > 0]
        entry["hand"] = {"bone": wr, "bones": subtree(sk["bones"], wr), "count": len(idx), "idx": idx, "w": [round(w[i], 6) for i in idx]}
        sides[side] = entry
    return {"format": "muscledeck.mhbody/1/hands", "generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "generator": "tools/legs_from_skeleton.py", "units": "dm",
            "indexing": "export vertex indexing of body.json (body 0..n_body-1, then the joint cubes); positions must be the MORPHED mesh",
            "down": [0.0, -1.0, 0.0], "steps": HAND_STEPS,
            "recipe": ["Same recipe as arms.json, one step per side: aim unit(tip - wrist) at the target (the anatomy's carpal -> middle fingertip direction), after the arm pose and the forearm roll."],
            "sides": sides}


def main():
    sk = load_json(os.path.join(MH, "skeleton.json"))
    body = load_json(os.path.join(MH, "body.json"))
    n = int(body["vertexCount"])
    legs = legs_json(sk, n)
    size = write_json(os.path.join(MH, "legs.json"), legs)
    print(f"legs.json {size:,} B  (" + ", ".join(f"{s} {seg} {legs['sides'][s][seg]['count']}" for s in "LR" for seg in ("upper", "lower")) + ")")
    hands = hands_json(sk, n)
    hsize = write_json(os.path.join(MH, "hands.json"), hands)
    print(f"hands.json {hsize:,} B  (" + ", ".join(f"{s} hand {hands['sides'][s]['hand']['count']}" for s in "LR") + ")")
    body["hands"] = {"file": "hands.json"}
    body.setdefault("sizes", {})["hands.json"] = hsize
    body["sizes"]["hands.json.gz"] = os.path.getsize(os.path.join(MH, "hands.json.gz"))
    missing = [j for j in LANDMARKS if j not in sk["joints"]]
    if missing:
        raise SystemExit("joints missing from skeleton.json: " + ", ".join(missing))
    body["joints"] = {j: [int(i) for i in sk["joints"][j]] for j in LANDMARKS}
    body["jointsNote"] = "landmark joint cubes (8 vertex indices each, export indexing): joint position = mean of the listed vertices of the morphed mesh; see tools/legs_from_skeleton.py"
    body["legs"] = {"file": "legs.json"}
    body.setdefault("sizes", {})["legs.json"] = size
    body["sizes"]["legs.json.gz"] = os.path.getsize(os.path.join(MH, "legs.json.gz"))
    bsize = write_json(os.path.join(MH, "body.json"), body, compact=False)
    print(f"body.json {bsize:,} B with {len(body['joints'])} landmark joints")


if __name__ == "__main__":
    main()
