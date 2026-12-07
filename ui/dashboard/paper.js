/* Paper view scene for the Code Village Post dashboard (see app.js for the hooks). */
(() => {
const $ = id => document.getElementById(id);
const RW = 172, RH = 175;
/* where each counter sits in the cut-away post office, its wallpaper and its prop */
const LAYOUT = {
  context:   {x:150, y:205, wall:'#fde2e4', prop:'shelf'},
  planner:   {x:330, y:205, wall:'#e8e0fb', prop:'blue'},
  coder:     {x:510, y:205, wall:'#ffe9d6', prop:'type'},
  tester:    {x:690, y:205, wall:'#dff5ea', prop:'scale'},
  reviewer:  {x:690, y:395, wall:'#fff1d6', prop:'glass'},
  evaluator: {x:510, y:395, wall:'#fff6c9', prop:'board'},
  explainer: {x:330, y:395, wall:'#ffe0ec', prop:'help'},
  you:       {x:150, y:395, wall:'#e3f1fb', prop:'stamp'},
};
let ui = null, sig = '', boardText = '—/10';

let sc = ''; for (let x = 120; x <= 880; x += 26) sc += `<circle cx="${x}" cy="194" r="13"/>`; $('scal').innerHTML = sc;

const bubble = (x, y, text, fill, color) => `<g><rect x="${x+98}" y="${y+60}" width="70" height="22" rx="11" fill="${fill}"/><text x="${x+133}" y="${y+75}" text-anchor="middle" font-size="11" font-weight="800" fill="${color}">${ui.esc(text)}</text></g>`;
const prop = (L, st) => {
  const {x, y} = L, b = y + RH;
  switch (L.prop) {
    case 'shelf': { let s = ''; for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) s += `<rect x="${x+126+i*14}" y="${y+60+j*13}" width="13" height="11" fill="#e8c9a8"/><rect x="${x+128+i*14}" y="${y+64+j*13}" width="9" height="5" fill="#fff"/>`; return s; }
    case 'blue': return `<rect x="${x+126}" y="${y+60}" width="38" height="46" fill="#7fb3e6"/><path d="M${x+131} ${y+70}h28M${x+131} ${y+80}h20M${x+131} ${y+90}h28M${x+131} ${y+98}h14" stroke="#fff" stroke-width="2"/>`;
    case 'type': return `<rect x="${x+118}" y="${b-92}" width="28" height="20" fill="#fff"/><rect x="${x+108}" y="${b-76}" width="48" height="20" rx="5" fill="#2f3b5c"/><path d="M${x+114} ${b-66}h36" stroke="#f3ecdf" stroke-width="3" stroke-dasharray="3 3"/>`;
    case 'scale': return `<path d="M${x+132} ${b-58}l-10 -26h20z" fill="#2f3b5c"/><path d="M${x+110} ${b-84}h44" stroke="#2f3b5c" stroke-width="3"/><path d="M${x+104} ${b-84}q6 10 12 0zM${x+148} ${b-84}q6 10 12 0z" fill="#9fdcc8"/>`;
    case 'glass': return `<path d="M${x+144} ${y+52}v12" stroke="#2f3b5c" stroke-width="2"/><circle cx="${x+144}" cy="${y+76}" r="14" fill="rgba(191,227,255,.7)" stroke="#2f3b5c" stroke-width="4"/><path d="M${x+154} ${y+86}l10 10" stroke="#2f3b5c" stroke-width="5" stroke-linecap="round"/>`;
    case 'board': return `<rect x="${x+120}" y="${y+60}" width="44" height="32" rx="4" fill="#2f3b5c"/><text x="${x+142}" y="${y+81}" text-anchor="middle" font-size="13" font-weight="800" fill="#f2c14e">${ui.esc(boardText)}</text>`;
    case 'help': return st === 'working' ? bubble(x, y, 'đang trả lời…', '#fff', '#d6406f') : '';
    case 'stamp': return `<rect x="${x+34}" y="${b-66}" width="30" height="20" fill="#fff" stroke="#2f3b5c" stroke-width="1.5" transform="rotate(-6 ${x+49} ${b-56})"/><rect x="${x+118}" y="${b-64}" width="34" height="8" rx="2" fill="#5b8bd9"/><rect x="${x+124}" y="${b-78}" width="22" height="14" rx="3" fill="#e8604f"/><rect x="${x+131}" y="${b-94}" width="8" height="18" fill="#a0745a"/><circle cx="${x+135}" cy="${b-98}" r="8" fill="#a0745a"/>` + (st === 'gate' ? `<g class="blink">${bubble(x, y, 'YOUR TURN!', '#e8604f', '#fff')}</g>` : '');
  }
  return '';
};

const drawRooms = statuses => {
  const next = JSON.stringify([statuses, boardText]); if (next === sig) return; sig = next;
  $('rooms').innerHTML = ui.AGENTS.map((a, i) => {
    const L = LAYOUT[a.key], {x, y} = L, b = y + RH, st = statuses[a.key] || 'none', [sl, col] = ui.ST[st] || ui.ST.none, lit = st === 'working' || st === 'gate';
    return `<g class="room" data-key="${a.key}" tabindex="0" role="button" aria-label="${a.n} ${a.name}, ${a.agent}, ${sl}">
<rect class="wall" x="${x}" y="${y}" width="${RW}" height="${RH}" rx="6" fill="${L.wall}"/>
<rect x="${x}" y="${y}" width="${RW}" height="12" rx="6" fill="rgba(47,59,92,.05)"/>
${lit ? `<circle class="glow" cx="${x+86}" cy="${y+60}" r="58" fill="#fff3b0"/><path d="M${x+86} ${y}v20" stroke="#2f3b5c" stroke-width="2"/><path d="M${x+74} ${y+30}q12 -16 24 0z" fill="#2f3b5c"/>` : ''}
${prop(L, st)}
<g transform="translate(${x+86} ${b-80}) scale(1.3)"><g class="${lit ? 'bob' : ''}" style="animation-delay:-${i*.3}s"><use href="#w" style="color:${a.color}"/></g></g>
<g filter="url(#ps)"><rect x="${x+8}" y="${b-56}" width="${RW-16}" height="10" rx="3" fill="#b07a50"/><rect x="${x+12}" y="${b-46}" width="${RW-24}" height="40" fill="#c98f62"/><rect x="${x+RW/2-16}" y="${b-36}" width="32" height="20" rx="3" fill="#b07a50"/></g>
<path d="M${x+30} ${y}v14" stroke="#2f3b5c" stroke-width="1.5"/>
<g filter="url(#ps)"><rect x="${x+10}" y="${y+12}" width="112" height="40" rx="5" fill="#fffaf1"/><circle cx="${x+20}" cy="${y+22}" r="3" fill="${L.wall}" stroke="#2f3b5c"/>
<text x="${x+28}" y="${y+28}" font-size="13" font-weight="800" fill="#2f3b5c">${a.n} ${a.name}</text>
<text x="${x+28}" y="${y+44}" font-size="11" font-weight="800" fill="${col}">${a.agent} · ${sl}</text></g></g>`;
  }).join('');
  document.querySelectorAll('.room').forEach(g => {
    const open = () => ui.showCounter(g.dataset.key);
    g.addEventListener('click', open);
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
  });
};

/* paper parallax */
const stage = $('stage'), svg = $('scene'), layers = [...document.querySelectorAll('.L')];
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const tilt = (nx, ny) => {
    layers.forEach(l => { const d = +l.dataset.d; l.setAttribute('transform', `translate(${(-nx*d*16).toFixed(1)} ${(-ny*d*10).toFixed(1)})`); });
    svg.style.transform = `rotateY(${(nx*4).toFixed(2)}deg) rotateX(${(-ny*3).toFixed(2)}deg)`;
  };
  stage.addEventListener('pointermove', e => { const r = stage.getBoundingClientRect(); tilt((e.clientX - r.left) / r.width * 2 - 1, (e.clientY - r.top) / r.height * 2 - 1); });
  stage.addEventListener('pointerleave', () => tilt(0, 0));
}
$('view3d').onclick = () => { try { localStorage.setItem('village-view', '3d'); } catch (e) {} location.href = 'index.html' + location.hash; };

window.VillageScene = {
  init(api) { ui = api; },
  detail(d, statuses) {
    const s = d.state || {};
    boardText = s.scores ? Math.min(...['fit','security','readability','reuse','flow','practicality','impact'].map(k => s.scores[k] || 0)) + '/10' : '—/10';
    drawRooms(statuses);
  },
  night(on) { svg.classList.toggle('night', on); },
};
})();
