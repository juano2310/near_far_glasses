// Runs the glasses' own tracking code (live.wasm, see live.cpp) away from the page, so scrolling stays smooth.
// In:  { base } once, then { on }, { dist, az, el } or { calibrate: true }.   Out: { ready } | { error } | { look, solved } | one state per pair of pictures.
let x, on = false, busy = false, set = false, want = { d: 4, az: 0, el: -4 }, now = { v: .25, az: 0, el: -4 }, blink = 0, next = 90, n = 0, timer = 0;
const W = 320, H = 240, wasi = new Proxy({}, { get: () => () => 0 }), read = () => new Float32Array(x.memory.buffer, x.nf_out(), 21).slice(), image = r => new Uint8Array(x.memory.buffer, x.nf_image(r), W * H).slice();
const pause = ms => new Promise(ok => setTimeout(ok, ms));
async function calibrate() {
  busy = true; x.nf_init(); let good = 0; for (let i = 0; i < 5; i++) { good += x.nf_look(i, 6); const a = image(0), b = image(1); postMessage({ look: i + 1, a, b }, [a.buffer, b.buffer]); await pause(60); }
  postMessage({ look: 5, solved: !!x.nf_solve(), good }); busy = false; set = true; tick();
}
function tick() {
  clearTimeout(timer); if (!on || busy || !set) return; const t0 = performance.now(), dt = 16.7, k = 1 - Math.exp(-2 * dt / 38), kv = 1 - Math.exp(-2 * dt / 130);
  now.az += (want.az - now.az) * k; now.el += (want.el - now.el) * k; now.v += (1 / want.d - now.v) * kv; if (--next < 0) { next = 75 + Math.random() * 110; blink = 1; }
  let close = 0; if (blink) { const p = (blink++ - 1) / 6; close = p < 1 ? Math.sin(Math.PI * p) : 0; if (p >= 1) blink = 0; }
  const d = 1 / Math.max(now.v, .02), pr = 2.35 - .55 * Math.min(1, now.v / 3); const eyes = []; for (const r of [0, 1]) { x.nf_frame(r, d, now.az, now.el, close, pr, dt); eyes.push(read()); }
  const a = image(0), b = image(1); postMessage({ eyes, a, b, d, t: (n++) * 2 * dt, ms: (performance.now() - t0) / 2 }, [a.buffer, b.buffer]); timer = setTimeout(tick, Math.max(2, 2 * dt - (performance.now() - t0)));
}
onmessage = async e => {
  const m = e.data; if (m.base) { try { const { instance } = await WebAssembly.instantiate(await (await fetch(m.base + 'live/live.wasm')).arrayBuffer(), { wasi_snapshot_preview1: wasi }); x = instance.exports; x._initialize?.(); postMessage({ ready: true }); } catch (err) { postMessage({ error: String(err) }); } return; }
  if ('dist' in m) want = { d: m.dist, az: m.az, el: m.el }; if (m.calibrate && x && !busy) { on = true; calibrate(); return; } if ('on' in m) { on = m.on; tick(); }
};
