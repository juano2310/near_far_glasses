// Near Far, drawn as lines: every part is a ground-coloured solid with hairline edges, so it reads as an engineering drawing you can turn.
{
const $ = id => document.getElementById(id), box = $('view'), cv = $('gl');
const ink = 0xf2f1ec, muted = 0x8e8d86, dim = 0x4a4a45, ground = 0x0a0a09, alert = 0xff6a3d;
const style = { body: [ink, 0x0d0d0c], soft: [muted, 0x0b0b0a], lens: [ink, null], gloss: [muted, 0x0a0a09], metal: [muted, 0x10100f], board: [ink, 0x141413], led: [ink, 0xf2f1ec], camera: [ink, 0x141413], filter: [muted, 0x0a0a09], cell: [muted, 0x10100f], orange: [alert, 0x0a0a09] };
const b64 = s => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; };
let R, scene, cam, root, parts = [], yaw = -0.62, pitch = 0.24, zoom = 1, k = 0, d = 0, queued = false;

function ask() { if (!queued) { queued = true; requestAnimationFrame(draw); } }
function draw() {
  queued = false; if (!R) return;
  const w = box.clientWidth, h = cv.clientHeight;
  if (cv.width !== Math.round(w * R.getPixelRatio()) || cv.height !== Math.round(h * R.getPixelRatio())) R.setSize(w, h, false);
  root.rotation.set(0, 0, 0); root.rotateX(pitch); root.rotateY(yaw);
  for (const p of parts) {
    const e = p.d.explode, t = p.d.travel, s = t ? t.min + (t.max - t.min) * d : 0;
    p.o.position.set(e[0] * k + (t ? t.axis[0] * s : 0), e[1] * k + (t ? t.axis[1] * s : 0), e[2] * k + (t ? t.axis[2] * s : 0));
  }
  // keep the drawing in the middle of the frame, also when it is taken apart
  root.position.set(0, 0, 0); root.updateMatrixWorld(true); let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (const p of parts) for (const c of p.c) { const v = c.clone().applyMatrix4(p.o.matrixWorld); x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); }
  if (parts.length) root.position.set(-(x0 + x1) / 2, -(y0 + y1) / 2, 0);
  const aspect = w / h, half = Math.max((x1 - x0) / 2 / aspect * 1.1, (y1 - y0) / 2 * 1.16, 52 + 30 * k) / zoom;
  cam.left = -half * aspect; cam.right = half * aspect; cam.top = half; cam.bottom = -half; cam.updateProjectionMatrix();
  R.render(scene, cam);
}
function setView(n) {
  [yaw, pitch] = { three: [-0.62, 0.24], front: [0, 0], side: [-Math.PI / 2, 0], eye: [Math.PI - 0.35, 0.12] }[n];
  document.querySelectorAll('.views button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === n)); ask();
}
function free() { document.querySelectorAll('.views button').forEach(b => b.setAttribute('aria-pressed', false)); }

async function start() {
  const data = await (await fetch('data/parts.json')).json(), T = window.THREE;
  R = new T.WebGLRenderer({ canvas: cv, antialias: true }); R.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); R.setClearColor(ground);
  scene = new T.Scene(); root = new T.Group(); scene.add(root); const inner = new T.Group(); inner.position.z = 42; root.add(inner);
  cam = new T.OrthographicCamera(-1, 1, 1, -1, -600, 600); cam.position.z = 1;
  for (const p of data.parts) {
    const v = new Int16Array(b64(p.v)), idx = new Uint16Array(b64(p.i)), f = new Float32Array(v.length);
    for (let i = 0; i < v.length; i++) f[i] = v[i] * data.scale;
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(f, 3)); g.setIndex(new T.BufferAttribute(idx, 1));
    const [lc, fc] = style[p.group] || [muted, ground], o = new T.Group();
    if (fc !== null) o.add(new T.Mesh(g, new T.MeshBasicMaterial({ color: fc, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 2 })));
    o.add(new T.LineSegments(new T.EdgesGeometry(g, p.group === 'metal' ? 40 : 28), new T.LineBasicMaterial({ color: lc })));
    g.computeBoundingBox(); const m = g.boundingBox.min, n = g.boundingBox.max, c = [0, 1, 2, 3, 4, 5, 6, 7].map(q => new T.Vector3(q & 1 ? n.x : m.x, q & 2 ? n.y : m.y, q & 4 ? n.z : m.z));
    inner.add(o); parts.push({ d: p, o, c });
  }
  $('wait').remove(); ask();
}
let last = null;
cv.addEventListener('pointerdown', e => { last = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove', e => { if (!last) return; yaw += (e.clientX - last[0]) * 0.008; pitch = Math.max(-1.4, Math.min(1.4, pitch + (e.clientY - last[1]) * 0.008)); last = [e.clientX, e.clientY]; free(); ask(); });
for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, () => last = null);
cv.addEventListener('keydown', e => { const m = { ArrowLeft: [-.1, 0], ArrowRight: [.1, 0], ArrowUp: [0, -.1], ArrowDown: [0, .1] }[e.key]; if (m) { yaw += m[0]; pitch += m[1]; e.preventDefault(); free(); ask(); } });
$('apart').addEventListener('input', e => { k = e.target.value / 100; $('apartv').textContent = Math.round(k * 100) + ' %'; ask(); });
$('focus').addEventListener('input', e => { d = e.target.value / 100; const D = -0.25 + 3 * d; $('focusv').textContent = D < 0.2 ? 'far' : (D < 1 ? (1 / D).toFixed(1) + ' m' : Math.round(100 / D) + ' cm'); ask(); });
document.querySelectorAll('.views button').forEach(b => b.addEventListener('click', () => setView(b.dataset.v)));
const ro = new ResizeObserver(ask); ro.observe(box);
start().catch(e => { $('wait').textContent = 'The 3D drawing needs WebGL. The drawings below show the same parts.'; });
}
