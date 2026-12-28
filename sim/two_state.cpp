// The whole product in a loop: a wearer looks around a room, two cameras and a depth sensor watch, the lens follows.
// Ours against the V2 list on the same random sequences.
//   scene [--seeds n] [--minutes m] [--images] [--mm_s v] [--out dir]
// Eye pictures are replaced by exact projection plus the error statistics of track_bench, because ray tracing 60 pictures
// per second is slow. --images traces every picture and runs the real tracker, to show that the short cut is honest.
#include "eye_render.h"
#include "nf_focus.h"
#include "nf_switch.h"
#include "nf_fusion.h"
#include "nf_gaze.h"
#include "nf_motion.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
using namespace sim;

static const V3 kTof{0, 0.0145, 0.016}; static const double kPitch = -13;
struct Rng { std::mt19937 g; explicit Rng(uint32_t s) : g(s) {} double N(double s) { return std::max(-3 * s, std::min(3 * s, std::normal_distribution<double>(0, 1)(g) * s)); } double U(double a, double b) { return std::uniform_real_distribution<double>(a, b)(g); } bool P(double p) { return U(0, 1) < p; } };

// ---------------------------------------------------------------- the room: upright or tilted rectangles, metres, head frame
struct Panel { const char* name; V3 c, ux, uy; double w, h, refl; bool glass; };     // centre, half-width direction, up direction
struct Room {
  std::vector<Panel> p;
  Room() {
    auto facing = [](V3 c) { const V3 n = unit(c), x = unit(cross(V3{0, 1, 0}, n)); return std::pair<V3, V3>{x, cross(n, x)}; };
    auto add = [&](const char* n, V3 c, double w, double h, double r, bool g = false) { auto f = facing(c); p.push_back({n, c, f.first, f.second, w, h, r, g}); };
    add("phone", at(0.40, 0, -25), 0.075, 0.150, 0.5);
    add("laptop", at(0.65, -13, -17), 0.33, 0.22, 0.4);
    add("person", at(1.5, 13, -5), 0.45, 0.95, 0.5);
    add("window", at(2.0, -17, 5), 1.0, 0.8, 0.12, true);          // pane 2 m away, the view behind it is far
    p.push_back({"wall", {0, 0, 4}, {1, 0, 0}, {0, 1, 0}, 14, 9, 0.7, false});
  }
  // First surfaces along a ray from o. Glass lets the view through: 0 dioptres behind it.
  double hit(V3 o, V3 d, int& id, bool skip_glass) const {
    double best = 1e9; id = -1;
    for (size_t i = 0; i < p.size(); ++i) { const Panel& q = p[i]; if (q.glass && skip_glass) continue; const V3 n = cross(q.ux, q.uy); const double k = dot(d, n); if (std::fabs(k) < 1e-6) continue; const double t = dot(q.c - o, n) / k; if (t < 0.05 || t > best) continue; const V3 r = o + d * t - q.c; if (std::fabs(dot(r, q.ux)) < q.w / 2 && std::fabs(dot(r, q.uy)) < q.h / 2) { best = t; id = int(i); } }
    return best;
  }
};

// VL53L5CX, 8x8 at 15 Hz. Range from the datasheet: white target 3.5 m in the dark, 1.1 m at 5 klux. Error 5 % and 10 % (taken as 2 sigma).
static nf::TofFrame depth(const Room& room, double klux, Rng& r, double t) {
  nf::TofFrame f; f.t_us = int64_t(t * 1e6); const double floor_ = klux > 1 ? 0.88 / (1.1 * 1.1) : 0.88 / (3.5 * 3.5), err = klux > 1 ? 0.05 : 0.025; constexpr int S = 6;
  for (int row = 0; row < 8; ++row) for (int col = 0; col < 8; ++col) {
    double sum[8] = {}, dist[8] = {}; int cnt[8] = {};
    for (int a = 0; a < S; ++a) for (int b = 0; b < S; ++b) {
      const double az = (col - 3.5 + (a + .5) / S - .5) * 5.625, el = kPitch - (row - 3.5 + (b + .5) / S - .5) * 5.625; int id; const V3 d = dir(az, el);
      double q = room.hit(kTof, d, id, false); if (id < 0) continue;
      sum[id] += room.p[id].refl / (q * q) / (S * S); dist[id] += q; ++cnt[id];
      if (room.p[id].glass) continue;                                  // the sky behind the pane sends nothing back
    }
    struct T { double d, s; } t2[8]; int n = 0;
    for (int i = 0; i < 8; ++i) if (cnt[i]) t2[n++] = {dist[i] / cnt[i], sum[i]};
    std::sort(t2, t2 + n, [](const T& a, const T& b) { return a.d < b.d; });
    for (int i = 0; i + 1 < n;) if (t2[i + 1].d - t2[i].d < 0.6) { const double s = t2[i].s + t2[i + 1].s; t2[i] = {(t2[i].d * t2[i].s + t2[i + 1].d * t2[i + 1].s) / s, s}; for (int j = i + 1; j + 1 < n; ++j) t2[j] = t2[j + 1]; --n; } else ++i;   // the chip merges targets closer than 0.6 m
    int k = 0;
    for (int i = 0; i < n && k < 2; ++i) { const double snr = t2[i].s / floor_; if (!r.P(1 / (1 + std::exp(-(snr - 1) * 8)))) continue; const double d = t2[i].d * (1 + r.N(err)); f.mm[row * 8 + col][k] = uint16_t(std::max(20., d * 1000)); f.ok[row * 8 + col][k] = snr > 1.8 ? 1 : 2; ++k; }
  }
  return f;
}

// ---------------------------------------------------------------- the wearer
struct Person {
#ifdef NF_FRAME_REVB
  Geometry geo = revB(); static constexpr double kPd = 59;
#else
  Geometry geo; static constexpr double kPd = 63;
#endif
  Eye eye[2]; nf::EyeParams p[2]; double wob[2][4]; double extra_shift;
  explicit Person(Rng& r) {
    Eye a; a.cornea_r += r.N(.2); a.cor_depth += r.N(.4); a.iris_depth += r.N(.12); a.kappa_deg += r.N(1.2); a.kappa_v += r.N(.8); a.pupil_shift += r.N(.03); a.lid_dn -= 0.3; Eye b = a; b.kappa_deg += r.N(.6); b.kappa_v += r.N(.5); b.cornea_r += r.N(.05); eye[0] = a; eye[1] = b;
    geo.pd += r.N(1.2); extra_shift = a.pupil_shift - 0.05;
    for (int e = 0; e < 2; ++e) {
      Geometry::Tol& t = geo.tol[e]; t.cam = {r.N(.12), r.N(.12), r.N(.12)}; t.yaw = r.N(.8); t.pitch = r.N(.8); t.roll = r.N(.8); t.f = 1 + r.N(.008);
      nf::EyeParams& q = p[e]; const Eye& y = eye[e]; q.e[0] = float(0.5 * (geo.pd - kPd) - t.cam.x); q.e[1] = float(-t.cam.y); q.e[2] = float(-y.cor_depth - t.cam.z); q.rc = float(y.cornea_r); q.dc = float(y.cor_depth - y.cornea_r); q.dp = float(y.cornea_r - y.iris_depth);
      q.kh = float(y.kappa_deg); q.kv = float(y.kappa_v); q.cam[0] = float(t.pitch); q.cam[1] = float(t.yaw); q.cam[2] = float(t.roll); q.f = float(t.f);
      for (double& w : wob[e]) w = r.U(0, 2 * M_PI);
    }
  }
};
struct Look { V3 g[2]; double diam, close; V3 slip; };      // unit gaze vectors (left, right), pupil, lid closure, frame slip

struct Cameras {
  const Person& w; Rng r; bool images; Renderer R; nf::EyeTracker trk[2];
  Cameras(const Person& p, uint32_t s, bool im) : w(p), r(s), images(im), R(p.geo, {183.3, 320, 240, 0.9, 3.0}, p.eye[0], s) { R.eye(-1) = p.eye[1]; nf::EyeCfg k; k.right = true; trk[1].configure(k); }
  nf::EyeObs shoot(int e, const Look& l) {
    nf::EyeObs o; const int side = e ? -1 : 1;
    if (images) { for (int i : {1, -1}) { R.eye(i).pupil_r = l.diam / 2; R.eye(i).close = l.close; } const Frame f = R.render(side, l.g[e], l.slip); trk[e].process(f.px.data(), o); return o; }
    // Exact projection, then what track_bench measured: 0.25 px and 0.1 px of error, 1.2 % misses, 0.5 % wrong locks, more trouble under a falling lid
    const double cover = l.close + std::max(0.0, (-std::asin(l.g[e].y) / kRad - 22) * 0.02);
    if (l.close > 0.55 || r.P(0.012 + (cover > 0.3 ? 0.3 : 0))) { o.why = 5; return o; }
    const nf::EyeParams& q = w.p[e]; const V3 g = l.g[e]; const double m = side, az = std::atan2(m * g.x, g.z) / kRad, el = std::asin(g.y) / kRad; const float s[3] = {float(m * l.slip.x), float(l.slip.y), float(l.slip.z)}; float h[6];
    nf::projectEye(q, float(az + q.kh), float(el - q.kv), s, float(l.diam / 2), h);
    const double extra = w.extra_shift * (l.diam - 4) * 7.5, *b = w.wob[e]; double np = 0.2 + 0.25 * (cover > 0.15), wx = 0, wy = 0, size = 1 + r.N(0.012);     // size error of good fits, and of wrong ones (track.csv)
    if (r.P(0.005)) { const double a = r.U(0, 6.28), d = r.U(2, 6); wx = d * std::cos(a); wy = d * std::sin(a); size *= r.P(.5) ? 1 + 0.02 * d : 1 - 0.02 * d; }
    h[0] += float(0.13 * extra + wx + r.N(np) + 0.12 * std::sin(az * 0.15 + b[0]) + 0.12 * std::sin(el * 0.13 + b[1])); h[1] += float(0.81 * extra + wy + r.N(np) + 0.12 * std::sin(az * 0.14 + b[2]) + 0.12 * std::sin(el * 0.16 + b[3]));
    for (int i = 2; i < 6; ++i) h[i] += float(r.N(0.1));
    o.valid = true; o.conf = 0.9f; o.seen = 3; o.glints = 2; o.contrast = 45; o.arc = 1; o.major = nf::pupilMajor(q, float(az + q.kh), float(el - q.kv), s, float(l.diam / 2)) * float(size); o.turn = nf::Turn::of(e, 0);
    auto put = [&](const float* c, float& x, float& y) { o.turn.back(c[0], c[1], x, y); x += 159.5f; y += 119.5f; }; put(h, o.px, o.py); put(h + 2, o.ax, o.ay); put(h + 4, o.bx, o.by); o.gx = 0.5f * (o.ax + o.bx); o.gy = 0.5f * (o.ay + o.by);
    return o;
  }
};

static V3 eyeAt(const Person& w, int e) { return {(e ? -0.5 : 0.5) * w.geo.pd * 1e-3, 0, -0.0135}; }

// One random session: where the wearer looks, when, and how the eyes get there
struct Session {
  struct Fix { double t0, t1; V3 p; double d; int id; double move; }; std::vector<Fix> f; struct Blink { double t; }; std::vector<double> blinks; double T, slip_t; V3 slip; std::vector<V3> jit; std::vector<double> pup;
  Session(const Room& room, Rng& r, double minutes, double slip_mm) : T(minutes * 60) {
    double t = 0; int last = -1;
    while (t < T) {
      const double x = r.U(0, 1); int id = x < 0.27 ? 0 : x < 0.50 ? 1 : x < 0.68 ? 2 : x < 0.80 ? 3 : 4; if (id == last && r.P(0.8)) continue;
      const int same = id == last ? 1 : 0; last = id; const Panel& q = room.p[id]; const int inside = 1 + int(r.U(0, 3.999)) * (same ? 0 : 1);     // a few glances at the same thing: reading, a face
      for (int k = 0; k < inside; ++k) {
        V3 p; double d;
        if (id == 4) { int h; do { const V3 u = dir(r.U(-14, 14), r.U(-14, 6)); d = room.hit({0, 0, 0}, u, h, false); p = u * d; } while (h != 4); }
        else { p = q.c + q.ux * (r.U(-.38, .38) * std::min(q.w, 0.5)) + q.uy * (r.U(-.40, .40) * std::min(q.h, 0.4)); if (id == 3) p = unit(p) * 60; }
        d = len(p); const double dw = std::min(6.0, 0.35 + std::exp(r.N(0.7) - 0.1)); f.push_back({t, t + dw, p, 1 / d, id, 0}); t += dw;
      }
    }
    for (t = r.U(1, 4); t < T; t += r.U(1.5, 6.5)) blinks.push_back(t);
    slip_t = slip_mm > 0 ? T / 2 : 1e9; const V3 u = unit({r.N(.5), -1, r.N(.5) + .3}); slip = u * slip_mm;
    V3 j; double q = 4; for (double s = 0; s < T + 1; s += 0.01) { j.x += -j.x * 0.02 + r.N(0.02); j.y += -j.y * 0.02 + r.N(0.02); jit.push_back(j); q += (4 - q) * 0.0005 + r.N(0.02); pup.push_back(std::max(2.2, std::min(6.8, q))); }
  }
  size_t at_(double t, size_t from) const { while (from + 1 < f.size() && f[from].t1 <= t) ++from; return from; }
  Look look(const Person& w, double t, size_t i) const {
    Look l; const Fix &b = f[i], &a = f[i ? i - 1 : 0]; double A[2][2], B[2][2];
    for (int e = 0; e < 2; ++e) { const V3 u = a.p - eyeAt(w, e), v = b.p - eyeAt(w, e); A[e][0] = std::atan2(u.x, u.z) / kRad; A[e][1] = std::atan2(u.y, std::hypot(u.x, u.z)) / kRad; B[e][0] = std::atan2(v.x, v.z) / kRad; B[e][1] = std::atan2(v.y, std::hypot(v.x, v.z)) / kRad; }
    const double amp = std::hypot(0.5 * (B[0][0] + B[1][0] - A[0][0] - A[1][0]), 0.5 * (B[0][1] + B[1][1] - A[0][1] - A[1][1])), D = 0.021 + 0.0022 * amp, x = std::min(1.0, (t - b.t0) / D), s = x * x * x * (10 - 15 * x + 6 * x * x);     // main sequence, minimum jerk
    const double part = amp > 2 ? 0.6 : 0.15, v = part * s + (1 - part) * (1 - std::exp(-(t - b.t0) / 0.13));                                    // vergence: partly with the saccade, the rest slowly
    const V3 j = jit[std::min(jit.size() - 1, size_t(t * 100))];
    for (int e = 0; e < 2; ++e) { const double c0 = 0.5 * (A[0][0] + A[1][0]), c1 = 0.5 * (B[0][0] + B[1][0]), h0 = A[e][0] - c0, h1 = B[e][0] - c1, el = A[e][1] + (B[e][1] - A[e][1]) * s; l.g[e] = dir(c0 + (c1 - c0) * s + h0 + (h1 - h0) * v + j.x, el + j.y); }
    l.diam = std::max(2.0, pup[std::min(pup.size() - 1, size_t(t * 100))] - 0.25 * b.d); l.close = 0;
    for (double q : blinks) if (t > q && t < q + 0.25) { const double z = t - q; l.close = std::max(l.close, z < 0.07 ? z / 0.07 : z < 0.11 ? 1 : 1 - (z - 0.11) / 0.14); }
    if (t > slip_t) l.slip = slip;
    return l;
  }
};

static bool calibrate(const Person& w, Cameras& cam, Rng& r, nf::GazeCal& c) {
  static const double P[5][3] = {{3, 0, 0}, {.4, 0, -5}, {.5, 0, -24}, {.5, 14, -10}, {.5, -14, -10}}; nf::CalPoint cp[5];
  for (int i = 0; i < 5; ++i) {
    const V3 t = at(P[i][0], P[i][1], P[i][2]), d = t - kTof; nf::EyeMean m[2]; const double vx = r.N(.3), vy = r.N(.3); Look l; l.diam = 4 + r.N(.4); l.close = 0;
    for (int e = 0; e < 2; ++e) { const V3 g = unit(t - eyeAt(w, e)); l.g[e] = unit(rotY(g, vx + r.N(.1)) + V3{0, vy * kRad, 0}); }
    for (int k = 0; k < 20; ++k) for (int e = 0; e < 2; ++e) m[e].add(cam.shoot(e, l));
    cp[i].v = {m[0].mean(), m[1].mean()}; cp[i].u = float(3.5 + std::atan2(d.x, d.z) / kRad / 5.625 + r.N(.15)); cp[i].w = float(3.5 - (std::atan2(d.y, std::hypot(d.x, d.z)) / kRad - kPitch) / 5.625 + r.N(.15)); cp[i].dioptres = float(1 / P[i][0] * (1 + r.N(.02)));
  }
  return nf::solveGaze(cp, 5, float(w.geo.pd), float(kPitch), c);
}

// ---------------------------------------------------------------- one run
struct Score {
  double e2 = 0, n = 0, in25 = 0, verg2 = 0, nv = 0; std::vector<double> ttf; int never = 0, wrong = 0, moves = 0, changes = 0; double minutes = 0;
  double by[5] = {}, nby[5] = {}; std::vector<double> t_sac, t_blink; int false_sac = 0, missed_blink = 0, blinks = 0; int far_off = 0; double set2 = 0, nset = 0, setin = 0, sby[5] = {}, snby[5] = {};
  void add(const Score& o) { e2 += o.e2; n += o.n; in25 += o.in25; verg2 += o.verg2; nv += o.nv; ttf.insert(ttf.end(), o.ttf.begin(), o.ttf.end()); never += o.never; wrong += o.wrong; moves += o.moves; changes += o.changes; minutes += o.minutes; for (int i = 0; i < 5; ++i) { by[i] += o.by[i]; nby[i] += o.nby[i]; } t_sac.insert(t_sac.end(), o.t_sac.begin(), o.t_sac.end()); t_blink.insert(t_blink.end(), o.t_blink.begin(), o.t_blink.end()); false_sac += o.false_sac; missed_blink += o.missed_blink; blinks += o.blinks; far_off += o.far_off; set2 += o.set2; nset += o.nset; setin += o.setin; for (int i = 0; i < 5; ++i) { sby[i] += o.sby[i]; snby[i] += o.snby[i]; } }
};
static double pct(std::vector<double> v, double p) { if (v.empty()) return 0; std::sort(v.begin(), v.end()); return v[size_t(p * (v.size() - 1))]; }
static double g_on=1.667,g_off=1.25,g_sw=0.05; struct Two{double n=0,badfar=0,badnear=0;int sw=0,wrong=0,need=0,miss=0;std::vector<double> t;double minutes=0;} g2;
static float g_snap = -1;                 // --snap ms: try another value
struct Setup { nf::FuseMode mode; bool learn; double mm_s, klux; int blind_eye; bool uncal; };   // blind_eye: 0, 1 or -1 (none)

static Score run(const Room& room, const Person& w, const Session& s, const nf::GazeCal& cal, const Setup& u, uint32_t seed, bool images, FILE* trace) {
  Cameras cam(w, seed, images); Rng r(seed + 1); nf::GazeEstimator gaze; gaze.setCal(cal); nf::Fusion fus; fus.setMode(u.mode); fus.cfg().learn = u.learn; nf::FocusController foc; foc.setMode(u.mode); if (g_snap >= 0) foc.cfg().snap_ms = g_snap;
  nf::AxisCfg ac; ac.pitch_mm = float(u.mm_s * ac.full_steps * ac.gear / ac.pps_max); nf::Axis ax(ac); ax.setPosition(0); nf::OpticsCal opt; opt.far_d = 0; opt.near_d = 2.5f; opt.near_mm = 3.0f;
  nf::TofFrame tof, tof_next; double tof_ready = 1e9; bool have = false; struct Shot { double ready; int e; nf::EyeObs o; double t; } shot[2] = {{1e9, 0, {}, 0}, {1e9, 1, {}, 0}};     // the delay is longer than the 16.7 ms between frames
  nf::SwitchCfg swc; swc.near_d=float(g_on); swc.far_d=float(g_off); nf::NearSwitch nsw(swc); bool nearS=false,effS=false; double t_cmd=-9; bool wt=false; double t_need=0; bool kind=false; int id0=-1; Score sc; size_t i = 0; double last_blink = -9, last_change = -9, ok_since = -1; bool waiting = false; int cam_n = 0, tof_n = 0; double lens = 0; size_t sac_i = 0, bl_i = 0; nf::GazeEvent ev = nf::GazeEvent::kLost; nf::FusionOut fo; const double lag = 0.020;
  for (long ms = 0; ms < long(s.T * 1000); ++ms) {
    const double t = ms * 1e-3; const size_t j = s.at_(t, i);
    if (j != i) { const double dd = std::fabs(s.f[j].d - s.f[i].d); if (waiting) ++sc.never; waiting = false; i = j; if (dd > 0.3) { waiting = true; last_change = t; ok_since = -1; ++sc.changes; } sac_i = j; }
    if (t >= cam_n / 60.0) { const int e = cam_n & 1; shot[e] = {t + lag, e, u.blind_eye == e ? nf::EyeObs() : cam.shoot(e, s.look(w, t, i)), t}; ++cam_n; }
    if (t >= tof_n / 15.0) { tof_next = depth(room, u.klux, r, t); tof_ready = t + 0.066; ++tof_n; }          // integrates for most of a frame, then I2C
    if (t >= tof_ready) { tof = tof_next; have = true; tof_ready = 1e9; }
    for (Shot& q : shot) if (t >= q.ready) {
      q.ready = 1e9; const nf::GazeState& g = gaze.push(q.e, int64_t(q.t * 1e6), q.o); nf::FusionIn in; in.t_us = g.t_us; in.gaze = g; in.tof = have ? &tof : nullptr; fo = fus.update(in);
      const float before = foc.out().lens_d; const nf::FocusOut& o = foc.update(g.t_us, g, fo);
      if (o.changed) { ax.moveTo(opt.mm(o.lens_d)); if (o.state != nf::FocusState::kSafe) { ++sc.moves; const double D = std::min(2.5, s.f[i].d); if (t - s.f[i].t0 > 0.3 && std::fabs(o.lens_d - D) > std::fabs(before - D) + 0.1) ++sc.wrong; } }
      if (g.usable() && g.s_verg < 5 && t - s.f[i].t0 > 0.5) { const double e = g.p_verg - s.f[i].d; sc.verg2 += e * e; ++sc.nv; sc.far_off += std::fabs(e) > 0.6; }
      // event latency: from the true start to the first frame that says so
      if (g.event == nf::GazeEvent::kSaccade && ev != g.event) { const double dt = t - s.f[i].t0; if (dt < 0.15) sc.t_sac.push_back(dt); else ++sc.false_sac; }
      if (g.event == nf::GazeEvent::kBlink && ev != g.event) { double best = 9; for (double b : s.blinks) if (t >= b && t - b < 0.3) best = t - b; if (best < 9 && t - last_blink > 0.3) { sc.t_blink.push_back(best); last_blink = t; } }
      ev = g.event;
    }
    if (u.mm_s > 0) for (int k = 0; k < 20; ++k) ax.tick();
    { const bool b=nearS; nsw.update(int64_t(t*1e6)+1, foc.out().lens_d); nearS=nsw.near(); const double TD=s.f[i].d;          // the class that runs in the glasses
      if(nearS!=b){ ++g2.sw; t_cmd=t; const bool okb = b? TD>0.75 : TD<1.67, oka = nearS? TD>0.75 : TD<1.67; if(okb&&!oka && t-s.f[i].t0>0.3) ++g2.wrong; }
      if(t-t_cmd>=g_sw) effS=nearS;
      const bool bad = effS? TD<0.75 : TD>1.67;            // near state cannot see past 1.33 m sharply; far state asks more than 1.67 D from the eye
      if(t>2 && t-s.f[i].t0>1.0){ ++g2.n; if(bad){ if(effS) ++g2.badfar; else ++g2.badnear; } }
      if(bad&&!wt&&t>2){ wt=true; t_need=t; kind=effS; id0=s.f[i].id; ++g2.need; } else if(wt&&bad&&kind!=effS){ kind=effS; }
      if(wt && !bad && s.f[i].id!=id0){ wt=false; ++g2.miss; }
      if(wt && !bad){ g2.t.push_back(t-t_need); wt=false; } }
    lens = opt.dioptres(ax.mm()); const double D = std::min(2.5, s.f[i].d), e = lens - D; (void)bl_i; (void)sac_i;
    if (t > 2) { sc.e2 += e * e; ++sc.n; sc.in25 += std::fabs(e) < 0.25; sc.by[s.f[i].id] += e * e; ++sc.nby[s.f[i].id]; }
    if (t > 2 && t - last_change > 1.0) { sc.set2 += e * e; ++sc.nset; sc.setin += std::fabs(e) < 0.25; sc.sby[s.f[i].id] += e * e; ++sc.snby[s.f[i].id]; }
    if (waiting) { if (std::fabs(e) < 0.25) { if (ok_since < 0) ok_since = t; if (t - ok_since > 0.1) { sc.ttf.push_back(ok_since - last_change); waiting = false; } } else ok_since = -1; }
    if (trace && ms % 10 == 0) fprintf(trace, "%.2f,%.3f,%.3f,%.3f,%.3f,%.3f,%d,%d,%.3f,%s\n", t, D, foc.out().lens_d, lens, gaze.state().s_verg < 5 ? gaze.state().p_verg : -1, fo.p_tof, int(gaze.state().event), fo.source, fo.slip_bias, room.p[s.f[i].id].name);
  }
  if (waiting) ++sc.never;
  sc.blinks = int(s.blinks.size()); sc.minutes = s.T / 60; return sc;
}

int main(int argc, char** argv) {
  int seeds = 12; double minutes = 4, mm = 4.5; bool images = false; std::string out = "results";
  for (int i = 1; i < argc; ++i) { const std::string a = argv[i]; if (a == "--images") images = true; else if (i + 1 < argc) { if (a == "--seeds") seeds = atoi(argv[++i]); else if (a == "--minutes") minutes = atof(argv[++i]); else if (a == "--mm_s") mm = atof(argv[++i]); else if (a == "--out") out = argv[++i]; else if (a == "--on") g_on=atof(argv[++i]); else if (a == "--off") g_off=atof(argv[++i]); else if (a == "--sw") g_sw=atof(argv[++i]); else if (a == "--snap") g_snap = float(atof(argv[++i])); } }
  const Room room; const auto A = nf::FuseMode::kAssociate, L = nf::FuseMode::kList;
  struct Case { const char* name; double slip, klux, mm_s; int blind; bool uncal; }; std::vector<Case> cs = {
    {"indoor", 0, 0, mm, -1, false}, {"indoor, 1 mm slip half way", 1, 0, mm, -1, false}, {"5 klux", 0, 5, mm, -1, false}, {"left eye not tracked", 0, 0, mm, 0, false}, {"never calibrated", 0, 0, mm, -1, true},
    {"slider 1.25 mm/s", 0, 0, 1.25, -1, false}, {"slider 12 mm/s", 0, 0, 12, -1, false}, {"slider 25 mm/s", 0, 0, 25, -1, false}};
  { auto c0=cs; cs={c0[0],c0[1],c0[2],c0[3],c0[4]}; }
  FILE* csv = fopen((out + (images ? "/scene_images.csv" : "/scene.csv")).c_str(), "w"); if (!csv) { printf("cannot write to %s\n", out.c_str()); return 1; }
  fprintf(csv, "case,system,seeds,minutes,slider_mm_s,focus_rms_D,within_0p25_pct,ttf_median_s,ttf_p90_s,never_pct,wrong_per_min,moves_per_min,verg_rms_D,settled_rms_D,settled_within_0p25_pct,rms_phone,rms_laptop,rms_person,rms_window,rms_wall\n");
  printf("%-28s %-16s %7s %7s | %7s %7s | %7s %7s %6s %6s %6s %6s | settled rms: phone laptop person window wall\n", "case", "system", "rms D", "<0.25", "settled", "<0.25", "median s", "90 % s", "never", "wrong", "moves", "verg D");
  for (const Case& c : cs) {
    struct Sys { const char* n; nf::FuseMode m; bool learn; } sys[3] = {{"ours", A, true}, {"ours, no re-zero", A, false}, {"V2 list", L, false}};
    for (const Sys& y : sys) { if(!(y.m==A&&y.learn)) continue;
      Score tot; int refused = 0; g2=Two();
      for (int k = 0; k < seeds; ++k) {
        Rng r(1000 + k); const Person w(r); Cameras cc(w, 77 + k, images); nf::GazeCal cal; if (c.uncal) cal = nf::nominalGaze(float(w.geo.pd), float(kPitch)); else if (!calibrate(w, cc, r, cal)) { ++refused; continue; }
        Rng q(5000 + k); const Session s(room, q, minutes, c.slip); FILE* tr = nullptr;
        if (k == 0 && &c == &cs[0] && y.learn == (y.m == A) && !images) { tr = fopen((out + (y.m == A ? "/trace_ours.csv" : "/trace_list.csv")).c_str(), "w"); fprintf(tr, "t,true_D,cmd_D,lens_D,p_verg,p_tof,event,source,bias,target\n"); }
        tot.add(run(room, w, s, cal, {y.m, y.learn, c.mm_s, c.klux, c.blind, c.uncal}, 300 + k, images, tr)); if (tr) fclose(tr);
      }
      printf("TWO  switches %.1f/min  wrong %.2f/min  right state %.2f %% (blurred far %.2f %%, blurred near %.2f %%)  time to sharp median %.2f s, 90 %% %.2f s  never %d of %d\n", g2.sw/tot.minutes, g2.wrong/tot.minutes, 100-100*(g2.badfar+g2.badnear)/g2.n, 100*g2.badfar/g2.n, 100*g2.badnear/g2.n, pct(g2.t,.5), pct(g2.t,.9), g2.miss, g2.need); const double rms = std::sqrt(tot.e2 / tot.n), in = 100 * tot.in25 / tot.n, med = pct(tot.ttf, .5), p90 = pct(tot.ttf, .9), nev = 100. * tot.never / std::max(1, tot.changes), wr = tot.wrong / tot.minutes, mv = tot.moves / tot.minutes, vg = std::sqrt(tot.verg2 / std::max(1., tot.nv)); double b[5]; for (int i = 0; i < 5; ++i) b[i] = std::sqrt(tot.sby[i] / std::max(1., tot.snby[i])); const double st = std::sqrt(tot.set2 / std::max(1., tot.nset)), si = 100 * tot.setin / std::max(1., tot.nset);
      printf("%-28s %-16s %7.3f %6.1f%% | %7.3f %6.1f%% | %7.2f %7.2f %5.0f%% %6.2f %6.1f %6.3f | %.2f %.2f %.2f %.2f %.2f%s\n", c.name, y.n, rms, in, st, si, med, p90, nev, wr, mv, vg, b[0], b[1], b[2], b[3], b[4], refused ? "  (calibrations refused)" : ""); fflush(stdout);
      fprintf(csv, "%s,%s,%d,%.1f,%.2f,%.4f,%.2f,%.3f,%.3f,%.2f,%.3f,%.2f,%.4f,%.4f,%.2f,%.3f,%.3f,%.3f,%.3f,%.3f\n", c.name, y.n, seeds, minutes, c.mm_s, rms, in, med, p90, nev, wr, mv, vg, st, si, b[0], b[1], b[2], b[3], b[4]);
      if (&c == &cs[0] && y.learn) {
        printf("    events: saccade flagged after %.0f ms (median), %.0f ms (90 %%), %d extra flags per minute; blink held after %.0f ms, %.0f ms, %zu of %d seen. Vergence off by more than 0.6 D in %.2f %% of steady frames\n", 1e3 * pct(tot.t_sac, .5), 1e3 * pct(tot.t_sac, .9), int(tot.false_sac / tot.minutes + .5), 1e3 * pct(tot.t_blink, .5), 1e3 * pct(tot.t_blink, .9), tot.t_blink.size(), tot.blinks, 100. * tot.far_off / std::max(1., tot.nv));
        FILE* j = fopen((out + "/events.json").c_str(), "w"); if (j && !images) { fprintf(j, "{\"saccade_ms_median\": %.0f, \"saccade_ms_p90\": %.0f, \"blink_ms_median\": %.0f, \"blink_ms_p90\": %.0f, \"blinks_seen\": %zu, \"blinks\": %d, \"extra_saccade_flags_per_min\": %.2f}\n", 1e3 * pct(tot.t_sac, .5), 1e3 * pct(tot.t_sac, .9), 1e3 * pct(tot.t_blink, .5), 1e3 * pct(tot.t_blink, .9), tot.t_blink.size(), tot.blinks, tot.false_sac / tot.minutes); } if (j) fclose(j);
      }
    }
  }
  fclose(csv);
}
