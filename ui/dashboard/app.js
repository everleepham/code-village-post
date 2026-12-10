/* Village dashboard: shared logic for both views.
 *
 * The page defines window.VillageScene before loading this file. The scene
 * draws the post office (paper SVG or 3D snow globes); this file does
 * everything else: the hub API, the letter on your desk and its stamps, the
 * help desk, records, the route, project tabs and polling.
 *
 * Scene hooks (all optional):
 *   init(api)                         api = {select, showCounter, toast, esc, AGENTS, ST}
 *   projects(list, currentId)         after each project list refresh
 *   detail(detail, statuses, notes)   after each project refresh; statuses[key] for the 7 agents plus "you"
 *   stamped(gate, decision)           right after a decision is accepted by the hub
 *   night(on)                         the Night button
 */
(() => {
const scene = window.VillageScene || {};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const toast = t => { const e = $('toast'); e.textContent = t; e.classList.add('show'); clearTimeout(toast.h); toast.h = setTimeout(() => e.classList.remove('show'), 2600); };

const AGENTS = [
  {key:'context',   n:'01', name:'Sorting',      agent:'Context',   color:'#8fb8e8', role:'Reads the task and maps every repo listed in project.json.'},
  {key:'planner',   n:'02', name:'Drafting',     agent:'Planner',   color:'#b9a2f0', role:'Grills you with the edge-case checklist, then drafts the plan and test plan.'},
  {key:'coder',     n:'03', name:'Writing',      agent:'Coder',     color:'#ff8f8f', role:'Writes one step at a time, under the line limit. Never writes tests or commits.'},
  {key:'tester',    n:'04', name:'Weighing',     agent:'Tester',    color:'#7fd9bf', role:'Writes the approved tests and runs every touched repo’s suite.'},
  {key:'reviewer',  n:'05', name:'Proofreading', agent:'Reviewer',  color:'#ffb38a', role:'Reviews step N, then steps 1..N together, and runs the quality tool.'},
  {key:'evaluator', n:'06', name:'Judging',      agent:'Evaluator', color:'#f2c14e', role:'Scores seven criteria, including no collateral damage (0–10); under 9 triggers up to two patch rounds.'},
  {key:'explainer', n:'07', name:'Help desk',    agent:'Explainer', color:'#f79cc0', role:'Answers your questions in your language and writes the handover booklet.'},
  {key:'you',       n:'★', name:'Your desk', agent:'You',      color:'#ffd25e', role:'Every letter stops here for your stamp.'},
];
const ST = {done:['DONE','#1f8a5c'], idle:['IDLE','#6b6f86'], working:['WORKING','#d6406f'], waiting:['WAITING','#b07d00'],
            blocked:['BLOCKED','#c8402f'], gate:['YOUR TURN','#c8402f'], none:['—','#6b6f86']};

/* token: from ?t=..., kept for this tab only, removed from the address bar */
const qs = new URLSearchParams(location.search);
let token = qs.get('t');
try { if (token) sessionStorage.setItem('village-token', token); else token = sessionStorage.getItem('village-token'); } catch (e) {}
if (qs.get('t')) { const keep = new URLSearchParams(location.search); keep.delete('t'); history.replaceState(null, '', location.pathname + (keep.toString() ? '?' + keep : '') + location.hash); }  /* drop the token, keep view=… */
const api = async (path, opt = {}) => {
  const r = await fetch(path, {...opt, headers: {'Content-Type':'application/json', 'X-Village-Token': token || '', ...(opt.headers || {})}});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || r.statusText), {status: r.status});
  return data;
};

/* tiny, escaping Markdown renderer for gate cards and records */
const inline = s => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
  .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
const md = text => {
  const out = [], lines = String(text || '').split('\n'); let i = 0;
  while (i < lines.length) {
    const l = lines[i];
    if (/^```/.test(l)) { const buf = []; i++; while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]); i++; out.push('<pre><code>' + esc(buf.join('\n')) + '</code></pre>'); continue; }
    if (/^\s*\|/.test(l)) {
      const rows = []; while (i < lines.length && /^\s*\|/.test(lines[i])) rows.push(lines[i++]);
      const cells = r => r.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim());
      const body = rows.filter(r => !/^\s*\|?\s*:?-{2,}/.test(r));
      out.push('<table>' + body.map((r, k) => '<tr>' + cells(r).map(c => k ? `<td>${inline(c)}</td>` : `<th>${inline(c)}</th>`).join('') + '</tr>').join('') + '</table>'); continue;
    }
    const h = l.match(/^(#{1,4})\s+(.*)/); if (h) { out.push(`<h3>${inline(h[2])}</h3>`); i++; continue; }
    if (/^\s*([-*]|\d+\.)\s+/.test(l)) {
      const items = []; while (i < lines.length && /^\s*([-*]|\d+\.)\s+/.test(lines[i])) items.push(lines[i++].replace(/^\s*([-*]|\d+\.)\s+/, ''));
      out.push('<ul>' + items.map(t => `<li>${inline(t)}</li>`).join('') + '</ul>'); continue;
    }
    if (!l.trim()) { i++; continue; }
    const para = []; while (i < lines.length && lines[i].trim() && !/^(```|\s*\||#{1,4}\s|\s*([-*]|\d+\.)\s)/.test(lines[i])) para.push(lines[i++]);
    out.push('<p>' + para.map(inline).join('<br>') + '</p>');
  }
  return out.join('');
};

/* the side panel and the record dialog */
$('side').innerHTML = `<div class="card" id="counter" hidden><button class="x" id="cx" aria-label="Close">×</button><div class="eb" id="cN"></div><h3 id="cT"></h3><p id="cR" style="margin:0 0 8px;font-size:15px"></p><div class="tags" id="cTags"></div></div>

<article class="letter" id="letter">
<div class="meta"><span id="lFrom">FROM: the team</span></div>
<div class="meta"><span>TO: You · your desk</span></div>
<div class="post" aria-hidden="true"><div style="text-align:center"><small id="lKind">LETTER</small><span id="lNo">–</span></div></div>
<h2 id="lT">No letters waiting</h2>
<div class="md" id="lBody"><p class="quiet">When the team needs your stamp, the letter lands here.</p></div>
<textarea class="note" id="lNote" hidden placeholder="What should the team change?"></textarea>
<div class="stamps" id="lActions"></div>
<div class="ink" id="ink" aria-hidden="true"></div>
</article>

<div class="card">
<div class="eb">HELP DESK · EXPLAINER · <span id="explainLang">ENGLISH</span></div>
<div id="chat" style="margin-top:8px"></div>
<form class="ask" id="askF"><label for="askI" style="position:absolute;left:-9999px">Ask a question</label><input id="askI" placeholder="Ask about this letter…" disabled><button id="askB" disabled>Ask</button></form>
<div class="small" id="askHint">Questions open while a letter is on your desk. Otherwise use /village:ask in Claude Code.</div>
<details id="older" hidden style="margin-top:8px"><summary class="small">Earlier questions</summary><div id="olderList"></div></details>
</div>

<div class="card" id="scoreCard" hidden><div class="eb">JUDGING</div><div class="score" id="scores"></div><div id="reportLink" style="margin-top:8px"></div></div>
<div class="card" id="stepsCard" hidden><div class="eb">LETTERS DELIVERED</div><ul class="steps" id="steps"></ul></div>
<div class="card"><div class="eb">RECORDS</div><div class="links" id="links"></div><div class="small" id="where"></div></div>`;
document.body.insertAdjacentHTML('beforeend', `<div id="modal" role="dialog" aria-modal="true" aria-label="Record"><div class="box"><button class="x" id="mx" aria-label="Close">×</button><div class="md" id="mBody"></div></div></div>`);

let projects = [], current = null, detail = null, gateShown = null, seenGates = new Set(), notifyOn = false;
let statuses = {}, notes = {};
const pickFromHash = () => { const m = location.hash.match(/^#p-([0-9a-f]{10})$/); return m && m[1]; };
const select = id => { if (id && id !== current) location.hash = 'p-' + id; };

const showCounter = key => {
  const a = AGENTS.find(x => x.key === key); if (!a) return;
  const st = statuses[key] || 'none';
  $('counter').hidden = false; $('cN').textContent = `COUNTER ${a.n} · ${(ST[st] || ST.none)[0]}`;
  $('cT').textContent = `${a.name} — ${a.agent}`; $('cR').textContent = a.role;
  $('cTags').innerHTML = notes[key] ? `<span>${esc(notes[key])}</span>` : '';
  $('counter').scrollIntoView({behavior:'smooth', block:'nearest'});
};
$('cx').onclick = () => { $('counter').hidden = true; };

const phaseIndex = (state, total) => {
  const s = state.step || {}, p = state.phase;
  return {context:0, interrogation:1, plan:2, step:3 + Math.max(0, (s.current || 1) - 1), judging:3 + total, handover:4 + total, final:5 + total, done:6 + total}[p] ?? -1;
};

const drawTabs = () => {
  $('tabs').innerHTML = projects.map(p => `<button class="chip${p.id === current ? ' on' : ''}" data-id="${p.id}"><span class="dot${p.gate_open ? ' wait' : ''}"></span>${esc(p.name)}${p.task ? ' · ' + esc(p.task) : ''}${p.step && p.step.total ? ` · ${p.step.current || 0}/${p.step.total}` : ''}</button>`).join('');
  $('tabs').querySelectorAll('[data-id]').forEach(b => b.onclick = () => select(b.dataset.id));
  const open = projects.filter(p => p.gate_open).length;
  $('appr').textContent = `Letters for you · ${open}`; $('appr').classList.toggle('on', open > 0);
  document.title = (open ? `(${open}) ` : '') + 'Village';
};

const drawEmpty = () => {
  let e = document.querySelector('.empty');
  if (projects.length) { if (e) e.remove(); return; }
  if (!e) { e = document.createElement('div'); e.className = 'empty'; $('stage').appendChild(e); }
  e.innerHTML = '<div><h2 style="font:800 22px Baloo 2;margin:0 0 6px">No post offices yet</h2><p>In Claude Code, open a repo and run <code>/village:init</code>, then <code>/village:start &lt;task&gt;</code>. The project appears here by itself.</p></div>';
};

const drawPipe = state => {
  const total = (state.step && state.step.total) || 0;
  const names = ['Context', 'Interrogation', 'Plan', ...(total ? Array.from({length: total}, (_, i) => `Letter ${i + 1}`) : ['Letters']), 'Judging', 'Handover', 'Merge'];
  const cur = phaseIndex(state, total || 1);
  $('pipe').innerHTML = '<b>Route</b>' + names.map((s, i) => `<span class="stp ${i < cur ? 'd' : i === cur ? 'c' : 'f'}">${esc(s)}</span>`).join('');
};

const inkStamp = (word, color) => {
  const ink = $('ink'); ink.textContent = word; ink.style.color = ink.style.borderColor = color;
  ink.classList.remove('hit'); void ink.offsetWidth; ink.classList.add('hit');
};
const decide = async (g, decision, body) => {
  await api(`/api/gates/${g.id}/decision`, {method:'POST', body: JSON.stringify({decision, ...body})});
  if (scene.stamped) { try { scene.stamped(g, decision); } catch (e) { console.error(e); } }
};

const drawLetter = (g, state) => {
  const acts = $('lActions'), note = $('lNote');
  if (!g) {
    gateShown = null; $('lKind').textContent = 'LETTER';
    $('lNo').textContent = state.step && state.step.total ? `${state.step.current || 0}/${state.step.total}` : '–';
    $('lFrom').textContent = 'FROM: the team'; $('lT').textContent = state.active ? 'No letters waiting' : 'The post office is quiet';
    const log = (state.log || []).slice(-4).reverse();
    $('lBody').innerHTML = log.length ? '<p class="quiet">Latest from the counters:</p><ul>' + log.map(l => `<li><b>${esc(l.agent)}</b>: ${esc(l.msg)}</li>`).join('') + '</ul>'
      : '<p class="quiet">When the team needs your stamp, the letter lands here.</p>';
    acts.innerHTML = ''; note.hidden = true; return;
  }
  if (gateShown === g.id) return;
  gateShown = g.id;
  const kinds = {questions:'QUESTIONS', understanding:'UNDERSTANDING', plan:'PLAN', step:'STEP', patch:'PATCH', split:'SPLIT', final:'FINAL'};
  $('lKind').textContent = kinds[g.kind] || 'LETTER';
  $('lNo').textContent = g.kind === 'step' && state.step && state.step.total ? `${g.step}/${state.step.total}` : g.kind === 'patch' ? `P${g.step ?? ''}` : (g.step ?? '★');
  $('lFrom').textContent = `FROM: ${g.kind === 'step' ? 'Coder → Tester → Reviewer' : g.kind === 'patch' ? 'Evaluator → Coder → Reviewer' : g.kind === 'final' ? 'Evaluator & Explainer' : 'Planner'}`;
  $('lT').textContent = g.title; note.hidden = true; note.value = '';
  if (g.kind === 'questions') {
    $('lNo').textContent = g.questions.length + ' Q'; $('lFrom').textContent = 'FROM: Planner (interrogation)';
    $('lBody').innerHTML = (g.summary ? md(g.summary) : '') + '<p class="quiet">Answer each one. Leave a box empty to accept the suggested default.</p>' +
      g.questions.map((q, i) => `<div class="qa"><label for="qa${i}"><b>${esc(q.id)}</b> ${inline(q.text)}</label>${q.why ? `<div class="quiet">Why it matters: ${inline(q.why)}</div>` : ''}
      <textarea class="note qa-in" id="qa${i}" data-id="${esc(q.id)}" placeholder="${esc(q.default ? 'Default: ' + q.default : 'Your answer')}"></textarea>
      ${q.default ? `<button type="button" class="usedef" data-i="${i}">Use default</button>` : ''}</div>`).join('');
    $('lBody').querySelectorAll('.usedef').forEach(b => b.onclick = () => { $('qa' + b.dataset.i).value = g.questions[+b.dataset.i].default; });
    acts.innerHTML = '<button class="sb ok" id="sendAns">SEND ANSWERS</button>';
    $('sendAns').onclick = async () => {
      const answers = {}; document.querySelectorAll('.qa-in').forEach(t => { answers[t.dataset.id] = t.value.trim(); });
      try {
        await decide(g, 'answer', {answers});
        inkStamp('ANSWERED', '#c8402f'); $('sendAns').disabled = true; toast('Answers posted to the Planner');
        setTimeout(() => { $('ink').classList.remove('hit'); refresh(); }, 1800);
      } catch (e) { toast(e.message); }
    };
    return;
  }
  $('lBody').innerHTML = md(g.summary);
  const label = {approve: g.kind === 'final' ? 'MERGE' : 'APPROVED', changes:'RETURN TO SENDER', idea:'MY IDEA', revert:'REVERT', stop:'STOP'};
  const cls = {approve:'ok', changes:'ch', idea:'id', revert:'rv', stop:'rv'};
  acts.innerHTML = g.choices.map(c => `<button class="sb ${cls[c]}" data-c="${c}">${label[c]}</button>`).join('');
  acts.querySelectorAll('button').forEach(b => b.onclick = () => stampIt(g, b.dataset.c, b));
};

let armed = null;
const stampIt = async (g, choice, btn) => {
  const note = $('lNote');
  const writes = choice === 'changes' || choice === 'idea';
  if (writes && (note.hidden || note.dataset.for !== choice)) {
    note.hidden = false; note.dataset.for = choice; note.focus();
    note.placeholder = choice === 'idea' ? 'Your own approach: where the logic goes, what stores the data, how it handles the edge cases. The planner will tell you its strengths, weaknesses and whether it works here.' : 'What should the team change?';
    $('lActions').querySelectorAll('button').forEach(b => { if (b !== btn && (b.dataset.c === 'changes' || b.dataset.c === 'idea')) b.textContent = ({changes: 'RETURN TO SENDER', idea: 'MY IDEA'})[b.dataset.c]; });
    btn.textContent = choice === 'idea' ? 'SEND MY IDEA' : 'SEND BACK'; return;
  }
  if (writes && !note.value.trim()) { note.focus(); toast(choice === 'idea' ? 'Describe your idea first' : 'Tell the team what to change'); return; }
  if ((choice === 'revert' || choice === 'stop') && armed !== choice) {
    armed = choice; btn.textContent = 'CLICK AGAIN TO CONFIRM';
    setTimeout(() => { if (armed === choice) { armed = null; btn.textContent = choice.toUpperCase(); } }, 4000); return;
  }
  armed = null;
  try {
    await decide(g, choice, {text: note.value.trim()});
    const word = {approve: g.kind === 'final' ? 'MERGED' : 'APPROVED', changes:'RETURN TO SENDER', idea:'IDEA SENT', revert:'REVERTED', stop:'STOPPED'}[choice];
    inkStamp(word, choice === 'changes' ? '#3a6cc0' : choice === 'idea' ? '#1f6b4c' : '#c8402f');
    $('lActions').querySelectorAll('button').forEach(b => b.disabled = true); note.hidden = true; toast('Stamped. The Postmaster has your letter.');
    setTimeout(() => { $('ink').classList.remove('hit'); refresh(); }, 1800);
  } catch (e) { toast(e.message); }
};

/* explanation language from project.json: a name ("Tiếng Việt") or a code ("vi"); English by default */
const LANG_CODES = {english:'en', vietnamese:'vi', 'tiếng việt':'vi', french:'fr', 'français':'fr', spanish:'es', 'español':'es', german:'de', deutsch:'de',
  italian:'it', portuguese:'pt', 'português':'pt', japanese:'ja', '日本語':'ja', chinese:'zh', '中文':'zh', korean:'ko', '한국어':'ko', thai:'th', indonesian:'id', russian:'ru', dutch:'nl', polish:'pl', turkish:'tr', arabic:'ar', hindi:'hi'};
const langInfo = value => {
  const v = String(value || 'English').trim();
  if (/^[a-z]{2,3}(-[a-z0-9]{2,8})*$/i.test(v)) {
    let name = v; try { name = new Intl.DisplayNames([v], {type: 'language'}).of(v) || v; } catch (e) {}
    return {code: v, name};
  }
  return {code: LANG_CODES[v.toLowerCase()] || '', name: v};
};
const drawChat = (g, qa) => {
  const c = $('chat'), msgs = g ? g.chat : [], lang = langInfo(detail && detail.explain_language);
  $('explainLang').textContent = lang.name.toUpperCase();
  ['chat', 'askI', 'olderList'].forEach(id => { if (lang.code) $(id).setAttribute('lang', lang.code); else $(id).removeAttribute('lang'); });
  c.innerHTML = msgs.length ? msgs.map(m => `<div class="msg ${m.role === 'me' ? 'me' : 'bot'}">${m.role === 'me' ? esc(m.text) : md(m.text)}</div>`).join('')
    : `<p class="quiet">${g ? `Ask anything about this letter. The explainer answers in ${esc(lang.name)}.` : 'No open letter.'}</p>`;
  const can = !!g; $('askI').disabled = $('askB').disabled = !can; $('askHint').hidden = can;
  $('older').hidden = !qa.length;
  $('olderList').innerHTML = qa.slice().reverse().map(e => `<div class="msg me">${esc(e.q)}</div><div class="msg bot">${md(e.a)}</div>`).join('');
};
$('askF').onsubmit = async e => {
  e.preventDefault(); const v = $('askI').value.trim(), g = detail && detail.gate; if (!v || !g) return;
  try { await api(`/api/gates/${g.id}/question`, {method:'POST', body: JSON.stringify({text: v})}); $('askI').value = ''; toast('Sent to the help desk'); refresh(); }
  catch (err) { toast(err.message); }
};

const SCORE_NAMES = {fit:'Fit to brief', security:'Security', readability:'Readability', reuse:'Reusability & extensibility', flow:'Clear, simple flow', practicality:'Practicality', impact:'No collateral damage'};
const drawSide = d => {
  const s = d.state || {}, sc = s.scores;
  $('scoreCard').hidden = !sc;
  if (sc) {
    $('scores').innerHTML = Object.keys(SCORE_NAMES).map(k => `<span>${SCORE_NAMES[k]}</span><b class="${(sc[k] || 0) >= 9 ? 'ok' : 'lo'}">${sc[k] ?? '–'}</b>`).join('');
    $('reportLink').innerHTML = d.report ? '<button class="sb ch" data-r="report.md">Read the report</button>' : '';
  }
  const steps = s.steps || []; $('stepsCard').hidden = !steps.length;
  $('steps').innerHTML = steps.map(t => `<li><b>${t.n}</b><span>${esc(t.title)}</span><span>${esc(t.status)}${t.commits ? ' · ' + Object.values(t.commits).map(esc).join(', ') : ''}</span></li>`).join('');
  const recs = [...(d.tour_ready ? [['tour.md','Codebase tour']] : []), ['understanding.md','Understanding'], ['plan.md','Plan & tests'], ...(d.idea_reviews || []).map(f => [f, 'Your idea ' + f.replace(/\D/g, '')]), ...d.step_cards.map(f => ['steps/' + f, (f.startsWith('patch') ? 'Patch ' : 'Card ') + f.replace(/\D/g, '').replace(/^0+(?=\d)/, '')]),
                ...(d.handover_ready ? [['HANDOVER.md','Handover']] : []), ['lessons.md','Lessons'], ['rules.md','Rules']];
  $('links').innerHTML = recs.map(([f, l]) => `<button data-r="${esc(f)}">${esc(l)}</button>`).join('');
  $('where').textContent = `${d.summary.root} · ${(d.repos || []).map(r => `${r.name} (${r.access})`).join(', ')}`;
  document.querySelectorAll('[data-r]').forEach(b => b.onclick = () => openRecord(b.dataset.r));
};
const openRecord = async name => {
  try { const r = await api(`/api/projects/${current}/records/${name}`); $('mBody').innerHTML = md(r.text); $('modal').classList.add('open'); $('mx').focus(); }
  catch (e) { toast('Not written yet'); }
};
$('mx').onclick = () => $('modal').classList.remove('open');
$('modal').onclick = e => { if (e.target.id === 'modal') $('modal').classList.remove('open'); };
document.addEventListener('keydown', e => { if (e.key === 'Escape') $('modal').classList.remove('open'); });

const notify = (p, g) => {
  if (!notifyOn || seenGates.has(g.id)) return; seenGates.add(g.id);
  try { new Notification('A letter for you', {body: `${p}: ${g.title}`}); } catch (e) {}
};
if ($('notify')) $('notify').onclick = async e => {
  const b = e.currentTarget;
  try { const r = await Notification.requestPermission(); notifyOn = r === 'granted'; b.classList.toggle('on', notifyOn); b.setAttribute('aria-pressed', notifyOn); toast(notifyOn ? 'You will be notified of new letters' : 'Notifications are blocked in this browser'); }
  catch (err) { toast('Notifications are not available here'); }
};
let night = false;
$('night').onclick = e => { night = !night; e.currentTarget.classList.toggle('on', night); e.currentTarget.setAttribute('aria-pressed', night); if (scene.night) scene.night(night); };
$('appr').onclick = () => { const p = projects.find(x => x.gate_open); if (p) select(p.id); $('letter').scrollIntoView({behavior:'smooth'}); };

const banner = t => { $('banner').hidden = !t; $('banner').textContent = t || ''; };
const refreshList = async () => {
  try { projects = (await api('/api/projects')).projects; banner(''); }
  catch (e) { banner(e.status === 401 ? 'This page needs its token. Open the link Claude Code gave you (/village:dashboard).' : 'The hub is not answering. Run /village:dashboard in Claude Code to start it.'); return; }
  const want = pickFromHash();
  current = projects.some(p => p.id === want) ? want : (projects[0] && projects[0].id) || null;
  drawTabs(); drawEmpty();
  if (scene.projects) scene.projects(projects, current);
};
const refresh = async () => {
  if (!current) return;
  try { detail = await api(`/api/projects/${current}`); } catch (e) { return; }
  const s = detail.state || {}, g = detail.gate, agents = s.agents || {};
  statuses = {}; notes = {};
  AGENTS.forEach(a => {
    if (a.key === 'you') { statuses.you = g ? 'gate' : 'none'; notes.you = g ? g.title : ''; }
    else { statuses[a.key] = (agents[a.key] || {}).status || 'idle'; notes[a.key] = (agents[a.key] || {}).note || ''; }
  });
  if (scene.detail) scene.detail(detail, statuses, notes);
  drawPipe(s); drawLetter(g, s); drawChat(g, detail.qa || []); drawSide(detail);
  if (g) notify(detail.summary.name, g);
};

if (scene.init) scene.init({select, showCounter, toast, esc, AGENTS, ST});
window.Village = {api, esc, md, toast, currentId: () => current};  /* used by map.js */
window.addEventListener('hashchange', async () => { await refreshList(); gateShown = null; refresh(); });
(async () => { await refreshList(); await refresh(); setInterval(refreshList, 5000); setInterval(refresh, 2000); })();
})();
