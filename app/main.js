/* main.js — boot: data, scene, UI; loading states; about text. */
import { loadData } from "./data.js";
import { Scene } from "./scene.js";
import { createUI } from "./ui.js";
import { startBackdrop } from "./backdrop.js";

const $ = (s) => document.querySelector(s);
const loading = $("#loading"), loadingText = $("#loadingText"), loadingBar = $("#loadingBar");
const progress = (text, frac) => { loadingText.textContent = text; if (frac != null) loadingBar.style.width = Math.round(frac * 100) + "%"; };
const fail = (what, e) => { loading.classList.add("err"); loading.querySelector(".big").textContent = "FAILED"; loadingText.textContent = what + ": " + (e && e.message || e); console.error(what, e); };

startBackdrop($("#bgCanvas"));

(async () => {
  let data, scene, ui;
  try {
    progress("exercise library…", 0.02);
    data = await loadData(progress);
  } catch (e) { return fail("data", e); }

  scene = new Scene($("#gl"));
  ui = createUI(data, scene);
  ui.status("LOADING", "warn");

  let index = null;
  try {
    const r = await fetch("./assets/anatomy/index.json", { cache: "no-cache" });
    if (r.ok) index = await r.json();
  } catch {}

  try {
    await scene.loadBody("./assets/makehuman/body.json", (t, f) => progress("body · " + t, 0.05 + 0.15 * (f || 0)));
  } catch (e) { console.warn("parametric body unavailable:", e); progress("body unavailable, continuing…"); }

  if (index) {
    try { await scene.load(index, (t, f) => progress("anatomy · " + t, 0.2 + 0.8 * (f || 0))); }
    catch (e) { return fail("anatomy", e); }
  } else {
    progress("anatomy assets not built yet (tools/build_anatomy.py)", 1);
  }
  ui.applyBody();
  loading.classList.add("hidden");
  ui.status(index ? "ONLINE" : "NO ANATOMY", index ? "live" : "warn");
  ui.setAbout(aboutHTML(data, index));
  window.__md = { data, scene, ui };
})();

function aboutHTML(data, index) {
  const n = Object.keys(data.exercises).length, m = Object.keys(data.muscles).length;
  const meshes = index ? Object.keys(index.meshes || {}).length : 0;
  return `
  <h3>What this is</h3>
  <p>A 3D muscle atlas for the HEIM exercise library: ${n} exercises, ${m} functional muscle groups${meshes ? `, ${meshes} anatomical meshes` : ""}.
  Click a muscle to see the exercises that work it, ordered by focus or by how common they are (and by what you actually do in HEIM); click an exercise to see its muscles with an estimated share of focus.</p>
  <h3>Percentages</h3>
  <p>Each exercise is assigned a movement pattern with a canonical muscle-share template, then adjusted per exercise. The numbers are an estimate of where the exercise's effort lands (summing to 100%), informed by the library's own primary/secondary tags and the public-domain free-exercise-db. They are not EMG measurements. Method and caveats: <span class="mono">data/MUSCLE-FOCUS-NOTES.md</span>.</p>
  <h3>Sources and licenses</h3>
  <ul>
    <li>Exercises and figures: <a href="https://github.com/bryllim/workout-guide" target="_blank" rel="noopener">Workout Guide</a> by Bryl Lim (code MIT, artwork CC BY-SA 4.0), traced from <a href="https://github.com/everkinetic/data" target="_blank" rel="noopener">Everkinetic</a> (CC BY-SA 4.0); recolored for this display. Via HEIM.</li>
    <li>Muscle tags cross-checked with <a href="https://github.com/yuhonas/free-exercise-db" target="_blank" rel="noopener">free-exercise-db</a> (public domain).</li>
    <li>Anatomy meshes: ${index && index.attribution ? index.attribution : "BodyParts3D, © The Database Center for Life Science, CC BY-SA 2.1 JP; Z-Anatomy, CC BY-SA 4.0"}.</li>
    <li>Parametric body: <a href="http://www.makehumancommunity.org/" target="_blank" rel="noopener">MakeHuman</a> base mesh and shape targets (CC0 1.0).</li>
    <li>Rendering: <a href="https://threejs.org" target="_blank" rel="noopener">three.js</a> (MIT).</li>
  </ul>
  <h3>Keys</h3>
  <p><span class="mono">1 2 3</span> layers · <span class="mono">M F</span> sex · <span class="mono">B</span> body · <span class="mono">P</span> pair sides · <span class="mono">0</span> reset view · <span class="mono">/</span> search · <span class="mono">Esc</span> clear</p>`;
}
