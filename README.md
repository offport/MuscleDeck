# MuscleDeck

A 3D muscle atlas for the HEIM exercise library, in the Batcomputer HUD theme. Click a muscle
on the body and see the exercises that work it, ordered by how much of the exercise lands on
that muscle, by how common the exercise is, or by what you actually do in HEIM. Click an
exercise and see its start/finish figures and every muscle it works with an estimated share
of focus. Toggle skin, muscles and skeleton; switch between a male and a female body; dial in
height, weight, body fat and age and the body reshapes around the anatomy. Works on a phone.

```
python server.py            # http://127.0.0.1:8012/   (loopback only, by policy)
```

No build step, no runtime dependencies beyond Python 3 (stdlib) for the server. The page is a
set of ES modules with three.js vendored under `vendor/`. Runs as the logon task
"MuscleDeck (port 8012)" and is mounted at `/muscledeck` on the Tailscale Serve front door.

## Screenshots

![Overview: skin, muscles and skeleton on the default body](docs/screenshots/01-overview.png)

![A muscle selected (glute max, back view): its exercises ordered by focus](docs/screenshots/02-muscle-glute-max.png)

![An exercise (bench press): figures, pattern, muscle shares, and the ramp on the body](docs/screenshots/03-exercise-bench-press.png)

![Squat: the ramp is relative to the exercise's top muscle](docs/screenshots/04-exercise-squat.png)

![Female body, skin layer only](docs/screenshots/05-skin-female.png)

![The Body drawer: height, weight, body fat, age](docs/screenshots/06-body-drawer.png)

<p><img src="docs/screenshots/07-phone-body.png" width="45%" alt="Phone: the body fills the screen, dock below"></p>

<p><img src="docs/screenshots/08-phone-exercise.png" width="45%" alt="Phone: an exercise on the detail sheet"></p>

Captured in headless Chromium with software rendering; a real GPU looks the same, only faster.

## What is on the screen

```
┌──────────────┬─────────────────────────────────┬────────────────┐
│ BROWSE       │             3D BODY             │ DETAIL         │
│ muscles by   │  hologram skin (parametric)     │ muscle →       │
│ group, or    │  muscles + skeleton (Z-Anatomy) │   exercises    │
│ exercises;   │  click = select, hover = label  │ exercise →     │
│ search (/)   │  F B L R views · spin · fascia  │   figures + %  │
└──────────────┴─────────────────────────────────┴────────────────┘
```

- **Layers** (keys `1 2 3`): skin, muscles, skeleton. The skin opacity slider is under the
  model. **Fascia** shows the fasciae, tendons, bursae and retinacula, which are off by
  default because they cover the muscles.
- **Arms** (`U`): arms down (the dataset's anatomical position) or straight out to the sides.
  The arm bones and muscles rotate about the humeral head, blended in over the first 10 cm so
  the deltoid and the shoulder-crossing muscles stretch instead of tearing; the skin follows.
- **Skin on skeleton**: MakeHuman rests in an A-pose with the legs splayed and has its own idea
  of leg and torso proportions; Z-Anatomy stands feet together. So the skin's arms *and legs*
  are posed along the anatomy's humerus, radius, femur and tibia (`arms.json`, `legs.json`),
  and the anatomy's height is mapped onto the skin band by band (floor, ankles, knees, pelvis,
  shoulders, skull) rather than with one scale, which had left the skeleton's knees 7 cm
  below the skin's. The skull is shifted forward so the occiput sits inside the scalp (the two
  datasets' spines lean differently), the skin's forearms roll so its thumbs point where the
  anatomy's do (palms forward, the anatomical position), and the anatomy's hands, a quarter
  smaller than an adult's, are stretched to the skin's hand length.
- **Spin** and its **Speed** slider under the model: a time-based turntable (same speed at any
  frame rate).
- **Male / Female** (`M` / `F`) and **Body** (`B`): height, weight, body fat % and age. The
  numbers become BMI and fat-free mass index, which drive MakeHuman's mass and muscle shape
  targets; sex and age drive the others. The anatomy underneath is one adult male dataset:
  it is scaled to sit just inside the body (torso width and depth to the skin minus a little
  subcutaneous margin; height band by band onto the skin's joints) and its arm and leg bones
  set the pose of the skin's limbs.
  It does not get thicker or thinner with your numbers; the skin does.
- **Muscle view**: exercises sorted by **Focus** (the percentage of the exercise that lands
  on this muscle), **Common** (a 1–5 rating of how common the exercise is in gym programming,
  then your HEIM usage) or **Yours** (planned sets and logged sets in HEIM, read from
  `../HEIM/data` by `server.py`).
- **Exercise view**: start/finish figures (click to animate), the movement pattern, the
  commonness rating, and the muscle bars. Bars sum to 100%; roles are primary / secondary /
  stabilizer (or "stretched" for stretches). The body colours the same muscles on a ramp
  relative to the exercise's top muscle.
- **Phone** (≤ 900 px): the body fills the screen; a bottom dock switches to Muscles,
  Exercises or a Detail sheet that slides over the model.

## Data

- `data/exercises.json`, `assets/ex/<id>/{1,3}.png`: HEIM's 302-exercise library and figures,
  copied from `../HEIM`. Source: Bryl Lim's Workout Guide (code MIT, artwork CC BY-SA 4.0,
  traced from Everkinetic). `data/exercises-upstream.json` keeps the upstream primary /
  secondary tags and the attribution source per exercise.
- `data/muscle-focus.json`: the percentages. Each exercise is assigned one of 44 movement
  patterns with a canonical muscle-share template, adjusted per exercise, cross-checked with
  the library's own tags and the public-domain free-exercise-db (226 of 302 matched by hand).
  44 canonical muscle groups. The numbers are an estimate of where the effort lands, not EMG.
  Method, templates, disagreements and caveats: `data/MUSCLE-FOCUS-NOTES.md`; regenerate with
  `py -3.14 data/scripts/build_muscle_focus.py && py -3.14 data/scripts/validate_muscle_focus.py`.
  If the file is missing the app derives rough percentages from the library tags and says so.
- `assets/anatomy/`: `muscular.glb` (683 nodes, 1.28 M triangles) and `skeletal.glb` (277
  nodes, 0.49 M triangles), Z-Anatomy at full export resolution, Draco-compressed, Y-up metres,
  as published in jeremyspm/flesh-and-bone. `index.json` maps every node to a layer, a side
  and a canonical muscle id (220 muscle nodes mapped; the 121 muscles no exercise trains, such
  as the face, larynx, hand intrinsics and deep hip rotators, are drawn and labelled but never
  highlighted). Rebuild with `py -3.14 tools/build_anatomy.py` (needs the flesh-and-bone
  clone; the path is at the top of the script). Licence: CC BY-SA 4.0, see
  `assets/anatomy/ATTRIBUTION.md`.
- `assets/makehuman/`: the parametric skin. MakeHuman's hm08 base mesh (13,380 vertices) and
  188 of its shape targets (sex × age × muscle × mass × height × proportions), packed
  losslessly into `body.bin` + `targets.bin` (5 MB gzipped) by `tools/export_mh.py` from
  `tools/mh_body.py`, which re-implements MakeHuman's macro-target weighting in Python.
  `arms.json` carries the skinning weights to pose the A-pose arms down (or along the
  anatomy's arm bones) in the browser. All CC0; see `assets/makehuman/README.md` for the
  format, the parameter-to-centimetre tables and the tools (`tools/fetch_mh_source.py`
  fetches the sources; nothing needs Blender).

## Rendering notes

Every anatomical structure is its own mesh with its own material when highlighted (shared
materials otherwise), so left and right stay independent even though Z-Anatomy's left side
is the right mesh mirrored. Picking is done on the GPU: a second scene renders every mesh in
a flat id colour into a 1 × 1 render target under the pointer, which is exact and cheap on
three million triangles. The skin is a fresnel hologram shader; the anatomy is lit with a
cool key, a fill and a cyan rim. About 960 draw calls and 1.8 M triangles are drawn per
frame; a phone GPU copes, an integrated desktop GPU is comfortable.

## Honest limits

- Female anatomy: no openly licensed female muscle or skeleton dataset exists (Z-Anatomy
  lists one as a future plan). The female body here is MakeHuman's female shape with the male
  anatomy scaled into it; it is labelled as such in the Body drawer.
- The skin is MakeHuman's average build; a very lean body makes the shell sit a little wide
  of the anatomy at the shoulders.
- Percentages are modelled estimates (see above), consistent across the library rather than
  measured per person.

## Licences

Code: MIT. Anatomy meshes: CC BY-SA 4.0 (Z-Anatomy; BodyParts3D, The Database Center for
Life Science, CC BY-SA 2.1 JP). Exercise figures: CC BY-SA 4.0 (Bryl Lim / Everkinetic).
Parametric body: CC0 (MakeHuman). Exercise cross-check data: public domain
(free-exercise-db). three.js: MIT.
