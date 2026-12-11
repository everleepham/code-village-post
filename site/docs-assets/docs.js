/* Village docs: theme, the menu on small screens, copy buttons, the "on this page" marker, and search. */
(() => {
  const $ = id => document.getElementById(id), root = document.documentElement;

  // theme, shared with the home page
  const theme = $('theme');
  const show = () => {
    const dark = root.dataset.theme === 'dark';
    theme.textContent = dark ? '☀' : '☾';
    theme.setAttribute('aria-pressed', String(dark));
    theme.setAttribute('aria-label', dark ? 'Light mode' : 'Dark mode');
    theme.title = theme.getAttribute('aria-label');
  };
  theme.onclick = () => {
    if (root.dataset.theme === 'dark') delete root.dataset.theme; else root.dataset.theme = 'dark';
    try { localStorage.setItem('village-theme', root.dataset.theme || 'light'); } catch (e) {}
    show();
  };
  show();

  // the menu on small screens
  const side = $('side'), menu = $('menuBtn');
  menu.onclick = () => { const open = side.classList.toggle('open'); menu.setAttribute('aria-expanded', String(open)); };
  side.addEventListener('click', e => { if (e.target.closest('a')) { side.classList.remove('open'); menu.setAttribute('aria-expanded', 'false'); } });

  // copy buttons on code blocks
  document.querySelectorAll('.doc pre').forEach(pre => {
    const b = document.createElement('button');
    b.className = 'copy'; b.type = 'button'; b.textContent = 'Copy';
    b.onclick = async () => {
      try { await navigator.clipboard.writeText(pre.querySelector('code')?.innerText || pre.innerText); b.textContent = 'Copied'; }
      catch (e) { b.textContent = 'Select and copy'; }
      setTimeout(() => { b.textContent = 'Copy'; }, 1600);
    };
    pre.appendChild(b);
  });

  // "on this page": mark the section being read
  const links = [...document.querySelectorAll('.otp a')];
  const heads = links.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1)))).filter(Boolean);
  if (heads.length && 'IntersectionObserver' in window) {
    const seen = new Set();
    const mark = () => {
      const first = heads.find(h => seen.has(h)) || null;
      links.forEach(a => a.classList.toggle('on', !!first && a.hash === '#' + first.id));
    };
    const io = new IntersectionObserver(entries => {
      entries.forEach(e => e.isIntersecting ? seen.add(e.target) : seen.delete(e.target));
      mark();
    }, {rootMargin: '-70px 0px -65% 0px'});
    heads.forEach(h => io.observe(h));
  }

  // search: a small index of every section, loaded on first use
  const q = $('q'), hits = $('hits');
  let index = null;
  const esc = s => s.replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const load = () => index || (index = fetch('search.json').then(r => r.json()).catch(() => []));
  const snippet = (text, words) => {
    const low = text.toLowerCase(), at = Math.max(0, low.indexOf(words[0]) - 40);
    let s = esc((at ? '…' : '') + text.slice(at, at + 150) + (text.length > at + 150 ? '…' : ''));
    words.forEach(w => { s = s.replace(new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig'), '<mark>$1</mark>'); });
    return s;
  };
  const search = async () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(w => w.length > 1);
    if (!words.length) { hits.hidden = true; return; }
    const all = await load();
    const scored = all.map(e => {
      const head = (e.title + ' ' + e.section).toLowerCase(), body = e.text.toLowerCase();
      if (!words.every(w => head.includes(w) || body.includes(w))) return null;
      return {e, score: words.reduce((s, w) => s + (head.includes(w) ? 5 : 0) + (body.includes(w) ? 1 : 0), 0)};
    }).filter(Boolean).sort((a, b) => b.score - a.score).slice(0, 8);
    hits.innerHTML = scored.length
      ? scored.map(({e}) => `<li><a href="${e.page}${e.anchor ? '#' + e.anchor : ''}"><b>${esc(e.title)}${e.section && e.section !== e.title ? ' › ' + esc(e.section) : ''}</b><span>${snippet(e.text, words)}</span></a></li>`).join('')
      : '<li class="none">Nothing found. Try another word.</li>';
    hits.hidden = false;
  };
  q.addEventListener('focus', load);
  q.addEventListener('input', search);
  q.addEventListener('keydown', e => {
    if (e.key === 'Escape') { q.value = ''; hits.hidden = true; }
    if (e.key === 'Enter') { const a = hits.querySelector('a'); if (a) location.href = a.href; }
  });
  document.addEventListener('keydown', e => {
    if (e.key === '/' && document.activeElement !== q && !/input|textarea/i.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
  });
})();
