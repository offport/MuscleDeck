#!/usr/bin/env python3
"""build_anatomy.py — assemble assets/anatomy/ for the app.

Source: Z-Anatomy (CC BY-SA 4.0; itself derived from BodyParts3D, CC BY-SA 2.1 JP), as the
full-resolution glTF exports found in the flesh-and-bone repository (models/muscular.glb,
models/skeletal.glb: Blender glTF export, apply-modifiers, Y-up metres, Draco level 6; every
node name matches the Z-Anatomy object list verbatim; no decimation). Those two files are
copied as they are; this script only READS their JSON chunk for the node names and writes
index.json, which maps every mesh node to a layer, a side and a canonical muscle id.

    py -3.14 tools/build_anatomy.py [--src <flesh-and-bone clone>]

Mapping rules live in RULES below (regexes on the lower-cased base name, side suffix
removed). Structures whose source material is connective (fascia, bursa, ligament, tendon,
retinaculum, sheath...) get kind "connective" and no muscle id: the app hides them by
default because they cover the muscles. Muscles that no exercise trains directly (face,
larynx, hand intrinsics, deep hip rotators...) keep kind "muscle" with muscle null: they are
drawn and labelled, just never highlighted.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "anatomy")
# a clone of github.com/jeremyspm/flesh-and-bone next to this repo (or pass --src)
SRC_DEFAULT = os.path.normpath(os.path.join(ROOT, "..", "flesh-and-bone"))

ATTRIBUTION = ("Z-Anatomy - The libre 3D atlas of anatomy - CC-BY-SA 4.0 (z-anatomy.com), derived from "
               "BodyParts3D - The Database Center for Life Science - CC-BY-SA 2.1 Japan. Full-resolution glTF "
               "export as published in github.com/jeremyspm/flesh-and-bone (models/muscular.glb, models/skeletal.glb).")

CONNECTIVE_MATERIALS = {"Fascia", "Bursa", "Ligament", "Tendon", "Articular capsule", "Cartilage"}
CONNECTIVE_WORDS = re.compile(r"fascia|bursa|ligament|tendon|retinaculum|aponeurosis|sheath|septum|arch\b|linea alba|"
                              r"iliotibial tract|tendinous|membrane|raphe|ring\b|tarsus\b", re.I)

# (regex, canonical id). First match wins; order matters.
RULES = [
    # chest
    (r"clavicular head of pectoralis major", "pec_major_clavicular"),
    (r"(sternocostal|abdominal) (head|part) of pectoralis major", "pec_major_sternal"),
    (r"pectoralis major", "pec_major_sternal"),
    (r"pectoralis minor", "pec_minor"),
    (r"serratus anterior", "serratus_anterior"),
    # shoulder
    (r"clavicular part of deltoid", "delt_anterior"),
    (r"acromial part of deltoid", "delt_lateral"),
    (r"spinal part of deltoid", "delt_posterior"),
    (r"^deltoid muscle", "delt_lateral"),
    (r"supraspinatus|infraspinatus|teres minor|subscapularis", "rotator_cuff"),
    (r"teres major", "teres_major"),
    # back
    (r"latissimus dorsi", "lats"),
    (r"descending part of trapezius", "traps_upper"),
    (r"transverse part of trapezius", "traps_middle"),
    (r"ascending part of trapezius", "traps_lower"),
    (r"^trapezius muscle", "traps_middle"),
    (r"rhomboid", "rhomboids"),
    (r"levator scapulae", "levator_scapulae"),
    (r"quadratus lumborum", "quadratus_lumborum"),
    (r"(iliocostalis|longissimus|spinalis|multifidus|interspinales|intertransversarii|rotatores|semispinalis).*(lumborum|thoracis)", "erector_spinae"),
    (r"(iliocostalis|longissimus|spinalis|multifidus|interspinales|intertransversarii|rotatores|semispinalis).*(colli|cervicis|capitis)", "neck_extensors"),
    (r"splenius|rectus posterior (major|minor) capitis|obliquus (superior|inferior) capitis", "neck_extensors"),
    (r"^rotatores$", "erector_spinae"),
    (r"sternocleidomastoid", "sternocleidomastoid"),
    # arm
    (r"biceps brachii", "biceps_brachii"),
    (r"^brachialis", "brachialis"),
    (r"brachioradialis", "brachioradialis"),
    (r"triceps brachii|anconeus", "triceps_brachii"),
    (r"flexor carpi|palmaris longus|flexor digitorum superficialis|flexor digitorum profundus|flexor pollicis longus|pronator", "forearm_flexors"),
    (r"extensor carpi|extensor digitorum(?! (longus|brevis))|extensor digiti minimi|extensor indicis|extensor pollicis|abductor pollicis longus|supinator", "forearm_extensors"),
    # core
    (r"rectus abdominis|pyramidalis", "rectus_abdominis"),
    (r"(external|internal) abdominal oblique", "obliques"),
    (r"transversus abdominis", "transversus_abdominis"),
    # hips
    (r"gluteus maximus", "glute_max"),
    (r"gluteus medius", "glute_med"),
    (r"gluteus minimus", "glute_min"),
    (r"tensor (of )?fasciae? latae", "tfl"),
    (r"^iliacus|psoas major|psoas minor|^sartorius", "hip_flexors"),
    (r"adductor (longus|brevis|magnus|minimus)|gracilis|pectineus", "adductors"),
    # thigh
    (r"rectus femoris", "rectus_femoris"),
    (r"vastus lateralis", "vastus_lateralis"),
    (r"vastus medialis", "vastus_medialis"),
    (r"vastus intermedius|articularis genus", "vastus_intermedius"),
    (r"biceps femoris", "biceps_femoris"),
    (r"semitendinosus", "semitendinosus"),
    (r"semimembranosus", "semimembranosus"),
    # leg
    (r"gastrocnemius|plantaris", "gastrocnemius"),
    (r"^soleus", "soleus"),
    (r"tibialis anterior|extensor digitorum longus|extensor hallucis longus", "tibialis_anterior"),
]
RULES = [(re.compile(p, re.I), cid) for p, cid in RULES]

SIDE_RE = re.compile(r"\.(l|r)$", re.I)
# thin superficial sheets no exercise trains: drawn, but clicks and hover pass through to what is under them
PASSTHROUGH = {"Platysma"}


def read_glb_json(path):
    with open(path, "rb") as f:
        magic, version, length = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF":
            raise ValueError(path + ": not a GLB")
        clen, ctype = struct.unpack("<II", f.read(8))
        if ctype != 0x4E4F534A:
            raise ValueError(path + ": first chunk is not JSON")
        return json.loads(f.read(clen).decode("utf-8"))


def mesh_nodes(gltf):
    """Node names that carry a mesh (what GLTFLoader turns into Mesh/Group objects)."""
    out = []
    for n in gltf.get("nodes", []):
        if "mesh" in n and n.get("name"):
            out.append(n["name"])
    return out


def load_materials(src):
    """base name -> source material, from flesh-and-bone/docs/mesh-names/muscular.txt."""
    mats = {}
    p = os.path.join(src, "docs", "mesh-names", "muscular.txt")
    if not os.path.isfile(p):
        return mats
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or "\t" not in line:
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3:
                mats[parts[0].strip()] = parts[2].strip()
    return mats


def classify(name, layer, mats):
    base = SIDE_RE.sub("", name).strip()
    side = (SIDE_RE.search(name) or [None, "C"])[1].upper()
    if side not in ("L", "R"):
        side = "C"
    label = base.strip("()")
    if layer == "skeleton":
        return {"layer": "skeleton", "muscle": None, "side": side, "label": label, "kind": "bone"}
    mat = mats.get(base) or mats.get(label) or ""
    low = label.lower()
    connective = mat in CONNECTIVE_MATERIALS or bool(CONNECTIVE_WORDS.search(low))
    muscle = None
    if not connective:
        for rx, cid in RULES:
            if rx.search(low):
                muscle = cid
                break
    info = {"layer": "muscles", "muscle": muscle, "side": side, "label": label,
            "kind": "connective" if connective else "muscle", "material": mat or None}
    if label in PASSTHROUGH:
        info["pick"] = False
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=SRC_DEFAULT, help="flesh-and-bone clone (models/*.glb, docs/mesh-names/*.txt)")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    files = [("muscular.glb", "muscles"), ("skeletal.glb", "skeleton")]
    mats = load_materials(args.src)
    meshes, stats = {}, {"bone": 0, "muscle": 0, "connective": 0, "mapped": 0}
    unmapped = {}
    for fname, layer in files:
        src = os.path.join(args.src, "models", fname)
        dst = os.path.join(OUT, fname)
        if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copy2(src, dst)
        gltf = read_glb_json(dst)
        names = mesh_nodes(gltf)
        for n in names:
            info = classify(n, layer, mats)
            meshes[n] = info
            stats[info["kind"]] += 1
            if info["muscle"]:
                stats["mapped"] += 1
            elif info["kind"] == "muscle":
                unmapped.setdefault(info["label"], info.get("material"))
        print(f"{fname}: {len(names)} mesh nodes, {os.path.getsize(dst)/1e6:.1f} MB")

    index = {
        "version": 1, "units": "m", "up": "Y",
        "files": [f for f, _ in files],
        "attribution": ATTRIBUTION,
        "license": "CC BY-SA 4.0 (meshes); see assets/anatomy/ATTRIBUTION.md",
        "meshes": meshes,
    }
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=0, ensure_ascii=False)
    with open(os.path.join(OUT, "ATTRIBUTION.md"), "w", encoding="utf-8") as f:
        f.write("# Anatomy meshes\n\n" + ATTRIBUTION + "\n\nThe GLB files are redistributed unchanged under CC BY-SA 4.0; "
                "index.json (layer / side / canonical-muscle mapping) is this project's own and is CC BY-SA 4.0 as well.\n\n"
                "Required notices:\n\n- BodyParts3D - The Database Center for Life Science - CC-BY-SA 2.1 Japan\n"
                "- Z-Anatomy - The libre 3D atlas of anatomy - CC-BY-SA 4.0\n")
    by_id = {}
    for info in meshes.values():
        if info["muscle"]:
            by_id.setdefault(info["muscle"], set()).add(info["label"])
    print(f"\nnodes: {len(meshes)}  bones {stats['bone']}  muscles {stats['muscle']}  connective {stats['connective']}  "
          f"muscle nodes mapped to a canonical id: {stats['mapped']}  canonical ids covered: {len(by_id)}")
    print("\ncanonical id -> structures:")
    for cid in sorted(by_id):
        print(f"  {cid:24s} {', '.join(sorted(by_id[cid]))}")
    print(f"\nmuscle structures without a canonical id ({len(unmapped)}):")
    for lab in sorted(unmapped):
        print(f"  - {lab}  [{unmapped[lab]}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
