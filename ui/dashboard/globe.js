/* Snow-globe view scene for the Village dashboard (see app.js for the hooks).
 * A walnut shelf holds one snow globe per project; inside each, an origami post office:
 * seven counters around a central post office with your desk in front. Paper cranes
 * carry letters between counters; your stamp lands on the envelope in 3D.
 */
(() => {
const $ = id => document.getElementById(id);
const T = window.THREE;
const stage = $('stage'), labels = $('labels');
const motion = !matchMedia('(prefers-reduced-motion: reduce)').matches;
const ROUTE = ['context', 'planner', 'coder', 'tester', 'reviewer', 'evaluator', 'explainer'];
let ui = null;

const renderer = new T.WebGLRenderer({antialias: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFSoftShadowMap;
stage.prepend(renderer.domElement);
const scene = new T.Scene();
const DAY = new T.Color('#ead7be'), NIGHT = new T.Color('#232a44');
scene.background = DAY.clone();
const camera = new T.PerspectiveCamera(38, 1, 0.03, 300);
const hemi = new T.HemisphereLight(0xfff6e8, 0xb08a6a, 0.75); scene.add(hemi);
const sun = new T.DirectionalLight(0xfff1dc, 0.8); sun.position.set(-8, 16, 12); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, {left: -24, right: 24, top: 12, bottom: -4, near: 1, far: 70}); scene.add(sun);

/* ---------- materials and paper helpers ---------- */
const mats = {};
const pm = (c, o = {}) => { const k = c + JSON.stringify(o); return mats[k] || (mats[k] = new T.MeshStandardMaterial({color: c, flatShading: true, roughness: .85, metalness: 0, ...o})); };
const crease = new T.LineBasicMaterial({color: 0xffffff, transparent: true, opacity: .55});
const paper = (geo, color, parent, x = 0, y = 0, z = 0, o) => {
  const m = new T.Mesh(geo, pm(color, o)); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true;
  m.add(new T.LineSegments(new T.EdgesGeometry(geo, 25), crease)); parent.add(m); return m;
};
const prism = (w, h, d) => {
  const s = new T.Shape(); s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(0, h); s.lineTo(-w / 2, 0);
  const g = new T.ExtrudeGeometry(s, {depth: d, bevelEnabled: false}); g.translate(0, 0, -d / 2); return g;
};
const crane = color => {
  const g = new T.Group(), m = pm(color, {side: T.DoubleSide});
  const tri = pts => { const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pts, 3)); geo.computeVertexNormals(); const me = new T.Mesh(geo, m); me.castShadow = true; return me; };
  g.add(tri([-.15,0,0, .15,0,0, 0,.09,.02,  -.15,0,0, 0,.09,-.02, .15,0,0]));
  g.add(tri([.1,.02,0, .32,.26,0, .15,.06,0,  .32,.26,0, .38,.21,0, .3,.23,.01]));
  g.add(tri([-.1,.02,0, -.34,.22,0, -.15,.06,0]));
  const wl = tri([-.09,.06,0, .11,.06,0, 0,.07,.38]), wr = tri([-.09,.06,0, 0,.07,-.38, .11,.06,0]);
  g.add(wl, wr); g.userData.wings = [wl, wr]; g.scale.setScalar(.5); return g;
};
const duck = () => { const g = new T.Group(); paper(prism(.26, .16, .16), '#ffd84d', g); paper(new T.ConeGeometry(.06, .12, 4), '#ffd84d', g, .11, .2, 0).rotation.z = -.3; paper(new T.ConeGeometry(.025, .07, 4), '#f2a24e', g, .18, .2, 0).rotation.z = -1.57; return g; };
const cat = color => {
  const g = new T.Group(); paper(new T.BoxGeometry(.32, .12, .16), color, g, 0, .06, 0); paper(new T.ConeGeometry(.1, .14, 4), color, g, .18, .13, 0).rotation.z = -1.2;
  paper(new T.ConeGeometry(.03, .07, 3), color, g, .2, .21, .05); paper(new T.ConeGeometry(.03, .07, 3), color, g, .2, .21, -.05);
  g.userData.tail = paper(new T.BoxGeometry(.22, .03, .03), color, g, -.24, .05, 0); return g;
};
const tree = (c, s = 1) => { const g = new T.Group(); paper(new T.CylinderGeometry(.03 * s, .03 * s, .18 * s, 5), '#a0745a', g, 0, .09 * s, 0); paper(new T.ConeGeometry(.16 * s, .36 * s, 5), c, g, 0, .34 * s, 0); paper(new T.ConeGeometry(.12 * s, .26 * s, 5), c, g, 0, .5 * s, 0); return g; };
const signTex = txt => {
  const c = document.createElement('canvas'); c.width = 256; c.height = 96; const x = c.getContext('2d');
  x.fillStyle = '#fffaf1'; x.fillRect(0, 0, 256, 96); x.fillStyle = '#e8604f'; x.font = '800 76px Baloo 2, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(txt, 128, 52);
  return new T.CanvasTexture(c);
};

/* ---------- the shelf ---------- */
const wall = new T.Mesh(new T.PlaneGeometry(120, 40), new T.MeshStandardMaterial({color: '#efdcc2', roughness: 1})); wall.position.set(0, 8, -3); scene.add(wall);
const plank = new T.Mesh(new T.BoxGeometry(1, .5, 5), pm('#9a6b47')); plank.position.set(0, -.25, 0); plank.receiveShadow = plank.castShadow = true; scene.add(plank);
const ends = [-1, 1].map(() => { const b = new T.Mesh(new T.BoxGeometry(.5, 3, 4.6), pm('#7d5435')); b.position.y = -1.6; scene.add(b); return b; });
const books = [['#5b8bd9', 1.6], ['#e8604f', 2.1], ['#f2c14e', 1.8]].map(([c, h], i) => { const b = new T.Mesh(new T.BoxGeometry(.45, h, 1.6), pm(c)); b.position.y = h / 2; b.rotation.z = i === 2 ? -.18 : 0; b.castShadow = true; scene.add(b); return b; });
const plant = new T.Group(); scene.add(plant);
{ const pot = new T.Mesh(new T.CylinderGeometry(.55, .4, .8, 8), pm('#d98a6a')); pot.position.y = .4; pot.castShadow = true; plant.add(pot);
  for (let i = 0; i < 5; i++) { const l = new T.Mesh(new T.ConeGeometry(.22, 1.2, 4), pm('#8cc48a')); l.position.set(Math.cos(i * 1.3) * .25, 1.3, Math.sin(i * 1.3) * .25); l.rotation.set(Math.sin(i * 1.3) * .5, 0, Math.cos(i * 1.3) * .5); plant.add(l); } }

/* ---------- one snow globe per project ---------- */
const R = 2.6, BASE_H = .9, CY = BASE_H + 2.2, DISC_Y = CY - 1.25, DISC_R = Math.sqrt(R * R - 1.25 * 1.25) - .08, SPACING = 6;
const globes = new Map(), tracked = [], pick = [];
const track = (el, obj, dy, show) => { labels.appendChild(el); const t = {el, obj, dy, show}; tracked.push(t); return t; };

const makeGlobe = summary => {
  const id = summary.id, g = new T.Group(); scene.add(g);
  const b1 = new T.Mesh(new T.CylinderGeometry(2.05, 2.35, BASE_H, 10), pm('#6f4a30')); b1.position.y = BASE_H / 2; b1.castShadow = b1.receiveShadow = true; g.add(b1);
  const ring = new T.Mesh(new T.TorusGeometry(2.06, .08, 6, 40), new T.MeshStandardMaterial({color: '#c9a24a', metalness: .7, roughness: .35})); ring.rotation.x = Math.PI / 2; ring.position.y = BASE_H; g.add(ring);
  const glass = new T.Mesh(new T.SphereGeometry(R, 48, 32), new T.MeshPhongMaterial({color: 0xdff3ff, transparent: true, opacity: .11, shininess: 140, specular: 0xffffff, depthWrite: false})); glass.position.y = CY; g.add(glass);
  const village = new T.Group(); village.position.y = DISC_Y; g.add(village);
  paper(new T.CylinderGeometry(DISC_R, DISC_R, .12, 11), '#bfe0b0', village, 0, -.06, 0);
  for (let i = 0; i < 11; i++) { const a = i / 11 * Math.PI * 2; paper(new T.CylinderGeometry(.06, .06, .02, 6), '#ffffff', village, Math.cos(a) * 1.0, .01, Math.sin(a) * 1.0); }
  /* the post office, with your desk in front */
  const po = new T.Group(); village.add(po);
  paper(new T.BoxGeometry(.9, .62, .7), '#fff3e2', po, 0, .31, -.1); paper(prism(1.06, .42, .84), '#e8604f', po, 0, .62, -.1);
  const sign = new T.Mesh(new T.PlaneGeometry(.7, .26), new T.MeshBasicMaterial({map: signTex('POST')})); sign.position.set(0, .5, .26); po.add(sign);
  paper(new T.BoxGeometry(.2, .32, .02), '#7a4f3a', po, 0, .16, .26);
  paper(new T.CylinderGeometry(.012, .012, .36, 4), '#2f3b5c', po, .42, 1.0, -.1); paper(new T.BoxGeometry(.18, .1, .01), '#f2c14e', po, .52, 1.12, -.1);
  const desk = new T.Group(); desk.position.set(0, 0, .62); village.add(desk);
  paper(new T.BoxGeometry(.6, .2, .3), '#c98f62', desk, 0, .1, 0);
  const env = new T.Group(); env.position.set(-.1, .215, 0); desk.add(env);
  paper(new T.BoxGeometry(.24, .016, .16), '#ffffff', env); paper(prism(.24, .08, .004), '#ffe1dc', env, 0, .01, 0).rotation.x = -Math.PI / 2;
  const ink = new T.Mesh(new T.RingGeometry(.035, .05, 16), new T.MeshBasicMaterial({color: '#c8402f', transparent: true, opacity: 0, side: T.DoubleSide}));
  ink.rotation.x = -Math.PI / 2; ink.position.set(-.1, .226, 0); desk.add(ink);
  const stamp = new T.Group(); stamp.position.set(.16, .2, 0); desk.add(stamp);
  paper(new T.BoxGeometry(.09, .03, .07), '#e8604f', stamp, 0, .015, 0); paper(new T.CylinderGeometry(.015, .015, .09, 6), '#a0745a', stamp, 0, .075, 0); paper(new T.SphereGeometry(.03, 6, 4), '#a0745a', stamp, 0, .13, 0);
  /* the seven counters around the ring */
  const kiosks = {};
  ui.AGENTS.filter(a => a.key !== 'you').forEach((a, i) => {
    const ang = -Math.PI / 2 - 1.05 + i * (Math.PI * 2 - 2.1) / 6 + Math.PI, k = new T.Group();
    k.position.set(Math.cos(ang) * 1.55, 0, Math.sin(ang) * 1.55); k.rotation.y = -ang - Math.PI / 2; village.add(k);
    paper(new T.BoxGeometry(.4, .32, .34), '#fff6ea', k, 0, .16, 0); paper(prism(.5, .24, .42), a.color, k, 0, .32, 0);
    const w = new T.Mesh(new T.PlaneGeometry(.1, .09), new T.MeshStandardMaterial({color: '#cfe8ff', emissive: '#000000'})); w.position.set(.1, .2, .171); k.add(w);
    paper(new T.BoxGeometry(.11, .18, .01), '#7a4f3a', k, -.06, .09, .172);
    k.traverse(o => { o.userData.kiosk = a.key; o.userData.globe = id; }); pick.push(k);
    const el = document.createElement('div'); el.className = 'lbl'; el.onclick = () => ui.showCounter(a.key);
    kiosks[a.key] = {g: k, win: w.material, el, status: 'idle'};
    track(el, k, .75, () => inside === id && current === id);
  });
  [[0, -1.0, '#f4a9bf'], [-.75, -.75, '#8cc48a'], [.8, -.7, '#c7b3f5'], [-1.25, .7, '#ffe07a'], [1.25, .75, '#8fc4f5']].forEach(([tx, tz, c]) => { const t = tree(c, .9); t.position.set(tx, 0, tz); village.add(t); });
  const kitty = cat(['#f4a259', '#b9b4c7', '#ffffff'][globes.size % 3]); kitty.position.set(.05, .79, -.1); kitty.rotation.y = .3; village.add(kitty);
  const ducks = [0, Math.PI].map(ph => { const d = duck(); village.add(d); return {d, ph}; });
  const N = 260, pos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) { const r = Math.random() * (R - .2), a = Math.random() * 6.28; pos[i * 3] = Math.cos(a) * r * .9; pos[i * 3 + 1] = Math.random() * R * 1.6 - R * .4; pos[i * 3 + 2] = Math.sin(a) * r * .9; }
  const sg = new T.BufferGeometry(); sg.setAttribute('position', new T.BufferAttribute(pos, 3));
  const snow = new T.Points(sg, new T.PointsMaterial({color: 0xffffff, size: .05, transparent: true, opacity: .5, depthWrite: false})); snow.position.y = CY - R * .2; g.add(snow);
  const light = new T.PointLight(0xffd9a0, night ? 1.4 : 0, 6); light.position.set(0, CY + .6, 0); g.add(light);
  const cranes = [0, 1].map(i => { const c = crane(['#ffd1dc', '#ffffff'][i]); c.visible = false; village.add(c); return {c, leg: null, t: i * .5}; });
  const plq = document.createElement('div'); plq.className = 'plq'; plq.onclick = () => enter(id);
  const anchor = new T.Object3D(); anchor.position.set(0, .2, 2.4); g.add(anchor);
  track(plq, anchor, 0, () => !inside);
  glass.userData.globe = b1.userData.globe = id; pick.push(glass, b1);
  const G = {id, g, glass, village, kiosks, env, ink, stamp, kitty, ducks, snow, light, cranes, plq, summary, hover: 0, hoverOn: false, anim: null, x: 0};
  globes.set(id, G); return G;
};

/* the empty globe: start a new post office */
const newGlobe = new T.Group(); newGlobe.scale.setScalar(.55); scene.add(newGlobe);
{ const b = new T.Mesh(new T.CylinderGeometry(2.05, 2.35, BASE_H, 10), pm('#6f4a30')); b.position.y = BASE_H / 2; b.castShadow = true; newGlobe.add(b);
  const gl = new T.Mesh(new T.SphereGeometry(R, 32, 24), new T.MeshPhongMaterial({color: 0xdff3ff, transparent: true, opacity: .2, shininess: 120, depthWrite: false})); gl.position.y = CY; newGlobe.add(gl);
  gl.userData.newGlobe = b.userData.newGlobe = true; pick.push(gl, b);
  const el = document.createElement('div'); el.className = 'plq new'; el.innerHTML = '<b>+ New</b><span>run /village:init</span>';
  el.onclick = () => ui.toast('Open a repo in Claude Code and run /village:init');
  const an = new T.Object3D(); an.position.set(0, .2, 2.4); newGlobe.add(an); track(el, an, 0, () => !inside); }

/* place the globes along the shelf and size the shelf to fit */
const SHELF = {pos: new T.Vector3(0, 5.4, 17), tgt: new T.Vector3(0, 2.9, 0)};
const layout = () => {
  const list = [...globes.values()], n = list.length, width = Math.max(1, n) * SPACING + 4;
  const left = -width / 2;
  list.forEach((G, i) => { G.x = left + SPACING / 2 + i * SPACING; G.g.position.x = G.x; });
  newGlobe.position.set(left + n * SPACING + 2.2, 0, .3);
  const total = width + 6; plank.scale.x = total + 2; plank.position.x = left + width / 2 + 1;
  ends[0].position.x = left - 4; ends[1].position.x = left + total - 1;
  books.forEach((b, i) => b.position.set(left - 3 + i * .5, b.position.y, -.6)); plant.position.set(left + total - 2, 0, -.2);
  const minX = (n ? list[0].x : newGlobe.position.x) - R - .5, maxX = newGlobe.position.x + 1.6;
  const span = maxX - minX, aspect = Math.max(.6, camera.aspect || 1.4), halfFov = Math.tan(19 * Math.PI / 180) * aspect;
  SHELF.tgt.set((minX + maxX) / 2, 3.6, 0); SHELF.pos.set(SHELF.tgt.x, 6.2, Math.max(15, (span / 2 + 1) / halfFov + 2));
};

/* ---------- live data ---------- */
let current = null, inside = null, night = false, wantFly = location.hash.startsWith('#p-');
const plaqueText = s => {
  if (s.gate_open) return 'a letter is waiting';
  if (!s.active) return s.phase === 'done' ? 'delivered' : 'quiet';
  const st = s.step || {};
  return s.phase === 'step' && st.total ? `letter ${st.current || 0}/${st.total} in progress` : `${s.phase}`;
};
const legsFor = (statuses, gate) => {
  if (gate) { const from = gate.kind === 'step' || gate.kind === 'patch' ? 'reviewer' : gate.kind === 'final' ? 'evaluator' : 'planner'; return [[from, 'desk']]; }
  const working = ROUTE.filter(k => statuses[k] === 'working');
  return working.slice(0, 2).map(k => k === 'explainer' ? ['desk', 'explainer'] : [ROUTE[Math.max(0, ROUTE.indexOf(k) - 1)], k]);
};
const applyStatuses = (G, statuses, gate) => {
  ui.AGENTS.filter(a => a.key !== 'you').forEach(a => {
    const k = G.kiosks[a.key], st = statuses[a.key] || 'idle', [sl, col] = ui.ST[st] || ui.ST.idle;
    k.status = st; k.el.innerHTML = `<span>${a.n} ${a.name}</span><i style="color:${col}">${a.agent} · ${sl}</i>`;
    k.win.emissive.set(st === 'working' ? '#ffb84d' : night ? '#ffd36b' : '#000000');
  });
  const legs = legsFor(statuses, gate);
  G.cranes.forEach((c, i) => { const leg = legs[i] || null; if (JSON.stringify(leg) !== JSON.stringify(c.leg)) { c.leg = leg; c.t = i * .5; } c.c.visible = !!leg; });
};

/* ---------- camera: shelf view and fly-in ---------- */
const view = {th: 0, ph: .95, r: 5.4, tgt: new T.Vector3()};
let fly = null, drag = null, downAt = null, yaw = 0, pitch = 0;
const curTgt = SHELF.tgt.clone(); camera.position.copy(SHELF.pos);
const camTo = (pos, tgt, dur = 1.3) => { fly = {from: camera.position.clone(), fromT: curTgt.clone(), to: pos.clone(), toT: tgt.clone(), t: 0, dur: motion ? dur : .01}; };
const insidePos = () => { const {th, ph, r, tgt} = view; return new T.Vector3(tgt.x + r * Math.sin(ph) * Math.sin(th), tgt.y + r * Math.cos(ph), tgt.z + r * Math.sin(ph) * Math.cos(th)); };
const flyTo = id => {
  const G = globes.get(id); if (!G) return;
  inside = id; view.tgt.set(G.x, DISC_Y + .45, 0); view.th = 0; view.ph = .95; view.r = 5.4; camTo(insidePos(), view.tgt);
  $('back').hidden = false; $('hint').textContent = 'Drag to look around · click a counter · stamp the letter on the right';
  $('crumbP').textContent = '› ' + G.summary.name;
};
const enter = id => { ui.select(id); flyTo(id); };
const toShelf = () => {
  inside = null; layout(); camTo(SHELF.pos, SHELF.tgt);
  $('back').hidden = true; $('hint').textContent = 'Click a snow globe to fly inside · drag to look around'; $('crumbP').textContent = '';
};
$('back').onclick = toShelf; $('toShelf').onclick = toShelf;
document.addEventListener('keydown', e => { if (e.key === 'Escape' && inside && !document.querySelector('#modal.open')) toShelf(); });
$('viewPaper').onclick = () => { try { localStorage.setItem('village-view', 'paper'); } catch (e) {} location.href = 'paper.html' + location.hash; };

const cv = renderer.domElement, ray = new T.Raycaster(), mv = new T.Vector2();
const hit = e => { const r = cv.getBoundingClientRect(); mv.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1); ray.setFromCamera(mv, camera); return ray.intersectObjects(pick, true); };
cv.addEventListener('pointerdown', e => { drag = {x: e.clientX, y: e.clientY}; downAt = {x: e.clientX, y: e.clientY}; cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove', e => {
  if (drag) {
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag = {x: e.clientX, y: e.clientY};
    if (inside && !fly) { view.th -= dx * .006; view.ph = Math.min(1.4, Math.max(.45, view.ph - dy * .005)); }
    else if (!inside) { yaw = Math.max(-.35, Math.min(.35, yaw - dx * .002)); pitch = Math.max(-.15, Math.min(.2, pitch - dy * .002)); }
    return;
  }
  if (!inside) { const h = hit(e)[0], id = h && h.object.userData.globe; globes.forEach(G => { G.hoverOn = G.id === id; }); cv.style.cursor = id || (h && h.object.userData.newGlobe) ? 'pointer' : 'grab'; }
});
cv.addEventListener('pointerup', e => {
  drag = null; if (!downAt || Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) > 5) { downAt = null; return; } downAt = null;
  const h = hit(e).find(x => x.object.userData.globe || x.object.userData.kiosk || x.object.userData.newGlobe); if (!h) return;
  const u = h.object.userData;
  if (u.newGlobe && !inside) return ui.toast('Open a repo in Claude Code and run /village:init');
  if (!inside && u.globe) return enter(u.globe);
  if (inside && u.kiosk && u.globe === inside) ui.showCounter(u.kiosk);
});
cv.addEventListener('wheel', e => { if (!inside) return; e.preventDefault(); view.r = Math.min(7, Math.max(2.2, view.r * (1 + Math.sign(e.deltaY) * .08))); }, {passive: false});

/* ---------- loop ---------- */
const size = () => { const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); if (ui) layout(); };
new ResizeObserver(size).observe(stage); size();
const ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
const v = new T.Vector3(), tmp = new T.Vector3(), clock = new T.Clock();
const spot = (G, key) => key === 'desk' ? new T.Vector3(-.1, .3, .62) : key === 'sky' ? new T.Vector3(0, 3, 0) : G.kiosks[key].g.position.clone().setY(.42);
const runStamp = (G, A, dt) => {
  A.t += dt; const s = A.t;
  if (A.press) {
    if (s < .3) { const k = s / .3; G.stamp.position.set(.16 - .26 * k, .2 + .16 * Math.sin(k * Math.PI * .5), 0); }
    else if (s < .5) G.stamp.position.set(-.1, .2 + .16 * (1 - (s - .3) / .2), 0);
    else if (s < .6) { G.stamp.position.set(-.1, .2, 0); G.ink.material.color.set(A.color); G.ink.material.opacity = 1; }
    else if (s < .9) { const k = (s - .6) / .3; G.stamp.position.set(-.1 + .26 * k, .2 + .12 * Math.sin(k * Math.PI), 0); }
    else G.stamp.position.set(.16, .2, 0);
  }
  const start = A.press ? .9 : 0, end = start + 1.7;
  if (s > start && s < end) {
    const k = ease((s - start) / 1.7), to = A.to === 'bin' ? new T.Vector3(-.1, .1, .62) : spot(G, A.to);
    G.env.position.set(-.1 + (to.x + .1) * k, .215 + (A.to === 'bin' ? -.1 * k : Math.sin(k * Math.PI) * 1.0 + (to.y - .3) * k), (to.z - .62) * k);
    G.env.rotation.z = k * 6; G.env.scale.setScalar(1 - k * (A.to === 'bin' ? .95 : .6)); G.ink.material.opacity = Math.max(0, 1 - k * 1.5);
  }
  if (s >= end) { G.env.position.set(-.1, .215, 0); G.env.rotation.z = 0; G.env.scale.setScalar(1); G.ink.material.opacity = 0; G.anim = null; }
};
const loop = () => {
  const dt = Math.min(clock.getDelta(), .05), t = clock.elapsedTime;
  if (fly) { fly.t += dt / fly.dur; const k = ease(Math.min(1, fly.t)); camera.position.lerpVectors(fly.from, fly.to, k); curTgt.lerpVectors(fly.fromT, fly.toT, k); if (fly.t >= 1) fly = null; }
  else if (inside) { camera.position.copy(insidePos()); curTgt.copy(view.tgt); }
  else { camera.position.set(SHELF.pos.x + Math.sin(yaw) * 6, SHELF.pos.y + pitch * 8, SHELF.pos.z); curTgt.copy(SHELF.tgt); }
  camera.lookAt(curTgt);
  globes.forEach(G => {
    const isIn = inside === G.id, waiting = G.summary.gate_open;
    G.glass.material.opacity += ((isIn ? 0 : .11) - G.glass.material.opacity) * .08; G.glass.visible = G.glass.material.opacity > .01;
    G.hover += (((G.hoverOn && !inside) ? 1 : 0) - G.hover) * .12; G.g.position.y = G.hover * .25;
    G.snow.material.opacity = waiting ? .95 : .45;
    if (motion) {
      const a = G.snow.geometry.attributes.position, sp = waiting ? .45 : .12;
      for (let i = 0; i < a.count; i++) { let y = a.getY(i) - sp * dt * (.6 + (i % 7) / 7); if (y < -R * .35) y += R * 1.6; a.setY(i, y); a.setX(i, a.getX(i) + Math.sin(t + i) * .0008); }
      a.needsUpdate = true;
      G.cranes.forEach((c, i) => {
        if (!c.leg) return; c.t = (c.t + dt * .16) % 1;
        const from = spot(G, c.leg[0]), to = spot(G, c.leg[1]), k = ease(c.t);
        v.lerpVectors(from, to, k); v.y += Math.sin(k * Math.PI) * .7 + .1; c.c.position.copy(v);
        tmp.subVectors(to, from); c.c.rotation.y = Math.atan2(-tmp.z, tmp.x);
        const f = Math.sin(t * 10 + i) * .6; c.c.userData.wings[0].rotation.x = f; c.c.userData.wings[1].rotation.x = -f;
      });
      G.kitty.userData.tail.rotation.y = Math.sin(t * 2) * .5;
      G.ducks.forEach(({d, ph}) => { const a2 = t * .4 + ph; d.position.set(Math.cos(a2), 0, Math.sin(a2)); d.rotation.y = -a2 + Math.PI / 2; });
      Object.values(G.kiosks).forEach((k, i) => { k.g.position.y = k.status === 'working' ? Math.abs(Math.sin(t * 4 + i)) * .03 : 0; });
    }
    if (G.anim) runStamp(G, G.anim, dt);
  });
  renderer.render(scene, camera);
  const W2 = stage.clientWidth / 2, H2 = stage.clientHeight / 2;
  tracked.forEach(({el, obj, dy, show}) => {
    if (!show() || fly) { el.style.display = 'none'; return; }
    obj.getWorldPosition(v); v.y += dy; v.project(camera);
    if (v.z > 1 || Math.abs(v.x) > 1.1 || Math.abs(v.y) > 1.1) { el.style.display = 'none'; return; }
    el.style.display = ''; el.style.transform = `translate(${(v.x * W2 + W2).toFixed(1)}px,${(-v.y * H2 + H2).toFixed(1)}px) translate(-50%,-100%)`;
  });
  requestAnimationFrame(loop);
};

/* ---------- hooks for app.js ---------- */
window.VillageScene = {
  init(api) { ui = api; layout(); loop(); },
  projects(list, currentId) {
    let changed = false;
    list.forEach(s => { if (!globes.has(s.id)) { makeGlobe(s); changed = true; } });
    globes.forEach((G, id) => { if (!list.some(s => s.id === id)) { scene.remove(G.g); G.plq.remove(); Object.values(G.kiosks).forEach(k => k.el.remove()); globes.delete(id); changed = true; } });
    list.forEach(s => { const G = globes.get(s.id); G.summary = s; G.plq.classList.toggle('wait', !!s.gate_open); G.plq.innerHTML = `<b>${ui.esc(s.name)}</b><span>${ui.esc(plaqueText(s))}</span>`; if (!s.active && s.id !== currentId) applyStatuses(G, {}, null); });
    if (changed && !inside) { layout(); camTo(SHELF.pos, SHELF.tgt, .6); }
    const switched = currentId !== current; current = currentId;
    if (current && (wantFly || (inside && switched))) { wantFly = false; flyTo(current); }
  },
  detail(d, statuses) { const G = globes.get(d.summary.id); if (G) applyStatuses(G, statuses, d.gate); },
  stamped(gate, decision) {
    const G = globes.get(current); if (!G || !motion) return;
    const planner = !['step', 'patch', 'final'].includes(gate.kind);
    const to = decision === 'approve' ? (gate.kind === 'final' ? 'sky' : planner ? 'planner' : 'coder')
             : decision === 'answer' ? 'planner'
             : decision === 'changes' ? (planner ? 'planner' : 'coder') : 'bin';
    G.anim = {t: 0, press: decision === 'approve' || decision === 'answer', to, color: '#c8402f'};
  },
  night(on) {
    night = on; scene.background.copy(on ? NIGHT : DAY); hemi.intensity = on ? .25 : .75; sun.intensity = on ? .12 : .8;
    wall.material.color.set(on ? '#3a3550' : '#efdcc2');
    globes.forEach(G => { G.light.intensity = on ? 1.4 : 0; Object.values(G.kiosks).forEach(k => k.win.emissive.set(k.status === 'working' ? '#ffb84d' : on ? '#ffd36b' : '#000000')); });
  },
};
})();
