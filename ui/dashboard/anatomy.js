/* Village · code anatomy: one card per file, its functions, methods, interfaces, structs and classes,
   and arrows for who calls whom, which struct implements which interface, and which type uses which.
   map.js opens it with VillageAnatomy.render(host, anatomy, options). */
(() => {
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const CARD_W = 300, HEAD = 40, ROW = 30, GAP_X = 130, GAP_Y = 30, PAD = 40;
const BADGE = {func: ['fn', 'Function'], method: ['fn', 'Method'], interface: ['I', 'Interface'], struct: ['S', 'Struct'], class: ['C', 'Class'], type: ['T', 'Type'], service: ['◎', 'Outside the code']};
const WHAT = {broker: '◎', stream: '≋', queue: '≋', subject: '#', topic: '#', database: '⛁', api: '↗', service: '◎'};
const ORDER = {service: 0, interface: 0, struct: 1, class: 1, type: 2, func: 3, method: 4};
const OUTSIDE = '§outside';
const STEP_WORD = {start: 'starts', do: 'does', call: 'calls', return: 'returns', send: 'sends', receive: 'receives', stop: 'stops'};
const EDGE = {
  calls: {dash: '', marker: 'anFill', words: 'calls'},
  implements: {dash: '7 5', marker: 'anHollow', words: 'implements'},
  uses: {dash: '2 5', marker: 'anOpen', words: 'uses'},
  embeds: {dash: '', marker: 'anHollow', words: 'embeds'},
  inherits: {dash: '', marker: 'anHollow', words: 'inherits'},
};

let state = null;

function layout(symbols, edges, steps) {
  // things outside the code (a broker, a stream) share one card per repo
  const fileKey = s => `${s.repo || ''}|${s.kind === 'service' ? OUTSIDE : s.file}`;
  const files = new Map();
  symbols.forEach(s => { if (!files.has(fileKey(s))) files.set(fileKey(s), {key: fileKey(s), repo: s.repo, file: s.kind === 'service' ? OUTSIDE : s.file, rows: []}); files.get(fileKey(s)).rows.push(s); });
  files.forEach(f => f.rows.sort((a, b) => (ORDER[a.kind] ?? 9) - (ORDER[b.kind] ?? 9) || a.line - b.line));
  const byId = new Map(symbols.map(s => [s.id, s]));
  // columns: callers on the left, what they call on the right; an interface sits left of what implements it
  const rank = new Map([...files.keys()].map(k => [k, 0]));
  const links = edges.map(e => {
    const a = byId.get(e.from), b = byId.get(e.to); if (!a || !b) return null;
    const [x, y] = e.kind === 'implements' ? [fileKey(b), fileKey(a)] : [fileKey(a), fileKey(b)];
    return x === y ? null : [x, y];
  }).filter(Boolean);
  (steps || []).forEach(st => {
    const a = byId.get(st.at), b = byId.get(st.to);
    if (a && b && st.kind !== 'return' && fileKey(a) !== fileKey(b)) links.push([fileKey(a), fileKey(b)]);
  });
  for (let i = 0; i < files.size; i++) {
    let moved = false;
    links.forEach(([x, y]) => { if (rank.get(y) < rank.get(x) + 1 && rank.get(x) + 1 < files.size) { rank.set(y, rank.get(x) + 1); moved = true; } });
    if (!moved) break;
  }
  const cols = [];
  files.forEach(f => { const r = rank.get(f.key); (cols[r] = cols[r] || []).push(f); });
  const pos = new Map();
  let height = 0;
  cols.filter(Boolean).forEach((col, ci) => {
    col.sort((a, b) => (a.repo || '').localeCompare(b.repo || '') || a.file.localeCompare(b.file));
    let y = PAD;
    col.forEach(f => {
      f.x = PAD + ci * (CARD_W + GAP_X); f.y = y; f.h = HEAD + f.rows.length * ROW + 8;
      f.rows.forEach((s, i) => pos.set(s.id, {f, y: f.y + HEAD + i * ROW + ROW / 2}));
      y += f.h + GAP_Y;
    });
    height = Math.max(height, y);
  });
  const width = PAD * 2 + cols.filter(Boolean).length * (CARD_W + GAP_X) - GAP_X;
  return {files: [...files.values()], pos, width: Math.max(width, 400), height: Math.max(height + PAD, 300)};
}

function edgePath(a, b) {
  const ax = a.f.x, bx = b.f.x;
  if (bx > ax) { const x1 = ax + CARD_W, x2 = bx - 2, d = Math.max(40, (x2 - x1) / 2); return {d: `M${x1} ${a.y} C${x1 + d} ${a.y} ${x2 - d} ${b.y} ${x2} ${b.y}`, mx: (x1 + x2) / 2, my: (a.y + b.y) / 2}; }
  if (bx < ax) { const x1 = ax, x2 = bx + CARD_W + 2, d = Math.max(40, (x1 - x2) / 2); return {d: `M${x1} ${a.y} C${x1 - d} ${a.y} ${x2 + d} ${b.y} ${x2} ${b.y}`, mx: (x1 + x2) / 2, my: (a.y + b.y) / 2}; }
  const x = ax + CARD_W, bend = 46 + Math.min(60, Math.abs(b.y - a.y) / 4);
  return {d: `M${x} ${a.y} C${x + bend} ${a.y} ${x + bend} ${b.y} ${x + 2} ${b.y}`, mx: x + bend * .75, my: (a.y + b.y) / 2};
}

function draw() {
  const {host, anatomy, opts} = state;
  const all = anatomy.symbols || [], allEdges = anatomy.edges || [];
  // a part picked in the menu: its symbols and the ones they connect to
  let symbols = all;
  if (state.focus) {
    const own = new Set(all.filter(s => s.node === state.focus).map(s => s.id));
    const near = new Set(own);
    allEdges.forEach(e => { if (own.has(e.from)) near.add(e.to); if (own.has(e.to)) near.add(e.from); });
    symbols = all.filter(s => near.has(s.id));
  }
  const ids = new Set(symbols.map(s => s.id));
  const edges = allEdges.filter(e => ids.has(e.from) && ids.has(e.to));
  const runs = anatomy.runs || [], run = runs.find(r => r.id === state.runId) || runs[0];
  const L = layout(symbols, edges, run ? run.steps : []);
  state.size = {w: L.width, h: L.height}; state.L = L; state.symbols = symbols;
  const now = opts.now || '#d6336c', multiRepo = new Set(all.map(s => s.repo).filter(Boolean)).size > 1;
  const nodes = [...new Set(all.map(s => s.node).filter(Boolean))];
  const label = opts.nodeLabel || (n => n);
  const lines = edges.map((e, i) => {
    const a = L.pos.get(e.from), b = L.pos.get(e.to), k = EDGE[e.kind] || EDGE.uses, p = edgePath(a, b);
    const from = symbols.find(s => s.id === e.from), to = symbols.find(s => s.id === e.to);
    const tip = `${from.name} ${k.words} ${to.name}${e.label ? ' · ' + e.label : ''}${e.line ? ` · ${from.file}:${e.line}` : ''}`;
    const text = e.label || (e.kind === 'calls' ? '' : k.words);
    return `<g class="an-edge k-${e.kind}" data-a="${esc(e.from)}" data-b="${esc(e.to)}"><title>${esc(tip)}</title>`
      + `<path d="${p.d}" stroke-dasharray="${k.dash}" marker-end="url(#${k.marker})"/>`
      + (text ? `<text x="${p.mx}" y="${p.my - 6}" text-anchor="middle">${esc(text)}</text>` : '') + `</g>`;
  }).join('');
  const cards = L.files.map(f => {
    const outside = f.file === OUTSIDE;
    const parts = outside ? ['Outside the code'] : f.file.split('/'), name = parts.pop(), dir = parts.join('/');
    const rows = f.rows.map(s => {
      const [b0, kind] = BADGE[s.kind] || ['?', s.kind], b = s.kind === 'service' ? (WHAT[s.what] || '◎') : b0;
      const owner = s.kind === 'method' && s.container ? `<i>${esc(s.container.replace(/^\*/, ''))}.</i>` : '';
      // short words on the row; the legend says whose
      const tag = s.status === 'new' ? `<em style="background:${now}" title="${esc(opts.newWord || 'new')}">new</em>` : s.status === 'changed' ? `<em class="ch" style="color:${now};border-color:${now}" title="${esc(opts.changedWord || 'changed')}">changed</em>` : '';
      return `<button class="an-row s-${s.status || 'old'}${state.picked === s.id ? ' on' : ''}" data-id="${esc(s.id)}" style="${s.status ? `--now:${now}` : ''}" title="${esc(s.signature || s.name)}${s.note ? '\n' + esc(s.note) : ''}">`
        + `<span class="b b-${s.kind}" aria-label="${esc(kind)}">${b}</span><span class="nm">${owner}${esc(s.short || s.name)}</span>${tag}<span class="ln">${s.kind === 'service' ? esc(s.file.split('/').pop() + ':' + s.line) : s.line}</span></button>`;
    }).join('');
    return `<section class="an-card${outside ? ' outside' : ''}" style="left:${f.x}px;top:${f.y}px;width:${CARD_W}px;height:${f.h}px">`
      + `<header title="${esc((f.repo ? f.repo + ' · ' : '') + f.file)}">${multiRepo && f.repo ? `<span class="rp">${esc(f.repo)}</span>` : ''}<span class="dir">${esc(dir ? dir + '/' : '')}</span><b>${esc(name)}</b></header>${rows}</section>`;
  }).join('');
  host.innerHTML = `<div class="an-bar">`
    + (nodes.length > 1 ? `<label class="sr" for="anFocus">Show</label><select id="anFocus" class="mv-which"><option value="">All parts</option>${nodes.map(n => `<option value="${esc(n)}"${state.focus === n ? ' selected' : ''}>${esc(label(n))}</option>`).join('')}</select>` : '')
    + `<span class="an-count">${symbols.length} symbols · ${edges.length} links</span>`
    + (runs.length ? `<span class="an-runs">${runs.length > 1 ? `<label class="sr" for="anRun">Case</label><select id="anRun" class="mv-which">${runs.map(r => `<option value="${esc(r.id)}"${run && r.id === run.id ? ' selected' : ''}>${esc(r.title)}</option>`).join('')}</select>` : ''}<button class="chip an-play" id="anSim" title="${esc(run.title)}">▶ Simulate</button></span>`
      // no simulation yet: say how to get one, instead of hiding the button without a word
      : `<span class="an-runs an-norun">No simulation yet${opts.addCommand ? ` · type in Claude Code <code>${esc(opts.addCommand)}</code>` : ''}</span>`)
    + `</div><div class="an-sim" id="anSimBox" hidden aria-live="polite"></div>`
    + `<div class="an-scroll" id="anScroll"><div class="an-canvas" id="anCanvas" style="width:${L.width}px;height:${L.height}px;transform:scale(${state.zoom})">`
    + `<svg class="an-svg" width="${L.width}" height="${L.height}" aria-hidden="true"><defs>`
    + `<marker id="anFill" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker>`
    + `<marker id="anHollow" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto-start-reverse"><path d="M1 1L11 6L1 11z" fill="var(--paper,#fbfcfd)" stroke="context-stroke" stroke-width="1.4"/></marker>`
    + `<marker id="anOpen" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="context-stroke" stroke-width="1.6"/></marker>`
    + `</defs>${lines}<g id="anSimLayer"></g></svg>${cards}</div></div>`
    + `<details class="an-legend" open><summary>Anatomy</summary><div>`
    + `<p><span class="b b-func">fn</span> function or method <span class="b b-interface">I</span> interface <span class="b b-struct">S</span> struct <span class="b b-class">C</span> class <span class="b b-type">T</span> type${all.some(s => s.kind === 'service') ? ' <span class="b b-service">◎</span> outside the code' : ''}</p>`
    + `<p><svg width="34" height="10"><path d="M2 5H30" class="lg k-calls"/></svg> calls <svg width="34" height="10"><path d="M2 5H30" class="lg k-implements"/></svg> implements <svg width="34" height="10"><path d="M2 5H30" class="lg k-uses"/></svg> uses</p>`
    + (all.some(s => s.status) ? `<p><span class="sw" style="background:${now}"></span>${esc(opts.newWord || 'new')} <span class="sw o" style="border-color:${now}"></span>${esc(opts.changedWord || 'changed')}</p>` : '')
    + `<p class="an-hint">Hover a row to follow its links · click it to open the code at that line</p></div></details>`;
  if (!symbols.length) host.querySelector('#anCanvas').innerHTML = `<p class="an-empty">${esc(opts.empty || 'No anatomy yet.')}</p>`;
  const focus = host.querySelector('#anFocus');
  if (focus) focus.onchange = () => { state.focus = focus.value; draw(); fit(); };
  const canvas = host.querySelector('#anCanvas');
  const lit = id => {
    canvas.classList.toggle('lit', !!id);
    const near = new Set([id]);
    canvas.querySelectorAll('.an-edge').forEach(g => {
      const on = !!id && (g.dataset.a === id || g.dataset.b === id);
      g.classList.toggle('on', on);
      if (on) { near.add(g.dataset.a); near.add(g.dataset.b); }
    });
    canvas.querySelectorAll('.an-row').forEach(r => r.classList.toggle('near', !!id && near.has(r.dataset.id)));
  };
  canvas.querySelectorAll('.an-row').forEach(r => {
    r.onmouseenter = r.onfocus = () => lit(r.dataset.id);
    r.onmouseleave = r.onblur = () => lit(state.picked);
    r.onclick = () => {
      state.picked = r.dataset.id;
      canvas.querySelectorAll('.an-row').forEach(x => x.classList.toggle('on', x === r));
      lit(state.picked);
      const s = all.find(x => x.id === r.dataset.id);
      if (s && opts.onPick) opts.onPick(s);
    };
  });
  if (state.picked) lit(state.picked);
  const runPick = host.querySelector('#anRun');
  if (runPick) runPick.onchange = () => { stopSim(); state.runId = runPick.value; draw(); };
  const simBtn = host.querySelector('#anSim');
  if (simBtn) simBtn.onclick = () => startSim(run);
  // drag the background to move around
  const scroll = host.querySelector('#anScroll');
  let drag = null;
  scroll.onpointerdown = e => { if (e.target.closest('.an-row,select')) return; drag = {x: e.clientX, y: e.clientY, l: scroll.scrollLeft, t: scroll.scrollTop}; scroll.setPointerCapture(e.pointerId); scroll.classList.add('drag'); };
  scroll.onpointermove = e => { if (drag) { scroll.scrollLeft = drag.l - (e.clientX - drag.x); scroll.scrollTop = drag.t - (e.clientY - drag.y); } };
  scroll.onpointerup = scroll.onpointercancel = () => { drag = null; scroll.classList.remove('drag'); };
}

/* ---- simulation: play one real case, step by step ---- */
const reduced = () => window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
function startSim(run) {
  if (!run || !run.steps.length) return;
  // every symbol of the run must be on the canvas
  const need = new Set(run.steps.flatMap(st => [st.at, st.to]).filter(Boolean));
  if ([...need].some(id => !state.symbols.find(s => s.id === id)) && state.focus) { state.focus = ''; draw(); fit(); }
  state.sim = {run, i: -1, playing: true, timer: null};
  step(1);
}
function stopSim() {
  if (!state || !state.sim) return;
  clearTimeout(state.sim.timer); cancelAnimationFrame(state.sim.raf);
  state.sim = null;
  const box = state.host.querySelector('#anSimBox'); if (box) box.hidden = true;
  const layer = state.host.querySelector('#anSimLayer'); if (layer) layer.innerHTML = '';
  state.host.querySelectorAll('.an-row').forEach(r => r.classList.remove('sim-at', 'sim-to', 'sim-stop', 'sim-done'));
  const c = state.host.querySelector('#anCanvas'); if (c) c.classList.remove('simming');
}
function step(delta) {
  const sim = state.sim; if (!sim) return;
  clearTimeout(sim.timer); cancelAnimationFrame(sim.raf);
  sim.i = Math.max(0, Math.min(sim.run.steps.length - 1, sim.i + delta));
  const st = sim.run.steps[sim.i], last = sim.i === sim.run.steps.length - 1;
  const byId = id => state.anatomy.symbols.find(s => s.id === id);
  const at = byId(st.at), to = st.to ? byId(st.to) : null;
  const canvas = state.host.querySelector('#anCanvas'), layer = state.host.querySelector('#anSimLayer');
  canvas.classList.add('simming');
  const done = new Set(sim.run.steps.slice(0, sim.i).flatMap(x => [x.at, x.to]).filter(Boolean));
  canvas.querySelectorAll('.an-row').forEach(r => {
    const id = r.dataset.id;
    r.classList.toggle('sim-at', id === st.at); r.classList.toggle('sim-to', !!to && id === st.to);
    r.classList.toggle('sim-stop', st.kind === 'stop' && id === st.at); r.classList.toggle('sim-done', done.has(id));
  });
  // the caption, with the controls
  const box = state.host.querySelector('#anSimBox'), now = state.opts.now || '#d6336c';
  box.hidden = false; box.classList.toggle('stop', st.kind === 'stop');
  box.innerHTML = `<div class="an-sim-top"><b>${esc(sim.run.title)}</b><span>Step ${sim.i + 1} of ${sim.run.steps.length}</span>`
    + `<span class="an-sim-ctl"><button id="anPrev" aria-label="Previous step" ${sim.i ? '' : 'disabled'}>⏮</button>`
    + `<button id="anPause" aria-label="${sim.playing ? 'Pause' : 'Play'}">${sim.playing ? '⏸' : '▶'}</button>`
    + `<button id="anNext" aria-label="Next step" ${last ? 'disabled' : ''}>⏭</button><button id="anStop" aria-label="Close the simulation">✕</button></span></div>`
    + `<p class="an-sim-what"><span class="k k-${st.kind}" style="${st.kind === 'stop' ? '' : `background:${now}`}">${st.kind === 'stop' ? 'the code stops here' : esc(STEP_WORD[st.kind])}</span>`
    + `<code>${esc(at.name)}</code>${to ? ` → <code>${esc(to.name)}</code>` : ''}${st.carries ? ` <span class="carry">${esc(st.carries)}</span>` : ''}</p>`
    + `<p class="an-sim-text">${esc(st.text)}</p>`
    + (st.line || at.kind !== 'service' ? `<p class="an-sim-where">${esc(at.file)}:${st.line || at.line}</p>` : '');
  box.querySelector('#anPrev').onclick = () => { sim.playing = false; step(-1); };
  box.querySelector('#anNext').onclick = () => { sim.playing = false; step(1); };
  box.querySelector('#anPause').onclick = () => { sim.playing = !sim.playing; if (sim.playing && last) sim.i = -1; step(sim.playing && last ? 1 : 0); };
  box.querySelector('#anStop').onclick = stopSim;
  // the token travels from one row to the next
  layer.innerHTML = '';
  const a = state.L.pos.get(st.at), b = to ? state.L.pos.get(st.to) : null;
  if (a) {
    const scroll = state.host.querySelector('#anScroll'), z = state.zoom;
    const cx = (a.f.x + CARD_W / 2) * z, cy = a.y * z;
    scroll.scrollTo({left: Math.max(0, cx - scroll.clientWidth / 2), top: Math.max(0, cy - scroll.clientHeight / 2), behavior: reduced() ? 'auto' : 'smooth'});
  }
  if (a && b) {
    const [from, into] = st.kind === 'return' || st.kind === 'receive' ? [b, a] : [a, b];
    const pth = edgePath(from, into);
    const dot = `<g class="an-token"><circle r="8" fill="${now}"/>${st.carries ? `<text y="-14" text-anchor="middle">${esc(st.carries)}</text>` : ''}</g>`;
    layer.innerHTML = `<path class="an-simpath" d="${pth.d}" stroke="${now}"/>${dot}`;
    const path = layer.querySelector('path'), tok = layer.querySelector('.an-token'), len = path.getTotalLength();
    const put = t => { const pt = path.getPointAtLength(len * t); tok.setAttribute('transform', `translate(${pt.x} ${pt.y})`); };
    if (reduced()) put(1);
    else {
      const t0 = performance.now(), dur = 1100;
      const tick = t => { const k = Math.min(1, (t - t0) / dur); put(k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2); if (k < 1) sim.raf = requestAnimationFrame(tick); };
      sim.raf = requestAnimationFrame(tick);
    }
  } else if (a) {
    layer.innerHTML = `<circle class="an-pulse${st.kind === 'stop' ? ' stop' : ''}" cx="${a.f.x + CARD_W}" cy="${a.y}" r="9" fill="${st.kind === 'stop' ? 'none' : now}"/>`;
  }
  if (state.opts.onStep) state.opts.onStep(st, at, to);
  if (sim.playing && !last) sim.timer = setTimeout(() => step(1), reduced() ? 3200 : 2600);
  else if (last) { sim.playing = false; const pb = box.querySelector('#anPause'); pb.textContent = '↻'; pb.setAttribute('aria-label', 'Play again'); }
}

function setZoom(z) {
  if (!state) return;
  state.zoom = Math.min(1.6, Math.max(.3, z));
  const c = state.host.querySelector('#anCanvas'); if (!c) return;
  c.style.transform = `scale(${state.zoom})`;
  // the scroll area follows the scaled size
  c.style.marginRight = `${state.size.w * (state.zoom - 1)}px`; c.style.marginBottom = `${state.size.h * (state.zoom - 1)}px`;
}
function fit() {
  if (!state) return;
  const s = state.host.querySelector('#anScroll'); if (!s) return;
  // never smaller than readable: past that, drag to move around
  setZoom(Math.max(.8, Math.min(1, (s.clientWidth - 8) / state.size.w, (s.clientHeight - 8) / state.size.h)));
}

window.VillageAnatomy = {
  render(host, anatomy, opts = {}) {
    const same = state && state.host === host;
    if (state && state.sim) stopSim();
    state = {host, anatomy: anatomy || {symbols: [], edges: []}, opts, zoom: same ? state.zoom : 1, focus: opts.focus ?? (same ? state.focus : ''),
             picked: same ? state.picked : null, runId: same ? state.runId : null, size: {w: 0, h: 0}};
    draw();
    if (!same || opts.fit) fit(); else setZoom(state.zoom);
  },
  zoom: f => setZoom((state ? state.zoom : 1) * f),
  stop: () => stopSim(),
  fit,
  has: anatomy => !!(anatomy && (anatomy.symbols || []).length),
};
})();
