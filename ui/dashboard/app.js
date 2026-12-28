/* Village dashboard: your projects and their explanations. Opening one shows its map, anatomy and
   simulation (map.js). Defines window.Village = {api, esc, md, toast, currentId}, used by map.js. */
(() => {
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const toast = t => { const e = $('toast'); e.textContent = t; e.classList.add('show'); clearTimeout(toast.h); toast.h = setTimeout(() => e.classList.remove('show'), 2600); };

/* token: from ?t=..., kept for this tab only, removed from the address bar (other parameters stay) */
const qs = new URLSearchParams(location.search);
let token = qs.get('t');
try { if (token) sessionStorage.setItem('village-token', token); else token = sessionStorage.getItem('village-token'); } catch (e) {}
if (qs.get('t')) { const keep = new URLSearchParams(location.search); keep.delete('t'); history.replaceState(null, '', location.pathname + (keep.toString() ? '?' + keep : '') + location.hash); }
const api = async (path, opt = {}) => {
  const r = await fetch(path, {...opt, headers: {'Content-Type': 'application/json', 'X-Village-Token': token || '', ...(opt.headers || {})}});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || r.statusText), {status: r.status});
  return data;
};

/* a tiny Markdown renderer that escapes everything first */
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
    const para = []; while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|\s*\||\s*([-*]|\d+\.)\s)/.test(lines[i])) para.push(lines[i++]);
    out.push(`<p>${inline(para.join(' '))}</p>`);
  }
  return out.join('');
};

/* the project in the address (#p-<id>) */
const currentId = () => (location.hash.match(/^#p-([0-9a-f]{10})/) || [])[1] || '';

/* night mode */
const root = document.documentElement, night = $('night');
const showTheme = () => { const dark = root.dataset.theme === 'dark'; night.classList.toggle('on', dark); night.setAttribute('aria-pressed', String(dark)); night.textContent = dark ? '☀ Day' : '☾ Night'; };
try { if (localStorage.getItem('village-theme') === 'dark') root.dataset.theme = 'dark'; } catch (e) {}
night.onclick = () => { if (root.dataset.theme === 'dark') delete root.dataset.theme; else root.dataset.theme = 'dark'; try { localStorage.setItem('village-theme', root.dataset.theme || 'light'); } catch (e) {} showTheme(); };
showTheme();

/* the list of projects, each with its explanations */
const KIND = {author: 'their work', pr: 'pull request', range: 'commits', paths: 'part of the code', flow: 'flow', overview: 'big picture'};
const when = s => { if (!s) return ''; const d = new Date(s); return isNaN(d) ? s : d.toLocaleDateString(undefined, {day: 'numeric', month: 'short', year: 'numeric'}); };
const openExplanation = (pid, slug) => {
  if (currentId() !== pid) history.replaceState(null, '', location.pathname + location.search + '#p-' + pid);
  if (window.VillageMap) window.VillageMap.open(slug);
};
let shown = '';
const draw = async () => {
  let projects;
  try { projects = (await api('/api/projects')).projects || []; }
  catch (e) { $('projects').innerHTML = `<p class="none">${esc(e.status === 401 ? 'This link has expired: run /village:dashboard again in Claude Code.' : e.message)}</p>`; return; }
  const lists = await Promise.all(projects.map(p => api(`/api/projects/${p.id}/explains`).then(r => r.explains || []).catch(() => [])));
  const sig = JSON.stringify([projects.map(p => [p.id, p.name, p.repos]), lists]);
  if (sig === shown) return; shown = sig;
  if (!projects.length) {
    $('projects').innerHTML = `<div class="empty"><h2>Nothing explained yet</h2><p>In Claude Code, inside one of your repos, type</p><code>/village:explain &lt;what you want to understand&gt;</code><p>for example <code>/village:explain the checkout flow</code></p></div>`;
    return;
  }
  $('projects').innerHTML = projects.map((p, k) => {
    const list = [...lists[k]].sort((a, b) => (b.kind === 'overview') - (a.kind === 'overview'));  /* the big picture first: it is where to start */
    const item = e => `<li><button class="exp" data-p="${esc(p.id)}" data-s="${esc(e.slug)}"><b>${esc(e.request || e.slug)}</b>`
      + `<span class="meta"><span class="tag${e.active ? ' live' : ''}">${e.active ? 'being written' : esc(KIND[e.kind] || 'explanation')}</span>`
      + `${e.who && e.kind !== 'paths' ? `<span>${esc(e.who)}</span>` : ''}${e.repos && e.repos.length > 1 ? `<span>${esc(e.repos.join(', '))}</span>` : ''}<span>${esc(when(e.created))}</span></span>`
      + `<span class="go">Open →</span></button></li>`;
    return `<section class="proj" data-id="${esc(p.id)}" aria-label="${esc(p.name)}"><header><h2>${esc(p.name)}</h2><span class="repos">${(p.repos || []).map(r => `<span>${esc(r)}</span>`).join('')}</span></header>`
      + `<p class="root">${esc(p.root)}</p>`
      + (list.length ? `<ul class="exps">${list.slice(0, 8).map(item).join('')}</ul>` + (list.length > 8 ? `<details class="more"><summary>${list.length - 8} more</summary><ul class="exps">${list.slice(8).map(item).join('')}</ul></details>` : '')
                     : `<p class="none">No explanations yet. In Claude Code: <code>/village:explain &lt;what&gt;</code></p>`)
      + `</section>`;
  }).join('');
  $('projects').querySelectorAll('.exp').forEach(b => b.onclick = () => openExplanation(b.dataset.p, b.dataset.s));
};
draw();
setInterval(() => { if (document.visibilityState === 'visible' && $('mapView') && $('mapView').hidden) draw(); }, 5000);

window.Village = {api, esc, md, toast, currentId};  /* used by map.js */
})();
