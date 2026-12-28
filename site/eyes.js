// Two eyes in real time. The cornea refracts the view onto a flat iris, the lids slide over the ball, the lashes ride on the lids.
// Millimetres, in the frame of the CAD: x = the wearer's left, y = up, z = forward, origin midway between the corneas.
import * as T from './vendor/three.js';

export const PD = 59, DEPTH = 13.5;                                    // pupil distance; centre of the ball behind the cornea
const N = (a, b, t) => a + (b - a) * t, S = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };

// The room: soft boxes as a function of direction. The cornea mirrors it, skin and lashes are lit by it, and the same boxes light the frame.
export const STUDIO = /* glsl */`
float box(vec3 d, vec3 c, vec3 u, vec3 v, vec2 h, float s) { float k = dot(d, c); if (k <= 0.) return 0.; vec3 p = d / k - c; vec2 q = abs(vec2(dot(p, u), dot(p, v))) - h; return (1. - smoothstep(-s, s, q.x)) * (1. - smoothstep(-s, s, q.y)); }
vec3 studio(vec3 d, float s) {
  vec3 c = vec3(0.);
  float w = box(d, normalize(vec3(-.52, .50, .70)), normalize(vec3(.8, 0., .6)), normalize(vec3(-.30, .86, -.42)), vec2(.30, .40), s);
  vec3 a = d / max(.001, dot(d, normalize(vec3(-.52, .50, .70)))); float bar = 1. - .85 * (1. - smoothstep(0., .012 + s, abs(dot(a, normalize(vec3(.8, 0., .6))))));
  c += w * mix(1., bar, .0) * vec3(1.02, 1., .97) * 5.;
  c += box(d, normalize(vec3(.93, .10, .34)), normalize(vec3(-.34, 0., .93)), vec3(0., 1., 0.), vec2(.10, .62), s) * vec3(.80, .92, 1.10) * 2.4;
  c += box(d, normalize(vec3(-.1, -.86, .5)), vec3(1., 0., 0.), normalize(vec3(0., .5, .86)), vec2(.55, .12), s) * vec3(1.1, .92, .8) * .28;
  c += vec3(.020, .021, .023) * (1. + .8 * d.y);
  return c;
}`;
const NOISE = /* glsl */`
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h21(i), h21(i + vec2(1., 0.)), f.x), mix(h21(i + vec2(0., 1.)), h21(i + vec2(1., 1.)), f.x), f.y); }
float fbm(vec2 p) { float a = .5, s = 0.; for (int i = 0; i < 5; i++) { s += a * n2(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p + 7.1; a *= .5; } return s; }`;

// ---- lids. u runs round the opening (0 = temporal corner, pi/2 = top, pi = nasal corner), rows run from the wet edge outwards
const upEl = c => { c += .16 * (1 - c * c); return .405 * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(c), 2.1)), .80); }, loEl = c => { c -= .14 * (1 - c * c); return -.420 * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(c), 2.4)), .92); };
const CORNER = 1.13;                                                   // azimuth of the corners
export function margin(u, open) {                                      // azimuth, elevation of the lid edge
  const c = Math.cos(u), az = c * CORNER, tilt = .06 * c, lo = loEl(c), up = upEl(c);
  return [az, tilt + (Math.sin(u) >= 0 ? N(lo + .015, up, open) : N(lo - .045 * Math.sin(-u), lo, open))];
}
const ball = (az, el, r) => [r * Math.sin(az) * Math.cos(el), r * Math.sin(el), r * Math.cos(az) * Math.cos(el)];
function lidPoint(u, row, open) {                                      // position relative to the centre of the ball; temporal = +x
  const [az, el] = margin(u, open), s = Math.sin(u), c = Math.cos(u), top = s >= 0, k = Math.abs(s), corner = Math.pow(1 - k, 3);
  const r0 = 11.95 + .55 * corner, nas = Math.max(0, -c);
  if (row === 0) return ball(az, el, r0 - .3);
  if (row === 1) return ball(az * 1.004, el + (top ? .010 : -.012) * k, r0 + .85);
  if (row === 2) return ball(az * 1.02, el + (top ? .050 : -.050) * k, r0 + 1.45);
  const X = 24.5 * c - 1.5 * nas, over = Math.max(0, open);
  if (top) {
    const plate = N(.40, .20, over);
    if (row === 3) return ball(az * 1.04, el + plate * .55 * k, r0 + 1.75);
    if (row === 4) return ball(az * 1.07, el + plate * k, r0 + 2.1 - N(-.2, .85, over) * k);
    if (row === 5) return ball(az * 1.10, el + (plate + .07) * k, r0 + 2.6 + .5 * k);
    if (row === 6) return ball(az * 1.15, el + (plate + .32) * k, r0 + 3.4 + 3.2 * k);
    if (row === 7) return [X * 1.02, 2 + 18.5 * Math.pow(k, .8), 13.2 + 2.2 * k - 9.0 * Math.pow(Math.max(0, c), 2) + 5.5 * nas * nas];
    return [X * 1.75, 4 + 29 * Math.pow(k, .8), 13.6 + .6 * k - 26 * Math.pow(Math.max(0, c), 2) + 14 * nas * nas];
  }
  if (row === 3) return ball(az * 1.04, el - .15 * k, r0 + 1.75);
  if (row === 4) return ball(az * 1.07, el - .32 * k, r0 + 2.1 - .05 * k);
  if (row === 5) return ball(az * 1.10, el - .50 * k, r0 + 2.6 + .25 * k);
  const far = [X * 1.02, 2 - 22 * Math.pow(k, .8), 13.2 - 1.8 * k - 9.0 * Math.pow(Math.max(0, c), 2) + 5.5 * nas * nas];
  if (row === 6) { const a = ball(az * 1.12, el - .62 * k, r0 + 3.0 + .5 * k), t = .42 * k; return a.map((v, i) => N(v, far[i], t)); }
  if (row === 7) return far;
  return [X * 1.75, 4 - 36 * Math.pow(k, .8), 13.6 - .4 * k - 26 * Math.pow(Math.max(0, c), 2) + 14 * nas * nas];
}
const ROWS = 9, SUB = 7, RING = 168;
function lidGeometry() {
  const V = (ROWS - 1) * SUB + 1, n = V * (RING + 1), build = open => {
    const p = new Float32Array(n * 3), row = new Float32Array(n);
    for (let j = 0; j <= RING; j++) {
      const u = 2 * Math.PI * j / RING, P = []; for (let r = 0; r < ROWS; r++) P.push(lidPoint(u, r, open));
      for (let i = 0; i < V; i++) {                                    // Catmull-Rom outwards
        const r = Math.min(ROWS - 2, Math.floor(i / SUB)), t = i / SUB - r, a = P[Math.max(0, r - 1)], b = P[r], c = P[r + 1], d = P[Math.min(ROWS - 1, r + 2)], q = (j * V + i) * 3;
        for (let k = 0; k < 3; k++) p[q + k] = r < 2 ? N(b[k], c[k], t) : .5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t * t * t);
        row[j * V + i] = i / SUB;
      }
    }
    return [p, row];
  };
  const g = new T.BufferGeometry(), [a, row] = build(1), [b] = build(0), idx = [], uv = new Float32Array(n * 2);
  for (let j = 0; j < RING; j++) for (let i = 0; i < V - 1; i++) { const q = j * V + i; idx.push(q, q + V, q + 1, q + 1, q + V, q + V + 1); }
  for (let j = 0; j <= RING; j++) for (let i = 0; i < V; i++) { uv[(j * V + i) * 2] = j / RING; uv[(j * V + i) * 2 + 1] = i / SUB; }
  const normals = p => { const h = new T.BufferGeometry(); h.setAttribute('position', new T.BufferAttribute(p, 3)); h.setIndex(idx); h.computeVertexNormals(); const m = h.getAttribute('normal').array; for (let i = 0; i < V; i++) { const s = i * 3, e = (RING * V + i) * 3; for (let k = 0; k < 3; k++) m[s + k] = m[e + k] = (m[s + k] + m[e + k]) / 2; } return m; };
  g.setAttribute('position', new T.BufferAttribute(a, 3)); g.setAttribute('shut', new T.BufferAttribute(b, 3)); g.setAttribute('normal', new T.BufferAttribute(normals(a), 3)); g.setAttribute('nshut', new T.BufferAttribute(normals(b), 3)); g.setAttribute('uv', new T.BufferAttribute(uv, 2)); g.setIndex(idx);
  return g;
}
const SLIDE = /* glsl */`
uniform float open, side;
vec3 slide(vec3 a, vec3 b, float t) {                                  // along the ball, not through it
  float ra = length(a), rb = length(b); vec3 d = mix(b / rb, a / ra, t); return normalize(d) * mix(rb, ra, t);
}`;
function lidMaterial(shared) {
  return new T.ShaderMaterial({
    uniforms: { ...shared, open: { value: 1 }, side: { value: 1 } }, side: T.DoubleSide,
    vertexShader: SLIDE + /* glsl */`
      attribute vec3 shut, nshut; varying vec3 vP, vN, vL; varying vec2 vUv;
      void main() { vec3 p = slide(position, shut, open), n = normalize(mix(nshut, normal, open)); vL = p; p.x *= side; n.x *= side; vUv = uv; vec4 w = modelMatrix * vec4(p, 1.); vP = w.xyz; vN = mat3(modelMatrix) * n; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: STUDIO + NOISE + /* glsl */`
      uniform float open, side, skin, key; varying vec3 vP, vN, vL; varying vec2 vUv;
      void main() {
        vec3 V = normalize(cameraPosition - vP), n = normalize(vN); if (dot(n, V) < 0.) n = -n;
        float away = length((vL.xy - vec2(1., 1.5)) / vec2(vL.x < 1. ? 18.5 : 25., 19.)); if (away > 1.14) { gl_FragColor = vec4(0., 0., 0., 1.); return; }
        vec2 q = vL.xy; float r = vUv.y, wet = 1. - smoothstep(.9, 1.25, r);
        float fine = fbm(q * 2.6) - .5, pores = fbm(q * 9.) - .5, fold = fbm(vec2(q.x * .45 + q.y * .5, q.y * 2.4 + 1.2 * n2(q * .5)) + 3.) - .5; float keep = smoothstep(1.2, 2.4, r);
        vec3 b = vec3(dFdx(1.), 0., 0.); float hgt = (fine * .050 + pores * .022 + fold * .038) * keep;
        vec3 dx = dFdx(vP), dy = dFdy(vP); float hx = dFdx(hgt), hy = dFdy(hgt); vec3 r1 = cross(dy, n), r2 = cross(n, dx); float det = dot(dx, r1); n = normalize(abs(det) * n - sign(det) * (hx * r1 + hy * r2) * 1.2);
        vec3 L = normalize(vec3(-.52, .50, .70)), L2 = normalize(vec3(.93, .10, .34));
        float d = dot(n, L), w = clamp((d + .35) / 1.35, 0., 1.), d2 = clamp((dot(n, L2) + .2) / 1.2, 0., 1.);
        vec3 base = mix(vec3(.36, .255, .205), vec3(.40, .225, .195), wet * .7); base *= 1. + .22 * fine;
        base = mix(base, vec3(.30, .16, .13), smoothstep(5.6, 3.6, r) * (1. - wet) * .35);
        vec3 c = base * (w * w * vec3(1.10, .98, .90) * 1.15 + d2 * d2 * vec3(.55, .70, .90) * .55 + .012);
        c += base * vec3(.9, .22, .12) * smoothstep(-.1, .25, d) * smoothstep(.55, .15, d) * .20;             // light bleeding through skin
        float F = .028 + .5 * pow(1. - clamp(dot(n, V), 0., 1.), 5.); vec3 R = reflect(-V, n);
        c += studio(R, mix(.55, .16, wet)) * F * mix(.55, 1.6, wet) * (1. - .5 * fine);
        float crease = 1. - .55 * exp(-pow((r - 4.35) * 1.9, 2.)) * step(0., vL.y) * open; c *= crease;
        c *= mix(1., .55, wet * (1. - smoothstep(.0, .9, r)));
        c *= pow(1. - smoothstep(.45, 1.12, away), 1.4) * skin;
        gl_FragColor = vec4(max(c, 0.) * key, 1.);
      }` });
}

// ---- lashes: one instanced, tapered, curved blade
function lashes() {
  const SEG = 9, P = [], I = []; for (let i = 0; i <= SEG; i++) for (const s of [-1, 1]) P.push(s, i / SEG, 0);
  for (let i = 0; i < SEG; i++) I.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
  const g = new T.InstancedBufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setIndex(I);
  const A = [], B = [], C = []; let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const put = (n, top) => { for (let i = 0; i < n; i++) {
    let f = (i + .5 + (rnd() - .5) * .9) / n; const u = top ? N(.16, Math.PI - .34, f) : -N(.30, Math.PI - .55, f), k = Math.sin(Math.abs(u)), j = (rnd() - .5) * .018;
    const pt = o => { const [az, el] = margin(u, o); const r = 11.95 + .55 * Math.pow(1 - k, 3) + 1.38; return ball(az * 1.02, el + (top ? .046 : -.048) * k, r); };
    A.push(...pt(1)); B.push(...pt(0)); const cl = Math.floor(f * n / 4), lean = (Math.cos(u) * (top ? .78 : .60)) + (rnd() - .5) * .30 + (Math.abs(f * n - (cl * 4 + 2)) > .1 ? -(f * n - (cl * 4 + 2)) * .055 : 0) + Math.sin(cl * 12.9) * .12;
    C.push((top ? N(4.6, 8.2, Math.pow(k, .8)) * N(.74, 1.16, Math.cos(u) * .5 + .5) : N(2.0, 3.6, k)) * N(.62, 1.08, Math.pow(rnd(), .7)), lean, top ? N(.85, 1.25, rnd()) : -N(.55, .95, rnd()), top ? 1 : 0);
  } };
  put(168, true); put(74, false);
  g.setAttribute('a', new T.InstancedBufferAttribute(new Float32Array(A), 3)); g.setAttribute('b', new T.InstancedBufferAttribute(new Float32Array(B), 3)); g.setAttribute('c', new T.InstancedBufferAttribute(new Float32Array(C), 4)); g.instanceCount = A.length / 3; return g;
}
function lashMaterial(shared) {
  return new T.ShaderMaterial({
    uniforms: { ...shared, open: { value: 1 }, side: { value: 1 } }, side: T.DoubleSide,
    vertexShader: SLIDE + /* glsl */`
      attribute vec3 a, b; attribute vec4 c; varying vec3 vP, vT; varying float vt;
      vec3 at(vec3 o, vec3 n, vec3 e, vec3 up, float t) { float top = c.w; vec3 d = normalize(n * mix(.62, 1., top) + e * c.y + up * mix(-.62, -.22, top)); return o + c.x * (d * (t - .22 * t * t) + up * c.z * mix(.26, .52, top) * t * t); }
      void main() {
        vec3 o = slide(a, b, open), n = normalize(o), e = normalize(cross(vec3(0., 1., 0.), n)), up = cross(n, e); float t = position.y;
        vec3 p = at(o, n, e, up, t), q = at(o, n, e, up, t + .04); p.x *= side; q.x *= side;
        vec4 w = modelMatrix * vec4(p, 1.); vec3 tan = normalize((modelMatrix * vec4(q, 1.)).xyz - w.xyz), V = normalize(cameraPosition - w.xyz), s = normalize(cross(tan, V));
        float wd = mix(.026, .043, c.w) * (1. - pow(t, 1.5)) + .003; w.xyz += s * position.x * wd; vP = w.xyz; vT = tan; vt = t; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform float key, skin; varying vec3 vP, vT; varying float vt;
      void main() { vec3 V = normalize(cameraPosition - vP), L = normalize(vec3(-.52, .50, .70)), H = normalize(L + V); float s = pow(sqrt(max(0., 1. - pow(dot(vT, H), 2.))), 90.); gl_FragColor = vec4((vec3(.006, .005, .0045) + vec3(.085, .080, .075) * s * smoothstep(.02, .3, vt)) * key * mix(.4, 1., skin), 1.); }` });
}

// ---- the ball
function ballGeometry() {
  const A = 160, B = 96, P = [], I = [];
  for (let i = 0; i <= B; i++) { const t = Math.PI * .62 * Math.pow(i / B, 1.25), c = Math.cos(t), s = Math.sin(t), co = 5.7 * c + Math.sqrt(Math.max(0, 60.84 - 32.49 * s * s)), k = 6, r = Math.log(Math.exp(k * (co - 11.8)) + 1) / k * 1 + 11.8 - Math.log(2) / k * 0; for (let j = 0; j <= A; j++) { const a = 2 * Math.PI * j / A; P.push(r * s * Math.cos(a), r * s * Math.sin(a), r * c); } }
  for (let i = 0; i < B; i++) for (let j = 0; j < A; j++) { const q = i * (A + 1) + j; I.push(q, q + A + 1, q + 1, q + 1, q + A + 1, q + A + 2); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals(); return g;
}
function ballMaterial(shared) {
  return new T.ShaderMaterial({
    uniforms: { ...shared, pupil: { value: 2 }, open: { value: 1 }, side: { value: 1 }, toLocal: { value: new T.Matrix3() }, led: { value: [new T.Vector3(), new T.Vector3()] } },
    vertexShader: /* glsl */`varying vec3 vL, vP, vN, vH; void main() { vL = position; vN = normal; vec4 w = modelMatrix * vec4(position, 1.); vP = w.xyz; vH = mat3(modelMatrix) * position; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: STUDIO + NOISE + /* glsl */`
      uniform sampler2D iris; uniform float pupil, open, side, key, glow, ir; uniform mat3 toLocal; uniform vec3 led[2]; varying vec3 vL, vP, vN, vH;
      const float TAU = 6.2831853;
      float margin(float az, float top) { float c = clamp(az / 1.13, -1., 1.), t = .06 * c, u = c + .16 * (1. - c * c), l = c - .14 * (1. - c * c); return t + (top > .5 ? .405 * pow(max(0., 1. - pow(abs(u), 2.1)), .80) : -.420 * pow(max(0., 1. - pow(abs(l), 2.4)), .92)); }
      vec3 tex(vec2 q, float bias) { float r = length(q), a = atan(q.y, q.x) / TAU; float rho = (r - pupil) / (6.15 - pupil); vec2 dx = dFdx(q), dy = dFdy(q); vec2 t = vec2(-q.y, q.x) / max(r, .01), n = q / max(r, .01); float s = 1. / (TAU * max(r, .4)), k = 1. / (6.15 - pupil);
        return textureGrad(iris, vec2(a, clamp(rho, .002, .998)), vec2(dot(dx, t) * s, dot(dx, n) * k) * bias, vec2(dot(dy, t) * s, dot(dy, n) * k) * bias).rgb; }
      void main() {
        vec3 V = normalize(cameraPosition - vP), v = -toLocal * V, n = normalize(vN), Nw = normalize(transpose(toLocal) * n), L = normalize(vec3(-.52, .50, .70)), l = toLocal * L;
        float ang = acos(clamp(normalize(vL).z, -1., 1.)); vec3 c = vec3(0.);
        // white of the eye
        float az = atan(vH.x * side, vH.z), el = asin(clamp(vH.y / length(vH), -1., 1.)); vec2 uv = normalize(vL).xy * 11.8;
        float ra = atan(uv.y, uv.x), rr = length(uv); float vein = 0.; if (rr > 6.5) for (int i = 0; i < 3; i++) { float f = float(i); vec2 p = vec2(ra * (5. + 4. * f) + f * 3.1 + 1.1 * fbm(uv * .7 + f), rr * .35 + f * 5.); vein += pow(1. - abs(2. * n2(p + fbm(uv * 1.5 + f) * .9) - 1.), 26. + 12. * f) * (.8 - .2 * f); }
        vein *= smoothstep(6.6, 10.5, rr) * (.55 + .45 * smoothstep(.2, .7, abs(uv.x) / 11.8));
        vec3 white = mix(vec3(.66, .63, .60), vec3(.50, .16, .12), clamp(vein * .75, 0., .8)); white = mix(white, vec3(.52, .42, .38), smoothstep(8.5, 11.8, rr) * .45); white *= .93 + .14 * fbm(uv * 1.3);
        float d = clamp((dot(Nw, L) + .28) / 1.28, 0., 1.), d2 = clamp((dot(Nw, normalize(vec3(.93, .10, .34))) + .2) / 1.2, 0., 1.);
        white *= d * d * 1.05 + d2 * d2 * vec3(.50, .62, .8) * .38 + .02;
        // iris, seen through the cornea
        vec3 q = vL; vec3 rf = refract(v, n, 1. / 1.3375); float t = (9.9 - vL.z) / min(rf.z, -.05); vec2 P = vL.xy + rf.xy * t; float r = length(P), rho = (r - pupil) / (6.15 - pupil);
        vec3 a = tex(P, 1.); vec2 nd = P / max(r, .01), tg = vec2(-nd.y, nd.x); float e = .05; float hx = dot(tex(P + tg * e, 2.) - tex(P - tg * e, 2.), vec3(.4)), hy = dot(tex(P + nd * e, 2.) - tex(P - nd * e, 2.), vec3(.4));
        vec3 ni = normalize(vec3(-(tg * hx + nd * hy) * 1.6, 1.)); vec3 li = normalize(vec3(l.xy * .75, l.z + .25)); float di = clamp(dot(ni, li), 0., 1.);
        float caustic = 1. + 1.25 * smoothstep(.0, 1., rho) * clamp(dot(nd, -normalize(l.xy + 1e-4)), -.35, 1.) * length(l.xy);
        vec3 ic = a * (.35 + 1.9 * a) * di * caustic * 2.9 + a * .05 + a * glow * .6; ic *= smoothstep(-.012, .03, rho); ic *= 1. - .35 * smoothstep(.10, .0, rho);
        vec3 deep = vec3(.0025, .002, .002); ic = mix(deep, ic, smoothstep(-.02, .015, rho));
        float grey = dot(a, vec3(.45, .45, .3)); ic = mix(ic, vec3(grey * .9) * smoothstep(-.012, .03, rho) + .01, ir);
        float limb = smoothstep(5.75, 6.55, r + .10 * n2(vec2(ra * 9., 2.))); float edge = smoothstep(.50, .64, ang);
        vec3 body = mix(ic, white * mix(.20, 1., smoothstep(5.6, 7.0, max(r * .98, length(vL.xy)))), max(limb, edge)); c = body;
        // shade of the lids and lashes
        float hi = margin(az, 1.), lo = margin(az, 0.); hi = mix(lo + .015, hi, open); float sh = smoothstep(-.015, .24, hi - el), sl = smoothstep(-.02, .10, el - lo); float comb = .5 + .5 * sin(az * 95. + 6. * n2(vec2(az * 22., 1.))); sh = mix(sh, sh * (.72 + .28 * comb), smoothstep(.34, .06, hi - el) * .8);
        c *= mix(.16, 1., sh) * mix(.45, 1., sl) * (1. - .55 * smoothstep(.75, 1.15, abs(az)));
        // wet surface: the room, both infrared LEDs, the tear line
        vec3 R = reflect(-V, Nw); float cor = 1. - smoothstep(.50, .66, ang); float wob = (fbm(uv * .8) - .5) * .04 * (1. - cor); R = normalize(R + wob);
        float F = .024 + .976 * pow(1. - clamp(dot(Nw, V), 0., 1.), 5.); vec3 room = studio(R, mix(.10, .012, cor)); float shade = mix(smoothstep(-.02, .10, hi - el), 1., 0.);
        c += room * F * mix(.75, 1.35, cor) * shade;
        for (int i = 0; i < 2; i++) { vec3 D = normalize(led[i] - vP); float k = max(0., dot(R, D)), fk = min(.01, fwidth(k)); c += vec3(1., .93, .88) * (smoothstep(.99955 - fk, .99985 + fk, k) * 5. / (1. + fk * 4000.) + pow(k, 1800.) * .5) * cor; }
        float tear = exp(-pow((el - lo - .030) * 42., 2.)); c += tear * (vec3(.10) + studio(normalize(R + vec3(0., .45, .1)), .3) * .06) * (.5 + .8 * n2(vec2(az * 30., 4.))) * step(lo, el);
        gl_FragColor = vec4(max(c, 0.) * key, 1.);
      }` });
}

export class Eyes {
  constructor(renderer) {
    this.group = new T.Group(); this.key = { value: 1 }; const shared = { iris: { value: null }, key: this.key, skin: { value: 1 }, glow: { value: 0 }, ir: { value: 0 } }; this.shared = shared;
    const gB = ballGeometry(), gL = lidGeometry(), gH = lashes(); this.eye = [];
    for (const side of [1, -1]) {                                      // 0 = the wearer's left eye
      const at = new T.Group(); at.position.set(side * PD / 2, 0, -DEPTH); const ball = new T.Mesh(gB, ballMaterial(shared)), lid = new T.Mesh(gL, lidMaterial(shared)), lash = new T.Mesh(gH, lashMaterial(shared)); lash.frustumCulled = lid.frustumCulled = false; lid.renderOrder = -1;            // lids first: what they hide of the ball costs nothing
     
      for (const m of [ball, lid, lash]) { m.material.uniforms.side.value = side; at.add(m); } this.group.add(at);
      this.eye.push({ side, at, ball, lid, lash, az: 0, el: 0, open: 1, pupil: 2.2 });
    }
  }
  texture(t) { t.wrapS = T.RepeatWrapping; t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = T.LinearMipmapLinearFilter; t.flipY = false; this.shared.iris.value = t; }
  // az, el in radians, az + = the wearer's left; open 0..1.15; pupil radius in mm
  pose(i, az, el, open, pupil) {
    const e = this.eye[i]; Object.assign(e, { az, el, open, pupil }); e.ball.rotation.set(-el, az, 0, 'YXZ'); e.ball.updateMatrix(); const o = Math.max(0, open + el * .55);
    for (const m of [e.ball, e.lid, e.lash]) m.material.uniforms.open.value = o; const u = e.ball.material.uniforms; u.pupil.value = pupil; u.toLocal.value.setFromMatrix4(e.ball.matrix).transpose();
  }
  leds(i, a, b) { const u = this.eye[i].ball.material.uniforms.led.value; u[0].copy(a); u[1].copy(b); }
  // where the pupil is seen: on the iris plane, a little in front because of the cornea
  pupilAt(i, out, x = 0, y = 0) { const e = this.eye[i]; return out.set(x, y, 10.6).applyEuler(e.ball.rotation).add(e.at.position); }
}
