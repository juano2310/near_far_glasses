// The glasses as parts: printed shells with baked shading, lenses, screws, both boards with their real components, batteries, cameras, and the
// flex board that folds. Data and pictures: tools/all.sh. `lit` of a part says how much light it gets, so one part can step forward.
import * as T from './vendor/three.js';
import { STUDIO } from './eyes.js';

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
export const FRAME_ENV = /* glsl */`
vec3 frameEnv(vec3 d) {
  vec3 c = mix(vec3(.010, .010, .010), vec3(.040, .042, .048), smoothstep(-.6, 1., d.y));
  c += box(d, normalize(vec3(-.30, .86, .42)), normalize(vec3(.94, .33, 0.)), normalize(cross(normalize(vec3(-.30, .86, .42)), normalize(vec3(.94, .33, 0.)))), vec2(1.10, .38), .30) * 9. * (.20 + .80 * smoothstep(.8, -.8, d.x));
  c += box(d, normalize(vec3(-.96, .10, .10)), vec3(0., 1., 0.), normalize(vec3(.10, 0., .96)), vec2(.95, .34), .30) * vec3(6.4, 6.1, 5.8) * (.12 + .88 * smoothstep(-.7, .8, d.y));
  c += box(d, normalize(vec3(.95, .15, .05)), vec3(0., 1., 0.), normalize(vec3(-.05, 0., .95)), vec2(.85, .26), .25) * vec3(6.2, 7.6, 9.6) * (.25 + .75 * smoothstep(-.6, .7, d.y));
  c += box(d, normalize(vec3(.30, -.50, .80)), vec3(1., 0., 0.), normalize(vec3(0., .85, .53)), vec2(.95, .10), .10) * 1.2;
  c += box(d, normalize(vec3(-.42, .22, .88)), normalize(vec3(.90, 0., .43)), vec3(0., 1., 0.), vec2(.20, .80), .2) * 2.2 * smoothstep(-.6, .7, d.y);
  c += box(d, normalize(vec3(.22, .42, -.88)), normalize(vec3(.97, 0., .24)), normalize(cross(normalize(vec3(.22, .42, -.88)), normalize(vec3(.97, 0., .24)))), vec2(.70, .20), .25) * vec3(6., 6., 6.4);
  c += box(d, normalize(vec3(-.55, .70, .46)), normalize(vec3(.64, 0., .77)), normalize(cross(normalize(vec3(-.55, .70, .46)), normalize(vec3(.64, 0., .77)))), vec2(.90, .035), .035) * 34.;
  c += box(d, normalize(vec3(.62, .55, -.56)), normalize(vec3(-.67, 0., -.74)), normalize(cross(normalize(vec3(.62, .55, -.56)), normalize(vec3(-.67, 0., -.74)))), vec2(.80, .035), .035) * vec3(24., 27., 30.);
  return c;
}`;
// which parts belong to a line of the list on the page
export const GROUPS = { front: /^(front|port_window)/, lens: /^lens/, cell: /^cell_[LR]/, flex: /^flex/, camera: /^camera/, temple: /^(temple_.*_R|ear_tip_R|core|cell_p.*_R|screw_8)/ };
// what slides further out of the way while a part has its turn, mm
const PUSH = { lens: [[/^(front|port)/, [0, 0, 46]]], cell: [[/^(front|port)/, [0, 0, 74]], [/^lens/, [0, 0, 52]]] };
// what goes dark altogether, because it would stand in front
const AWAY = { flex: /^(front|port|lens|cell_[LR])/, camera: /^(rear_plate|screw|nose|core|cell_p|temple|ear_tip|front|port)/, temple: /_L$|^screw_(5|6|7)$/ };

const GRAIN = sh => {                                                    // the fine grain of a sintered nylon part, and what light reaches a pocket
  sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 gP;').replace('#include <begin_vertex>', '#include <begin_vertex>\ngP = position;');
  sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
    varying vec3 gP; float g3(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
    float gn(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(mix(g3(i), g3(i + vec3(1,0,0)), f.x), mix(g3(i + vec3(0,1,0)), g3(i + vec3(1,1,0)), f.x), f.y), mix(mix(g3(i + vec3(0,0,1)), g3(i + vec3(1,0,1)), f.x), mix(g3(i + vec3(0,1,1)), g3(i + vec3(1,1,1)), f.x), f.y), f.z); }`)
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
    { float far = 1. - smoothstep(.08, .32, length(fwidth(gP))); vec3 q = gP * 6.; normal = normalize(normal + (vec3(gn(q), gn(q + 17.), gn(q + 41.)) - .5) * .15 * far); }`)
    .replace('#include <opaque_fragment>', `float pit = texture2D(aoMap, vAoMapUv).r; outgoingLight *= mix(.03, 1., pit * pit);
    #include <opaque_fragment>`);
};
const CHIP = sh => {                                                     // colour per point (square root of linear light), last number: metal or not
  sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 tint; varying vec4 vT;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvT = tint;');
  sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec4 vT;').replace('#include <color_fragment>', 'diffuseColor.rgb = vT.rgb * vT.rgb;').replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(.46, .27, step(.5, vT.a));').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = step(.5, vT.a);');
};
const PADS = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <metalnessmap_fragment>', 'float metalnessFactor = smoothstep(.10, .30, diffuseColor.r - diffuseColor.b);').replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(.40, .24, smoothstep(.10, .30, diffuseColor.r - diffuseColor.b));'); };
const FOIL = sh => {
  sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec2 print; varying vec2 vPr; varying float vSide;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvPr = print; vSide = abs(normal.x);');
  sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vPr; varying float vSide; uniform sampler2D label;').replace('#include <color_fragment>', 'float ink = texture2D(label, vPr).r * step(.8, vSide); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.012), ink);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = 1. - ink;');
};

export class Glasses extends T.Group {
  constructor(env, cell) { super(); this.env = env; this.uCell = cell; this.list = []; this.run = 0; this.shown = null; this.lz = 0; }
  static label() {                                                       // the print on the battery
    const c = document.createElement('canvas'); c.width = 1024; c.height = 352; const x = c.getContext('2d'); x.fillStyle = '#000'; x.fillRect(0, 0, 1024, 352); x.fillStyle = '#fff'; x.font = '500 88px "Archivo Expanded", Archivo, sans-serif'; x.fillText('200 mAh', 190, 150); x.font = '500 34px "JetBrains Mono", monospace'; x.fillText('LI-PO 501235   3.7 V', 194, 214); x.fillText('ONE IN EACH TEMPLE', 194, 262); x.font = '500 88px "Archivo Expanded", Archivo, sans-serif'; x.fillText('+', 92, 130); x.fillRect(96, 236, 44, 9); x.fillRect(190, 292, 690, 4); return c;
  }
  build(J, bin, tex) {
    const get = (k, A) => new A(bin, k[0], k[1]), env = this.env, std = o => new T.MeshPhysicalMaterial({ envMap: env, envMapIntensity: 0, ...o }); this.J = J; this.lz = J.lean_z; for (const t of [tex.ao, tex.core]) { t.anisotropy = 8; } tex.ao.colorSpace = T.NoColorSpace; tex.core.colorSpace = T.SRGBColorSpace;
    const label = new T.CanvasTexture(Glasses.label()); label.anisotropy = 8; label.colorSpace = T.NoColorSpace; this.print = label; this.uShow = { value: 0 };
    const glass = (frag, u) => new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.AdditiveBlending, uniforms: { k: { value: 0 }, show: this.uShow, ...u }, vertexShader: 'varying vec3 L, N, P; void main() { L = position; vec4 w = modelMatrix * vec4(position, 1.); P = w.xyz; N = mat3(modelMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }', fragmentShader: STUDIO + FRAME_ENV + frag });
    const make = {
      body: () => { const m = std({ color: 0x0b0b0b, roughness: .40, specularIntensity: .72, aoMap: tex.ao, aoMapIntensity: 1 }); m.onBeforeCompile = GRAIN; return m; },
      soft: () => { const m = std({ color: 0x0d0d0d, roughness: .68, specularIntensity: .6, aoMap: tex.ao, aoMapIntensity: 1 }); m.onBeforeCompile = GRAIN; return m; },
      window: () => std({ color: 0x020203, roughness: .08, specularIntensity: .55 }), metal: () => std({ color: 0xc4c2ba, metalness: 1, roughness: .2 }), steel: () => std({ color: 0x45464a, metalness: 1, roughness: .34 }),
      chips: () => { const m = std({ color: 0xffffff, specularIntensity: .45 }); m.onBeforeCompile = CHIP; return m; },
      pcb: () => { const m = std({ map: tex.core }); m.onBeforeCompile = PADS; return m; },
      pack: () => { const m = std({ color: 0x6f7074, roughness: .40, metalness: 1 }); m.onBeforeCompile = sh => { sh.uniforms.label = { value: label }; FOIL(sh); }; return m; },
      lens: () => glass(`uniform float k, show; varying vec3 L, N, P;
        void main() { vec3 V = normalize(cameraPosition - P), n = normalize(N); if (dot(n, V) < 0.) n = -n; vec3 R = reflect(-V, n); float g = 1. - clamp(dot(n, V), 0., 1.), F = mix(.010, .030, show) + .55 * pow(g, 5.); vec3 E = min(frameEnv(R), vec3(9.)); vec3 c = E * mix(vec3(.42, 1., .78), vec3(.62, 1., .90), show) * F * mix(.55, 1., show); float edge = 1. - smoothstep(.55, .9, abs(normalize(N).z)); c += vec3(.10, .13, .13) * pow(g, 3.) * .22 + edge * show * (E * .05 + vec3(.020, .034, .032)); gl_FragColor = vec4(c * k, 1.); }`),
      cell: () => glass(`uniform float on, time, k, worn, show; varying vec3 L, N, P;
        void main() { vec2 q = vec2(abs(L.x) - 29.5, L.y + 4.); float r = length(q); vec3 V = normalize(cameraPosition - P), n = normalize(N); float rim = pow(1. - abs(dot(n, V)), 3.); float front = on * 24.; float a = smoothstep(front, front - 5., r) * smoothstep(0., .02, on); float saw = fract(r * r / 34.), fw = fwidth(r * r / 34.); float line = saw * saw * smoothstep(1., 1. - fw * 1.5, saw) * (1. - smoothstep(.12, .45, fw)) * 1.6; float wave = exp(-pow((r - front) * .55, 2.)) * smoothstep(0., .06, on) * (1. - on) * 3.;
          vec3 hue = .5 + .5 * cos(6.2832 * (r * r / 260. + vec3(0., .33, .67)) + dot(V, vec3(3., 2., 0.)) * 2.); vec3 c = mix(vec3(.95, .93, .88), hue, mix(.35, .5, show)) * line * a * mix(.085, .16, show) * mix(1., 1. - on, worn) + vec3(1., .42, .24) * wave * .5 + vec3(.5, .6, .7) * rim * .05; vec3 m = dot(n, V) < 0. ? -n : n, R = reflect(-V, m); float edge = 1. - smoothstep(.55, .9, abs(n.z)); c += edge * mix(vec3(.035, .05, .06), vec3(.030, .045, .055) + min(frameEnv(R), vec3(9.)) * .05, show) + show * min(frameEnv(R), vec3(9.)) * vec3(.8, .9, 1.) * (.014 + .4 * pow(1. - abs(dot(n, V)), 5.)); gl_FragColor = vec4(c * k, 1.); }`, { on: this.uCell.on, time: this.uCell.time, worn: this.uCell.worn }),
    };
    this.make = make;
    const shape = q => {
      const g = new T.BufferGeometry(), p = get(q.p, Int16Array), n = p.length / 4, f = new Float32Array(n * 3), z = q.name === 'screw' || q.tri ? 0 : J.lean_z; for (let i = 0; i < n; i++) { f[i * 3] = p[i * 4] / J.scale; f[i * 3 + 1] = p[i * 4 + 1] / J.scale; f[i * 3 + 2] = p[i * 4 + 2] / J.scale - z; }
      g.setAttribute('position', new T.BufferAttribute(f, 3)); g.setAttribute('normal', new T.BufferAttribute(get(q.n, Int8Array), 4, true)); if (q.uv) g.setAttribute('uv', new T.BufferAttribute(get(q.uv, Uint16Array), 2, true)); if (q.pr) g.setAttribute('print', new T.BufferAttribute(get(q.pr, Uint16Array), 2, true)); if (q.c) g.setAttribute('tint', new T.BufferAttribute(get(q.c, Uint8Array), 4, true)); g.setIndex(new T.BufferAttribute(get(q.i, q.big ? Uint32Array : Uint16Array), 1)); g.computeBoundingBox(); return g;
    };
    const put = (name, group, g, ex, twin, home) => {
      const m = make[group](), o = new T.Mesh(g, m); o.name = name; if (twin) o.scale.x = -1; o.renderOrder = group === 'lens' ? 3 : group === 'cell' ? 2 : 0; this.add(o); const q = { o, m, name, group, e: ex, home: home || new T.Vector3(), x: 0, v: 0, lit: 1, off: new T.Vector3(), order: Math.min(1, Math.abs(ex[2]) / 90), hidden: /^(core|cell_p|screw|camera_glass)/.test(name) && !/^camera/.test(name), mid: g.boundingBox.getCenter(new T.Vector3()) }; this.list.push(q); return q;
    };
    for (const q of J.parts) {
      const g = shape(q); if (q.name === 'screw') { const z = new T.Vector3(0, 0, 1); J.screws.forEach((s, i) => { const k = put('screw_' + i, 'steel', g, s.explode, false, new T.Vector3(s.at[0], s.at[1], s.at[2] - J.lean_z)); k.o.quaternion.setFromUnitVectors(z, new T.Vector3(...s.dir)); }); continue; }
      put(q.name, q.group, g, q.explode); if (q.twin) put(q.name.replace(/_L$/, '_R'), q.group, g, [-q.explode[0], q.explode[1], q.explode[2]], true);
    }
    // ---- the flex board
    const F = J.flex, xy = get(F.xy, Int16Array), n = F.count, uv = new Float32Array(n * 2), flat = new Float32Array(n * 2); for (let i = 0; i < n; i++) { flat[i * 2] = xy[i * 2] / 100; flat[i * 2 + 1] = xy[i * 2 + 1] / 100; uv[i * 2] = (flat[i * 2] - F.bounds[0]) / (F.bounds[2] - F.bounds[0]); uv[i * 2 + 1] = (flat[i * 2 + 1] - F.bounds[1]) / (F.bounds[3] - F.bounds[1]); }
    for (const t of [tex.fa, tex.fb]) { t.anisotropy = 16; t.colorSpace = T.NoColorSpace; } const fg = new T.BufferGeometry(); fg.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3).setUsage(T.DynamicDrawUsage)); fg.setAttribute('uv', new T.BufferAttribute(uv, 2)); fg.setAttribute('flat2', new T.BufferAttribute(flat, 2)); fg.setIndex(new T.BufferAttribute(get(F.i, Uint16Array), 1));
    this.uFlex = { a: { value: tex.fa }, b: { value: tex.fb }, time: { value: 0 }, k: { value: 0 }, run: { value: 0 } };
    this.flex = new T.Mesh(fg, new T.ShaderMaterial({ side: T.DoubleSide, uniforms: this.uFlex, vertexShader: 'attribute vec2 flat2; varying vec2 u, q; varying vec3 P, N; void main() { u = uv; q = flat2; vec4 w = modelMatrix * vec4(position, 1.); P = w.xyz; N = mat3(modelMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: STUDIO + FRAME_ENV + /* glsl */`uniform sampler2D a, b; uniform float time, k, run; varying vec2 u, q; varying vec3 P, N;
        void main() {
          vec3 V = normalize(cameraPosition - P), n = normalize(N); bool back = !gl_FrontFacing; if (back) n = -n; vec3 A = texture2D(a, u).rgb, B = texture2D(b, u).rgb; vec3 m = back ? B : A; float cu = m.r, pad = m.g, deep = back ? A.r : B.r;
          vec3 R = reflect(-V, n); float F = .03 + .5 * pow(1. - clamp(dot(n, V), 0., 1.), 5.); vec3 L = normalize(vec3(-.35, .88, .30)); float d = .35 + .65 * clamp(dot(n, L) * .5 + .5, 0., 1.);
          vec3 c = vec3(.018, .0165, .014) * d + frameEnv(R) * F * .7; c += vec3(.20, .115, .055) * cu * d * .75 + vec3(.05, .03, .016) * deep * d * .5; vec3 gold = vec3(.95, .66, .30); c = mix(c, gold * (d * .32) + gold * frameEnv(R) * .30, pad);
          float x = q.x, s = 0.; for (int i = 0; i < 3; i++) { float f = float(i), ph = fract(time * .17 + f * .333), head = mix(66., -98., ph); s += exp(-pow((x - head) * .16, 2.)) + .35 * exp(-abs(x - head - 9.) * .09) * step(head, x); float h2 = mix(-62., -98., fract(time * .55 + f * .333)); s += .7 * exp(-pow((x - h2) * .22, 2.)) * step(x, -58.); }
          c += vec3(1.9, .46, .15) * cu * s * run * 1.5; gl_FragColor = vec4(c * k, 1.);
        }` })); this.flex.frustumCulled = false; this.add(this.flex); this.fold = { s: get(F.p, Int16Array), n, K: F.steps, t: -1 }; this.flexEx = F.explode; this.flexLit = 1; this.flexX = 0;
    this.mChip = make.chips(); this.chips = J.chips.map(q => { const o = new T.Mesh(shape(q), this.mChip); o.matrixAutoUpdate = false; o.frustumCulled = false; this.flex.add(o); return { o, q }; }); this.refold(1);
  }
  refold(t) {                                                            // t = 1 folded into the frame, 0 = flat; the components ride on it
    if (Math.abs(t - this.fold.t) < 1e-4) return; const { s, n, K } = this.fold; this.fold.t = t; const q = clamp(t) * (K - 1), i = Math.min(K - 2, Math.floor(q)), f = q - i, a = i * n * 3, b = a + n * 3, p = this.flex.geometry.getAttribute('position'), P = p.array, z = this.lz; for (let j = 0; j < n * 3; j++) P[j] = (s[a + j] + (s[b + j] - s[a + j]) * f) / 100 - (j % 3 === 2 ? z : 0); p.needsUpdate = true; this.flex.geometry.computeVertexNormals();
    const o = this.w1 ||= new T.Vector3(), e1 = this.w2 ||= new T.Vector3(), e2 = this.w3 ||= new T.Vector3(), X = this.w4 ||= new T.Vector3(), Y = this.w5 ||= new T.Vector3(), N = this.w6 ||= new T.Vector3(); for (const { o: m, q: c } of this.chips) { const [u, v, w] = c.tri; o.fromArray(P, u * 3); e1.fromArray(P, v * 3).sub(o); e2.fromArray(P, w * 3).sub(o); X.copy(e1).multiplyScalar(c.ex[0]).addScaledVector(e2, c.ex[1]).normalize(); N.crossVectors(e1, e2).normalize(); Y.crossVectors(N, X); o.addScaledVector(e1, c.st[0]).addScaledVector(e2, c.st[1]); m.matrix.makeBasis(X, Y, N).setPosition(o); m.matrixWorldNeedsUpdate = true; }
  }
  // light: 0..1 for everything, flexLight for the flex board alone; apart, flat: 0..1; active: a name of GROUPS or null
  step(dt, { light, flexLight, apart, flat, active, still, time }) {
    const hot = active && GROUPS[active], d = Math.min(dt, .033); this.uShow.value = clamp(apart * 1.5);
    for (const q of this.list) {
      const on = !hot || hot.test(q.name), dim = hot && AWAY[active] && AWAY[active].test(q.name) ? 0 : .2, goal = clamp(apart * 1.3 - q.order * .3) * (hot && on ? 1.07 : 1); if (still) { q.x = goal; q.lit = on ? 1 : dim; } else { q.v += ((goal - q.x) * 70 - q.v * 14.5) * d; q.x += q.v * d; q.lit += ((on ? 1 : dim) - q.lit) * (1 - Math.exp(-dt * 7)); }
      const p = hot && PUSH[active] && PUSH[active].find(([n]) => n.test(q.name)), g = this.w7 ||= new T.Vector3(); p ? g.set(...p[1]) : g.set(0, 0, 0); q.off.lerp(g, still ? 1 : 1 - Math.exp(-dt * 4)); q.o.position.set(q.home.x + q.e[0] * q.x, q.home.y + q.e[1] * q.x, q.home.z + q.e[2] * q.x).addScaledVector(q.off, clamp(q.x)); q.o.visible = light > .004 && q.lit > .012 && (!q.hidden || q.x > .004); const k = light * q.lit; if (q.m.uniforms) q.m.uniforms.k.value = k; else q.m.envMapIntensity = k;
    }
    const fo = !hot || hot.test('flex'), fx = clamp(apart) * (1 - flat); this.flexLit = still ? (fo ? 1 : .2) : this.flexLit + ((fo ? 1 : .2) - this.flexLit) * (1 - Math.exp(-dt * 7)); this.refold(1 - flat); this.flex.position.set(this.flexEx[0] * fx, this.flexEx[1] * fx, this.flexEx[2] * fx);
    const U = this.uFlex, k = flexLight * this.flexLit, top = flat > .3; U.k.value = k; this.mChip.envMapIntensity = k * .9; this.flex.material.depthFunc = top ? T.AlwaysDepth : T.LessEqualDepth; this.flex.renderOrder = top ? 5 : 0; for (const c of this.chips) c.o.renderOrder = top ? 6 : 0; this.flex.visible = flexLight > .01 && (apart > .02 || flat > .02); U.time.value = time; const run = active === 'flex' ? 1 : clamp(flat * 2 - 1); this.run = still ? run : this.run + (run - this.run) * (1 - Math.exp(-dt * 5)); U.run.value = this.run;
  }
  find(name) { return this.list.find(q => q.name === name); }
}
