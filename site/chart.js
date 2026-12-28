// Lens power over time against what the eyes needed. One ink, told apart by line style and labels.
{
const svg = document.getElementById('trace'), NS = 'http://www.w3.org/2000/svg';
let rows = null;
const el = (n, a, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t) e.textContent = t; svg.append(e); return e; };
function draw() {
  if (!rows) return; svg.replaceChildren();
  const W = svg.clientWidth, H = svg.clientHeight, small = W < 560, L = 38, Rr = 6, T = 34, B = 26, tm = rows[rows.length - 1][0];
  const x = t => L + t / tm * (W - L - Rr), y = d => T + (2.8 - Math.max(-.1, d)) / 2.9 * (H - T - B);
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  for (const d of [0, 1, 2]) { el('path', { d: `M${L} ${y(d)}H${W - Rr}`, stroke: '#2a2a27', fill: 'none' }); el('text', { x: 0, y: y(d) + 4 }, d ? d + ' D' : 'far'); }
  for (let t = 0; t <= tm; t += small ? 8 : 4) el('text', { x: x(t), y: H - 6, 'text-anchor': t ? 'middle' : 'start' }, t + ' s');
  const line = (c, a) => el('path', { d: rows.map((r, i) => (i ? 'L' : 'M') + x(r[0]).toFixed(1) + ' ' + y(r[c]).toFixed(1)).join(''), fill: 'none', ...a });
  let band = '', back = ''; rows.forEach((r, i) => { band += (i ? 'L' : 'M') + x(r[0]).toFixed(1) + ' ' + y(r[1] + .25).toFixed(1); back = 'L' + x(r[0]).toFixed(1) + ' ' + y(r[1] - .25).toFixed(1) + back; });
  el('path', { d: band + back + 'Z', fill: '#1d1d1b', stroke: 'none' });
  line(3, { stroke: '#8e8d86', 'stroke-width': 1.2, 'stroke-dasharray': '2 4' });
  line(2, { stroke: '#f2f1ec', 'stroke-width': 1.8 });
  const key = [['Near Far', { stroke: '#f2f1ec', 'stroke-width': 1.8 }], ['The list', { stroke: '#8e8d86', 'stroke-width': 1.2, 'stroke-dasharray': '2 4' }], [small ? 'Sharp' : 'In focus, within 0.25 D', { stroke: '#1d1d1b', 'stroke-width': 10 }]];
  let kx = L; for (const [n, a] of key) { el('path', { d: `M${kx} 12h22`, fill: 'none', ...a }); const t = el('text', { x: kx + 30, y: 16, class: 'on' }, n); kx += 30 + (t.getComputedTextLength?.() || n.length * 7.2) + 24; }
}
fetch('data/trace.json').then(r => r.json()).then(j => { rows = j; draw(); });
const ro = new ResizeObserver(draw); ro.observe(svg);
}
