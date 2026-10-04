#!/usr/bin/env python3
"""mh_body.py - MakeHuman "macro" body shape in pure Python + numpy (no Blender, no MakeHuman).

Re-implements the part of MakeHuman 1.2 (apps/humanmodifier.py + apps/human.py + lib/targets.py)
that turns the six macro sliders  gender, age, muscle, weight, height, proportions  (all 0..1)
plus the three ethnic mix values into a weighted sum of the "macrodetails" morph targets:

    vertices = base + sum_t  w_t * delta_t
    w_t      = product of the factor values named in the target's file name

Example target  macrodetails/height/female-young-maxmuscle-minweight-maxheight.target
    w = female * young * maxmuscle * minweight * maxheight

where the factor values come from the sliders exactly as MakeHuman computes them
(see `macro_factors`).  Units are MakeHuman units = decimetres (1 unit = 10 cm), Y up,
+Z = front (the model faces +Z), X = model's left (+X is the model's left arm).

Data sources (see assets/makehuman/README.md):
    assets/_src/makehuman/3dobjs/base.obj           hm08 base mesh, 19158 verts, 18486 quads
    assets/_src/makehuman/targets/macrodetails/**   348 .target files (sparse "idx dx dy dz")
    assets/_src/makehuman/rigs/default.mhskel       default skeleton (163 bones)
    assets/_src/makehuman/rigs/default_weights.mhw  vertex weights for the default skeleton

The module can also run from the compact web export (assets/makehuman/body.json + .bin) via
`MHBody.from_export()`, so the 114 MB raw source is only needed to (re)build the export.

Public API
----------
    macro_factors(gender, age, muscle, weight, height, proportions, african, asian, caucasian) -> dict
    MHBody.from_source(src_dir=None, ages=None)      # raw MakeHuman data (slow first time, cached .npz)
    MHBody.from_export(export_dir=None)              # compact body.json/body.bin/targets.bin
    body.shape(gender=.5, age=.5, muscle=.5, weight=.5, height=.5, proportions=.5, **ethnic) -> (N,3)
    body.target_weights(**params) -> {target_name: weight}   (only non-zero)
    body.n_body, body.base, body.quads, body.triangles, body.groups, body.targets, body.target_factors
    body.height_cm(verts), body.bbox(verts), body.surface_area_m2(verts), body.weight_kg_mosteller(verts)
    body.joint_positions(verts), body.bone_head(verts, name), body.arm_angles_deg(verts)
    body.rotate_subtree(verts, bone, R, pivot=None)   # linear-blend-skinning of one joint rotation
    body.pose_arms_down(verts)                        # A-pose -> arms at the sides (anatomical position)
    body.write_obj(path, verts, triangles=False)
    body.age_years(age) / body.age_from_years(years)

Command line
------------
    py -3.14 tools/mh_body.py --info
    py -3.14 tools/mh_body.py --gender 1 --weight 0.8 --out preview.obj
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_SRC = os.path.join(REPO, "assets", "_src", "makehuman")
DEFAULT_EXPORT = os.path.join(REPO, "assets", "makehuman")

# --------------------------------------------------------------------------------------
# Macro variables (verbatim from makehuman/lib/targets.py `_cat_data`)
# --------------------------------------------------------------------------------------
CATEGORIES = [
    ("gender", ["male", "female"]),
    ("age", ["baby", "child", "young", "old"]),
    ("race", ["caucasian", "asian", "african"]),
    ("muscle", ["maxmuscle", "averagemuscle", "minmuscle"]),
    ("weight", ["minweight", "averageweight", "maxweight"]),
    ("height", ["minheight", "averageheight", "maxheight"]),
    ("breastsize", ["mincup", "averagecup", "maxcup"]),
    ("breastfirmness", ["minfirmness", "averagefirmness", "maxfirmness"]),
    ("bodyproportions", ["uncommonproportions", "regularproportions", "idealproportions"]),
]
VALUE_TO_CATEGORY = {v: c for c, vals in CATEGORIES for v in vals}

# The modifier groups of modeling_modifiers.json that the macro system uses and the slider
# ("macrovar") that controls each.  Group name == target folder/filename prefix joined by '-'.
MACRO_GROUPS = {
    "macrodetails": ["Gender", "Age", "African", "Asian", "Caucasian"],
    "macrodetails-universal": ["Muscle", "Weight"],
    "macrodetails-height": ["Height"],
    "macrodetails-proportions": ["BodyProportions"],
}

# Age mapping (apps/human.py): MIN_AGE=1, MID_AGE=25, MAX_AGE=90 years; age 0.5 == 25 years.
MIN_AGE, MID_AGE, MAX_AGE = 1.0, 25.0, 90.0

# Original base.obj vertex ranges (0-based, inclusive-exclusive) that we keep.
BODY_RANGE = (0, 13380)          # group "body": the skin surface (13380 verts, 13378 quads)
JOINT_CUBE_RANGE = (13606, 14598)  # 124 "joint-*" helper cubes, 8 verts each (skeleton joint centres)


def age_years(age: float) -> float:
    """MakeHuman age slider (0..1) -> years. 0 -> 1 y, 0.5 -> 25 y, 1 -> 90 y (piecewise linear)."""
    if age < 0.5:
        return MIN_AGE + (MID_AGE - MIN_AGE) * 2 * age
    return MID_AGE + (MAX_AGE - MID_AGE) * 2 * (age - 0.5)


def age_from_years(years: float) -> float:
    """Inverse of age_years."""
    years = float(min(max(years, MIN_AGE), MAX_AGE))
    if years < MID_AGE:
        return (years - MIN_AGE) / ((MID_AGE - MIN_AGE) * 2)
    return (years - MID_AGE) / ((MAX_AGE - MID_AGE) * 2) + 0.5


def macro_factors(gender=0.5, age=0.5, muscle=0.5, weight=0.5, height=0.5, proportions=0.5,
                  african=1.0 / 3, asian=1.0 / 3, caucasian=1.0 / 3) -> dict:
    """Slider values (0..1) -> factor values, exactly as apps/human.py `_set*Vals` does.

    Returns a dict {factor_name: value} for every keyword that can appear in a macro target
    file name.  A target's weight is the product of the values of the keywords in its name.
    """
    clamp = lambda v: float(min(1.0, max(0.0, v)))
    gender, age, muscle, weight, height, proportions = map(clamp, (gender, age, muscle, weight, height, proportions))
    f = {}
    # gender  (human._setGenderVals)
    f["male"] = gender
    f["female"] = 1.0 - gender
    # age  (human._setAgeVals) - breakpoints baby 0, child 0.1875, young 0.5, old 1.0
    if age < 0.5:
        f["old"] = 0.0
        f["baby"] = max(0.0, 1 - age * 5.333)              # 1/0.1875 ~ 5.333 (MakeHuman uses 5.333 literally)
        f["young"] = max(0.0, (age - 0.1875) * 3.2)        # 1/(0.5-0.1875) = 3.2
        f["child"] = max(0.0, min(1.0, 5.333 * age) - f["young"])
    else:
        f["child"] = 0.0
        f["baby"] = 0.0
        f["old"] = max(0.0, age * 2 - 1)
        f["young"] = 1 - f["old"]
    # muscle / weight  (human._setMuscleVals / _setWeightVals)
    f["maxmuscle"] = max(0.0, muscle * 2 - 1)
    f["minmuscle"] = max(0.0, 1 - muscle * 2)
    f["averagemuscle"] = 1 - (f["maxmuscle"] + f["minmuscle"])
    f["maxweight"] = max(0.0, weight * 2 - 1)
    f["minweight"] = max(0.0, 1 - weight * 2)
    f["averageweight"] = 1 - (f["maxweight"] + f["minweight"])
    # height  (human._setHeightVals)
    f["maxheight"] = max(0.0, height * 2 - 1)
    f["minheight"] = max(0.0, 1 - height * 2)
    f["averageheight"] = 1 - (f["maxheight"] if f["maxheight"] > f["minheight"] else f["minheight"])
    # body proportions  (human._setBodyProportionVals)
    f["idealproportions"] = max(0.0, proportions * 2 - 1)
    f["uncommonproportions"] = max(0.0, 1 - proportions * 2)
    f["regularproportions"] = 1 - (f["idealproportions"] if f["idealproportions"] > f["uncommonproportions"]
                                   else f["uncommonproportions"])
    # ethnic mix: MakeHuman keeps the three summing to 1 (EthnicModifier); we normalise.
    eth = np.array([max(0.0, african), max(0.0, asian), max(0.0, caucasian)], dtype=float)
    eth = eth / eth.sum() if eth.sum() > 0 else np.full(3, 1.0 / 3)
    f["african"], f["asian"], f["caucasian"] = map(float, eth)
    # breast factors are not part of the macro groups (they belong to the "breast" modifier group)
    f["mincup"] = f["maxcup"] = 0.0
    f["averagecup"] = 1.0
    f["minfirmness"] = f["maxfirmness"] = 0.0
    f["averagefirmness"] = 1.0
    return f


def parse_target_name(name: str):
    """'macrodetails/height/female-young-maxmuscle-minweight-maxheight' -> (group, [factors]).

    Mirrors lib/targets.py TargetsCrawler.walkTargets: every path component and every
    '-'/'_'/'.'-separated part of the file name is either a known factor keyword (-> dependency)
    or a group-key atom (-> group name joined by '-').
    """
    parts = []
    for comp in name.replace("\\", "/").split("/"):
        parts += comp.replace("_", "-").replace(".", "-").split("-")
    group, factors = [], []
    for p in parts:
        if not p or p == "target":
            continue
        if p in VALUE_TO_CATEGORY:
            factors.append(p)
        else:
            group.append(p)
    return "-".join(group), factors


# --------------------------------------------------------------------------------------
# Loading raw MakeHuman data
# --------------------------------------------------------------------------------------
def load_obj(path):
    """Parse base.obj -> (verts (V,3) float64, faces list[list[int]] 0-based, face_groups list[str])."""
    verts, faces, fgroups = [], [], []
    cur = None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("f "):
                faces.append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
                fgroups.append(cur)
            elif line.startswith("g "):
                cur = line[2:].strip()
    return np.array(verts, dtype=np.float64), faces, fgroups


def read_target_file(path):
    """Read a MakeHuman ASCII .target -> (idx int32 (n,), delta float32 (n,3)); 0-based indices."""
    idx, dl = [], []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line or line[0] == "#":
                continue
            p = line.split()
            if len(p) < 4:
                continue
            idx.append(int(p[0]))
            dl.append((float(p[1]), float(p[2]), float(p[3])))
    if not idx:
        return np.zeros(0, np.int32), np.zeros((0, 3), np.float32)
    return np.array(idx, dtype=np.int32), np.array(dl, dtype=np.float32)


def list_macro_targets(src_dir):
    """All .target files under targets/macrodetails -> sorted list of names (no extension, '/' separated)."""
    root = os.path.join(src_dir, "targets")
    names = []
    for dirpath, _dirs, files in os.walk(os.path.join(root, "macrodetails")):
        for fn in files:
            if fn.lower().endswith(".target"):
                rel = os.path.relpath(os.path.join(dirpath, fn), root).replace("\\", "/")
                names.append(rel[: -len(".target")])
    return sorted(names)


def load_macro_targets(src_dir, use_cache=True, verbose=False):
    """Load every macrodetails target as {name: (idx int32, delta float32[n,3])} (original indices).

    First run parses 348 text files (~113 MB, ~10 s) and writes targets/macrodetails.cache.npz;
    later runs load the cache in well under a second.
    """
    cache = os.path.join(src_dir, "targets", "macrodetails.cache.npz")
    names = list_macro_targets(src_dir)
    if use_cache and os.path.isfile(cache):
        z = np.load(cache, allow_pickle=False)
        cnames = list(z["names"])
        if cnames == names:
            offs = z["offsets"]
            idx_all, dl_all = z["idx"], z["delta"]
            return {n: (idx_all[offs[i]:offs[i + 1]], dl_all[offs[i]:offs[i + 1]]) for i, n in enumerate(cnames)}
    t0 = time.time()
    out = {}
    for n in names:
        out[n] = read_target_file(os.path.join(src_dir, "targets", n + ".target"))
    if verbose:
        print(f"parsed {len(out)} targets in {time.time() - t0:.1f}s", file=sys.stderr)
    if use_cache:
        offs = np.zeros(len(names) + 1, dtype=np.int64)
        for i, n in enumerate(names):
            offs[i + 1] = offs[i] + len(out[n][0])
        idx_all = np.concatenate([out[n][0] for n in names]) if names else np.zeros(0, np.int32)
        dl_all = np.concatenate([out[n][1] for n in names]) if names else np.zeros((0, 3), np.float32)
        try:
            np.savez(cache, names=np.array(names), offsets=offs, idx=idx_all, delta=dl_all)
        except OSError:
            pass
    return out


# --------------------------------------------------------------------------------------
# The body
# --------------------------------------------------------------------------------------
class MHBody:
    """Base mesh + macro targets + (optional) skeleton, with the MakeHuman weighting logic.

    Vertex indexing after loading ("export indexing"):
        [0, n_body)            body skin surface (13380 verts) - identical to base.obj indices
        [n_body, n_verts)      joint-helper cube vertices (124 cubes x 8) used for joint centres
    Faces reference only body vertices.
    """

    units = "dm"  # MakeHuman units: decimetres. height_cm = 10 * (ymax - ymin)

    def __init__(self, base, quads, groups, targets, target_factors, target_groups, vertex_map=None,
                 skeleton=None, source_info=None):
        self.base = np.asarray(base, dtype=np.float64)          # (N,3) export indexing
        self.quads = np.asarray(quads, dtype=np.int32)          # (F,4) body faces, export indexing
        self.groups = dict(groups)                              # name -> [start, end)
        self.n_body = self.groups["body"][1]
        self.targets = targets                                  # name -> (idx int32, delta float32 (n,3))
        self.target_factors = target_factors                    # name -> [factor keywords]
        self.target_groups = target_groups                      # name -> 'macrodetails-height' etc.
        self.vertex_map = vertex_map                            # original base.obj idx -> export idx (-1 dropped)
        self.skeleton = skeleton                                # dict or None (see load_skeleton)
        self.source_info = source_info or {}
        self._subtree_weight_cache = {}

    # ---------------------------------------------------------------- construction
    @classmethod
    def from_source(cls, src_dir=None, ages=None, verbose=False, with_skeleton=True):
        """Build from the raw MakeHuman files in assets/_src/makehuman.

        ages: optional iterable of {'baby','child','young','old'} to keep (None = all).
        """
        src_dir = src_dir or DEFAULT_SRC
        verts, faces, fgroups = load_obj(os.path.join(src_dir, "3dobjs", "base.obj"))
        n_orig = len(verts)
        # keep body + joint cubes, build remap
        keep = np.zeros(n_orig, dtype=bool)
        keep[BODY_RANGE[0]:BODY_RANGE[1]] = True
        keep[JOINT_CUBE_RANGE[0]:JOINT_CUBE_RANGE[1]] = True
        vertex_map = np.full(n_orig, -1, dtype=np.int32)
        vertex_map[keep] = np.arange(int(keep.sum()), dtype=np.int32)
        base = verts[keep]
        n_body = BODY_RANGE[1] - BODY_RANGE[0]
        groups = {"body": [0, n_body], "joint-cubes": [n_body, int(keep.sum())]}
        quads = np.array([f for f, g in zip(faces, fgroups) if g == "body"], dtype=np.int32)
        assert quads.shape[1] == 4 and quads.max() < n_body, "body group is expected to be all quads on body verts"
        quads = vertex_map[quads]

        raw = load_macro_targets(src_dir, verbose=verbose)
        ages_keep = set(ages) if ages else None
        targets, tfactors, tgroups = {}, {}, {}
        for name, (idx, dl) in raw.items():
            group, factors = parse_target_name(name)
            if ages_keep is not None:
                age_f = [f for f in factors if VALUE_TO_CATEGORY[f] == "age"]
                if age_f and age_f[0] not in ages_keep:
                    continue
            m = vertex_map[idx]
            sel = m >= 0
            targets[name] = (m[sel].astype(np.int32), dl[sel].astype(np.float32))
            tfactors[name] = factors
            tgroups[name] = group
        skel = load_skeleton(src_dir, vertex_map) if with_skeleton else None
        info = {"src_dir": src_dir}
        sc = os.path.join(src_dir, "SOURCE_COMMIT.txt")
        if os.path.isfile(sc):
            for line in open(sc, encoding="utf-8"):
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    info[k] = v
        return cls(base, quads, groups, targets, tfactors, tgroups, vertex_map, skel, info)

    @classmethod
    def from_export(cls, export_dir=None):
        """Load the compact web export written by export_mh.py (body.json, body.bin, targets.bin, skeleton.json)."""
        export_dir = export_dir or DEFAULT_EXPORT
        with open(os.path.join(export_dir, "body.json"), "r", encoding="utf-8") as fh:
            meta = json.load(fh)
        bin_ = np.fromfile(os.path.join(export_dir, meta["mesh"]["file"]), dtype=np.uint8)
        p = meta["mesh"]["positions"]
        base = np.frombuffer(bin_[p["byteOffset"]:p["byteOffset"] + p["count"] * 3 * 4].tobytes(), dtype="<f4").reshape(-1, 3)
        t = meta["mesh"]["triangles"]
        tri_dtype = "<u2" if t["dtype"] == "uint16" else "<u4"
        tris = np.frombuffer(bin_[t["byteOffset"]:t["byteOffset"] + t["count"] * 3 * np.dtype(tri_dtype).itemsize].tobytes(),
                             dtype=tri_dtype).reshape(-1, 3)
        q = meta["mesh"].get("quads")
        if q:
            quads = np.frombuffer(bin_[q["byteOffset"]:q["byteOffset"] + q["count"] * 4 * 2].tobytes(), dtype="<u2").reshape(-1, 4)
        else:  # rebuild quads from triangle pairs (a,b,c),(a,c,d)
            quads = np.stack([tris[0::2, 0], tris[0::2, 1], tris[0::2, 2], tris[1::2, 2]], axis=1)
        tb = np.fromfile(os.path.join(export_dir, meta["targets"]["file"]), dtype=np.uint8)
        targets, tfactors, tgroups = {}, {}, {}
        for rec in meta["targets"]["list"]:
            n, o = rec["count"], rec["byteOffset"]
            # uint16 index deltas (cumulative sum gives the vertex index), then planar int16 x[n], y[n], z[n]
            didx = np.frombuffer(tb[o:o + n * 2].tobytes(), dtype="<u2").astype(np.int64)
            idx = np.cumsum(didx).astype(np.int32)
            q = np.frombuffer(tb[o + n * 2:o + n * 2 + n * 6].tobytes(), dtype="<i2").reshape(3, -1).T
            dl = q.astype(np.float32) * np.float32(rec["scale"])
            targets[rec["name"]] = (idx, np.ascontiguousarray(dl))
            tfactors[rec["name"]] = rec["factors"]
            tgroups[rec["name"]] = rec["group"]
        groups = {k: list(v) for k, v in meta["vertexGroups"].items()}
        skel = None
        sp = os.path.join(export_dir, meta.get("skeleton", {}).get("file", "skeleton.json"))
        if os.path.isfile(sp):
            with open(sp, "r", encoding="utf-8") as fh:
                skel = json.load(fh)
            skel["weights"] = {b: (np.array([i for i, _ in w], np.int32), np.array([x for _, x in w], np.float32))
                               for b, w in skel["weights"].items()}
            children = {}
            for b, d in skel["bones"].items():
                children.setdefault(d.get("parent"), []).append(b)
            skel["children"] = children
        return cls(base.astype(np.float64), quads.astype(np.int32), groups, targets, tfactors, tgroups, None, skel,
                   meta.get("source", {}))

    # ---------------------------------------------------------------- geometry helpers
    @property
    def n_verts(self):
        return len(self.base)

    @property
    def triangles(self):
        """(2F,3) triangles: quad (a,b,c,d) -> (a,b,c),(a,c,d), same winding as the OBJ."""
        q = self.quads
        # interleaved so that triangles 2k and 2k+1 come from quad k
        return np.stack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]], axis=1).reshape(-1, 3)

    def body(self, verts):
        return verts[: self.n_body]

    def bbox(self, verts):
        b = self.body(verts)
        return b.min(axis=0), b.max(axis=0)

    def height_cm(self, verts):
        """MakeHuman's Human.getHeightCm(): 10 * bounding-box height of the body group."""
        lo, hi = self.bbox(verts)
        return 10.0 * (hi[1] - lo[1])

    def surface_area_m2(self, verts):
        """Body surface area in m^2 (sum of triangle areas; dm^2 / 100).  == Human.getBsa()."""
        t = self.triangles
        a, b, c = verts[t[:, 0]], verts[t[:, 1]], verts[t[:, 2]]
        return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 100.0)

    def weight_kg_mosteller(self, verts):
        """MakeHuman's Human.getWeightKg(): inverts Mosteller BSA = sqrt(h_cm * kg / 3600)."""
        bsa = self.surface_area_m2(verts)
        return bsa * bsa * 3600.0 / self.height_cm(verts)

    # ---------------------------------------------------------------- the macro system
    def target_weights(self, **params):
        """Non-zero target weights for the given slider values (see macro_factors for names)."""
        f = macro_factors(**params)
        out = {}
        for name, factors in self.target_factors.items():
            w = 1.0
            for k in factors:
                w *= f[k]
                if w == 0.0:
                    break
            if w != 0.0 and len(self.targets[name][0]):
                out[name] = w
        return out

    def shape(self, gender=0.5, age=0.5, muscle=0.5, weight=0.5, height=0.5, proportions=0.5,
              african=1.0 / 3, asian=1.0 / 3, caucasian=1.0 / 3):
        """Morphed vertices (N,3) in MakeHuman units (dm) for the given macro sliders (0..1)."""
        verts = self.base.copy()
        for name, w in self.target_weights(gender=gender, age=age, muscle=muscle, weight=weight, height=height,
                                           proportions=proportions, african=african, asian=asian,
                                           caucasian=caucasian).items():
            idx, dl = self.targets[name]
            verts[idx] += w * dl
        return verts

    # ---------------------------------------------------------------- skeleton
    def joint_positions(self, verts):
        """{joint_name: (3,)} = mean of the joint's vertices (Skeleton.getJointPosition)."""
        if not self.skeleton:
            raise RuntimeError("no skeleton loaded")
        return {j: verts[np.asarray(v, dtype=np.int64)].mean(axis=0) for j, v in self.skeleton["joints"].items()}

    def bone_head(self, verts, bone):
        b = self.skeleton["bones"][bone]
        return verts[np.asarray(self.skeleton["joints"][b["head"]], dtype=np.int64)].mean(axis=0)

    def bone_tail(self, verts, bone):
        b = self.skeleton["bones"][bone]
        return verts[np.asarray(self.skeleton["joints"][b["tail"]], dtype=np.int64)].mean(axis=0)

    def bone_subtree(self, bone):
        out, stack = [], [bone]
        children = self.skeleton["children"]
        while stack:
            b = stack.pop()
            out.append(b)
            stack.extend(children.get(b, []))
        return out

    def subtree_weight(self, bone):
        """Per-vertex (N,) sum of normalised skin weights of `bone` and all its descendants."""
        if bone not in self._subtree_weight_cache:
            w = np.zeros(self.n_verts, dtype=np.float64)
            for b in self.bone_subtree(bone):
                if b in self.skeleton["weights"]:
                    idx, val = self.skeleton["weights"][b]
                    np.add.at(w, idx, val)
            self._subtree_weight_cache[bone] = np.clip(w, 0.0, 1.0)
        return self._subtree_weight_cache[bone]

    def arm_angles_deg(self, verts):
        """Rest-pose report: angle from straight down (-Y) of upper arm, forearm and whole arm, per side."""
        rep = {}
        down = np.array([0.0, -1.0, 0.0])
        for side in ("L", "R"):
            sh = self.bone_head(verts, f"upperarm01.{side}")
            el = self.bone_head(verts, f"lowerarm01.{side}")
            wr = self.bone_tail(verts, f"wrist.{side}")
            def ang(v):
                v = v / np.linalg.norm(v)
                return float(np.degrees(np.arccos(np.clip(np.dot(v, down), -1, 1))))
            def ang_frontal(v):  # projected on the XY (frontal) plane
                return float(np.degrees(np.arctan2(abs(v[0]), -v[1])))
            rep[side] = {
                "upper_arm_from_vertical": ang(el - sh), "upper_arm_frontal_plane": ang_frontal(el - sh),
                "forearm_from_vertical": ang(wr - el), "forearm_forward_component": float((wr - el)[2] / np.linalg.norm(wr - el)),
                "shoulder_to_wrist_from_vertical": ang(wr - sh), "shoulder_to_wrist_frontal_plane": ang_frontal(wr - sh),
                "shoulder": sh.tolist(), "elbow": el.tolist(), "wrist": wr.tolist(),
            }
        return rep

    def rotate_subtree(self, verts, bone, R, pivot=None):
        """Linear-blend skinning of a single joint rotation.

        Every vertex v with subtree weight w (sum of the normalised weights of `bone` and its
        descendants) becomes  v' = v + w * (R @ (v - c) + c - v)  with c = head of `bone`
        (computed from the current `verts`, so morphs are respected).  Exact LBS for a single
        rotated joint; applying several joints in parent->child order is the usual approximation.
        """
        c = self.bone_head(verts, bone) if pivot is None else np.asarray(pivot, dtype=float)
        w = self.subtree_weight(bone)
        rotated = (verts - c) @ np.asarray(R, dtype=float).T + c
        return verts + w[:, None] * (rotated - verts)

    def pose_arms_down(self, verts, straighten_elbow=True):
        """A-pose -> arms hanging at the sides: rotate each upper arm so that shoulder->elbow points
        straight down (-Y), then (optionally) rotate the forearm so elbow->wrist points down too.
        Returns new vertices.  Quick LBS preview, not an animation-quality pose."""
        down = np.array([0.0, -1.0, 0.0])
        out = verts.copy()
        for side in ("L", "R"):
            for bone, child in ((f"upperarm01.{side}", f"lowerarm01.{side}"), (f"lowerarm01.{side}", f"wrist.{side}")):
                if bone.startswith("lowerarm") and not straighten_elbow:
                    continue
                a = self.bone_head(out, bone)
                b = self.bone_head(out, child) if child.startswith("lowerarm") else self.bone_tail(out, child)
                out = self.rotate_subtree(out, bone, rotation_between(b - a, down), pivot=a)
        return out

    # ---------------------------------------------------------------- output
    def write_obj(self, path, verts, triangles=False, comment=""):
        """Write the body group (quads by default) as Wavefront OBJ in MakeHuman units (dm)."""
        faces = self.triangles if triangles else self.quads
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# MakeHuman hm08 body (CC0 1.0) processed by MuscleDeck tools/mh_body.py\n")
            fh.write("# units: decimetres, Y up, +Z front\n")
            if comment:
                fh.write("# " + comment.replace("\n", "\n# ") + "\n")
            fh.write("o body\n")
            for v in self.body(verts):
                fh.write(f"v {v[0]:.5f} {v[1]:.5f} {v[2]:.5f}\n")
            for f in faces:
                fh.write("f " + " ".join(str(int(i) + 1) for i in f) + "\n")

    def info(self):
        groups = {}
        for n, g in self.target_groups.items():
            groups[g] = groups.get(g, 0) + 1
        return {
            "vertices": int(self.n_verts), "body_vertices": int(self.n_body), "quads": int(len(self.quads)),
            "triangles": int(2 * len(self.quads)), "targets": len(self.targets), "targets_per_group": groups,
            "target_entries": int(sum(len(t[0]) for t in self.targets.values())),
            "skeleton_bones": len(self.skeleton["bones"]) if self.skeleton else 0,
            "base_height_cm": round(self.height_cm(self.base), 2), "units": self.units,
        }


def rotation_between(a, b):
    """Rotation matrix taking direction a onto direction b (Rodrigues)."""
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    v = np.cross(a, b)
    s = np.linalg.norm(v)
    c = float(np.dot(a, b))
    if s < 1e-12:
        if c > 0:
            return np.eye(3)
        # 180 degrees: pick any perpendicular axis
        p = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
        v = np.cross(a, p); v /= np.linalg.norm(v)
        K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        return np.eye(3) + 2 * K @ K
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c) / (s * s))


def load_skeleton(src_dir, vertex_map):
    """default.mhskel + default_weights.mhw -> dict with bones/joints/children/weights in export indexing.

    weights: {bone: (idx int32, w float32)} normalised per vertex (MakeHuman VertexBoneWeights:
    drop < 1e-4, merge duplicates, normalise to sum 1) and restricted to kept vertices.
    """
    p_skel = os.path.join(src_dir, "rigs", "default.mhskel")
    if not os.path.isfile(p_skel):
        return None
    with open(p_skel, "r", encoding="utf-8") as fh:
        sk = json.load(fh)
    joints = {}
    for j, vs in sk["joints"].items():
        m = vertex_map[np.asarray(vs, dtype=np.int64)]
        m = m[m >= 0]
        if len(m):
            joints[j] = [int(x) for x in m]
    bones = {}
    children = {}
    for b, d in sk["bones"].items():
        bones[b] = {"parent": d.get("parent"), "head": d["head"], "tail": d["tail"],
                    "rotation_plane": d.get("rotation_plane"), "reference": d.get("reference")}
        children.setdefault(d.get("parent"), []).append(b)
    out = {"name": sk.get("name"), "version": sk.get("version"), "license": sk.get("license"),
           "copyright": sk.get("copyright"), "description": sk.get("description"),
           "bones": bones, "children": children, "joints": joints, "planes": sk.get("planes", {}), "weights": {}}
    p_w = os.path.join(src_dir, "rigs", sk.get("weights_file", "default_weights.mhw"))
    if os.path.isfile(p_w):
        with open(p_w, "r", encoding="utf-8") as fh:
            wd = json.load(fh)
        n_keep = int((vertex_map >= 0).sum())
        total = np.zeros(n_keep, dtype=np.float64)
        per_bone = {}
        for b, pairs in wd["weights"].items():
            acc = {}
            for vi, w in pairs:
                m = int(vertex_map[vi])
                if m >= 0 and w >= 1e-4:
                    acc[m] = acc.get(m, 0.0) + float(w)
            if acc:
                idx = np.fromiter(acc.keys(), dtype=np.int32, count=len(acc))
                val = np.fromiter(acc.values(), dtype=np.float64, count=len(acc))
                per_bone[b] = (idx, val)
                np.add.at(total, idx, val)
        for b, (idx, val) in per_bone.items():
            out["weights"][b] = (idx, (val / np.where(total[idx] > 0, total[idx], 1.0)).astype(np.float32))
        out["weights_meta"] = {k: v for k, v in wd.items() if k != "weights"}
    return out


# --------------------------------------------------------------------------------------
def _main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--src", default=None, help="raw MakeHuman data dir (default assets/_src/makehuman)")
    ap.add_argument("--export", default=None, help="load the compact export dir instead of raw data")
    ap.add_argument("--info", action="store_true")
    for k in ("gender", "age", "muscle", "weight", "height", "proportions"):
        ap.add_argument("--" + k, type=float, default=0.5)
    ap.add_argument("--arms-down", action="store_true", help="LBS-rotate the arms to the sides")
    ap.add_argument("--out", help="write OBJ")
    a = ap.parse_args(argv)
    body = MHBody.from_export(a.export) if a.export else MHBody.from_source(a.src, verbose=True)
    if a.info or not a.out:
        print(json.dumps(body.info(), indent=1))
        if body.skeleton:
            print(json.dumps(body.arm_angles_deg(body.base), indent=1))
    v = body.shape(a.gender, a.age, a.muscle, a.weight, a.height, a.proportions)
    if a.arms_down:
        v = body.pose_arms_down(v)
    lo, hi = body.bbox(v)
    print(f"height {body.height_cm(v):.1f} cm  bbox dm {np.round(lo, 3).tolist()} .. {np.round(hi, 3).tolist()}  "
          f"BSA {body.surface_area_m2(v):.3f} m2  ~{body.weight_kg_mosteller(v):.1f} kg (Mosteller)")
    if a.out:
        body.write_obj(a.out, v)
        print("wrote", a.out)


if __name__ == "__main__":
    _main()
