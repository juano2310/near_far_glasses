// Near Far, drawn as lines from the CAD: every part is a ground-coloured solid with hairline edges. The distance slider runs the same rule as
// the firmware (nf_switch.h): closer than 60 cm the near lens is on, beyond 80 cm it is off, in between it stays as it is.
{
const $ = id => document.getElementById(id), box = $('view'), cv = $('gl');
const ink = 0xf2f1ec, muted = 0x8e8d86, dim = 0x55544e, ground = 0x0a0a09;
const style = { body: [ink, 0x0d0d0c], soft: [muted, 0x0b0b0a], lens: [muted, null], cell: [dim, null], gloss: [muted, 0x0a0a09], metal: [ink, 0x141413], board: [ink, 0x141413], camera: [ink, 0x1c1c1a], flex: [ink, 0x191917] };
const buf = s => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; };
const VIEW = { three: [-0.62, 0.2], front: [0, 0], side: [-Math.PI / 2, 0], eye: [Math.PI - 0.42, 0.16] };
let R, scene, cam, root, rings, parts = [], [yaw, pitch] = VIEW.three, k = 0, near = true, queued = false;

const ask = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
function draw() {
  queued = false; if (!R) return;
  const w = box.clientWidth, h = cv.clientHeight, pr = R.getPixelRatio();
  if (cv.width !== Math.round(w * pr) || cv.height !== Math.round(h * pr)) R.setSize(w, h, false);
  root.rotation.set(0, 0, 0); root.rotateX(pitch); root.rotateY(yaw);
  for (const p of parts) p.o.position.set(p.e[0] * k, p.e[1] * k, p.e[2] * k);
  rings.visible = near;
  root.position.set(0, 0, 0); root.updateMatrixWorld(true); let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (const p of parts) for (const c of p.c) { const v = c.clone().applyMatrix4(p.o.matrixWorld); x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); }
  root.position.set(-(x0 + x1) / 2, -(y0 + y1) / 2, 0);
  const a = w / h, half = Math.max((x1 - x0) / 2 / a * 1.12, (y1 - y0) / 2 * 1.2, 48);
  cam.left = -half * a; cam.right = half * a; cam.top = half; cam.bottom = -half; cam.updateProjectionMatrix();
  R.render(scene, cam);
}
const mark = n => document.querySelectorAll('.views button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === n));
function look() {
  const cm = 25 * Math.pow(600 / 25, $('dist').value / 100), was = near;
  if (cm < 60) near = true; else if (cm > 80) near = false;
  $('distv').textContent = cm < 100 ? Math.round(cm) + ' cm' : (cm / 100).toFixed(1) + ' m';
  $('state').textContent = near ? 'Near lens on, +1.00' : 'Near lens off'; $('state').classList.toggle('on', near);
  $('why').textContent = cm < 60 ? 'Closer than 60 cm: on' : cm > 80 ? 'Beyond 80 cm: off' : 'Between 60 and 80 cm: stays as it was';
  if (was !== near) ask();
}
async function start() {
  const J = await (await fetch('data/parts_revb.json')).json(), T = window.THREE;
  R = new T.WebGLRenderer({ canvas: cv, antialias: true }); R.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); R.setClearColor(ground);
  scene = new T.Scene(); root = new T.Group(); scene.add(root);
  const lean = new T.Group(); lean.position.z = 42; lean.rotation.x = J.lean * Math.PI / 180; root.add(lean);
  cam = new T.OrthographicCamera(-1, 1, 1, -1, -900, 900); cam.position.z = 1;
  const cells = [];
  for (const p of J.parts) {
    const v = new Int16Array(buf(p.v)), f = new Float32Array(v.length); for (let i = 0; i < v.length; i++) f[i] = v[i] * J.scale;
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(f, 3)); g.setIndex(new T.BufferAttribute(new Uint16Array(buf(p.i)), 1));
    const [lc, fc] = style[p.group] || [muted, ground], o = new T.Group();
    if (fc !== null) o.add(new T.Mesh(g, new T.MeshBasicMaterial({ color: fc, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 2 })));
    let e; if (p.e) { e = new T.BufferGeometry(); e.setAttribute('position', g.getAttribute('position')); e.setIndex(new T.BufferAttribute(new Uint16Array(buf(p.e)), 1)); } else e = new T.EdgesGeometry(g, p.group === 'metal' ? 40 : 28);
    o.add(new T.LineSegments(e, new T.LineBasicMaterial({ color: lc })));
    g.computeBoundingBox(); const m = g.boundingBox.min, n = g.boundingBox.max, c = [0, 1, 2, 3, 4, 5, 6, 7].map(q => new T.Vector3(q & 1 ? n.x : m.x, q & 2 ? n.y : m.y, q & 4 ? n.z : m.z));
    lean.add(o); parts.push({ o, c, e: p.explode }); if (p.group === 'cell') cells.push([o, p.name.endsWith('L') ? 1 : -1]);
  }
  // the switched lens, drawn as rings round the optical centre. The real ones are far finer.
  rings = { set visible(v) { for (const [o] of cells) o.userData.r.visible = v; } };
  for (const [o, s] of cells) {
    const q = []; for (let i = 1; i <= 7; i++) { const r = 15 * Math.sqrt(i / 7); for (let a = 0; a < 72; a++) for (const t of [a, a + 1]) q.push(s * 29.5 + r * Math.cos(t * Math.PI / 36), -4 + r * Math.sin(t * Math.PI / 36), 14.1); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(q, 3)); o.userData.r = new T.LineSegments(g, new T.LineBasicMaterial({ color: ink })); o.add(o.userData.r);
  }
  $('wait').remove(); ask();
}
let last = null;
cv.addEventListener('pointerdown', e => { last = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove', e => { if (!last) return; yaw += (e.clientX - last[0]) * 0.008; pitch = Math.max(-1.4, Math.min(1.4, pitch + (e.clientY - last[1]) * 0.008)); last = [e.clientX, e.clientY]; mark(''); ask(); });
for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, () => last = null);
cv.addEventListener('keydown', e => { const m = { ArrowLeft: [-.1, 0], ArrowRight: [.1, 0], ArrowUp: [0, -.1], ArrowDown: [0, .1] }[e.key]; if (m) { yaw += m[0]; pitch += m[1]; e.preventDefault(); mark(''); ask(); } });
$('apart').addEventListener('input', e => { k = e.target.value / 100; $('apartv').textContent = Math.round(k * 100) + ' %'; ask(); });
$('dist').addEventListener('input', look); look();
document.querySelectorAll('.views button').forEach(b => b.addEventListener('click', () => { [yaw, pitch] = VIEW[b.dataset.v]; mark(b.dataset.v); ask(); }));
new ResizeObserver(ask).observe(box);
start().catch(() => { $('wait').textContent = 'The 3D drawing needs WebGL. The pictures below show the same parts.'; });
}
