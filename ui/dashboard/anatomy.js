/* Village · code anatomy: one card per file, its functions, methods, interfaces, structs and classes,
   and arrows for who calls whom, which struct implements which interface, and which type uses which.
   map.js opens it with VillageAnatomy.render(host, anatomy, options). */
(() => {
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const CARD_W = 300, HEAD = 40, ROW = 30, GAP_X = 130, GAP_Y = 30, PAD = 40;
const BADGE = {func: ['fn', 'Function'], method: ['fn', 'Method'], interface: ['I', 'Interface'], struct: ['S', 'Struct'], class: ['C', 'Class'], type: ['T', 'Type']};
const ORDER = {interface: 0, struct: 1, class: 1, type: 2, func: 3, method: 4};
const EDGE = {
  calls: {dash: '', marker: 'anFill', words: 'calls'},
  implements: {dash: '7 5', marker: 'anHollow', words: 'implements'},
  uses: {dash: '2 5', marker: 'anOpen', words: 'uses'},
  embeds: {dash: '', marker: 'anHollow', words: 'embeds'},
  inherits: {dash: '', marker: 'anHollow', words: 'inherits'},
};

let state = null;

function layout(symbols, edges) {
  const fileKey = s => `${s.repo || ''}|${s.file}`;
  const files = new Map();
  symbols.forEach(s => { if (!files.has(fileKey(s))) files.set(fileKey(s), {key: fileKey(s), repo: s.repo, file: s.file, rows: []}); files.get(fileKey(s)).rows.push(s); });
  files.forEach(f => f.rows.sort((a, b) => (ORDER[a.kind] ?? 9) - (ORDER[b.kind] ?? 9) || a.line - b.line));
  const byId = new Map(symbols.map(s => [s.id, s]));
  // columns: callers on the left, what they call on the right; an interface sits left of what implements it
  const rank = new Map([...files.keys()].map(k => [k, 0]));
  const links = edges.map(e => {
    const a = byId.get(e.from), b = byId.get(e.to); if (!a || !b) return null;
    const [x, y] = e.kind === 'implements' ? [fileKey(b), fileKey(a)] : [fileKey(a), fileKey(b)];
    return x === y ? null : [x, y];
  }).filter(Boolean);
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
  const L = layout(symbols, edges);
  state.size = {w: L.width, h: L.height};
  const now = opts.now || '#e8604f', multiRepo = new Set(all.map(s => s.repo).filter(Boolean)).size > 1;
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
    const parts = f.file.split('/'), name = parts.pop(), dir = parts.join('/');
    const rows = f.rows.map(s => {
      const [b, kind] = BADGE[s.kind] || ['?', s.kind];
      const owner = s.kind === 'method' && s.container ? `<i>${esc(s.container.replace(/^\*/, ''))}.</i>` : '';
      // short words on the row; the legend says whose
      const tag = s.status === 'new' ? `<em style="background:${now}" title="${esc(opts.newWord || 'new')}">new</em>` : s.status === 'changed' ? `<em class="ch" style="color:${now};border-color:${now}" title="${esc(opts.changedWord || 'changed')}">changed</em>` : '';
      return `<button class="an-row s-${s.status || 'old'}${state.picked === s.id ? ' on' : ''}" data-id="${esc(s.id)}" style="${s.status ? `--now:${now}` : ''}" title="${esc(s.signature || s.name)}${s.note ? '\n' + esc(s.note) : ''}">`
        + `<span class="b b-${s.kind}" aria-label="${esc(kind)}">${b}</span><span class="nm">${owner}${esc(s.short || s.name)}</span>${tag}<span class="ln">${s.line}</span></button>`;
    }).join('');
    return `<section class="an-card" style="left:${f.x}px;top:${f.y}px;width:${CARD_W}px;height:${f.h}px">`
      + `<header title="${esc((f.repo ? f.repo + ' · ' : '') + f.file)}">${multiRepo && f.repo ? `<span class="rp">${esc(f.repo)}</span>` : ''}<span class="dir">${esc(dir ? dir + '/' : '')}</span><b>${esc(name)}</b></header>${rows}</section>`;
  }).join('');
  host.innerHTML = `<div class="an-bar">`
    + (nodes.length > 1 ? `<label class="sr" for="anFocus">Show</label><select id="anFocus" class="mv-which"><option value="">All parts</option>${nodes.map(n => `<option value="${esc(n)}"${state.focus === n ? ' selected' : ''}>${esc(label(n))}</option>`).join('')}</select>` : '')
    + `<span class="an-count">${symbols.length} symbols · ${edges.length} links</span></div>`
    + `<div class="an-scroll" id="anScroll"><div class="an-canvas" id="anCanvas" style="width:${L.width}px;height:${L.height}px;transform:scale(${state.zoom})">`
    + `<svg class="an-svg" width="${L.width}" height="${L.height}" aria-hidden="true"><defs>`
    + `<marker id="anFill" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker>`
    + `<marker id="anHollow" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto-start-reverse"><path d="M1 1L11 6L1 11z" fill="var(--paper,#fffaf1)" stroke="context-stroke" stroke-width="1.4"/></marker>`
    + `<marker id="anOpen" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="context-stroke" stroke-width="1.6"/></marker>`
    + `</defs>${lines}</svg>${cards}</div></div>`
    + `<details class="an-legend" open><summary>Anatomy</summary><div>`
    + `<p><span class="b b-func">fn</span> function or method <span class="b b-interface">I</span> interface <span class="b b-struct">S</span> struct <span class="b b-class">C</span> class <span class="b b-type">T</span> type</p>`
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
  // drag the background to move around
  const scroll = host.querySelector('#anScroll');
  let drag = null;
  scroll.onpointerdown = e => { if (e.target.closest('.an-row,select')) return; drag = {x: e.clientX, y: e.clientY, l: scroll.scrollLeft, t: scroll.scrollTop}; scroll.setPointerCapture(e.pointerId); scroll.classList.add('drag'); };
  scroll.onpointermove = e => { if (drag) { scroll.scrollLeft = drag.l - (e.clientX - drag.x); scroll.scrollTop = drag.t - (e.clientY - drag.y); } };
  scroll.onpointerup = scroll.onpointercancel = () => { drag = null; scroll.classList.remove('drag'); };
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
    state = {host, anatomy: anatomy || {symbols: [], edges: []}, opts, zoom: same ? state.zoom : 1, focus: opts.focus ?? (same ? state.focus : ''), picked: same ? state.picked : null, size: {w: 0, h: 0}};
    draw();
    if (!same || opts.fit) fit(); else setZoom(state.zoom);
  },
  zoom: f => setZoom((state ? state.zoom : 1) * f),
  fit,
  has: anatomy => !!(anatomy && (anatomy.symbols || []).length),
};
})();
