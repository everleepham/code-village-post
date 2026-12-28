/* Code map view (shared by both dashboard views): the project's component network
 * from .code-village/map.json beside the code. New nodes of the current task are red,
 * nodes added by earlier tasks have their task's colour, nodes this task changed get a
 * red outline, and planned nodes are dashed. Needs window.Village from app.js.
 *
 * Explain view (/village:explain): the same split screen on .code-village/explain/<slug>/,
 * the explained parts in teal, the explanation and node notes on the left, and a panel
 * on the technology behind the code in the top corner of the map.
 */
(() => {
const V = window.Village; if (!V) return;
const $ = id => document.getElementById(id);
const esc = V.esc;
const PALETTE = ['#c9b6f2', '#9ee0c8', '#8fc4f5', '#ffd86b', '#f7a8c4', '#ffc09f', '#b8e3a1'];
const KIND = {module: 'mod', api: 'api', db: 'db', queue: 'queue', external: 'ext'};
const SIZE = {api: [150, 46], mod: [172, 52], db: [140, 64], ext: [150, 48], queue: [154, 50]};

document.body.insertAdjacentHTML('beforeend', `
<section id="mapView" hidden aria-label="Explanation">
 <header class="mv-top"><h2 id="mvTitle">Code map</h2>
  <select id="mvWhich" class="mv-which" aria-label="Which map" hidden></select><button class="chip" id="mvOverview" hidden>Overview</button>
  <button class="chip on" id="mvAll" aria-pressed="true">Whole map</button><button class="chip" id="mvTask" aria-pressed="false">This task only</button><button class="chip" id="mvReplay">▶ Replay growth</button><button class="chip" id="mvAnat" aria-pressed="false" hidden title="Functions, interfaces and structs, and how they connect">Anatomy</button>
  <span class="sp"></span><button class="chip" id="mvClose">← All explanations</button></header>
 <div class="mv-split" id="mvSplit">
  <section class="mv-code" aria-label="Code">
   <div class="mv-head"><h3 id="mvName">Pick a component</h3><p id="mvWhy">Click a node on the map to see its code.</p><div class="mv-notebox" id="mvNote" hidden></div></div>
   <div class="mv-files" id="mvFiles" role="tablist"></div>
   <div class="mv-mode" id="mvMode" hidden><button id="mvDiff">Diff</button><button id="mvFile">File</button><span id="mvInfo"></span></div>
   <pre class="mv-src" id="mvSrc"></pre>
   <div class="mv-md" id="mvMd" hidden></div>
  </section>
  <div class="mv-div" id="mvDiv" role="separator" aria-orientation="vertical" aria-label="Resize panes" tabindex="0"></div>
  <section class="mv-map" aria-label="Component map">
   <svg id="mvSvg" role="img" aria-label="Network of code components">
    <defs><marker id="mvAh" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker>
    <filter id="mvSh" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="0" dy="3" stdDeviation="2.5" flood-color="#2f3b5c" flood-opacity=".22"/></filter></defs>
    <g><g id="mvLanes"></g><g id="mvEdges"></g><g id="mvNodes"></g></g>
   </svg>
   <details class="mv-domain" id="mvDomain" open hidden><summary id="mvDomTitle">About</summary><div class="dom-body"><p id="mvDomWhat" class="what"></p><button class="more" id="mvDomMore">more</button><div class="feats" id="mvFeats"></div><p class="fplain" id="mvFeatPlain" hidden></p><p class="dom-links" id="mvDomLinks"></p></div></details>
   <div class="mv-anat" id="mvAnatomy" hidden></div>
   <div class="mv-zoom"><button id="mvIn" aria-label="Zoom in">+</button><button id="mvOut" aria-label="Zoom out">−</button><button id="mvFit" aria-label="Fit to view">⤢</button></div>
   <details class="mv-legend" id="mvLegend" open><summary>Tasks</summary><div class="rows" id="mvRows"></div></details>
   <div class="mv-note" id="mvHint">drag to pan · scroll to zoom · click a node</div>
  </section>
 </div>
</section>`);

let data = null, sig = '', selected = null, onlyTask = false, mode = 'diff', curFile = null, timer = null, stageLimit = 99, growFrom = -1;
let exSlug = '', ex = null, hiFeature = null;  /* explain view */
let anat = false, userPicked = false;  /* the anatomy view; it opens on the part the human clicked, if any */
const NOW = () => ex ? '#2a9d8f' : '#d6336c';
const sel = () => (ex && ex.selection) || {};
const isFlow = () => sel().kind === 'flow';
const isOverview = () => sel().kind === 'overview';
const who = () => isFlow() ? `the ${sel().flow || sel().who} flow` : (sel().who || 'this selection');
/* did the explained commits touch this node's repo? A flow, or a neighbour repo, has no diff */
const hasCommits = repo => {
  if (sel().kind === 'paths') return false;  /* a folder, explained as it is today */
  const parts = sel().parts;
  if (!parts || !parts.length) return (sel().commits || []).length > 0;
  const p = parts.find(x => x.repo === repo) || (!repo && parts.length === 1 ? parts[0] : null);
  return !!(p && (p.commits || []).length);
};
const REPO_INK = ['#2f6f9f', '#8a5a00', '#7a3e9d', '#2b7a4b', '#a23b5a'];
const view = $('mapView'), svg = $('mvSvg');

const taskList = () => [{id: null, name: 'Existing code'}, ...(data.tasks || []).map(t => ({id: t.id, name: ex ? (isOverview() ? 'where a program starts' : isFlow() ? `in ${who()}` : `added by ${who()}`) : t.id + (t.id === data.current_task ? ' (now)' : '')}))];
const colourOf = tid => {
  if (!tid) return {fill: '#fbfcfd', ink: '#2f3b5c'};
  if (tid === data.current_task) return {fill: NOW(), ink: '#ffffff'};
  const earlier = (data.tasks || []).filter(t => t.id !== data.current_task).map(t => t.id);
  return {fill: PALETTE[Math.max(0, earlier.indexOf(tid)) % PALETTE.length], ink: '#2f3b5c'};
};
const stageOf = tid => taskList().findIndex(t => t.id === (tid || null));
const changedNow = n => (n.changed_by || []).includes(data.current_task);
const isNow = n => n.added_by && n.added_by === data.current_task;

/* nodes without a position (rare) go in a column to the right */
const positioned = () => {
  const nodes = (data.nodes || []).map(n => ({...n}));
  const xs = nodes.filter(n => typeof n.x === 'number');
  let maxX = xs.length ? Math.max(...xs.map(n => n.x)) : 0, y = 100;
  nodes.forEach(n => { if (typeof n.x !== 'number') { n.x = maxX + 220; n.y = y; y += 90; } });
  return nodes;
};

const shape = (n, c) => {
  const k = KIND[n.kind] || 'mod', [w, h] = SIZE[k], x = -w / 2, y = -h / 2;
  const fill = n.planned ? 'transparent' : (k === 'ext' && !n.added_by ? '#e6ebf1' : c.fill);
  const chg = changedNow(n) && stageLimit >= stageOf(data.current_task);  /* hidden while a replay shows earlier tasks */
  const stroke = chg ? NOW() : n.planned ? 'currentColor' : '#2f3b5c', sw = chg ? 4 : 2, dash = n.planned || k === 'ext' ? ' stroke-dasharray="6 5"' : '';
  if (k === 'api') return `<rect class="shape" x="${x}" y="${y}" width="${w}" height="${h}" rx="${h / 2}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash} filter="url(#mvSh)"/>`;
  if (k === 'db') return `<g class="shape" filter="url(#mvSh)" stroke="${stroke}" stroke-width="${sw}"${dash}><path d="M${x} ${y + 9}v${h - 18}a${w / 2} 9 0 0 0 ${w} 0v${-(h - 18)}" fill="${fill}"/><ellipse cx="0" cy="${y + 9}" rx="${w / 2}" ry="9" fill="${fill}"/></g>`;
  if (k === 'queue') return `<path class="shape" d="M${x + 12} ${y}H${-x}l-12 ${h}H${x}z" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash} filter="url(#mvSh)"/>`;
  return `<rect class="shape" x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash} filter="url(#mvSh)"/>`;
};
const edgePath = (a, b) => {
  const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1, [aw, ah] = SIZE[KIND[a.kind] || 'mod'], [bw, bh] = SIZE[KIND[b.kind] || 'mod'];
  const cut = (w, h) => Math.min(Math.abs(w / 2 / (dx / len || 1e-6)), Math.abs(h / 2 / (dy / len || 1e-6))) + 4;
  const s = cut(aw, ah), e = cut(bw, bh), x1 = a.x + dx / len * s, y1 = a.y + dy / len * s, x2 = b.x - dx / len * e, y2 = b.y - dy / len * e;
  const mx = (x1 + x2) / 2 - dy / len * 18, my = (y1 + y2) / 2 + dx / len * 18;
  return {d: `M${x1} ${y1}Q${mx} ${my} ${x2} ${y2}`, mx: (x1 + 2 * mx + x2) / 4, my: (y1 + 2 * my + y2) / 4};
};

const render = () => {
  const nodes = positioned(), byId = Object.fromEntries(nodes.map(n => [n.id, n]));
  if (!nodes.length) {
    $('mvEdges').innerHTML = ''; $('mvNodes').innerHTML = `<text x="500" y="350" text-anchor="middle" fill="currentColor" style="font:700 16px Nunito">The map is empty. The context agent draws it at the start of a task.</text>`;
    return;
  }
  const visible = n => stageOf(n.added_by) <= stageLimit;
  const core = new Set(nodes.filter(n => isNow(n) || changedNow(n)).map(n => n.id)), near = new Set(core);
  (data.edges || []).forEach(e => { if (core.has(e.from)) near.add(e.to); if (core.has(e.to)) near.add(e.from); });
  const feat = hiFeature && ex && ((ex.domain || {}).features || []).find(f => f.id === hiFeature);
  const lit = feat ? new Set(feat.nodes || []) : null;  /* a feature picked in the technology panel lights its nodes */
  const grows = tid => growFrom >= 0 && stageOf(tid) > growFrom;
  /* one lane per repo when the map was laid out with lanes (a flow across repos) */
  const lanes = data.lanes || [], xs = nodes.map(n => n.x), x1 = Math.min(...xs) - 170, x2 = Math.max(...xs) + 110;
  $('mvLanes').innerHTML = lanes.map((l, i) => `<g class="mv-lane"><rect x="${x1}" y="${l.y}" width="${x2 - x1}" height="${l.h}" rx="14" style="fill:${l.repo ? REPO_INK[i % REPO_INK.length] : 'currentColor'}"/><text x="${x1 + 14}" y="${l.y + 22}" style="fill:${l.repo ? REPO_INK[i % REPO_INK.length] : 'currentColor'}">${esc(l.label)}</text></g>`).join('');
  const repos = [...new Set(nodes.map(n => n.repo).filter(Boolean))], tagRepos = !lanes.length && repos.length > 1;
  $('mvEdges').innerHTML = (data.edges || []).filter(e => byId[e.from] && byId[e.to] && visible(byId[e.from]) && visible(byId[e.to]) && stageOf(e.added_by) <= stageLimit).map(e => {
    const a = byId[e.from], b = byId[e.to], p = edgePath(a, b);
    const col = !e.added_by ? 'currentColor' : e.added_by === data.current_task ? NOW() : '#8f78d6';
    const dim = lit ? !(lit.has(e.from) && lit.has(e.to)) : onlyTask && !(near.has(e.from) && near.has(e.to));
    const step = e.step ? `<g class="mv-step"><circle cx="${p.mx}" cy="${p.my}" r="11" fill="${col === 'currentColor' ? '#2f3b5c' : col}"/><text x="${p.mx}" y="${p.my + 4.5}" text-anchor="middle">${e.step}</text></g>` : '';
    return `<g class="mv-edge${dim ? ' dim' : ''}${grows(e.added_by) ? ' mv-grow' : ''}"><path d="${p.d}" stroke="${col}"${e.planned ? ' stroke-dasharray="6 5"' : ''} marker-end="url(#mvAh)" opacity="${e.added_by ? 1 : .6}"/>${e.label ? `<text x="${p.mx}" y="${p.my - (e.step ? 16 : 4)}" text-anchor="middle">${esc(e.label)}</text>` : ''}${step}</g>`;
  }).join('');
  $('mvNodes').innerHTML = nodes.filter(visible).map(n => {
    const c = colourOf(n.added_by), dim = lit ? !lit.has(n.id) : onlyTask && !near.has(n.id);
    return `<g class="mv-node${dim ? ' dim' : ''}${n.id === selected ? ' sel' : ''}" data-id="${esc(n.id)}" tabindex="0" role="button" aria-label="${esc(n.label)}" transform="translate(${n.x} ${n.y})">
      <g class="${grows(n.added_by) ? 'mv-grow' : ''}" style="transform-box:fill-box;transform-origin:center">${shape(n, c)}<text text-anchor="middle" dy="4.5" fill="${n.planned ? 'currentColor' : c.ink}">${esc(n.label)}</text>${tagRepos && n.repo ? `<text class="mv-rtag" text-anchor="middle" dy="${SIZE[KIND[n.kind] || 'mod'][1] / 2 + 15}" style="fill:${REPO_INK[repos.indexOf(n.repo) % REPO_INK.length]}">${esc(n.repo)}</text>` : ''}</g></g>`;
  }).join('');
  $('mvNodes').querySelectorAll('.mv-node').forEach(g => {
    g.addEventListener('click', () => { userPicked = true; pick(g.dataset.id); });
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); userPicked = true; pick(g.dataset.id); } });
  });
};

const drawLegend = () => {
  $('mvRows').innerHTML = taskList().map(t => `<div class="mv-lg"><span class="mv-sw" style="background:${colourOf(t.id).fill}"></span>${esc(t.name)}</div>`).join('') +
    (isFlow() || isOverview() ? '' : `<div class="mv-lg"><span class="mv-sw" style="background:#fbfcfd;border-color:${NOW()};border-width:2.5px"></span>changed by ${ex ? esc(who()) : 'this task'}</div>`) +
    `<div class="mv-lg"><span class="mv-sw" style="border-style:dashed;border-color:currentColor;background:transparent"></span>${isOverview() ? 'outside the code' : 'planned / external'}</div>`;
};
try { if (localStorage.getItem('village-legend') === 'closed') $('mvLegend').open = false; } catch (e) {}
$('mvLegend').addEventListener('toggle', () => { try { localStorage.setItem('village-legend', $('mvLegend').open ? 'open' : 'closed'); } catch (e) {} });

/* pan and zoom */
let vb = {x: 0, y: 0, w: 1000, h: 700}, drag = null;
const setVB = () => svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
const fit = () => {
  const nodes = data ? positioned() : [], W = svg.clientWidth || 1000, H = svg.clientHeight || 700;
  if (!nodes.length) { vb = {x: 0, y: 0, w: 1000, h: 700}; return setVB(); }
  /* keep the nodes clear of the technology panel in the top-left corner */
  const dom = $('mvDomain'), top = !dom.hidden ? dom.offsetHeight + 20 : 0;
  /* lanes reach the left edge, where the legend sits: keep the last lane's name clear of it */
  const bottom = lanes0() ? $('mvLegend').offsetHeight + 16 : 0, Hv = H - top - bottom, Wv = W;
  const minX = Math.min(...nodes.map(n => n.x)) - (lanes0() ? 180 : 110), maxX = Math.max(...nodes.map(n => n.x)) + 110;
  const lanes = (data && data.lanes) || [];
  const minY = Math.min(...nodes.map(n => n.y - 70), ...lanes.map(l => l.y - 10)), maxY = Math.max(...nodes.map(n => n.y + 90), ...lanes.map(l => l.y + l.h + 10));
  const w = maxX - minX, h = maxY - minY, s = Math.max(w / Wv, h / Hv, .6);
  vb = {w: W * s, h: H * s, x: minX - (Wv * s - w) / 2, y: minY - top * s - (Hv * s - h) / 2}; setVB();
};
function lanes0() { return !!(data && (data.lanes || []).length); }
const zoom = (f, cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2) => { vb = {x: cx - (cx - vb.x) * f, y: cy - (cy - vb.y) * f, w: vb.w * f, h: vb.h * f}; setVB(); };
svg.addEventListener('pointerdown', e => { if (e.target.closest('.mv-node')) return; drag = {x: e.clientX, y: e.clientY}; svg.classList.add('drag'); svg.setPointerCapture(e.pointerId); });
svg.addEventListener('pointermove', e => { if (!drag) return; const s = vb.w / svg.clientWidth; vb.x -= (e.clientX - drag.x) * s; vb.y -= (e.clientY - drag.y) * s; drag = {x: e.clientX, y: e.clientY}; setVB(); });
svg.addEventListener('pointerup', () => { drag = null; svg.classList.remove('drag'); });
svg.addEventListener('wheel', e => { e.preventDefault(); const r = svg.getBoundingClientRect(); zoom(e.deltaY > 0 ? 1.1 : 1 / 1.1, vb.x + (e.clientX - r.left) / r.width * vb.w, vb.y + (e.clientY - r.top) / r.height * vb.h); }, {passive: false});
const AN = () => window.VillageAnatomy;
$('mvIn').onclick = () => anat ? AN().zoom(1.2) : zoom(1 / 1.2);
$('mvOut').onclick = () => anat ? AN().zoom(1 / 1.2) : zoom(1.2);
$('mvFit').onclick = () => anat ? AN().fit() : fit();
new ResizeObserver(() => { if (!view.hidden) fit(); }).observe(svg);

const setOnly = on => {
  onlyTask = on; $('mvAll').classList.toggle('on', !on); $('mvTask').classList.toggle('on', on);
  $('mvAll').setAttribute('aria-pressed', String(!on)); $('mvTask').setAttribute('aria-pressed', String(on)); render();
};
$('mvAll').onclick = () => setOnly(false); $('mvTask').onclick = () => setOnly(true);
$('mvReplay').onclick = () => {
  const stages = taskList().length;
  for (let s = 0; s < stages; s++) setTimeout(() => { stageLimit = s; growFrom = s - 1; render(); if (s === stages - 1) setTimeout(() => { stageLimit = 99; growFrom = -1; }, 600); }, s * 900);
};

/* the code side */
const renderCode = (text, asDiff) => {
  const rows = []; let oldN = 0, newN = 0;
  String(text || '').replace(/\n$/, '').split('\n').forEach((l, i) => {
    if (!asDiff) { rows.push(['', i + 1, l]); return; }
    if (/^(diff --git|index |--- |\+\+\+ |new file mode|deleted file mode)/.test(l)) return;
    if (l.startsWith('@@')) {
      const m = l.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)/); oldN = m ? +m[1] : 0; newN = m ? +m[2] : 1;
      rows.push(['hunk', '', m ? '···' : l]);
    }
    else if (l.startsWith('+')) rows.push(['add', newN++, l.slice(1)]);
    else if (l.startsWith('-')) rows.push(['del', oldN++, l.slice(1)]);
    else if (!l.startsWith('\\')) { rows.push(['', newN++, l.startsWith(' ') ? l.slice(1) : l]); oldN++; }
  });
  return rows.map(([k, n, s]) => `<div class="${k}" data-n="${n}"><span>${esc(s) || ' '}</span></div>`).join('');
};
const showFile = async (n, file) => {
  curFile = file;
  $('mvFiles').querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.f === file));
  const canDiff = (isNow(n) || changedNow(n)) && (!ex || hasCommits(n.repo));
  if (!canDiff) mode = 'file';
  $('mvDiff').disabled = !canDiff; $('mvDiff').classList.toggle('on', mode === 'diff'); $('mvFile').classList.toggle('on', mode === 'file');
  $('mvSrc').innerHTML = '<div class="mv-empty" style="display:block">Loading…</div>';
  try {
    const r = await V.api(`/api/projects/${V.currentId()}/code?repo=${encodeURIComponent(n.repo || '')}&path=${encodeURIComponent(file)}&mode=${mode}${ex && mode === 'diff' ? '&explain=' + encodeURIComponent(exSlug) : ''}`);
    if (curFile !== file) return;
    if (mode === 'diff') {
      const add = (r.text.match(/^\+(?!\+\+)/gm) || []).length, del = (r.text.match(/^-(?!--)/gm) || []).length;
      $('mvInfo').textContent = r.text ? `+${add} −${del} ${ex ? 'in these commits' : 'in this task'}` : 'no changes yet';
      $('mvSrc').innerHTML = r.text ? renderCode(r.text, true) : `<div class="mv-empty" style="display:block">${ex ? 'These commits did not change this file.' : 'No changes in this file yet.'}</div>`;
    } else {
      $('mvInfo').textContent = canDiff ? '' : ex ? (isFlow() || sel().kind === 'paths' || !hasCommits(n.repo) && (isNow(n) || changedNow(n)) ? 'as the code is today' : 'not changed by these commits') : 'not changed by this task';
      $('mvSrc').innerHTML = renderCode(r.text, false);
    }
  } catch (e) { $('mvSrc').innerHTML = `<div class="mv-empty" style="display:block">${esc(e.message)}</div>`; }
};
$('mvDiff').onclick = () => { mode = 'diff'; const n = (data.nodes || []).find(x => x.id === selected); if (n && curFile) showFile(n, curFile); };
$('mvFile').onclick = () => { mode = 'file'; const n = (data.nodes || []).find(x => x.id === selected); if (n && curFile) showFile(n, curFile); };

const pick = id => {
  const n = (data.nodes || []).find(x => x.id === id); if (!n) return;
  selected = id; render();
  const badge = n.planned ? '<span class="mv-badge plan">planned</span>' : isNow(n) ? `<span class="mv-badge new"${ex ? ` style="background:${NOW()}"` : ''}>${ex ? (isFlow() ? 'in ' + esc(who()) : 'added by ' + esc(who())) : 'new in this task'}</span>`
    : changedNow(n) ? `<span class="mv-badge chg"${ex ? ` style="border-color:${NOW()};color:#1d6f66"` : ''}>${ex ? 'changed by ' + esc(who()) : 'changed in this task'}</span>` : n.added_by ? `<span class="mv-badge" style="background:${colourOf(n.added_by).fill}">added by ${esc(n.added_by)}</span>` : '<span class="mv-badge">existing</span>';
  $('mvName').innerHTML = `${esc(n.label)} ${badge}`;
  $('mvWhy').textContent = (n.why || '') + (n.repo ? ` · ${n.repo}` : '');
  const note = ex && (ex.notes || {})[n.id], feats = ((ex && ex.domain && ex.domain.features) || []);
  $('mvNote').hidden = !note;
  if (note) $('mvNote').innerHTML = `<p>${esc(note.text)}</p>` + (note.features || []).map(fid => { const f = feats.find(x => x.id === fid); return f ? `<button class="fchip" data-f="${esc(fid)}">${esc(f.name)}</button>` : ''; }).join('');
  $('mvNote').querySelectorAll('.fchip').forEach(b => b.onclick = () => lightFeature(b.dataset.f));
  $('mvFiles').hidden = $('mvMode').hidden = false; $('mvSrc').hidden = false; $('mvMd').hidden = true;
  const files = n.files || [];
  $('mvFiles').innerHTML = files.map(f => `<button role="tab" data-f="${esc(f)}" title="${esc(f)}">${esc(f.split('/').pop())}</button>`).join('');
  $('mvFiles').querySelectorAll('button').forEach(b => b.onclick = () => showFile(n, b.dataset.f));
  $('mvMode').hidden = !files.length;
  if (files.length) { mode = (isNow(n) || changedNow(n)) && (!ex || hasCommits(n.repo)) ? 'diff' : 'file'; showFile(n, files[0]); }
  else $('mvSrc').innerHTML = `<div class="mv-empty" style="display:block">${n.planned ? 'Not written yet: it is planned for a later step.' : n.kind === 'external' ? 'Outside this project: no code to show.' : 'No files recorded for this component.'}</div>`;
};

/* the anatomy: open a part to see its functions, interfaces and structs */
const drawAnatomy = (refit) => {
  if (!anat || !AN()) return;
  const who_ = ex ? who() : 'this task';
  AN().render($('mvAnatomy'), data.anatomy, {
    now: NOW(), fit: refit, focus: refit ? (userPicked && selected || '') : undefined,
    newWord: ex ? (isFlow() ? 'in the flow' : `added by ${who_}`) : 'new in this task',
    changedWord: ex ? `changed by ${who_}` : 'changed in this task',
    nodeLabel: id => ((data.nodes || []).find(n => n.id === id) || {}).label || id,
    empty: ex ? `No anatomy for this explanation yet. Type in Claude Code: /village:explain simulate ${exSlug}` : 'No anatomy for this map yet.',
    addCommand: ex ? `/village:explain simulate ${exSlug}` : '',
    onPick: sym => pickSymbol(sym),
    // the simulation: the code on the left follows each step to its line
    onStep: (st, at) => pickSymbol(at, st.line || at.line),
  });
};
const setAnat = on => {
  // an explanation always offers the anatomy: without one, it says how to get it
  anat = on && !!(AN() && (AN().has(data && data.anatomy) || ex));
  $('mvAnat').classList.toggle('on', anat); $('mvAnat').setAttribute('aria-pressed', String(anat));
  $('mvSvg').style.display = anat ? 'none' : '';
  $('mvAnatomy').hidden = !anat;
  ['mvAll', 'mvTask'].forEach(id => { $(id).hidden = anat; });
  $('mvReplay').hidden = anat || !!ex;
  $('mvLegend').hidden = anat; $('mvHint').hidden = anat;
  $('mvDomain').hidden = anat || !(ex && ex.domain && ex.domain.topic);
  if (anat) drawAnatomy(true); else { if (AN()) AN().stop(); fit(); }
};
$('mvAnat').onclick = () => setAnat(!anat);
const pickSymbol = async (sym, line) => {
  const kinds = {func: 'function', method: 'method', interface: 'interface', struct: 'struct', class: 'class', type: 'type', service: 'outside the code'};
  const tag = sym.status ? `<span class="mv-badge new" style="background:${NOW()}">${sym.status === 'new' ? 'new' : 'changed'}</span>` : '';
  $('mvName').innerHTML = `${esc(sym.name)} <span class="mv-badge">${esc(kinds[sym.kind] || sym.kind)}</span> ${tag}`;
  $('mvWhy').textContent = `${sym.repo ? sym.repo + ' · ' : ''}${sym.file}:${sym.line}`;
  $('mvNote').hidden = !sym.note && !sym.signature;
  $('mvNote').innerHTML = (sym.signature ? `<p><code>${esc(sym.signature)}</code></p>` : '') + (sym.note ? `<p>${esc(sym.note)}</p>` : '');
  $('mvFiles').hidden = false; $('mvMode').hidden = false; $('mvSrc').hidden = false; $('mvMd').hidden = true;
  $('mvFiles').innerHTML = `<button role="tab" class="on" data-f="${esc(sym.file)}" title="${esc(sym.file)}">${esc(sym.file.split('/').pop())}</button>`;
  selected = null; mode = 'file';
  await showFile({repo: sym.repo, files: [sym.file], changed_by: []}, sym.file);
  const rows = [...$('mvSrc').querySelectorAll('div[data-n]')];
  rows.forEach(r => {
    const n = +r.dataset.n;
    r.classList.toggle('hl', n >= sym.line && n <= (sym.end || sym.line));
    r.classList.toggle('hl2', !!line && n === line);
  });
  const first = rows.find(r => +r.dataset.n === (line || sym.line));
  if (first) first.scrollIntoView({block: 'center'});
};

/* draggable divider */
const split = $('mvSplit'), dv = $('mvDiv'); let dd = false;
dv.addEventListener('pointerdown', e => { dd = true; dv.classList.add('drag'); dv.setPointerCapture(e.pointerId); });
dv.addEventListener('pointermove', e => { if (!dd) return; const r = split.getBoundingClientRect(); split.style.setProperty('--left', Math.min(70, Math.max(25, (e.clientX - r.left) / r.width * 100)) + '%'); });
dv.addEventListener('pointerup', () => { dd = false; dv.classList.remove('drag'); });
dv.addEventListener('keydown', e => { const cur = parseFloat(split.style.getPropertyValue('--left')) || 42; if (e.key === 'ArrowLeft') split.style.setProperty('--left', Math.max(25, cur - 3) + '%'); if (e.key === 'ArrowRight') split.style.setProperty('--left', Math.min(70, cur + 3) + '%'); });

/* explain view: overview, technology panel, which map */
const showOverview = () => {
  if (!ex) return;
  selected = null; hiFeature = null; render(); drawDomain();
  const s = sel(), parts = (s.parts && s.parts.length) ? s.parts : [{repo: '', commits: s.commits || [], files: s.files || []}];
  const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const line = p => {
    const files = p.files || [], add = files.reduce((t, f) => t + (f.added || 0), 0), del = files.reduce((t, f) => t + (f.deleted || 0), 0);
    return (parts.length > 1 ? `${p.repo}: ` : '') + ((p.commits || []).length ? `${plural(p.commits.length, 'commit')} · ${plural(files.length, 'file')} · +${add} −${del}` : `${plural(files.length, 'path')}`);
  };
  $('mvName').innerHTML = `${esc(s.request || exSlug)} <span class="mv-badge" style="background:${NOW()};color:#fff">explained</span>`;
  const ov = ex.overview || {};
  const langs = r => Object.keys(r.languages || {}).slice(0, 2).join(', ');
  $('mvWhy').textContent = isOverview() ? 'The whole codebase, as it is today · ' + (ov.repos || []).map(r => `${r.name}: ${plural(r.files, 'file')}${langs(r) ? ' (' + langs(r) + ')' : ''}`).join(' · ') : (isFlow() ? `${who()[0].toUpperCase() + who().slice(1)}, as the code is today · ` : (s.commits || []).length ? `By ${who()} · ` : '') + parts.map(line).join(' · ');
  $('mvNote').hidden = true; $('mvFiles').hidden = $('mvMode').hidden = true; $('mvSrc').hidden = true; $('mvMd').hidden = false;
  const next = (ov.next || []).map((n, i) => `<li><b>${esc(n.flow)}</b><span>${esc(n.why)}</span><span class="nx-cmd"><code id="nx${i}">${esc(n.command)}</code><button class="nx-copy" data-c="nx${i}">Copy</button></span></li>`).join('');
  $('mvMd').innerHTML = (next ? `<section class="nx"><h3>Explain next</h3><p>Flows worth understanding first. Type one in Claude Code:</p><ol>${next}</ol></section>` : '')
    + (ex.explanation ? V.md(ex.explanation) : '<p>The explainer is still writing. The map and the panel fill in as it works.</p>');
  $('mvMd').querySelectorAll('.nx-copy').forEach(b => b.onclick = async () => {
    const t = $(b.dataset.c).textContent;
    try { await navigator.clipboard.writeText(t); b.textContent = 'Copied'; } catch (e) { const r = document.createRange(); r.selectNodeContents($(b.dataset.c)); getSelection().removeAllRanges(); getSelection().addRange(r); b.textContent = 'Selected'; }
    setTimeout(() => { b.textContent = 'Copy'; }, 1600);
  });
};
$('mvOverview').onclick = showOverview;

const lightFeature = fid => { hiFeature = hiFeature === fid ? null : fid; drawDomain(); render(); };
const drawDomain = () => {
  const d = ex && ex.domain;
  $('mvDomain').hidden = anat || !(d && d.topic);
  if (!d || !d.topic) return;
  $('mvDomTitle').textContent = `About ${d.topic}`;
  $('mvDomWhat').textContent = d.what || '';
  const feats = [...(d.features || [])].sort((a, b) => (b.focus ? 1 : 0) - (a.focus ? 1 : 0));
  $('mvFeats').innerHTML = feats.map(f => `<button class="feat${f.focus ? ' focus' : ''}${hiFeature === f.id ? ' on' : ''}" data-f="${esc(f.id)}" aria-pressed="${hiFeature === f.id}" title="${f.focus ? 'Used by the explained code' : 'Part of ' + esc(d.topic)}">${f.focus ? '✓ ' : ''}${esc(f.name)}</button>`).join('');
  const on = feats.find(f => f.id === hiFeature);
  $('mvFeatPlain').hidden = !on; if (on) $('mvFeatPlain').innerHTML = `<b>${esc(on.name)}</b>${on.focus ? ' · used here' : ''}: ${esc(on.plain)}`;
  $('mvFeats').querySelectorAll('.feat').forEach(b => b.onclick = () => lightFeature(b.dataset.f));
  $('mvDomLinks').innerHTML = (d.links || []).map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.title)} ↗</a>`).join(' · ');
};
try { if (localStorage.getItem('village-domain') === 'closed') $('mvDomain').open = false; } catch (e) {}
$('mvDomMore').onclick = () => { const w = $('mvDomWhat'); w.classList.toggle('open'); $('mvDomMore').textContent = w.classList.contains('open') ? 'less' : 'more'; };
$('mvDomain').addEventListener('toggle', () => { try { localStorage.setItem('village-domain', $('mvDomain').open ? 'open' : 'closed'); } catch (e) {} fit(); });

const fillWhich = async () => {
  try {
    const id = V.currentId();
    const [list, own] = await Promise.all([V.api(`/api/projects/${id}/explains`).then(r => r.explains || []),
                                           V.api(`/api/projects/${id}/map`).then(m => (m.nodes || []).length > 0).catch(() => false)]);
    const w = $('mvWhich'); w.hidden = list.length + (own ? 1 : 0) < 2;
    // the project's own map exists only for projects that used Village to write code (0.12 and earlier)
    w.innerHTML = (own ? '<option value="">Code map (earlier tasks)</option>' : '') + list.map(e => `<option value="${esc(e.slug)}">${esc(e.request || e.slug)}</option>`).join('');
    w.value = exSlug;
  } catch (e) { /* the menu is optional */ }
};
$('mvWhich').onchange = () => open($('mvWhich').value);

/* open, close, refresh */
const load = async (first) => {
  const id = V.currentId(); if (!id) return;
  try {
    let next;
    if (exSlug) { const r = await V.api(`/api/projects/${id}/explains/${encodeURIComponent(exSlug)}`); next = r.map; ex = r; }
    else { next = await V.api(`/api/projects/${id}/map`); ex = null; }
    const s = JSON.stringify(ex || next);
    if (s === sig) return; sig = s; data = next;
    $('mvTitle').textContent = ex ? 'Explanation' : 'Code map';
    $('mvTask').textContent = ex ? (isOverview() ? 'Where to start' : isFlow() ? 'Flow only' : 'Their part only') : 'This task only';
    $('mvOverview').hidden = !ex; $('mvReplay').hidden = !!ex;
    drawLegend(); drawDomain(); render();
    $('mvAnat').hidden = isOverview() || !(AN() && (AN().has(data.anatomy) || ex));  /* the big picture has no anatomy: explain a flow for that */
    if (anat) { if ($('mvAnat').hidden) setAnat(false); else drawAnatomy(false); }
    $('mvLegend').querySelector('summary').textContent = ex ? 'Colours' : 'Tasks';
    if (first) {
      fit();
      if (ex) showOverview();
      else {
        const start = (data.nodes || []).find(n => isNow(n) && !n.planned) || (data.nodes || []).find(changedNow) || (data.nodes || [])[0];
        if (start) pick(start.id);
      }
    } else if (ex && !selected) showOverview();
  } catch (e) { V.toast(e.message); }
};
const open = (slug = '') => {
  exSlug = typeof slug === 'string' ? slug : ''; ex = null; hiFeature = null; userPicked = false;
  if (anat) setAnat(false);
  view.hidden = false; sig = ''; selected = null; fillWhich(); load(true);
  clearInterval(timer); timer = setInterval(() => load(false), 3000);
};
const close = () => { view.hidden = true; clearInterval(timer); };
$('mvClose').onclick = close;
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !view.hidden && !document.querySelector('#modal.open')) close(); });
window.VillageMap = {open, close};  /* the project list opens explanations through this */
window.addEventListener('hashchange', () => { if (!view.hidden) open(exSlug); });
const params = new URLSearchParams(location.search);
if (params.get('view') === 'map') setTimeout(() => open(''), 300);
if (params.get('view') === 'explain') setTimeout(() => open((params.get('slug') || '').toLowerCase().replace(/[^a-z0-9-]/g, '')), 300);
/* ?anatomy=1 opens straight on the anatomy, once the map has loaded */
if (params.get('anatomy') === '1') { const wait = setInterval(() => { if (data && !view.hidden) { clearInterval(wait); setAnat(true); } }, 200); setTimeout(() => clearInterval(wait), 10000); }
})();
