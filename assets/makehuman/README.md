# MakeHuman parametric body for MuscleDeck

A skin-surface body mesh driven by **gender, age, muscle, weight, height, proportions** (all 0..1),
built from the MakeHuman 1.2 base mesh and its "macrodetails" morph targets, processed in pure
Python (`tools/mh_body.py`, `tools/export_mh.py`; no Blender, no MakeHuman install).

## Files in this folder

| file | size | gz | what |
|---|---|---|---|
| `body.json` | 66 KB | 5 KB | index: vertex groups, byte layout of `body.bin`, list of 188 targets (name, group, factor keywords, count, byteOffset into `targets.bin`, scale), factor formulas, source + license |
| `body.bin` | 440 KB | 323 KB | `float32 positions[14372*3]` (dm), `uint16 triangles[26756*3]`, `uint16 quads[13378*4]` |
| `targets.bin` | 16.7 MB | 4.7 MB | 188 sparse morph targets, 2,090,621 (vertex, dx, dy, dz) entries, int16 at 0.1 mm (lossless, see below) |
| `skeleton.json` | 611 KB | 177 KB | MakeHuman default skeleton: 163 bones (parent, head/tail joint names, rest positions), joint -> vertex lists, roll planes, normalised vertex weights (139 bones, 33k pairs, 4 decimals) |
| `arms.json` | 96 KB | 19 KB | everything `poseArmsDown()` needs without parsing `skeleton.json`: per side the shoulder/elbow/wrist joint vertex lists, sparse summed subtree weights for the upper arm (2633 verts) and forearm (2125 verts), step order, recipe (see below) |
| `preview/*.obj` | 0.66 MB each | | five check models + one arms-down LBS test (git-ignored) |
| `*.gz` | | | pre-compressed siblings, served by `server.py` when the browser accepts gzip |

Total 17.8 MB on disk, **5.2 MB over the wire** (gzip). The raw MakeHuman source files live in
`assets/_src/makehuman/` (114 MB, git-ignored); recreate them with `py -3.14 tools/fetch_mh_source.py`.

## Sources and license

Everything comes from the MakeHuman 1.2.x repository (master branch, commit
`a8bc2d54ff0ac92e78ff71431b1023eda42bf482`, 2024-06-26):

* repo: <https://github.com/makehumancommunity/makehuman>
* base mesh: `makehuman/data/3dobjs/base.obj` (basemesh **hm08**, 19158 verts / 18486 quads incl. helpers)
* macro targets: `makehuman/data/targets/macrodetails/*.target`, `.../macrodetails/height/*.target`, `.../macrodetails/proportions/*.target` (348 files, 113 MB ASCII)
* skeleton + weights: `makehuman/data/rigs/default.mhskel`, `makehuman/data/rigs/default_weights.mhw`
* modifier definitions: `makehuman/data/modifiers/modeling_modifiers.json` (groups `macrodetails`, `macrodetails-universal`, `macrodetails-height`, `macrodetails-proportions`)
* weighting logic re-implemented from `makehuman/apps/humanmodifier.py` (MacroModifier / getTargetWeights), `makehuman/apps/human.py` (`_setGenderVals` ... `_setBodyProportionVals`) and `makehuman/lib/targets.py` (file-name -> factor parsing). That code is AGPL-3.0 and is **not** copied; only its arithmetic is reproduced.

**License of the data: CC0 1.0 Universal.** `LICENSE.md` in the repo states: "The assets are defined as any data
contributing to the graphical output of MakeHuman. This includes: the base mesh and proxies, targets and modifiers,
textures, clothes, poses and expressions. These assets have been released under CC0 1.0 Universal." Each `.target`,
`base.obj` and `base.mhclo` file carries the header "This asset was explicitly released as CC0 in september 2020";
`default.mhskel` and `default_weights.mhw` carry `"license": "CC0"` (copyright (c) 2020/2021 Data Collection AB,
Joel Palmius, Jonas Hauquier). Full text: `assets/_src/makehuman/LICENSE.ASSETS.md`
(<https://github.com/makehumancommunity/makehuman/blob/master/LICENSE.ASSETS.md>). No attribution is legally required;
we credit the MakeHuman team anyway: *Body mesh and morph targets: MakeHuman (www.makehumancommunity.org), CC0 1.0.*

Other candidate sources checked: `github.com/makehumancommunity/makehuman-assets` no longer exists (404; the assets were
merged into the main repo in 2020). The MPFB2 Blender add-on (`github.com/makehumancommunity/mpfb2`) ships the same
hm08 mesh and targets as "system assets", also CC0, but needs Blender, so it was not used.

## Coordinate system, units, rest pose

* **Units: decimetres** (MakeHuman "units"; `Human.getHeightCm()` is `10 * bbox height`). Multiply by `0.1` for metres in Three.js.
* **Y up, +Z front** (the model faces +Z), **+X = model's left** (left arm is at positive X). Origin is at hip height: the base mesh spans y = -8.17 .. 8.49 dm, feet at y_min (flat ground at y = -8.19).
* **Rest pose is an A-pose with bent elbows**, measured from the skeleton joints of the unmorphed base mesh:
  * upper arm (shoulder -> elbow) **39.6 deg from vertical**, purely in the frontal (XY) plane;
  * forearm (elbow -> wrist) 59.8 deg from vertical, with a strong forward component (direction cosine 0.73 along +Z): the hands are in front of the hips, palms down;
  * shoulder -> wrist as a whole 46.5 deg from vertical (40.9 deg projected on the frontal plane);
  * legs straight (upper leg 7.7 deg, lower leg 10.5 deg from vertical), feet flat;
  * the morphs move the joints a little: on the average male the same angles are 41.1 / 61.4 / 48.7 deg (`MHBody.arm_angles_deg`).
  Consequently the x-extent of the body (113 cm for the average male) is the span of the hands, not the shoulders.
* The base mesh (gender 0.5, no ethnic blend) is 166.6 cm tall. The MakeHuman "default human" is base + 1/3 of each ethnic target: 165.9 cm.

## How the macro system works (what `mh_body.py` and the browser must do)

1. Slider values (0..1) become **factor values** exactly as in `apps/human.py`:

   ```
   male = gender                      female = 1 - gender
   age < 0.5: old = 0; baby = max(0, 1 - age*5.333); young = max(0, (age - 0.1875)*3.2); child = max(0, min(1, 5.333*age) - young)
   age >= .5: baby = child = 0; old = max(0, 2*age - 1); young = 1 - old
   maxmuscle = max(0, 2m - 1)  minmuscle = max(0, 1 - 2m)  averagemuscle = 1 - maxmuscle - minmuscle     (same for weight)
   maxheight = max(0, 2h - 1)  minheight = max(0, 1 - 2h)      (averageheight exists as a value but has no targets)
   idealproportions = max(0, 2p - 1)  uncommonproportions = max(0, 1 - 2p)   (regularproportions: no targets)
   african, asian, caucasian: the three ethnic sliders, normalised to sum 1 (default 1/3 each)
   ```
2. Every target's **weight is the product of the factor values named in its file name**
   (`lib/targets.py` splits the path on `-`; known keywords are factors, the rest is the group name):
   * `macrodetails/african-female-young` -> `african * female * young` (24 files: 3 races x 2 genders x 4 ages). These carry the basic gender/age shape; the `universal-*-averagemuscle-averageweight` files are empty, so "average male" is base + the three `*-male-young` ethnic targets at 1/3.
   * `macrodetails/universal-female-young-maxmuscle-minweight` -> `female * young * maxmuscle * minweight` (72 files, 8 empty)
   * `macrodetails/height/female-young-maxmuscle-minweight-maxheight` -> `... * maxheight` (144 files)
   * `macrodetails/proportions/female-young-maxmuscle-minweight-idealproportions` -> `... * idealproportions` (108 files; no baby entries)
3. `vertices = base + sum_t w_t * delta_t` (plain additive morphs, `core/algos3d.py`). At most ~56 targets are non-zero at once.

The exported bundle keeps the **young + old** ages (adults, age slider 0.5..1 = 25..90 years): 188 non-empty targets,
2.09 M entries. Baby/child targets (age < 0.5) are omitted by default; `py -3.14 tools/export_mh.py --ages all`
produces the full set (340 targets, 3.81 M entries, 31.6 MB / 22.5 MB gz with the same format).

### `targets.bin` layout

Per target, at `byteOffset` (little-endian, 2-byte aligned):

```
uint16 didx[count]                    idx[k] = idx[k-1] + didx[k]   (idx[-1] = 0; indices ascend)
int16  dx[count], dy[count], dz[count]   planar; delta_dm = int16 * scale
```

`scale = max(0.001, max|delta| / 32767)`. All MakeHuman deltas are written with 3 decimals in dm, so the 0.001 dm
(0.1 mm) grid is **lossless** for every target (verified: export round-trip error 1e-4 mm). The delta-coded indices and
the planar layout are what make gzip effective (12 MB -> 4.7 MB).

### `body.bin` layout (see `body.json["mesh"]`)

* `positions`: float32 x 3 x 14372. Vertices `[0, 13380)` are the **body** skin surface (identical to `base.obj` order);
  `[13380, 14372)` are the 124 MakeHuman **joint helper cubes** (8 verts each), kept only so joint centres can be computed from the morphed mesh (they are morphed by the same targets). They are never referenced by faces. All other helpers (tights, skirt, hair, eyes, teeth, tongue, eyebrows, eyelashes, genital helper, joint-ground) are dropped.
* `triangles`: uint16 x 3 x 26756; quad `(a,b,c,d)` -> `(a,b,c), (a,c,d)` interleaved, OBJ winding (counter-clockwise = outward; signed volume of the base body is +54.9 L).
* `quads`: uint16 x 4 x 13378, the original quads (for wireframes / recomputing smooth normals the MakeHuman way).
* No UVs (base.obj has 21334 UVs on seams, which would require splitting vertices and remapping the targets).

### Minimal browser blend

```js
const meta = await (await fetch('assets/makehuman/body.json')).json();
const bin  = await (await fetch('assets/makehuman/body.bin')).arrayBuffer();
const tb   = await (await fetch('assets/makehuman/targets.bin')).arrayBuffer();
const P = meta.mesh.positions, T = meta.mesh.triangles;
const base = new Float32Array(bin, P.byteOffset, P.count * 3);
const index = new Uint16Array(bin, T.byteOffset, T.count * 3);
const targets = meta.targets.list.map(t => ({ ...t,
  didx: new Uint16Array(tb, t.byteOffset, t.count),
  d: new Int16Array(tb, t.byteOffset + t.count * 2, t.count * 3) }));   // d[k], d[count+k], d[2*count+k]

function factors(s) {            // s = {gender, age, muscle, weight, height, proportions, african, asian, caucasian}
  const f = { male: s.gender, female: 1 - s.gender };
  if (s.age < 0.5) { f.old = 0; f.baby = Math.max(0, 1 - s.age * 5.333); f.young = Math.max(0, (s.age - 0.1875) * 3.2);
                     f.child = Math.max(0, Math.min(1, 5.333 * s.age) - f.young); }
  else { f.baby = f.child = 0; f.old = Math.max(0, s.age * 2 - 1); f.young = 1 - f.old; }
  for (const [k, v] of [['muscle', s.muscle], ['weight', s.weight], ['height', s.height]]) {
    f['max' + k] = Math.max(0, v * 2 - 1); f['min' + k] = Math.max(0, 1 - v * 2); f['average' + k] = 1 - f['max' + k] - f['min' + k]; }
  f.idealproportions = Math.max(0, s.proportions * 2 - 1); f.uncommonproportions = Math.max(0, 1 - s.proportions * 2);
  f.regularproportions = 1 - Math.max(f.idealproportions, f.uncommonproportions);
  const e = [s.african ?? 1/3, s.asian ?? 1/3, s.caucasian ?? 1/3], es = e[0] + e[1] + e[2];
  [f.african, f.asian, f.caucasian] = e.map(x => x / es);
  return f;
}
function blend(s, out /* Float32Array like base */) {
  out.set(base); const f = factors(s);
  for (const t of targets) {
    let w = 1; for (const k of t.factors) { w *= f[k]; if (w === 0) break; }
    if (w === 0) continue;
    const ws = w * t.scale, n = t.count; let vi = 0;
    for (let k = 0; k < n; k++) { vi += t.didx[k]; const o = vi * 3;
      out[o] += ws * t.d[k]; out[o + 1] += ws * t.d[n + k]; out[o + 2] += ws * t.d[2 * n + k]; }
  }
  return out; // dm; scale the Object3D by 0.1 for metres. Recompute normals after blending.
}
```

## MakeHuman parameters -> real-world numbers

MakeHuman defines closed formulas only for age; the rest is measured on the mesh (as the MakeHuman UI does):

* **Age**: `years = age < 0.5 ? 1 + 48*age : 25 + 130*(age - 0.5)` (1 y, 25 y at 0.5, 90 y). Inverse in `mh_body.age_from_years`.
* **Height**: `10 * (ymax - ymin)` of the body group. Measured for young adults, muscle/weight/proportions 0.5, ethnic 1/3:

  | height slider | 0.00 | 0.25 | 0.50 | 0.75 | 1.00 |
  |---|---|---|---|---|---|
  | male (gender 1) | 136.4 | 154.7 | **173.0** | 209.2 | 245.4 cm |
  | female (gender 0) | 122.3 | 140.6 | **159.0** | 195.1 | 231.2 cm |
  | neutral (0.5) | 129.2 | 147.6 | 165.9 | 202.1 | 238.2 cm |

  Piecewise linear: about +36.6 cm per 0.5 below the middle, +72.4 cm per 0.5 above it, for both genders (gender itself is worth 14 cm). Age 1.0 (90 y) shrinks a male by 3 cm; proportions do not change height.
* **Weight**: the UI shows `50 + 100*weight` % (50..150 %) or, with the "real weight" setting, kg via the Mosteller BSA inverse `kg = BSA^2 * 3600 / height_cm` with BSA = mesh surface area (`mh_body.weight_kg_mosteller`). Both are crude. A better mass proxy is the **closed-mesh volume** (`~1.01 kg/L`), which also exposes the MakeHuman quirk that weight and muscle interact strongly (the `minmuscle-maxweight` target is the obese one, `averagemuscle-maxweight` is mild):

  | volume (L) / BMI at height 0.5 | weight 0 | 0.25 | 0.5 | 0.75 | 1.0 |
  |---|---|---|---|---|---|
  | male, muscle 0.0 | 41 L / 14.0 | 55 / 18.6 | 71 / 24.0 | 93 / 31.4 | 119 / 40.1 |
  | male, muscle 0.5 | 58 / 19.4 | 60 / 20.4 | 63 / 21.4 | 66 / 22.4 | 69 / 23.4 |
  | male, muscle 1.0 | 54 / 18.3 | 57 / 19.3 | 60 / 20.2 | 75 / 25.2 | 92 / 30.9 |
  | female, muscle 0.0 | 31 / 12.2 | 41 / 16.2 | 53 / 21.1 | 67 / 26.9 | 84 / 33.4 |
  | female, muscle 0.5 | 40 / 16.1 | 44 / 17.6 | 48 / 19.2 | 51 / 20.5 | 55 / 21.9 |
  | female, muscle 1.0 | 41 / 16.4 | 44 / 17.5 | 47 / 18.7 | 53 / 21.3 | 61 / 24.2 |

  Suggested mapping for a (height, weight kg, body-fat %) UI: solve the height slider from the table above (then
  scale volume by `(h/h0)^3` if you want mass to track height); pick **muscle** from body-fat % (low fat -> high muscle)
  and then **weight** from the BMI row for that muscle value by inverting the table (bilinear in weight x muscle).
  `mh_body.MHBody.shape` + a volume function make it easy to regenerate this grid for other heights.
* **Muscle**: UI shows `100*muscle` %.
* **Proportions**: 0 = "uncommon", 0.5 = regular, 1 = "ideal" (classical 8-heads proportions); cosmetic, no number.

## Preview models (`preview/`, body group only, 13380 vertices / 13378 quads = 26756 triangles)

| file | params (others 0.5) | bbox min (dm) | bbox max (dm) | height | x-span | BSA-kg |
|---|---|---|---|---|---|---|
| average_male.obj | gender 1 | -5.663 -8.187 -1.000 | 5.663 9.117 3.772 | **173.0 cm** | 113 cm | ~67 kg |
| average_female.obj | gender 0 | -4.854 -8.183 -0.914 | 4.854 7.715 2.920 | **159.0 cm** | 97 cm | ~49 kg |
| male_muscle1.0_weight0.3.obj | gender 1, muscle 1, weight .3 | -5.663 -8.187 -0.959 | 5.663 9.117 3.772 | 173.0 cm | 113 cm | ~61 kg |
| male_weight1.0_muscle0.2.obj | gender 1, weight 1, muscle .2 | -5.663 -8.187 -1.280 | 5.663 9.117 3.772 | 173.0 cm | 113 cm | ~92 kg |
| tall_female_height1.0.obj | gender 0, height 1 | -7.011 -8.205 -1.191 | 7.011 14.917 4.423 | **231.2 cm** | 140 cm | ~125 kg |
| average_male_arms_down.obj | gender 1 + `pose_arms_down()` | | | 173.0 cm | 50.5 cm | |

Height and gender behave as expected; weight changes depth (buttocks z_min -1.00 -> -1.28) and volume, not height or the hand span.

## Skeleton (`skeleton.json`) and posing

The default skeleton has 163 bones (`root` -> `spine05..01` -> `neck01..03` -> `head`, `clavicle` -> `shoulder01` ->
`upperarm01/02` -> `lowerarm01/02` -> `wrist` -> metacarpals/fingers, `pelvis` -> `upperleg01/02` -> `lowerleg01/02` -> `foot` -> toes,
plus facial and tongue bones). A joint position is the **mean of the listed vertices of the current (morphed) mesh**, so joints follow the morphs for free. Weights are normalised per vertex over the exported vertices (MakeHuman does the same, threshold 1e-4). The six `tongue05..07` bones have no joint vertices here (their helper geometry was dropped).

**Linear-blend skinning of the upper arms is feasible and implemented** (`MHBody.rotate_subtree`, `MHBody.pose_arms_down`):
for a single rotated joint, LBS reduces to `v' = v + w * (R(v - c) + c - v)` where `w` is the summed normalised weight of the
bone and all its descendants (2559 vertices move for one arm, 2191 of them rigidly) and `c` the joint head. `pose_arms_down`
rotates each `upperarm01` so shoulder->elbow points straight down, then each `lowerarm01` so elbow->wrist points down
(A-pose -> anatomical position); on the average male the arms end at 0.0 deg from vertical and the x-span drops from 113 cm
to 50.5 cm. It is a preview-quality deformation (shoulder region stretches slightly; the hand roll is not controlled).

### Arms-down pose in the browser (`arms.json`)

`arms.json` holds everything `pose_arms_down` needs so the browser does not have to parse `skeleton.json`:

* `steps`: the four steps in order: `L upper (pivot shoulder, aim elbow)`, `L lower (pivot elbow, aim wrist)`, then the same for `R`.
* `sides[L|R].shoulder|elbow|wrist`: `{joint, idx}` - the vertex indices whose **mean on the current (morphed, partially posed) positions** is the joint position (`upperarm01 head`, `lowerarm01 head`, `wrist tail`; 8 verts each, joint cubes).
* `sides[L|R].upper|lower`: `{bone, bones, count, idx[], w[]}` - sparse summed normalised weights of the `upperarm01` subtree (24 bones, 2633 verts) and the `lowerarm01` subtree (22 bones, 2125 verts). Joint-cube vertices are included, so the elbow moves with the upper arm.
* `down = [0,-1,0]`, `recipe[]` (prose of the exact algorithm), `restAnglesDeg` (A-pose angles of the base mesh).
* Weights in `arms.json` are the source weights at 6 decimals; `skeleton.json` rounds to 4 decimals, so `MHBody.from_export().pose_arms_down` differs from the source/JS result by up to 0.04 mm (irrelevant visually, but that is why the reference for the check below is `MHBody.from_source`).

Recipe: for each step, `a = mean(pivot.idx)`, `b = mean(aim.idx)` from the current positions; `R` = minimal (Rodrigues) rotation taking `unit(b - a)` onto `down`; for every `(i, w)` of the segment: `p_i += w * (R(p_i - a) + a - p_i)`. The lower step is computed **after** the upper step moved the elbow and wrist. Target direction is world `-Y`. Hand roll is not controlled (whatever the minimal rotation produces); add a roll about `unit(wrist - elbow)` with the lower weights if you need palms facing the thighs.

```js
// Mirrors MHBody.pose_arms_down exactly. positions: Float32Array of morphed dm positions (export indexing), edited in place.
function poseArmsDown(positions, arms) {
  const P = positions, down = arms.down;
  const mean = (idx) => { let x = 0, y = 0, z = 0; for (const i of idx) { x += P[3*i]; y += P[3*i+1]; z += P[3*i+2]; }
                          const n = idx.length; return [x / n, y / n, z / n]; };
  const cross = (a, b) => [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]];
  const unit = (a) => { const n = Math.hypot(a[0], a[1], a[2]); return [a[0]/n, a[1]/n, a[2]/n]; };
  const mul = (A, B) => { const C = new Array(9).fill(0);
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) for (let k = 0; k < 3; k++) C[3*i+j] += A[3*i+k] * B[3*k+j]; return C; };
  const skew = (v) => [0, -v[2], v[1], v[2], 0, -v[0], -v[1], v[0], 0];
  const I = [1, 0, 0, 0, 1, 0, 0, 0, 1];
  function rotationBetween(a, b) {                     // rotation matrix (row-major 3x3) taking direction a onto b
    a = unit(a); b = unit(b);
    const v = cross(a, b), s = Math.hypot(v[0], v[1], v[2]), c = a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
    if (s < 1e-12) {
      if (c > 0) return I.slice();
      const p = Math.abs(a[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0];  // 180 deg about any axis perpendicular to a
      const K = skew(unit(cross(a, p))), KK = mul(K, K);
      return I.map((x, k) => x + 2 * KK[k]);
    }
    const K = skew(v), KK = mul(K, K), f = (1 - c) / (s * s);
    return I.map((x, k) => x + K[k] + KK[k] * f);
  }
  for (const step of arms.steps) {                     // L upper, L lower, R upper, R lower
    const side = arms.sides[step.side], seg = side[step.segment];
    const a = mean(side[step.pivot].idx), b = mean(side[step.aim].idx);   // current positions
    const R = rotationBetween([b[0] - a[0], b[1] - a[1], b[2] - a[2]], down);
    const idx = seg.idx, w = seg.w;
    for (let k = 0; k < idx.length; k++) {
      const o = 3 * idx[k], wk = w[k];
      const x = P[o] - a[0], y = P[o+1] - a[1], z = P[o+2] - a[2];
      const rx = R[0]*x + R[1]*y + R[2]*z + a[0], ry = R[3]*x + R[4]*y + R[5]*z + a[1], rz = R[6]*x + R[7]*y + R[8]*z + a[2];
      P[o] += wk * (rx - P[o]); P[o+1] += wk * (ry - P[o+1]); P[o+2] += wk * (rz - P[o+2]);
    }
  }
  return P;
}
```

Verified by running the two JS blocks of this README verbatim in node (file-backed `fetch`) on the average male
(`gender 1`, everything else 0.5): `blend()` matches `MHBody.shape` within 0.0001 mm, `poseArmsDown()` matches
`MHBody.from_source().pose_arms_down` within 0.0001 mm (float32 rounding only); arm angles go from 41.12 deg (upper) /
61.37 deg (forearm) to 0.00 / 0.00 deg from vertical on both sides, body x-span 113.25 cm -> 50.51 cm, height 173.04 cm
unchanged, depth 47.72 -> 31.10 cm.

## Tools

* `tools/mh_body.py` - library + CLI (`py -3.14 tools/mh_body.py --info`, `--gender 1 --weight .8 --arms-down --out x.obj`).
  `MHBody.from_source()` reads `assets/_src/makehuman` (first run parses 348 files in ~5 s and caches `targets/macrodetails.cache.npz`);
  `MHBody.from_export()` reads this folder. Both expose the same API: `shape()`, `target_weights()`, `height_cm()`, `bbox()`,
  `surface_area_m2()`, `weight_kg_mosteller()`, `joint_positions()`, `arm_angles_deg()`, `rotate_subtree()`, `pose_arms_down()`, `write_obj()`.
* `tools/export_mh.py` - writes this folder (`--ages all`, `--dry-run`, `--previews`, `--no-gz`).
* `tools/fetch_mh_source.py` - blob-less sparse git checkout of the needed MakeHuman files into `assets/_src/makehuman`.

## legs.json, hands.json and the landmark joints (added 2026-10-05)

`legs.json` is `arms.json`'s twin for the legs: per side the hip, knee and ankle joint cubes and
the summed subtree skin weights of `upperleg01` (thigh) and `lowerleg01` (shin, foot and toes),
with the same two-step recipe. body.js poses each leg along the anatomy's hip -> knee -> ankle
joints, because the MakeHuman base mesh stands with its legs splayed while Z-Anatomy stands feet
together. `body.json` also carries `joints`: 22 landmark joint cubes (top of head, neck, acromia,
shoulder, elbow and wrist joints, pelvis centre, hips, knees, ankles, toes) so the page can report
where the skin's joints are and fit the anatomy's height onto them band by band. Both are written
by `tools/legs_from_skeleton.py` from `skeleton.json` (export_mh.py calls it at the end of an export).

`hands.json` is a one-step chain per hand (wrist joint -> middle fingertip, weights = the wrist
bone's subtree). body.js first rolls each forearm about its own axis so the skin's thumb points
where the anatomy's does (MakeHuman hangs the hands palm-in, Z-Anatomy stands palms forward),
then aims the hand at the anatomy's carpal -> middle fingertip direction. The anatomy's hands are
also stretched in scene.js to the skin's hand length (Z-Anatomy's are about a quarter small).
