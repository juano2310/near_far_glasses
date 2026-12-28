// Near Far, the page: which shot the scroll position stands for, where the eyes look, the marks over the picture, and the live tracker.
import { Stage, clamp, mix, ease } from './stage.js';

const root = document.documentElement, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)], Q = new URLSearchParams(location.search);
const motion = root.classList.contains('motion'), touch = matchMedia('(hover: none)').matches, RAD = Math.PI / 180;
const MONO = '"JetBrains Mono", ui-monospace, monospace', INK = '#f2f1ec', DIM = '#a5a39b', HOT = '#ff6a3d';

// ---- pointer: -1..1 across the window, and how long ago it moved
const P = { x: 0, y: 0, at: -1e9, seen: false }, now = () => performance.now() / 1000; const idle = () => now() - P.at;
addEventListener('pointermove', e => { P.x = e.clientX / innerWidth * 2 - 1; P.y = e.clientY / innerHeight * 2 - 1; P.at = now(); P.seen = true; }, { passive: true });
addEventListener('pointerdown', e => { P.x = e.clientX / innerWidth * 2 - 1; P.y = e.clientY / innerHeight * 2 - 1; P.at = now(); P.seen = true; }, { passive: true });
document.addEventListener('pointerleave', () => { P.at = -1e9; });

// ---- words come into focus
const io = 'IntersectionObserver' in window && new IntersectionObserver(l => { for (const e of l) if (e.isIntersecting) { const sib = [...e.target.parentElement.children].filter(x => x.hasAttribute('data-focus')); e.target.style.setProperty('--i', Math.max(0, sib.indexOf(e.target))); e.target.classList.add('is-in'); io.unobserve(e.target); const c = e.target.querySelector('[data-count]'); if (c && motion) count(c); } }, { rootMargin: '0px 0px -12% 0px' });
$$('[data-focus]').forEach(e => io ? io.observe(e) : e.classList.add('is-in'));
function count(e) { const to = +e.dataset.count, d = (e.dataset.count.split('.')[1] || '').length, t0 = now(); (function f() { const t = clamp((now() - t0) / 1.3), k = 1 - Math.pow(1 - t, 4); e.textContent = (to * k).toFixed(d); if (t < 1) requestAnimationFrame(f); })(); }

// ---- the bar
const nav = $('.site-nav'), paper = $('#numbers'); const links = $$('.rd-sitenav__links a'), spots = links.map(a => $(a.hash)); let maxY = 1;
function bar() { const y = scrollY; maxY = Math.max(1, root.scrollHeight - innerHeight); root.style.setProperty('--read', clamp(y / maxY)); root.classList.toggle('scrolled', y > innerHeight * .7); const pr = paper.getBoundingClientRect(), on = pr.top <= 26 && pr.bottom > 26; if (on !== (nav.dataset.theme === 'paper')) on ? nav.dataset.theme = 'paper' : delete nav.dataset.theme; let k = -1; spots.forEach((s, i) => { if (s && s.getBoundingClientRect().top < innerHeight * .5) k = i; }); links.forEach((a, i) => i === k ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current')); }
addEventListener('scroll', bar, { passive: true }); addEventListener('resize', bar); bar();

const cmText = d => d < 995 ? `${Math.round(d / 10)} cm` : d > 6000 ? 'far away' : `${(d / 1000).toFixed(1)} m`;

// ================================================================ the shot
const scenes = $$('[data-shot]'); let stage = null;
async function film() {
  const c = $('#stage'); if (!root.classList.contains('film')) return; const still = () => root.classList.remove('film', 'live'); const probe = document.createElement('canvas').getContext('webgl2'); if (!probe) return still(); probe.getExtension('WEBGL_lose_context')?.loseContext();
  const phone = Math.min(innerWidth, innerHeight) < 620;
  try { stage = new Stage(c, { low: phone }); await Promise.all([stage.load(), document.fonts.load('500 84px "Archivo Expanded"').catch(() => 0), document.fonts.load('400 38px Archivo').catch(() => 0), document.fonts.load('500 11px "JetBrains Mono"').catch(() => 0)]); stage.drawPage(); if (Q.has('t')) stage.intro = 0; } catch (e) { console.warn(e); stage = null; return still(); }
  const title = $('#hero-title'), hud = $('#hud'), g = hud.getContext('2d'); let W = 0, H = 0, D = 1; const smooth = { i: 0, first: true }; let t0 = now(), last = t0, slow = 0, frames = 0;
  if (!touch) { const h = $('#hint'); h.hidden = false; }

  // -- where the page is: a number between the scenes, 0 = first
  function place() { const vh = innerHeight; let v = 0; for (let k = 1; k < scenes.length; k++) v += clamp((vh * .92 - scenes[k].getBoundingClientRect().top) / (vh * .80)); return v; }

  // -- where the eyes look when nobody points
  const auto = { t: 0, k: 0 }, GL = [[-.35, .06, 900], [.32, .10, 1500], [.02, -.30, 380], [.10, -.24, 380], [-.08, -.27, 380], [-.38, .16, 2600], [.30, -.02, 1200]], GD = [[-60, 0, 350], [160, 0, 690], [150, 0, 1000], [90, 0, 560], [40, 0, 330]];
  const target = { look: 'near', by: -1e9 };
  function look(shot, t, dt) {
    const s = stage, user = P.seen && idle() < 2.6; auto.t -= dt;
    if (shot === 'iris' || shot === 'both' || shot === 'dark') {
      if (user) { const a = {}; s.iris(0, a); const cx = shot === 'iris' ? a.x / W * 2 - 1 : (s.now.at[0] * 2), cy = shot === 'iris' ? a.y / H * 2 - 1 : -(s.now.at[1] * 2), dx = P.x - cx, dy = P.y - cy, d = 330 * Math.exp(clamp((-P.y + .72) / 1.5) * 2.1); s.gaze.taz = Math.atan(dx * .62); s.gaze.tel = clamp(-Math.atan(dy * .42), -.42, .30); s.gaze.td = d; auto.t = .3; }
      else if (auto.t <= 0) { const q = GL[auto.k++ % GL.length]; s.gaze.taz = q[0] + (Math.random() - .5) * .05; s.gaze.tel = q[1]; s.gaze.td = q[2]; auto.t = q[2] < 500 ? .55 + Math.random() * .4 : 1.1 + Math.random() * 1.3; }
    } else if (shot === 'gaze') {
      if (user) { const f = s.floor(P.x, -P.y, {}); if (f.ok) { let a = Math.atan2(f.x, f.z), d = Math.hypot(f.x, f.z); a = clamp(a, -.62, .62); d = clamp(d, 220, 1150); if (f.z < 0) d = 220; s.aimAt3(Math.sin(a) * d, 0, Math.cos(a) * d); } auto.t = .4; }
      else if (auto.t <= 0) { s.aimAt3(...GD[auto.k++ % GD.length]); auto.t = 2.3; }
    } else if (shot === 'wear') {
      if (now() - target.by > 6) { if (user && !touch) target.look = P.y > .12 ? 'near' : 'far'; else if (auto.t <= 0) { target.look = target.look === 'near' ? 'far' : 'near'; auto.t = 3.4; } }
      s.gaze.td = target.look === 'near' ? 350 : 4000; s.gaze.taz = 0; s.gaze.tel = 0;
    }
  }
  $$('[data-look]').forEach(b => b.addEventListener('click', () => { target.look = b.dataset.look; target.by = now(); }));
  const nf = $('#wear-title'), looks = $$('[data-look]');

  // -- parts under the pointer
  const plist = $('#part-list'), PARTS = $$('#part-list button'), sec = $('#parts'); let tour = 0, stop = 0, grip = null; const setHot = n => { stage.active = n || null; PARTS.forEach(b => b.classList.toggle('is-on', b.dataset.part === n)); }, hold = s => { tour = now() + s; };
  plist.addEventListener('pointerover', e => { const b = e.target.closest('button'); if (b && e.pointerType === 'mouse') { setHot(b.dataset.part); hold(3); } }); plist.addEventListener('focusin', e => { const b = e.target.closest('button'); if (b && b.matches(':focus-visible')) { setHot(b.dataset.part); hold(8); } }); plist.addEventListener('click', e => { const b = e.target.closest('button'); if (b) { setHot(b.dataset.part); stop = PARTS.indexOf(b) + 1; hold(9); } });
  // drag to turn the parts, with some weight
  sec.addEventListener('pointerdown', e => { if (e.target.closest('button, a') || e.button) return; grip = { x: e.clientX, t: now() }; stage.orbit.held = true; stage.orbit.spin = 0; }); addEventListener('pointermove', e => { if (!grip || !stage) return; const dx = e.clientX - grip.x, t = now(); grip.x = e.clientX; stage.orbit.turn -= dx * .38; stage.orbit.spin = mix(stage.orbit.spin, -dx * .38 / Math.max(.008, t - grip.t), .35); grip.t = t; hold(7); }, { passive: true }); for (const n of ['pointerup', 'pointercancel']) addEventListener(n, () => { if (!grip) return; grip = null; if (stage) { stage.orbit.held = false; stage.orbit.spin = clamp(stage.orbit.spin, -260, 260); } });
  plist.addEventListener('pointerover', e => { const b = e.target.closest('button'); if (b) { setHot(b.dataset.part); tour = now() + 3; } }); plist.addEventListener('pointerleave', () => setHot(null)); plist.addEventListener('focusin', e => setHot(e.target.dataset.part)); plist.addEventListener('focusout', () => setHot(null)); plist.addEventListener('click', e => { const b = e.target.closest('button'); if (b) { setHot(b.dataset.part); tour = now() + 6; } });

  // -- marks drawn over the picture
  const text = (s, x, y, o = {}) => { g.font = `${o.w || 500} ${o.s || 11}px ${o.f || MONO}`; g.letterSpacing = o.ls || '1.3px'; g.textAlign = o.a || 'left'; g.fillStyle = o.c || INK; g.fillText(s, x, y); };
  const line = (...p) => { g.beginPath(); g.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]); g.stroke(); };
  const lock = [{}, {}], tmp = {}, read = { t: 0 };
  function ring(i, a, big, t, dt) {
    const e = stage.iris(i, tmp), L = lock[i]; if (L.x === undefined || Math.hypot(L.x - e.x, L.y - e.y) > H * .5) Object.assign(L, { x: e.x, y: e.y, f: 0 }); const k = 1 - Math.exp(-dt * 15), miss = Math.hypot(e.x - L.x, e.y - L.y) / e.r; L.x += (e.x - L.x) * k; L.y += (e.y - L.y) * k; const shut = e.open < .45; L.f += ((shut || miss > .3 ? 0 : 1) - L.f) * (1 - Math.exp(-dt * 9)); const f = L.f, sc = (big ? 1.13 : 1.32) + (1 - f) * .28, rot = (1 - f) * .7; if (a < .01) return L;
    g.save(); g.globalAlpha = a; g.strokeStyle = INK; g.lineWidth = 1; const pt = (th, m) => [L.x + (e.ux * Math.cos(th) + e.vx * Math.sin(th)) * m, L.y + (e.uy * Math.cos(th) + e.vy * Math.sin(th)) * m];
    for (let q = 0; q < 4; q++) { g.beginPath(); const c = q * Math.PI / 2 + Math.PI / 4 + rot, h = mix(.30, .56, f); for (let j = 0; j <= 18; j++) { const p = pt(c - h + 2 * h * j / 18, sc); j ? g.lineTo(...p) : g.moveTo(...p); } g.stroke(); }
    if (big) { g.globalAlpha = a * .55; for (let d = 0; d < 360; d += 5) { const th = d * RAD, m = sc + .035, n = m + (d % 45 ? d % 15 ? .018 : .04 : .075) * (.4 + .6 * f); line(...pt(th, m), ...pt(th, n)); } g.globalAlpha = a; }
    const s = big ? 9 : 5; g.strokeStyle = shut ? DIM : HOT; line(L.x - s, L.y, L.x - s * .35, L.y); line(L.x + s * .35, L.y, L.x + s, L.y); line(L.x, L.y - s, L.x, L.y - s * .35); line(L.x, L.y + s * .35, L.x, L.y + s); g.restore(); L.shut = shut; L.r = e.r * sc; return L;
  }
  const note = (x, y, tx, ty, s, a, o = {}) => { if (a < .01) return; g.save(); g.globalAlpha = a; g.strokeStyle = o.c || INK; g.lineWidth = 1; g.fillStyle = o.c || INK; g.fillRect(x - 1.5, y - 1.5, 3, 3); g.font = `500 11px ${MONO}`; g.letterSpacing = '1.3px'; const tw = g.measureText(s).width; let r = tx >= x ? 1 : -1; if (r > 0 && tx + 8 + tw > W - 14) { r = -1; tx = Math.min(tx - 20, W - 24); } if (r < 0 && tx - 8 - tw < 14) { r = 1; tx = Math.max(tx + 20, 24); } line(x, y, tx - r * 10, ty, tx, ty); text(s, tx + r * 8, ty + 4, { a: r > 0 ? 'left' : 'right', c: o.c }); if (o.sub) text(o.sub, tx + r * 8, ty + 20, { a: r > 0 ? 'left' : 'right', c: DIM }); g.restore(); };
  function marks(w, t, dt) {
    if (D !== Math.min(2, devicePixelRatio) || W !== innerWidth || H !== hud.clientHeight) { D = Math.min(2, devicePixelRatio); W = innerWidth; H = hud.clientHeight; hud.width = W * D; hud.height = H * D; } g.setTransform(D, 0, 0, D, 0, 0); g.clearRect(0, 0, W, H); const s = stage, q = {}, tall = s.tall, G = s.gaze, intro = clamp((t - .9) / .8);
    if (w.iris > 0) {
      const a = w.iris * intro, L = ring(0, a, true, t, dt); if (now() - read.t > .11) { read.t = now(); const az = G.az / RAD, el = G.el / RAD; read.a = `${Math.abs(az).toFixed(0).padStart(2)}\u00b0 ${az > 0 ? 'left' : 'right'}, ${Math.abs(el).toFixed(0).padStart(2)}\u00b0 ${el > 0 ? 'up' : 'down'}`; read.p = `${(G.pupil * 2).toFixed(1)} mm`; read.d = cmText(G.d); read.n = G.near ? 'on' : 'off'; }
      const by = tall ? H * .085 + 20 : Math.min(H * .15, 150); const room = tall ? a : a * clamp((title.getBoundingClientRect().top - by - 118) / 30); if (room > .01) { g.save(); g.globalAlpha = room; g.strokeStyle = INK; const bx = tall ? 24 : Math.max(40, W * .335 - 170), an = 225 * RAD, x1 = L.x + Math.cos(an) * L.r, y1 = L.y + Math.sin(an) * L.r; if (!tall) { line(x1, y1, bx + 262, by + 30, bx, by + 30); }
        const row = [['Gaze', read.a], ['Pupil', read.p], ['Looks at', read.d], ['Near lens', read.n]]; const yy = tall ? H * .47 : by + 50; if (tall) { [['Looks at', read.d], ['Near lens', read.n]].forEach(([k, v], i) => { text(k, 24 + i * (W / 2 - 12), yy); text(v, 24 + i * (W / 2 - 12), yy + 17, { c: k === 'Near lens' && G.near ? HOT : INK }); }); } else { text(L.shut ? 'Blink' : L.f > .8 ? 'Left eye' : 'Left eye, searching', bx, by + 20, { c: L.shut || L.f > .8 ? INK : HOT }); row.forEach(([k, v], i) => { text(k, bx, yy + i * 18, { c: DIM }); text(v, bx + 96, yy + i * 18, { c: k === 'Near lens' && G.near ? HOT : INK }); }); } g.restore(); }
    }
    if (w.both > 0) { const a = w.both; ring(0, a, false, t, dt); ring(1, a, false, t, dt); s.flexAt(0, 14.3, q); note(q.x, q.y, q.x + (tall ? 26 : 54), q.y - H * (tall ? .10 : .17), 'Depth sensor', a); s.partAt('camera_R', q); note(q.x, q.y, q.x + (tall ? 18 : -20), q.y + H * (tall ? .13 : .27), 'Eye camera', a, { sub: tall ? '' : 'behind the rim' }); s.partAt('cell_L', q, 12, -12, 0); note(q.x, q.y, q.x + (tall ? -16 : 40), q.y + H * (tall ? .165 : .22), G.near ? 'Near lens on' : 'Near lens off', a, { c: G.near ? HOT : INK }); }
    if (w.gaze > 0) { const a = w.gaze, v = s.aimAt, z = s.card.position, p = s.project(z.clone(), q); g.save(); g.globalAlpha = a; const nw = tall ? 130 : 205, sx = p.x + (tall ? 18 : 34) + nw > W - 14 ? p.x - (tall ? 24 : 44) - nw : p.x + (tall ? 18 : 34), sy = Math.max(118, p.y - (tall ? 60 : 84)); text(cmText(G.d), sx, sy, { s: tall ? 34 : 56, w: 400, f: '"Archivo Expanded", Archivo, sans-serif', ls: '-2px' }); text(G.near ? 'Near lens on' : 'Near lens off', sx + 2, sy + 22, { c: G.near ? HOT : DIM }); const at = (r, d) => s.project(z.clone().set(r * Math.sin(d * RAD), -46, r * Math.cos(d * RAD)), q); for (const [r, l] of [[600, '60 cm'], [800, '80 cm']]) { const b = at(r, tall ? 14 : 36); text(l, b.x + 8, b.y + (r === 600 ? 14 : -6)); } const m = at(700, tall ? -12 : -8); text('No change', m.x - 30, m.y + 4, { c: DIM }); g.restore(); }
    if (w.apart > 0) {
      const a = w.apart * ((s.since = s.active === s.sinceOf ? (s.since || 0) + dt : (s.sinceOf = s.active, 0)) > .9 || dt === 0 ? 1 : clamp((s.since - .45) / .45)), k = tall ? .55 : 1, A = (n, ox, oy, l, sub, d = [0, 0, 0]) => { s.partAt(n, q, ...d); note(q.x, q.y, q.x + ox * k, q.y + oy * k, l, a, { sub: tall ? '' : sub }); }, B = (x, y, ox, oy, l, sub) => { s.flexAt(x, y, q); note(q.x, q.y, q.x + ox * k, q.y + oy * k, l, a, { sub: tall ? '' : sub }); };
      if (s.active === 'front') { A('front', -56, 118, 'Front', '140 x 45 x 6.5 mm', [-20, -21, 0]); A('port_window', 40, -150, 'Window of the depth sensor', '', [0, 2, 0]); }
      if (s.active === 'lens') A('lens_L', -30, -150, 'Prescription lens', 'cut by an optician', [-8, 14, 0]);
      if (s.active === 'cell') A('cell_L', -30, -150, 'Switching lens', '+1.00 while it has power', [-10, 13, 0]);
      if (s.active === 'flex') { B(0, 14, 34, -128, 'Depth sensor'); B(-88, 8, -20, 118, 'Main board plug', '50 pins'); B(-12, -4, 26, 120, 'Infrared light'); B(62, 1, 24, 96, 'Camera plug'); }
      if (s.active === 'camera') { A('camera_R', -70, -130, 'Eye camera', '320 x 240, infrared', [0, 0, 0]); A('camera_pod_R', 60, 120, 'Cover', 'printed'); }
      if (s.active === 'temple') { A('core_board', -40, -130, 'Main board', '29 x 10.4 mm, 6 layers'); A('cell_pack_R', 46, -118, 'Battery', 'one in each temple'); A('temple_lid_R', -40, 110, 'Lid'); }
    }
    if (w.flex > 0) { const a = w.flex * clamp(s.now.flat * 3 - 2), F = (x, y, ox, oy, l, sub) => { s.flexAt(x, y, q); note(q.x, q.y, q.x + ox, q.y + oy, l, a, { sub }); }; if (tall) { F(-88, 8, 12, -62, 'Main board'); F(0, 15, 14, -50, 'Depth sensor'); F(62, 1, -12, 58, 'Eye camera'); F(-12, -4, -10, 58, 'Lights'); } else { F(-86, 8, 22, -150, 'Plug for the main board', '50 pins'); F(-67, 14, 34, -78, 'Hinge'); F(-35, 16, 26, 60, 'To the lens'); F(0, 15, 30, -92, 'Depth sensor'); F(-12, -5, -26, 44, 'Infrared light'); F(62, 1, -26, 76, 'Eye camera'); F(98, 6, -26, -96, 'Left battery'); } }
  }
  // -- as fine as the graphics card can draw it 60 times a second, and never stuck low after one hiccup
  const gaps = []; let quick = 1, bad = 0, cap = 9, capAt = 0;
  function pace(raw) {
    if (Q.has('film') || raw > 1) return; gaps.push(raw * 1000); if (gaps.length < (raw > .2 ? 6 : 40)) return; const g1 = gaps.sort((a, b) => a - b), mid = g1[g1.length >> 1]; gaps.length = 0; if (++frames < 2) return; quick = Math.min(quick === 1 ? 1e3 : quick, Math.max(6, mid)); const K = stage.clock, gpu = K.n > 10 ? K.ms : 0, top = stage.top; let d = stage.dpr;
    if (now() - capAt > 25) cap = 9; const late = mid > 21 && mid > quick * 1.5; bad = late ? bad + 1 : 0;
    if (gpu > 13.5) d *= Math.max(.72, Math.sqrt(11 / gpu)); else if (!gpu && bad > 1) { cap = d * .95; capAt = now(); d *= .84; bad = 0; } else if (gpu && bad > 3) { d *= .9; bad = 0; } else if (gpu ? gpu < 7.5 : !late && quick < 18) d *= 1.12;
    d = clamp(d, .75, Math.min(top, cap)); if (Math.abs(d / stage.dpr - 1) > .04) { stage.dpr = d; K.n = 0; } root.dataset.scale = `${stage.dpr.toFixed(2)} ${gpu.toFixed(1)} ms`;
    slow = mid > 200 ? slow + 2 : mid > 75 && d <= .76 ? slow + 1 : 0; if (slow > 3) { g.clearRect(0, 0, W, H); stage.r.dispose(); stage = null; still(); }
  }
  // -- one frame
  const shots = scenes.map(s => s.dataset.shot); let lastShot = '', booted = false;
  function frame() {
    if (!stage) return; requestAnimationFrame(frame); if (document.hidden) { last = now(); return; } const n = now(), raw = n - last, dt = Math.min(.05, raw); last = n; const t = Q.has('t') ? 3 : n - t0; const goal = place(); smooth.i = smooth.first || Q.has('t') ? goal : smooth.i + (goal - smooth.i) * (1 - Math.exp(-dt * 7.5)); smooth.first = false;
    const end = scenes[scenes.length - 1].getBoundingClientRect().bottom; if (end < 0) { if (root.dataset.off !== '1') { g.clearRect(0, 0, W, H); root.dataset.off = '1'; } return; } root.dataset.off = '';
    const i = Math.min(shots.length - 1, Math.floor(smooth.i + 1e-4)), f = clamp(smooth.i - i), a = shots[i], b = shots[Math.min(i + 1, shots.length - 1)]; const here = f > .5 ? b : a; if (here !== lastShot) { lastShot = here; auto.t = 0; if (here === 'wear') target.look = 'near'; if (here !== 'apart') setHot(null); else { stop = 0; hold(1.6); } }
    const dark = a === 'dark' && f < .01; if (dark && stage.wasDark) { g.clearRect(0, 0, W, H); return; } stage.wasDark = dark;
    stage.px = mix(stage.px || 0, P.seen && !touch ? P.x : 0, 1 - Math.exp(-dt * 3)); stage.py = mix(stage.py || 0, P.seen && !touch ? P.y : 0, 1 - Math.exp(-dt * 3)); stage.size(); stage.shot(a, b, f); look(here, t, dt);
    if (here === 'apart') { if (f > .12 && b !== 'apart') { if (stage.active) setHot(null); } else if (now() > tour && !Q.has('t') && !grip && !plist.matches(':hover')) { setHot(PARTS[stop++ % PARTS.length].dataset.part); hold(4.6); } } stage.turn(dt);
    stage.step(dt, t); const w = {}; for (const k of new Set(shots)) w[k] = 0; const e = stage.mixT; w[a] = clamp(1 - e * 3.2); if (b !== a) w[b] = Math.max(w[b], clamp((e - .72) / .28)); if (H !== hud.clientHeight) marks(w, t, 0); marks(w, t, dt);
    if (here === 'wear') { const on = stage.gaze.near; nf.classList.toggle('at-near', on); nf.classList.toggle('at-far', !on); looks.forEach(x => x.setAttribute('aria-pressed', String((x.dataset.look === 'near') === (target.look === 'near')))); }
    if (idle() < 1 && t > 3) $('#hint').classList.add('is-done');
    if (!booted) { booted = true; t0 = now(); root.classList.add('live'); }
    // keep it smooth: draw fewer points when frames take long, more when there is room; give up on machines that cannot do it
    pace(raw);
  }
  frame();
}
film();

// ================================================================ the tracker, live
(function tracker() {
  const box = $('#bench'); if (!('Worker' in window) || !('WebAssembly' in window)) { box.classList.add('is-off'); return; } let w; try { w = new Worker(new URL('./live/worker.js', import.meta.url)); } catch { box.classList.add('is-off'); return; }
  const cam = [$('#cam-l'), $('#cam-r')].map(c => ({ c, x: c.getContext('2d'), d: new ImageData(320, 240) })), over = [$('#over-l'), $('#over-r')].map(c => ({ c, x: c.getContext('2d') })), cap = [$('#cap-l'), $('#cap-r')], vd = $('#v-dist'), vu = $('#v-unit'), vs = $('#v-state'), lamp = $('#v-lamp'), dial = $('#d-in'), dout = $('#d-out'), chart = $('#chart'), cx = chart.getContext('2d');
  let ready = false, seen = false, begun = false, visible = false, hist = [], user = -1e9, k = 0, timer = 0, state = null, target = { dist: 4, az: 0, el: -4 }; const V = v => 1 / (.25 + v / 1000 * 3.5), VI = d => Math.round((1 / d - .25) / 3.5 * 1000);    // the dial runs in dioptres: 4 m to 27 cm
  const send = (o = {}) => { Object.assign(target, o); w.postMessage(target); dout.textContent = target.dist < 1 ? `${Math.round(target.dist * 100)} cm` : `${target.dist.toFixed(1)} m`; };
  const LOOK = [[.35, -6, -20, 2.1], [.33, 5, -22, 1.6], [2.2, 14, -2, 1.9], [.68, 0, -10, 2.4], [4, -16, 3, 2.0], [.42, 0, -18, 2.0], [1.2, 9, -5, 1.8]];
  function play() { clearTimeout(timer); if (!visible) return; if (motion && now() - user > 7 && ready && begun) { const q = LOOK[k++ % LOOK.length]; send({ dist: q[0], az: q[1], el: q[2] }); dial.value = VI(q[0]); timer = setTimeout(play, q[3] * 1000); } else timer = setTimeout(play, 500); }
  dial.addEventListener('input', () => { user = now(); const d = V(+dial.value); send({ dist: d, el: mix(-3, -20, clamp((1 / d) / 3.2)) }); });
  for (const c of over) c.c.parentElement.addEventListener('pointermove', e => { const b = c.c.getBoundingClientRect(); user = now(); send({ az: (.5 - (e.clientX - b.left) / b.width) * -34, el: (.45 - (e.clientY - b.top) / b.height) * 38 }); });
  $('#recal').addEventListener('click', () => { hist = []; state = null; vs.textContent = 'Calibrating'; w.postMessage({ calibrate: true }); });
  const put = (i, a) => { const d = new Uint32Array(cam[i].d.data.buffer); for (let j = 0; j < a.length; j++) { const v = a[j]; d[j] = 0xff000000 | v << 16 | v << 8 | v; } cam[i].x.putImageData(cam[i].d, 0, 0); };
  function draw(i, q, note) {
    const o = over[i], r = o.c.getBoundingClientRect(), D = Math.min(2, devicePixelRatio), W = Math.round(r.width * D), H = Math.round(r.height * D); if (o.c.width !== W || o.c.height !== H) { o.c.width = W; o.c.height = H; } const x = o.x, s = W / 320; x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, W, H); x.lineWidth = Math.max(1, D);
    if (q && q[0]) { const [, px, py, conf, A, B, an] = q; x.strokeStyle = HOT; x.beginPath(); x.ellipse(px * s, py * s, A * s, B * s, an, 0, 7); x.stroke(); x.beginPath(); x.moveTo(px * s, 0); x.lineTo(px * s, (py - A - 7) * s); x.moveTo(px * s, (py + A + 7) * s); x.lineTo(px * s, H); x.moveTo(0, py * s); x.lineTo((px - A - 7) * s, py * s); x.moveTo((px + A + 7) * s, py * s); x.lineTo(W, py * s); x.globalAlpha = .38; x.stroke(); x.globalAlpha = 1; x.beginPath(); x.moveTo((px - 3) * s, py * s); x.lineTo((px + 3) * s, py * s); x.moveTo(px * s, (py - 3) * s); x.lineTo(px * s, (py + 3) * s); x.stroke(); x.strokeStyle = INK; for (const [gx, gy] of [[q[8], q[9]], [q[10], q[11]]].slice(0, q[7])) { const m = 4.5 * s; x.strokeRect(gx * s - m, gy * s - m, 2 * m, 2 * m); } cap[i].textContent = `Pupil ${px.toFixed(1)}, ${py.toFixed(1)}`; }
    else cap[i].textContent = note || 'Blink'; if (note) { x.fillStyle = INK; x.font = `500 ${11 * D}px ${MONO}`; x.fillText(note, 12 * D, 22 * D); }
  }
  function plot() {
    const r = chart.getBoundingClientRect(), D = Math.min(2, devicePixelRatio), W = r.width, H = r.height; if (chart.width !== Math.round(W * D) || chart.height !== Math.round(H * D)) { chart.width = Math.round(W * D); chart.height = Math.round(H * D); } const x = cx; x.setTransform(D, 0, 0, D, 0, 0); x.clearRect(0, 0, W, H); const L = 58, B = 26, Y = v => 10 + (H - B - 20) * clamp(v / 3.4), T = 10000, end = hist.length ? hist[hist.length - 1].t : T, X = t => L + (W - L) * (1 - (end - t) / T);
    x.font = `500 11px ${MONO}`; x.letterSpacing = '.6px'; x.fillStyle = 'rgba(242,241,236,.055)'; x.fillRect(L, Y(1.25), W - L, Y(1 / .6) - Y(1.25)); x.strokeStyle = '#2a2a27'; x.lineWidth = 1; for (const [d, l] of [[1e9, 'Far'], [.8, '80 cm'], [.6, '60 cm'], [.33, '33 cm']]) { const y = Math.round(Y(1 / d)) + .5; x.beginPath(); x.moveTo(L, y); x.lineTo(W, y); x.stroke(); x.fillStyle = '#8e8d86'; x.fillText(l, 0, y + 4); }
    if (!hist.length) return; x.fillStyle = INK; let on = -1; const bar = (a, b) => x.fillRect(Math.max(L, a), H - 14, Math.max(0, b - Math.max(L, a)), 8); for (const h of hist) { if (h.near && on < 0) on = X(h.t); if (!h.near && on >= 0) { bar(on, X(h.t)); on = -1; } } if (on >= 0) bar(on, W); x.fillStyle = '#8e8d86'; x.fillText('Lens', 0, H - 6); x.strokeStyle = '#2a2a27'; x.strokeRect(L + .5, H - 14.5, W - L - 1, 8);
    const path = (f, c, w) => { x.beginPath(); let up = true; for (const h of hist) { const v = f(h); if (v === null) { up = true; continue; } const px = X(h.t); if (px < L) continue; up ? x.moveTo(px, Y(v)) : x.lineTo(px, Y(v)); up = false; } x.strokeStyle = c; x.lineWidth = w; x.lineJoin = 'round'; x.stroke(); }; path(h => 1 / h.d, '#6f6e67', 1); path(h => h.v, HOT, 2); const z = hist[hist.length - 1]; if (z.v !== null) { x.fillStyle = HOT; x.beginPath(); x.arc(W - 4, Y(z.v), 4, 0, 7); x.fill(); }
  }
  let shown = 0;
  w.onerror = () => box.classList.add('is-off');
  w.onmessage = e => {
    const m = e.data; if (m.error) { box.classList.add('is-off'); return; } if (m.ready) { ready = true; go(); return; }
    if (m.look) { if (m.a) { put(0, m.a); put(1, m.b); draw(0, null, `Look ${m.look} of 5`); draw(1, null, `Look ${m.look} of 5`); vs.textContent = `Calibrating, look ${m.look} of 5`; } if ('solved' in m) { begun = true; vs.textContent = m.solved ? 'Calibrated' : 'Not calibrated'; play(); } return; }
    put(0, m.a); put(1, m.b); draw(0, m.eyes[0]); draw(1, m.eyes[1]); const q = m.eyes[1], ok = q[13] > 1.5 || q[13] === 3, v = q[16], near = q[19] > .5; hist.push({ t: m.t, d: m.d, v: isFinite(v) ? clamp(v, 0, 5) : null, near }); while (hist.length && hist[0].t < m.t - 10400) hist.shift(); plot();
    if (now() - shown > .1) { shown = now(); const d = v > .12 ? 1 / v : 99; if (d < 1) { vd.textContent = Math.round(d * 100); vu.textContent = 'cm'; } else if (d < 5) { vd.textContent = d.toFixed(1); vu.textContent = 'm'; } else { vd.textContent = 'Far'; vu.textContent = ''; } } if (state !== near) { state = near; vs.textContent = near ? 'Near lens on' : 'Near lens off'; } lamp.classList.toggle('is-on', near);
  };
  function go() { if (!ready) return; w.postMessage({ on: visible && !document.hidden }); if (visible && !begun && !seen) { seen = true; w.postMessage({ calibrate: true }); } if (visible) play(); }
  let asked = false; const vo = new IntersectionObserver(l => { visible = l[0].isIntersecting; if (visible && !asked) { asked = true; plot(); w.postMessage({ base: new URL('./', import.meta.url).href }); } go(); }, { rootMargin: '60px' }); vo.observe(box); document.addEventListener('visibilitychange', go); addEventListener('resize', plot);
})();
