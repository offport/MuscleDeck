#!/usr/bin/env python3
"""export_mh.py - write the MakeHuman macro body as a compact web bundle for Three.js.

Output (default assets/makehuman/):
    body.json      index + metadata: vertex groups, byte layout of body.bin, the list of targets
                   (name, group, factor keywords, count, byteOffset into targets.bin, int16 scale),
                   the factor formulas as data, source + license.
    body.bin       float32 positions [n_verts*3]  then  uint16 triangles [n_tris*3]  then uint16 quads [n_quads*4]
    targets.bin    per target: uint16 idx[count]  then  int16 delta[count*3] (xyz interleaved);
                   delta_dm = int16 * scale  (scale = max|delta| / 32767 per target)
    skeleton.json  default skeleton (bones, parents, joint vertex lists, planes) + normalised vertex weights
    *.gz           pre-compressed siblings (server.py serves them when the browser accepts gzip)
    preview/*.obj  (with --previews) five check models

Browser blend (same maths as mh_body.MHBody.shape):
    f = factors(sliders)                      # formulas in body.json "factors"
    pos = base.slice()
    for t of targets:
        w = t.factors.reduce((p, k) => p * f[k], 1); if (w === 0) continue
        for k: pos[3*idx[k]+c] += w * t.scale * delta[3*k+c]

Usage:
    py -3.14 tools/export_mh.py                      # adults only (ages young,old) -> ~17 MB targets.bin
    py -3.14 tools/export_mh.py --ages all           # also baby + child targets
    py -3.14 tools/export_mh.py --dry-run --ages all # just report sizes
    py -3.14 tools/export_mh.py --previews           # also write assets/makehuman/preview/*.obj
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh_body  # noqa: E402

FORMAT = "muscledeck.mhbody/1"
ALL_AGES = ["baby", "child", "young", "old"]

PREVIEWS = [
    # name, kwargs (everything else 0.5 / ethnic 1/3)
    ("average_male", dict(gender=1.0)),
    ("average_female", dict(gender=0.0)),
    ("male_muscle1.0_weight0.3", dict(gender=1.0, muscle=1.0, weight=0.3)),
    ("male_weight1.0_muscle0.2", dict(gender=1.0, weight=1.0, muscle=0.2)),
    ("tall_female_height1.0", dict(gender=0.0, height=1.0)),
]


def gz_size(data: bytes) -> int:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as g:
        g.write(data)
    return buf.tell()


def write_gz(path: str, data: bytes):
    with gzip.GzipFile(path + ".gz", mode="wb", compresslevel=9, mtime=0) as g:
        g.write(data)


QUANT_FLOOR_DM = 0.001  # 0.1 mm: coarser steps compress much better (gz 12 MB -> 4.7 MB) and are invisible


def pack_targets(body: mh_body.MHBody, quant_floor_dm=QUANT_FLOOR_DM):
    """-> (bytes, list of index records, max quantisation step in mm).

    Per target (all little-endian, 2-byte aligned):
        uint16 didx[count]   vertex index deltas: idx[k] = idx[k-1] + didx[k]  (idx[-1] = 0)
        int16  dx[count], dy[count], dz[count]   (planar)  delta_dm = int16 * scale
    scale = max(quant_floor_dm, max|delta| / 32767).  Indices in each .target are ascending.
    """
    chunks, records = [], []
    offset = 0
    max_step = 0.0
    for name in sorted(body.targets):
        idx, dl = body.targets[name]
        n = len(idx)
        if n == 0:
            continue  # the eight *-averagemuscle-averageweight universal targets are empty
        order = np.argsort(idx, kind="stable")
        idx, dl = idx[order], dl[order]
        if len(idx) > 1 and (np.diff(idx) <= 0).any():
            raise ValueError(f"duplicate vertex index in target {name}")
        amax = float(np.abs(dl).max())
        scale = max(quant_floor_dm, amax / 32767.0) if amax > 0 else 1.0
        q = np.clip(np.rint(dl / scale), -32767, 32767).astype("<i2")
        if idx.max() > 65535:
            raise ValueError("vertex index does not fit uint16")
        didx = np.diff(idx.astype(np.int64), prepend=0)
        b_idx = didx.astype("<u2").tobytes()
        b_dl = np.ascontiguousarray(q.T).tobytes()  # planar: all x, then all y, then all z
        chunks.append(b_idx)
        chunks.append(b_dl)
        records.append({
            "name": name, "group": body.target_groups[name], "factors": body.target_factors[name],
            "count": int(n), "byteOffset": int(offset), "scale": float(scale),
            "maxAbsDm": round(amax, 5),
        })
        offset += len(b_idx) + len(b_dl)
        max_step = max(max_step, scale * 100.0)  # dm -> mm
    return b"".join(chunks), records, max_step


def pack_mesh(body: mh_body.MHBody):
    pos = body.base.astype("<f4").tobytes()
    tris = body.triangles
    quads = body.quads
    tri_dtype = "<u2" if tris.max() <= 65535 else "<u4"
    b_tris = tris.astype(tri_dtype).tobytes()
    b_quads = quads.astype("<u2").tobytes()
    layout = {
        "file": "body.bin",
        "positions": {"byteOffset": 0, "dtype": "float32", "count": int(len(body.base)), "components": 3},
        "triangles": {"byteOffset": len(pos), "dtype": "uint16" if tri_dtype == "<u2" else "uint32",
                      "count": int(len(tris)), "components": 3},
        "quads": {"byteOffset": len(pos) + len(b_tris), "dtype": "uint16", "count": int(len(quads)), "components": 4},
    }
    return pos + b_tris + b_quads, layout


def skeleton_json(body: mh_body.MHBody):
    sk = body.skeleton
    if not sk:
        return None
    rest = body.joint_positions(body.base)
    bones = {}
    missing = []
    for b, d in sk["bones"].items():
        # joints defined only on dropped helper vertices (tongue) have no rest position
        rh = rest.get(d["head"])
        rt = rest.get(d["tail"])
        if rh is None or rt is None:
            missing.append(b)
        bones[b] = {
            "parent": d["parent"], "head": d["head"], "tail": d["tail"], "rotation_plane": d.get("rotation_plane"),
            "rest_head": [round(float(x), 5) for x in rh] if rh is not None else None,
            "rest_tail": [round(float(x), 5) for x in rt] if rt is not None else None,
        }
    if missing:
        print("bones without joint vertices in the export (helper geometry dropped):", ", ".join(missing))
    weights = {}
    n_pairs = 0
    for b, (idx, val) in sk["weights"].items():
        order = np.argsort(idx)
        weights[b] = [[int(i), round(float(w), 4)] for i, w in zip(idx[order], val[order]) if w >= 1e-4]
        n_pairs += len(weights[b])
    return {
        "format": FORMAT + "/skeleton",
        "name": sk.get("name"), "version": sk.get("version"), "license": sk.get("license"),
        "copyright": sk.get("copyright"), "description": sk.get("description"),
        "weights_meta": sk.get("weights_meta"),
        "units": "dm", "indexing": "export indexing of body.json (body 0..n_body-1, then joint cubes)",
        "notes": [
            "joint position = mean of the listed vertices of the CURRENT (morphed) mesh, as in MakeHuman Skeleton.getJointPosition",
            "rest_head / rest_tail are for the unmorphed base.obj (gender 0.5, no ethnic blend)",
            "weights are normalised per vertex (sum over bones = 1) and restricted to exported vertices",
            "rotation_plane names three joints whose plane defines the bone roll (see MakeHuman shared/skeleton.py)",
        ],
        "bone_count": len(bones), "weight_pairs": n_pairs,
        "bones": bones, "joints": sk["joints"], "planes": sk.get("planes", {}), "weights": weights,
    }


ARM_STEPS = [  # same order as MHBody.pose_arms_down: per side, upper arm first, then forearm on the updated mesh
    {"side": "L", "segment": "upper", "pivot": "shoulder", "aim": "elbow"},
    {"side": "L", "segment": "lower", "pivot": "elbow", "aim": "wrist"},
    {"side": "R", "segment": "upper", "pivot": "shoulder", "aim": "elbow"},
    {"side": "R", "segment": "lower", "pivot": "elbow", "aim": "wrist"},
]


def arms_json(body: mh_body.MHBody):
    """Everything a JS port of MHBody.pose_arms_down needs, in export vertex indexing (see README)."""
    sk = body.skeleton
    if not sk:
        return None
    sides = {}
    for side in ("L", "R"):
        up, lo, wr = f"upperarm01.{side}", f"lowerarm01.{side}", f"wrist.{side}"
        joints = {
            "shoulder": sk["bones"][up]["head"],   # upperarm01 head  = rotation centre of the upper arm
            "elbow": sk["bones"][lo]["head"],      # lowerarm01 head  = aim of step 1, rotation centre of step 2
            "wrist": sk["bones"][wr]["tail"],      # wrist tail       = aim of step 2
        }
        entry = {}
        for jname, joint in joints.items():
            entry[jname] = {"joint": joint, "idx": [int(i) for i in sk["joints"][joint]]}
        for seg, bone in (("upper", up), ("lower", lo)):
            w = body.subtree_weight(bone)
            idx = np.nonzero(w > 0)[0]
            entry[seg] = {"bone": bone, "bones": body.bone_subtree(bone), "count": int(len(idx)),
                          "idx": [int(i) for i in idx], "w": [round(float(x), 6) for x in w[idx]]}
        sides[side] = entry
    rest = body.arm_angles_deg(body.base)
    return {
        "format": FORMAT + "/arms",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "units": "dm",
        "indexing": "export vertex indexing of body.json (body 0..n_body-1, then the joint cubes); positions must be the MORPHED mesh (after blending the targets)",
        "down": [0.0, -1.0, 0.0],
        "steps": ARM_STEPS,
        "recipe": [
            "Apply the steps in the listed order, in place on the morphed positions (L upper, L lower, R upper, R lower).",
            "For a step: a = mean position of sides[side][pivot].idx and b = mean position of sides[side][aim].idx, both read from the CURRENT positions (so the lower step sees the elbow and wrist already moved by the upper step).",
            "R = minimal rotation taking unit(b - a) onto 'down' (0,-1,0), Rodrigues: v = u x d, s = |v|, c = u.d; if s < 1e-12 then R = I when c > 0, else a 180-degree rotation about any axis perpendicular to u (pick p = (1,0,0) if |u.x| < 0.9 else (0,1,0), axis = unit(u x p), R = I + 2*K*K); otherwise R = I + K + K*K*(1 - c)/(s*s) with K = [[0,-v2,v1],[v2,0,-v0],[-v1,v0,0]].",
            "For every (i, w) of sides[side][segment]: p_i <- p_i + w * (R (p_i - a) + a - p_i). w is the summed, per-vertex normalised skin weight of the segment bone and all its descendants (exact linear-blend skinning for a single rotated joint; w == 1 means rigid).",
            "The joint-cube vertices (indices >= bodyVertexCount) are weighted too, so the elbow/wrist joint positions move with the arm and the second step is computed from the moved elbow.",
            "Target direction is world -Y (straight down), not 'along the body'; the arm therefore hangs vertically regardless of the torso lean.",
            "Hand roll is NOT controlled: the minimal rotation leaves whatever roll about the arm axis it produces (on the base mesh the palms end up facing roughly inwards/backwards). To set it, add a third rotation about unit(wrist - elbow) using the lower weights (not part of this recipe).",
            "Applying two joints sequentially on already-deformed vertices is the usual parent->child LBS approximation; vertices with 0 < w < 1 near the shoulder stretch slightly.",
        ],
        "restAnglesDeg": {s: {k: v for k, v in r.items() if k.endswith("vertical") or k.endswith("plane")} for s, r in rest.items()},
        "sides": sides,
    }


def build_index(body: mh_body.MHBody, mesh_layout, records, ages, sizes):
    cats = {c: v for c, v in mh_body.CATEGORIES}
    return {
        "format": FORMAT,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "generator": "tools/export_mh.py",
        "source": {
            "project": "MakeHuman 1.2 (makehumancommunity)",
            "repo": body.source_info.get("repo", "https://github.com/makehumancommunity/makehuman"),
            "commit": body.source_info.get("commit"),
            "files": ["makehuman/data/3dobjs/base.obj", "makehuman/data/targets/macrodetails/**/*.target",
                      "makehuman/data/rigs/default.mhskel", "makehuman/data/rigs/default_weights.mhw",
                      "makehuman/data/modifiers/modeling_modifiers.json"],
            "license": "CC0 1.0 Universal (all MakeHuman bundled assets, see LICENSE.ASSETS.md in the repo)",
            "basemesh": "hm08",
        },
        "units": "dm", "unitsNote": "MakeHuman units are decimetres: multiply by 0.1 for metres, 10 for cm. Y up, +Z front, +X = model's left.",
        "restPose": "A-pose: upper arms ~40 deg from vertical in the frontal plane, forearms bent ~47 deg forward (hands in front of the hips); legs straight, feet flat at y = ymin.",
        "vertexCount": int(body.n_verts), "bodyVertexCount": int(body.n_body),
        "vertexGroups": body.groups,
        "vertexGroupsNote": "faces reference only 'body'. 'joint-cubes' are the 124 MakeHuman joint helper cubes (8 verts each) kept so skeleton joint centres can be computed from the morphed mesh; they are not drawn.",
        "triangleCount": int(2 * len(body.quads)), "quadCount": int(len(body.quads)),
        "mesh": mesh_layout,
        "baseHeightCm": round(body.height_cm(body.base), 2),
        "defaults": {"gender": 0.5, "age": 0.5, "muscle": 0.5, "weight": 0.5, "height": 0.5, "proportions": 0.5,
                     "african": 1 / 3, "asian": 1 / 3, "caucasian": 1 / 3},
        "factors": {
            "categories": cats,
            "formulas": {
                "male": "gender", "female": "1 - gender",
                "baby": "age < 0.5 ? max(0, 1 - age*5.333) : 0",
                "young": "age < 0.5 ? max(0, (age - 0.1875)*3.2) : 1 - max(0, age*2 - 1)",
                "child": "age < 0.5 ? max(0, min(1, 5.333*age) - young) : 0",
                "old": "age < 0.5 ? 0 : max(0, age*2 - 1)",
                "maxmuscle": "max(0, muscle*2 - 1)", "minmuscle": "max(0, 1 - muscle*2)", "averagemuscle": "1 - maxmuscle - minmuscle",
                "maxweight": "max(0, weight*2 - 1)", "minweight": "max(0, 1 - weight*2)", "averageweight": "1 - maxweight - minweight",
                "maxheight": "max(0, height*2 - 1)", "minheight": "max(0, 1 - height*2)", "averageheight": "1 - max(maxheight, minheight)",
                "idealproportions": "max(0, proportions*2 - 1)", "uncommonproportions": "max(0, 1 - proportions*2)",
                "regularproportions": "1 - max(idealproportions, uncommonproportions)",
                "african|asian|caucasian": "the three ethnic sliders normalised to sum 1 (default 1/3 each)",
            },
            "targetWeight": "product of f[k] for k in target.factors; vertices = base + sum(w_t * scale_t * delta_t)",
            "realWorld": {
                "ageYears": "age < 0.5 ? 1 + 48*age : 25 + 130*(age - 0.5)   (1 y .. 25 y .. 90 y)",
                "heightCm": "measured: 10 * (max_y - min_y) of body vertices (no closed formula in MakeHuman)",
                "weightPercent": "50 + 100*weight  (MakeHuman UI label, 50%..150%)",
                "musclePercent": "100*muscle",
                "weightKg": "Mosteller inverse: BSA^2 * 3600 / heightCm with BSA = body surface area in m^2",
            },
        },
        "macroGroups": mh_body.MACRO_GROUPS,
        "agesIncluded": ages,
        "targets": {"file": "targets.bin", "count": len(records),
                    "layout": "per target at byteOffset: uint16 didx[count] (idx[k] = idx[k-1] + didx[k], idx[-1]=0), "
                              "then int16 dx[count], dy[count], dz[count] (planar); delta_dm = int16 * scale; little-endian",
                    "quantisationFloorDm": QUANT_FLOOR_DM,
                    "entries": int(sum(r["count"] for r in records)), "list": records},
        "skeleton": {"file": "skeleton.json"},
        "sizes": sizes,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--src", default=None, help="raw MakeHuman data (default assets/_src/makehuman)")
    ap.add_argument("--out", default=mh_body.DEFAULT_EXPORT)
    ap.add_argument("--ages", default="young,old", help="comma list of baby,child,young,old or 'all'")
    ap.add_argument("--dry-run", action="store_true", help="compute and print sizes only")
    ap.add_argument("--previews", action="store_true", help="write preview/*.obj")
    ap.add_argument("--no-gz", action="store_true")
    a = ap.parse_args(argv)

    ages = ALL_AGES if a.ages.strip().lower() == "all" else [s.strip() for s in a.ages.split(",") if s.strip()]
    t0 = time.time()
    body = mh_body.MHBody.from_source(a.src, ages=ages, verbose=True)
    print(f"loaded in {time.time() - t0:.1f}s: {json.dumps(body.info())}")

    mesh_bytes, mesh_layout = pack_mesh(body)
    tgt_bytes, records, max_step_mm = pack_targets(body)
    skel = skeleton_json(body)
    skel_bytes = json.dumps(skel, separators=(",", ":")).encode("utf-8") if skel else b""

    sizes = {
        "body.bin": len(mesh_bytes), "body.bin.gz": gz_size(mesh_bytes),
        "targets.bin": len(tgt_bytes), "targets.bin.gz": gz_size(tgt_bytes),
        "skeleton.json": len(skel_bytes), "skeleton.json.gz": gz_size(skel_bytes) if skel_bytes else 0,
        "maxQuantisationStepMm": round(max_step_mm, 4),
    }
    index = build_index(body, mesh_layout, records, ages, sizes)
    idx_bytes = json.dumps(index, indent=1).encode("utf-8")
    sizes["body.json"] = len(idx_bytes)
    sizes["body.json.gz"] = gz_size(idx_bytes)
    index["sizes"] = sizes
    idx_bytes = json.dumps(index, indent=1).encode("utf-8")

    total = sizes["body.bin"] + sizes["targets.bin"] + sizes["skeleton.json"] + sizes["body.json"]
    total_gz = sizes["body.bin.gz"] + sizes["targets.bin.gz"] + sizes["skeleton.json.gz"] + sizes["body.json.gz"]
    print(f"ages={ages} targets={len(records)} entries={index['targets']['entries']:,}")
    for k in ("body.json", "body.bin", "targets.bin", "skeleton.json"):
        print(f"  {k:14s} {sizes[k]:>12,} B   gz {sizes[k + '.gz']:>12,} B")
    print(f"  {'TOTAL':14s} {total:>12,} B   gz {total_gz:>12,} B   ({total / 1e6:.1f} MB / {total_gz / 1e6:.1f} MB gz)")
    print(f"  max int16 quantisation step: {max_step_mm:.4f} mm")
    if a.dry_run:
        return

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "body.bin"), "wb") as fh:
        fh.write(mesh_bytes)
    with open(os.path.join(a.out, "targets.bin"), "wb") as fh:
        fh.write(tgt_bytes)
    with open(os.path.join(a.out, "body.json"), "wb") as fh:
        fh.write(idx_bytes)
    if skel_bytes:
        with open(os.path.join(a.out, "skeleton.json"), "wb") as fh:
            fh.write(skel_bytes)
    arms = arms_json(body)
    arms_bytes = json.dumps(arms, separators=(",", ":")).encode("utf-8") if arms else b""
    if arms_bytes:
        with open(os.path.join(a.out, "arms.json"), "wb") as fh:
            fh.write(arms_bytes)
        print(f"  {'arms.json':14s} {len(arms_bytes):>12,} B   gz {gz_size(arms_bytes):>12,} B   "
              f"(weights: " + ", ".join(f"{s} {seg} {arms['sides'][s][seg]['count']}" for s in 'LR' for seg in ('upper', 'lower')) + ")")
    if not a.no_gz:
        write_gz(os.path.join(a.out, "body.bin"), mesh_bytes)
        write_gz(os.path.join(a.out, "targets.bin"), tgt_bytes)
        write_gz(os.path.join(a.out, "body.json"), idx_bytes)
        if skel_bytes:
            write_gz(os.path.join(a.out, "skeleton.json"), skel_bytes)
        if arms_bytes:
            write_gz(os.path.join(a.out, "arms.json"), arms_bytes)
    # legs.json and the landmark "joints" in body.json come from the exported skeleton (same recipe as
    # arms.json); tools/legs_from_skeleton.py also rebuilds them without the sources
    try:
        import legs_from_skeleton
        legs_from_skeleton.main()
    except Exception as e:  # noqa: BLE001
        print(f"  legs.json / joints not written: {e}")
    print("wrote", a.out)

    if a.previews:
        pdir = os.path.join(a.out, "preview")
        os.makedirs(pdir, exist_ok=True)
        rows = []
        for name, kw in PREVIEWS:
            v = body.shape(**kw)
            lo, hi = body.bbox(v)
            h = body.height_cm(v)
            body.write_obj(os.path.join(pdir, name + ".obj"), v, comment=f"params {kw}; height {h:.1f} cm")
            rows.append((name, kw, lo, hi, h, body.weight_kg_mosteller(v)))
        # bonus: the average male with the arms LBS-rotated down to the sides
        v = body.pose_arms_down(body.shape(gender=1.0))
        body.write_obj(os.path.join(pdir, "average_male_arms_down.obj"), v, comment="pose_arms_down() LBS preview")
        print("previews (dm bbox, body group only):")
        for name, kw, lo, hi, h, kg in rows:
            print(f"  {name:28s} min {np.round(lo, 3).tolist()} max {np.round(hi, 3).tolist()}  "
                  f"height {h:6.1f} cm  width {10 * (hi[0] - lo[0]):5.1f} cm  depth {10 * (hi[2] - lo[2]):4.1f} cm  ~{kg:5.1f} kg")
        print(f"  body group: {body.n_body} vertices, {len(body.quads)} quads = {2 * len(body.quads)} triangles")


if __name__ == "__main__":
    main()
