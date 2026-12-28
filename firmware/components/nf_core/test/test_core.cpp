// Unit tests for nf_core. One file, no framework: `make test` in sim/. Eye pictures come from sim/eye_render.h, whose exact
// projection is the reference.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include <vector>
#include "eye_render.h"
#include "nf_cam_ae.h"
#include "nf_focus.h"
#include "nf_fusion.h"
#include "nf_gaze.h"
#include "nf_motion.h"
#include "nf_proto.h"
#include "nf_rules.h"
#include "nf_switch.h"

static int g_fail = 0, g_checks = 0; static const char* g_name = "";
#define CHECK(x, ...) do { ++g_checks; if (!(x)) { ++g_fail; printf("  FAIL %s, line %d: %s  ", g_name, __LINE__, #x); printf(" " __VA_ARGS__); puts(""); } } while (0)
using namespace nf;
static std::mt19937 rng(11);
static float U(float a, float b) { return std::uniform_real_distribution<float>(a, b)(rng); }
static float N(float s) { return std::normal_distribution<float>(0, 1)(rng) * s; }

// ------------------------------------------------------------------------------------------------ ellipse
static void conic(float a, float b, float th, float* s) { const float c = std::cos(th), z = std::sin(th), r = b * b / (a * a); s[0] = (c * c * r + z * z) / (1 + r); s[1] = 2 * c * z * (r - 1) / (1 + r); }
static void tEllipse() {
  float worst = 0, noisy = 0, cut = 0; int found = 0;
  for (int k = 0; k < 400; ++k) {
    const float a = U(9, 38), b = a * U(0.5f, 0.97f), th = U(-1.5f, 1.5f), cx = U(60, 200), cy = U(60, 180); float x[64], y[64], s[2]; conic(a, b, th, s);
    auto put = [&](float noise) { for (int i = 0; i < 64; ++i) { const float t = 6.28319f * i / 64, p = a * std::cos(t), q = b * std::sin(t); x[i] = cx + p * std::cos(th) - q * std::sin(th) + N(noise); y[i] = cy + p * std::sin(th) + q * std::cos(th) + N(noise); } };
    Ellipse e; uint64_t m = 0;
    put(0); CHECK(fitEllipse(x, y, 64, e, m)); worst = std::max({worst, std::hypot(e.x - cx, e.y - cy), std::fabs(e.a - a), std::fabs(e.b - b)});
    put(0.2f); CHECK(fitEllipse(x, y, 64, e, m, s, 0.2f)); noisy += (e.x - cx) * (e.x - cx) + (e.y - cy) * (e.y - cy);
    // A straight lid hides a third of the outline: those rays end on the lid instead
    put(0.15f); const float n = U(0, 6.28f), c = std::cos(n), z = std::sin(n), ext = std::hypot(a * std::cos(n - th), b * std::sin(n - th)), d = 0.45f * ext;
    for (int i = 0; i < 64; ++i) { const float h = (x[i] - cx) * c + (y[i] - cy) * z; if (h > d) { const float f = d / h; x[i] = cx + (x[i] - cx) * f; y[i] = cy + (y[i] - cy) * f; } }
    if (fitEllipse(x, y, 64, e, m, s, 1.f)) { const float er = std::hypot(e.x - cx, e.y - cy); if (er < 1.5f) { ++found; cut += er * er; } }
  }
  noisy = std::sqrt(noisy / 400); cut = std::sqrt(cut / found);
  CHECK(worst < 0.02f, "%.4f", worst); CHECK(noisy < 0.06f, "%.3f", noisy); CHECK(found >= 390, "%d of 400", found); CHECK(cut < 0.25f, "%.3f", cut);
  printf("  exact %.4f px, 0.2 px noise %.3f px, a third behind a lid %.3f px (%d of 400)\n", worst, noisy, cut, found);
  float x[64] = {}, y[64] = {}; Ellipse e; uint64_t m; CHECK(!fitEllipse(x, y, 64, e, m)); CHECK(!fitEllipse(x, y, 5, e, m));
  for (int i = 0; i < 64; ++i) x[i] = float(i);
  CHECK(!fitEllipse(x, y, 64, e, m));                                                      // a line
}

// ------------------------------------------------------------------------------------------------ tracker
static const sim::Camera kCamera{183.3, 320, 240, 0.9, 3.0};
static void tTracker() {
  struct G { int side; double az, el, r; int kind; } g[] = {{1, 0, 0, 2, 0}, {-1, 0, 0, 2, 0}, {1, 12, -8, 1.2, 0}, {-1, -12, -20, 1.5, 0}, {1, -12, 3, 3.2, 0}, {-1, 10, -15, 3.4, 0}, {1, 0, -25, 2, 0}, {-1, 5, -10, 2, 1}, {1, -5, -10, 2.5, 2}, {-1, 0, -5, 2, 3}, {1, 8, -12, 1.5, 4}, {-1, 0, -18, 2.4, 5}};
  double e2 = 0, g2 = 0; int n = 0;
  for (auto& q : g) {
    sim::Eye e; if (q.kind == 1) e.iris_level = 38; if (q.kind == 2) e = sim::mascara(e); if (q.kind == 3) e.sclera_gain = 1.8; if (q.kind == 5) e.close = 0.3; e.pupil_r = q.r;
    sim::Renderer R({}, kCamera, e, uint32_t(5 + n)); if (q.kind == 4) R.light().gain = 0.55; EyeCfg c; c.right = q.side < 0; EyeTracker t(c); EyeObs o;
    const sim::V3 d = sim::dir(q.az, q.el); const sim::Frame f = R.render(q.side, d); const sim::Truth u = R.truth(q.side, d); const bool ok = t.process(f.px.data(), o); const double err = std::hypot(o.px - u.px, o.py - u.py);
    CHECK(ok, "golden %d", n); CHECK(err < 0.9, "golden %d: %.2f px", n, err); CHECK(o.glints == 2 && std::hypot(o.ax - u.ax, o.ay - u.ay) < 0.5 && std::hypot(o.bx - u.bx, o.by - u.by) < 0.5, "golden %d glints", n); e2 += err * err; g2 += std::pow(o.ax - u.ax, 2) + std::pow(o.ay - u.ay, 2); ++n;
  }
  printf("  %d golden pictures: pupil %.2f px rms, glint %.2f px rms\n", n, std::sqrt(e2 / n), std::sqrt(g2 / n));
  { sim::Eye e; e.close = 1.25; sim::Renderer R({}, kCamera, e); EyeTracker t; EyeObs o; for (int i = 0; i < 6; ++i) CHECK(!t.process(R.render(1, sim::dir(-10 + 4 * i, -10)).px.data(), o), "closed lid taken for a pupil"); }
  std::vector<uint8_t> im(320 * 240); EyeTracker t; EyeObs o; int fooled = 0;
  for (int k = 0; k < 200; ++k) { const int m = k % 4; for (size_t i = 0; i < im.size(); ++i) im[i] = m == 0 ? uint8_t(k) : m == 1 ? uint8_t(rng()) : m == 2 ? uint8_t(80 + int(rng() % 20)) : uint8_t((i / 320 / (3 + k % 9) + i % 320 / (3 + k % 7)) & 1 ? 200 : 20); fooled += t.process(im.data(), o); }
  CHECK(fooled == 0, "%d of 200 pictures without an eye accepted", fooled);
}
static void tOrient() {
  // The sensor may sit in the module any way round: every quarter turn, plain and mirrored, must be recognised and then tracked
  for (int right = 0; right < 2; ++right) for (int q = 0; q < 4; ++q) for (int mir = 0; mir < 2; ++mir) {
    sim::Geometry g; g.roll_deg += 90 * q; sim::Renderer R(g, kCamera, sim::Eye(), 9); OrientCheck ck; EyeTracker scratch; EyeCfg c; c.right = right; const int side = right ? -1 : 1; std::vector<sim::Frame> f;
    for (int i = 0; i < 4; ++i) { f.push_back(R.render(side, sim::dir(-9 + 6 * i, -4 - 5 * i))); if (mir) for (int y = 0; y < 240; ++y) std::reverse(f[i].px.begin() + y * 320, f[i].px.begin() + (y + 1) * 320); ck.push(scratch, c, f[i].px.data()); }
    CHECK(ck.sure(), "right %d turn %d mirror %d: %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f", right, q, mir, ck.score(0), ck.score(1), ck.score(2), ck.score(3), ck.score(4), ck.score(5), ck.score(6), ck.score(7)); if (!q && !mir) CHECK(ck.best() == 0);
    c.orient = uint8_t(ck.best()); EyeTracker t(c); const GazeCal cal = nominalGaze(63, -13); EyeObs o;
    for (int i = 0; i < 4; ++i) { SlipState s; s.reset(); CHECK(t.process(f[i].px.data(), o)); const EyeFix x = solveEye(cal, right, sampleOf(o), s); CHECK(x.ok && std::hypot(x.a.az - (-9 + 6 * i), x.a.el - (-4 - 5 * i)) < 1.5f, "gaze %.1f %.1f", x.a.az, x.a.el); }
    if (q || mir) { c.orient = 0; EyeTracker w(c); int ok = 0; for (auto& p : f) ok += w.process(p.px.data(), o); CHECK(ok <= 1, "wrong orientation still tracks (%d)", ok); }
  }
}

// ------------------------------------------------------------------------------------------------ calibration
static EyePairVec project(const EyeParams* p, sim::V3 target_mm, const float* slip, float r, float np, float ng, double pd) {
  EyePairVec v;
  for (int e = 0; e < 2; ++e) {
    const double m = e ? -1 : 1, x = m * target_mm.x - 0.5 * pd, y = target_mm.y, z = target_mm.z + 13.5; const float s[3] = {float(m * slip[0]), slip[1], slip[2]}; float h[6]; EyeSample& q = e ? v.r : v.l;
    const float az = float(std::atan2(x, z) / sim::kRad) + p[e].kh, el = float(std::atan2(y, std::hypot(x, z)) / sim::kRad) - p[e].kv; projectEye(p[e], az, el, s, r, h);
    q.p[0] = h[0] + N(np); q.p[1] = h[1] + N(np); q.a[0] = h[2] + N(ng); q.a[1] = h[3] + N(ng); q.b[0] = h[4] + N(ng); q.b[1] = h[5] + N(ng); q.seen = 3; q.major = pupilMajor(p[e], az, el, s, r) * (1 + N(.01f));
  }
  return v;
}
static CalPoint look(const EyeParams* p, double d, double az, double el, float np) {
  const float z[3] = {}; const sim::V3 t = sim::at(d, az, el), s = t - sim::V3{0, 0.0145, 0.016}; CalPoint c; c.v = project(p, t * 1000, z, 2, np, np / 3, 63);
  c.u = float(3.5 + std::atan2(s.x, s.z) / sim::kRad / 5.625); c.w = float(3.5 - (std::atan2(s.y, std::hypot(s.x, s.z)) / sim::kRad + 13) / 5.625); c.dioptres = float(1 / d); return c;
}
static void tCalib() {
  double worst = 0, sum = 0; int n = 0;                                                    // model against ray tracer
  for (int side : {1, -1}) for (double r : {1., 2.2, 3.5}) for (double az = -15; az <= 15; az += 10) for (double el = -28; el <= 5; el += 11) {
    sim::Eye e; e.pupil_r = r; sim::Renderer R({}, kCamera, e); const sim::V3 sl{.5, -1, .4}; const sim::Truth t = R.truth(side, sim::dir(az, el), sl); const float s[3] = {float(side * sl.x), float(sl.y), float(sl.z)}; float h[6];
    projectEye(EyeParams(), float(side * std::atan2(t.optical.x, t.optical.z) / sim::kRad), float(std::asin(t.optical.y) / sim::kRad), s, float(r), h);
    const double v[6] = {side * (t.px - 159.5), t.py - 119.5, side * (t.ax - 159.5), t.ay - 119.5, side * (t.bx - 159.5), t.by - 119.5}; for (int i = 0; i < 6; ++i) { worst = std::max(worst, std::fabs(h[i] - v[i])); sum += (h[i] - v[i]) * (h[i] - v[i]); ++n; }
  }
  CHECK(std::sqrt(sum / n) < 0.15 && worst < 1.0, "model %.3f px rms, %.2f worst", std::sqrt(sum / n), worst);
  EyeParams p[2]; double e0 = 0, e1 = 0, es = 0; int cases = 0, tries = 0;
  static const double L[5][3] = {{3, 0, 0}, {.4, 0, -5}, {.5, 0, -24}, {.5, 14, -10}, {.5, -14, -10}};
  for (int k = 0; k < 20; ++k) {
    for (int e = 0; e < 2; ++e) { p[e] = EyeParams(); p[e].kh += N(1.2f); p[e].kv += N(.8f); p[e].rc += N(.15f); p[e].dc += N(.25f); p[e].cam[0] = N(.6f); p[e].cam[1] = N(.6f); p[e].cam[2] = N(.6f); p[e].f = 1 + N(.006f); }
    CalPoint c[5]; for (int i = 0; i < 5; ++i) c[i] = look(p, L[i][0], L[i][1], L[i][2], 0.05f);
    GazeCal g; CHECK(solveGaze(c, 5, 63, -13, g), "%.2f px %.2f cells %.2f D", g.rms_px, g.rms_cell, g.rms_d); if (!g.ok()) continue;
    for (int s = 0; s < 2; ++s) {
      const float sl[3] = {s * N(.5f), s * -1.f, s * .4f}; SlipState st; st.reset(1); const sim::V3 t = sim::at(U(.4f, 3), U(-12, 12), U(-25, 4)); EyeFix l, r; for (int i = 0; i < 12; ++i) { const EyePairVec v = project(p, t * 1000, sl, 2, .2f, .08f, 63); l = solveEye(g, false, v.l, st); r = solveEye(g, true, v.r, st); }
      const EyePairVec v = project(p, t * 1000, sl, 2, 0, 0, 63); l = solveEye(g, false, v.l, st); r = solveEye(g, true, v.r, st); const double e = vergence(g, l.a, r.a) - 1 / sim::len(t); CHECK(l.ok && r.ok); (s ? e1 : e0) += e * e; ++tries;
      if (s) for (int i = 0; i < 3; ++i) es += std::pow(st.s[i] - sl[i], 2);
    }
    ++cases;
  }
  e0 = std::sqrt(e0 / cases); e1 = std::sqrt(e1 / cases); es = std::sqrt(es / cases); CHECK(e0 < 0.10 && e1 < 0.15 && es < 0.35, "%.3f %.3f %.3f", e0, e1, es);
  printf("  %d wearers: vergence %.3f D rms, with 1.1 mm slip %.3f D, slip found to %.2f mm\n", cases, e0, e1, es);
  // Nonsense must be refused, not solved
  for (auto& q : p) q = EyeParams();
  CalPoint c[5]; GazeCal g; auto fresh = [&] { for (int i = 0; i < 5; ++i) c[i] = look(p, L[i][0], L[i][1], L[i][2], 0.05f); };
  fresh(); std::swap(c[1], c[3]); std::swap(c[1].u, c[3].u); std::swap(c[1].w, c[3].w); std::swap(c[1].dioptres, c[3].dioptres); CHECK(!solveGaze(c, 5, 63, -13, g), "looks in the wrong order");
  fresh(); for (auto& q : c) std::swap(q.v.l, q.v.r); CHECK(!solveGaze(c, 5, 63, -13, g), "eyes swapped");
  fresh(); for (auto& q : c) for (EyeSample* s : {&q.v.l, &q.v.r}) for (int i = 0; i < 2; ++i) std::swap(s->a[i], s->b[i]); CHECK(!solveGaze(c, 5, 63, -13, g), "glints swapped (picture the wrong way round)");
  fresh(); for (auto& q : c) for (EyeSample* s : {&q.v.l, &q.v.r}) { s->p[1] *= -1; s->a[1] *= -1; s->b[1] *= -1; } CHECK(!solveGaze(c, 5, 63, -13, g), "picture upside down");
  fresh(); c[2].v.l.seen = 1; CHECK(!solveGaze(c, 5, 63, -13, g)); CHECK(!solveGaze(c, 4, 63, -13, g));
}

// ------------------------------------------------------------------------------------------------ gaze events
static EyeObs obs(const EyeSample& s, bool right) { EyeObs o; o.valid = true; o.conf = .9f; o.glints = 2; o.seen = 3; o.major = s.major; o.turn = Turn::of(right, 0); auto put = [&](const float* c, float& x, float& y) { o.turn.back(c[0], c[1], x, y); x += 159.5f; y += 119.5f; }; put(s.p, o.px, o.py); put(s.a, o.ax, o.ay); put(s.b, o.bx, o.by); o.gx = .5f * (o.ax + o.bx); o.gy = .5f * (o.ay + o.by); return o; }
static void tGaze() {
  const EyeParams p[2]; GazeEstimator g; GazeCal c = nominalGaze(63, -13); c.points = 5; g.setCal(c); int64_t t = 0; const float z[3] = {}; int k = 0;
  auto feed = [&](sim::V3 at, int n, int lost = 0) { for (int i = 0; i < n; ++i) { const int e = k++ & 1; const EyePairVec v = project(p, at * 1000, z, 2, .1f, .05f, 63); g.push(e, t += 16667, lost >> e & 1 ? EyeObs() : obs(e ? v.r : v.l, e)); } return g.state(); };
  GazeState s = feed(sim::at(.4, 0, -20), 20); CHECK(s.event == GazeEvent::kFixation && s.eyes == 3 && std::fabs(s.p_verg - 2.5f) < .1f && std::fabs(s.el + 19.3f) < .5f, "%.2f D, %.1f deg", s.p_verg, s.el); CHECK(s.fixations == 1);
  s = feed(sim::at(2, 10, 0), 2); CHECK(s.event == GazeEvent::kSaccade); s = feed(sim::at(2, 10, 0), 20); CHECK(s.event == GazeEvent::kFixation && s.fixations == 2 && std::fabs(s.p_verg - .5f) < .1f && std::fabs(s.az - 10) < .6f, "%.2f", s.p_verg);
  s = feed(sim::at(2, 10, 0), 8, 3); CHECK(s.event == GazeEvent::kBlink); s = feed(sim::at(2, 10, 0), 12); CHECK(s.event == GazeEvent::kFixation && s.fixations == 2, "a blink is not a new fixation (%u)", s.fixations);
  s = feed(sim::at(2, 10, 0), 40, 3); CHECK(s.event == GazeEvent::kLost); s = feed(sim::at(2, 10, 0), 14); CHECK(s.event == GazeEvent::kFixation);
  s = feed(sim::at(2, 10, 0), 16, 1); CHECK(s.event == GazeEvent::kFixation && s.eyes == 2 && s.s_verg > 5, "right eye alone"); s = feed(sim::at(2, 10, 0), 14); CHECK(s.eyes == 3);
  const uint32_t f = s.fixations; for (int i = 0; i <= 20; ++i) s = feed(sim::at(1 / (.5 + i * .1), 10, 0), 2); s = feed(sim::at(.4, 10, 0), 20); CHECK(s.fixations > f && std::fabs(s.p_verg - 2.5f) < .15f, "slow change of distance along one line: %.2f", s.p_verg);
  // Frame jumps by 1.5 mm: found again within half a second
  const float sl[3] = {.3f, -1.4f, .5f}; for (int i = 0; i < 30; ++i) { const int e = k++ & 1; const EyePairVec v = project(p, sim::at(.4, 10, 0) * 1000, sl, 2, .1f, .05f, 63); g.push(e, t += 16667, obs(e ? v.r : v.l, e)); }
  s = g.state(); CHECK(std::fabs(s.slip[1] + 1.4f) < .3f && std::fabs(s.p_verg - 2.5f) < .2f, "slip %.2f, %.2f D", s.slip[1], s.p_verg);
}

// ------------------------------------------------------------------------------------------------ fusion truth table
static TofFrame grid(uint16_t mm) { TofFrame f; for (int i = 0; i < 64; ++i) if (mm) { f.mm[i][0] = mm; f.ok[i][0] = 1; } return f; }
static GazeState gazeAt(float col, float row, float p, int eyes = 3, float s = .15f) { static uint32_t id = 0; GazeState g; g.event = GazeEvent::kFixation; g.eyes = uint8_t(eyes); g.col = col; g.row = row; g.p_verg = p; g.par_p = eyes == 3 ? p : 0; g.s_verg = eyes == 3 ? s : 9; g.fix_frames = 20; g.fixations = ++id; g.pupil_mm = 4; return g; }
static FusionOut fuse(FuseMode m, const GazeState& g, const TofFrame* f, float age_ms = 40) { Fusion u; u.setMode(m); FusionIn in; in.t_us = 1000000; in.gaze = g; TofFrame c; if (f) { c = *f; c.t_us = in.t_us - int64_t(age_ms * 1000); in.tof = &c; } return u.update(in); }
static void tFusion() {
  const auto A = FuseMode::kAssociate, L = FuseMode::kList; FusionOut o;
  TofFrame wall = grid(3000), none = grid(0), phone = grid(3000); for (int r = 4; r < 7; ++r) for (int c = 3; c < 5; ++c) { phone.mm[r * 8 + c][0] = 390; if (c == 4) { phone.mm[r * 8 + c][1] = 3000; phone.ok[r * 8 + c][1] = 1; } }
  o = fuse(A, gazeAt(3.6f, 5, 2.4f), &phone); CHECK(o.source == kSrcBoth && std::fabs(o.add_d - 2.46f) < .08f, "phone in front of a wall: %.2f", o.add_d);
  o = fuse(L, gazeAt(3.6f, 5, 2.4f), &phone); CHECK(std::fabs(o.add_d - 2.4f) < .15f, "list, gaze right on the phone: %.2f", o.add_d);
  o = fuse(A, gazeAt(5.0f, 4.4f, 2.4f), &phone); CHECK(std::fabs(o.add_d - 2.46f) < .08f, "gaze a cell beside it: %.2f", o.add_d);
  o = fuse(L, gazeAt(5.2f, 4.4f, 2.4f), &phone); CHECK(o.add_d < 1.95f && o.add_d > 1.6f, "the list mixes phone and wall: %.2f", o.add_d);
  o = fuse(A, gazeAt(3.6f, 5, .33f), &phone); CHECK(std::fabs(o.add_d - .33f) < .1f, "looking past the phone: %.2f", o.add_d);
  o = fuse(A, gazeAt(4, 3, 2.5f), &wall); CHECK(o.source == kSrcVergence && std::fabs(o.add_d - 2.5f) < .05f, "thing too thin for the grid: %.2f", o.add_d);
  TofFrame pane = grid(1000); o = fuse(A, gazeAt(4, 3, .05f), &pane); CHECK(o.source == kSrcVergence && o.add_d < .1f, "window glass at 1 m, far view: %.2f", o.add_d);
  o = fuse(L, gazeAt(4, 3, .05f), &pane); CHECK(o.add_d > .8f, "the list focuses on the glass: %.2f", o.add_d);
  o = fuse(A, gazeAt(4, 3, .2f), &none); CHECK(o.valid && o.add_d < .1f, "sky: %.2f", o.add_d); o = fuse(A, gazeAt(4, 3, 2.3f), &none); CHECK(o.source == kSrcVergence && std::fabs(o.add_d - 2.3f) < .05f, "sunlight blinds the sensor: %.2f", o.add_d);
  o = fuse(A, gazeAt(4, -3, 1.5f), &wall); CHECK(o.source == kSrcVergence, "outside the grid"); o = fuse(A, gazeAt(4, 3, 1.5f), &wall, 400); CHECK(o.source == kSrcVergence && o.p_tof == 0, "stale depth"); o = fuse(A, gazeAt(4, 3, 1.5f), nullptr); CHECK(o.source == kSrcVergence, "no depth sensor");
  o = fuse(A, gazeAt(4, 3, 0, 1), &wall); CHECK(o.source == kSrcDepth && std::fabs(o.add_d - .33f) < .03f, "one eye, one surface: %.2f", o.add_d); o = fuse(A, gazeAt(4, 3, 0, 2), &none); CHECK(o.source == kSrcDepth && o.add_d < .3f, "one eye, nothing in range: far");
  TofFrame half = grid(3000); for (int i = 0; i < 64; ++i) if ((i & 7) < 4) half.mm[i][0] = 500; o = fuse(A, gazeAt(3.5f, 3, 0, 1), &half); CHECK(!o.valid || o.source == kSrcDepth);
  for (GazeEvent e : {GazeEvent::kBlink, GazeEvent::kSaccade, GazeEvent::kLost}) { GazeState g = gazeAt(4, 3, 1); g.event = e; o = fuse(A, g, &wall); CHECK(!o.valid && o.source == kSrcHold); }
  o = fuse(L, gazeAt(4, 3, 0), &wall); CHECK(std::fabs(o.add_d - .34f) < .02f, "the list never goes below 0.85 x 0.4 D: %.2f", o.add_d);
  o = fuse(L, gazeAt(4, 3, 2.4f), &wall); CHECK(std::fabs(o.add_d - (.7f * 2.4f + .3f * .4f)) < .01f); { TofFrame n = grid(500); o = fuse(L, gazeAt(4, 3, 1.8f), &n); CHECK(std::fabs(o.add_d - 1.9f) < .01f, "gap in the rule, 0.5 / 0.5: %.2f", o.add_d); }

  // Re-zero. A true bias of 0.4 D is learned from looks at two depths, and stops mattering
  auto live = [&](Fusion& u, float depth_m, float verg, int n) { for (int i = 0; i < n; ++i) { static int64_t t = 0; TofFrame f = grid(uint16_t(depth_m * 1000 - 16 + N(depth_m * 20))); FusionIn in; in.t_us = t += 1000000; f.t_us = in.t_us - 40000; in.gaze = gazeAt(4, 3, verg + N(.08f)); in.tof = &f; u.update(in); } };
  { Fusion u; for (int i = 0; i < 12; ++i) { live(u, .5f, 2.4f, 1); live(u, 2, .9f, 1); } CHECK(std::fabs(u.bias() - .4f) < .1f, "learned %.2f of 0.4 D", u.bias()); }
  { Fusion u; live(u, 1, 0, 500); CHECK(std::fabs(u.bias()) <= .21f, "an hour at one window moved it to %.2f D", u.bias()); }
  { Fusion u; for (int i = 0; i < 200; ++i) { live(u, 1, 0, 1); live(u, .6f, 0, 1); live(u, 2, 0, 1); } CHECK(std::fabs(u.bias()) <= .25f, "looking past things at any depth moved it to %.2f D", u.bias()); }
  { Fusion u; for (int i = 0; i < 40; ++i) { live(u, .5f, 2.f, 1); live(u, 2, .5f, 1); live(u, 1, i % 2 ? 0.f : 1.8f, 1); } CHECK(std::fabs(u.bias()) < .1f, "a third of bad looks: %.2f D", u.bias()); }
  { Fusion u; for (int i = 0; i < 100; ++i) { live(u, .5f, 3.1f, 1); live(u, 2, 1.6f, 1); } CHECK(u.bias() <= u.cfg().bias_limit + .001f, "limit: %.2f", u.bias()); }
  TofFrame hand = grid(2500); hand.mm[3 * 8 + 4][0] = 400; hand.mm[3 * 8 + 5][0] = 405; hand.mm[4 * 8 + 4][0] = 410; hand.mm[4 * 8 + 5][0] = 408; float c, r, mm; CHECK(locateTarget(hand, 250, 900, c, r, mm) && std::fabs(c - 4.5f) < .01f && std::fabs(r - 3.5f) < .01f && std::fabs(mm - 406) < 2); CHECK(!locateTarget(wall, 250, 900, c, r, mm)); TofFrame table = grid(500); CHECK(!locateTarget(table, 250, 900, c, r, mm));
}

// ------------------------------------------------------------------------------------------------ focus controller
static void tFocus() {
  FocusController f; int64_t t = 0; GazeState g = gazeAt(4, 3, 0); FusionOut u; u.valid = true; u.source = kSrcBoth; u.sigma_d = .1f;
  auto run = [&](float d, int ms, GazeEvent e = GazeEvent::kFixation, bool valid = true) { int moves = 0; g.event = e; u.valid = valid; u.add_d = d; for (int i = 0; i < ms; i += 17) { t += 16667; g.t_us = t; if (g.fix_frames < 9999) ++g.fix_frames; moves += f.update(t, g, u).changed; } return moves; };
  auto jump = [&] { run(0, 40, GazeEvent::kSaccade, false); ++g.fixations; g.fix_frames = 0; };
  run(0, 300); CHECK(f.out().lens_d == 0);
  jump(); const int64_t t0 = t; int n = 0; while (f.out().lens_d < 2 && n++ < 60) run(2.5f, 17); const double snapped = double(t - t0) * 1e-3; CHECK(std::fabs(f.out().lens_d - 2.5f) < .01f && (t - t0) < 80000, "snap after %.0f ms", (t - t0) * 1e-3); CHECK(run(2.5f, 2000) == 0, "hunting");
  n = 0; for (int i = 0; i < 200; ++i) n += run(2.5f + N(.06f), 17); CHECK(n == 0, "noise of 0.06 D moved the lens %d times", n);
  CHECK(run(0, 200, GazeEvent::kBlink, false) == 0 && f.out().lens_d > 2.4f, "blink"); CHECK(run(2.5f, 500) == 0);
  jump(); CHECK(run(2.4f, 1000) == 0, "0.1 D is not worth a move"); run(2.33f, 1500); CHECK(std::fabs(f.out().lens_d - 2.33f) < .03f, "slow trim: %.2f", f.out().lens_d);
  jump(); n = run(1.f, 34); jump(); n += run(2.33f, 300); CHECK(n == 0, "a passing glance of 34 ms");
  u.source = kSrcVergence; jump(); CHECK(run(1.f, 100) == 0, "one sensor alone waits longer"); run(1.f, 120); CHECK(std::fabs(f.out().lens_d - 1) < .01f); u.source = kSrcBoth;
  jump(); run(2.5f, 200); CHECK(run(0, 1400, GazeEvent::kLost, false) == 0, "eyes lost: wait"); run(0, 400, GazeEvent::kLost, false); CHECK(f.out().state == FocusState::kSafe && f.out().lens_d < 2.4f); run(0, 1800, GazeEvent::kLost, false); CHECK(f.out().lens_d == 0, "far after a loss: %.2f", f.out().lens_d);
  run(2.f, 200); CHECK(std::fabs(f.out().lens_d - 2) < .01f, "eyes back: %.2f", f.out().lens_d);
  f.cfg().gain = .6f; f.cfg().max_add = 1.4f; f.cfg().far_d = -.1f; CHECK(std::fabs(f.target(2) - 1.1f) < .001f && std::fabs(f.target(4) - 1.3f) < .001f && std::fabs(f.target(-1) + .1f) < .001f);
  FocusController l; l.setMode(FuseMode::kList); g = gazeAt(4, 3, 0); u.valid = true; t = 0; u.add_d = 0; for (int i = 0; i < 30; ++i) l.update(t += 16667, g, u); u.add_d = 2.5f; int64_t first = 0, last = 0; const int64_t s0 = t; for (int i = 0; i < 120; ++i) if (l.update(t += 16667, g, u).changed) { if (!first) first = t; last = t; }
  printf("  2.5 D step: ours commands it after %.0f ms, in one move. EMA 0.25 + deadband + dwell: first %.0f ms, last of %u moves %.0f ms, ends at %.2f D\n", snapped, (first - s0) * 1e-3, l.out().moves, (last - s0) * 1e-3, l.out().lens_d);
  CHECK(first - s0 > 130000 && std::fabs(l.out().lens_d - 2.5f) < .21f);
}

// ------------------------------------------------------------------------------------------------ rules of the firmware
static void tRules() {
  // The list's rule keeps the lens where it was when the eyes are gone. With list_safe it goes home like ours
  for (bool safe : {false, true}) {
    FocusController l; l.setMode(FuseMode::kList); l.cfg().list_safe = safe; GazeState g; FusionOut f; g.event = GazeEvent::kFixation; g.eyes = 3; f.valid = true; f.add_d = 2.5f;
    int64_t t = 1; for (; t < 2000000; t += 16640) l.update(t, g, f); CHECK(l.out().lens_d > 2.2f);
    g = GazeState(); f.valid = false; for (; t < 9000000; t += 16640) l.update(t, g, f);
    CHECK(safe ? l.out().lens_d < .01f : l.out().lens_d > 2.2f, "list rule, safe %d: %.2f D without eyes", safe, l.out().lens_d);
  }
  // Safe mode: once per run of crashes, and it knows whether the try was cut short
  OnceEach o; o.clear(); CHECK(o.begin(1) && !o.begin(1)); CHECK(o.interrupted(1) && !o.interrupted(2)); o.end(1); CHECK(!o.interrupted(1) && !o.begin(1) && o.begin(2)); o.clear(); CHECK(o.begin(1));
  // Bluetooth: strangers go when their attempt is over or after 35 s, the wearer's phone and an open window are left alone
  CHECK(!hangUp(true, false, true, 90000000)); CHECK(!hangUp(false, true, true, 90000000)); CHECK(hangUp(false, false, true, 0)); CHECK(!hangUp(false, false, false, 30000000)); CHECK(hangUp(false, false, false, 36000000));
  // Calibration: 90 s in one look, 20 s without an eye. A new look starts both clocks again
  { CalWatch w; int64_t t = 0; bool e = false; for (; t < 80000000; t += 50000) e |= w.expired(t, true, 0, true); CHECK(!e); for (; t < 160000000; t += 50000) e |= w.expired(t, true, 1, true); CHECK(!e); while (!w.expired(t, true, 1, true)) t += 50000; CHECK(std::abs(t - 170000000) < 100000, "look ended after %.1f s", (t - 80000000) * 1e-6); }
  { CalWatch w; int64_t t = 0; while (!w.expired(t, true, 0, t < 5000000)) t += 50000; CHECK(std::abs(t - 25000000) < 200000, "gave up at %.1f s", t * 1e-6); CHECK(!w.expired(t, false, 0, false) && !w.expired(t, true, 0, false)); }
  // The lens owes an answer until somebody could act on it
  { LensDebt d; CHECK(!d.due(false, false, true)); CHECK(d.due(true, false, true)); d.sent(false); CHECK(!d.due(false, false, true)); CHECK(d.due(false, true, true)); d.sent(true); CHECK(!d.due(false, true, true));   // said while homing
    CHECK(!d.due(true, true, false)); CHECK(!d.due(false, true, false)); CHECK(d.due(false, true, true)); d.sent(true);                                         // said while somebody else had the lens
    d.due(false, false, true); CHECK(d.due(false, true, true)); d.sent(true); d.owe(); CHECK(d.due(false, true, true)); }                                       // homed again; left by a command
  CHECK(pictureFits(12288, 1035) && !pictureFits(5000, 1035)); CHECK(kReplyRoom >= 4 * 1040);
}

// One eye as the exposure loop meets it: the sensor makes 60 pictures/s and applies a new exposure two of its pictures after
// the write, we use every second one, get it one picture late, and write at most every 50 ms
static void tExposure() {
  auto run = [](int wait, double phase, int from, int& changes, float& peak) {
    int chip[4] = {from, from, from, from}, live = from, settle = 0; uint16_t want = uint16_t(from); uint8_t gain = 0; bool dirty = false; double next = phase; float mean = 0, late = float(from) * 1.6f; changes = 0; peak = 0;
    for (int n = 0; n < 240; ++n) {
      const double t = n * 16.64; while (next <= t) { if (dirty) { live = want << gain; chip[2] = chip[3] = live; dirty = false; settle = wait; ++changes; } next += 50; }
      const int now = chip[0]; chip[0] = chip[1]; chip[1] = chip[2]; chip[2] = chip[3];
      if (n % 2) continue;
      mean = late; late = std::min(255.f, float(now) * 1.6f); peak = std::max(peak, mean);
      if (dirty) continue;
      if (settle) { --settle; continue; }
      uint16_t l = want; uint8_t g = gain; if (aeStep(mean, l, g, 78, 70)) { want = l; gain = g; dirty = true; }
    }
    CHECK(std::fabs(mean / 70 - 1) < .2f, "from %d, wait %d: ends at %.0f", from, wait, mean);
  };
  for (int from : {8, 160}) {
    int most[2] = {}; float worst[2] = {};
    for (int i = 0; i < 2; ++i) for (double ph = 0; ph < 50; ph += 3.1) { int n; float pk; run(i ? kAeSettle : 0, ph, from, n, pk); most[i] = std::max(most[i], n); worst[i] = std::max(worst[i], from == 8 ? pk : 0); }
    printf("  exposure from %d lines: up to %d changes, peak %.0f. Without waiting for the sensor %d and %.0f\n", from, most[1], worst[1], most[0], worst[0]);
    CHECK(most[1] <= most[0] && worst[1] < 84, "changes %d of %d, peak %.0f", most[1], most[0], worst[1]);
  }
}

// ------------------------------------------------------------------------------------------------ axis
static void tAxis() {
  AxisCfg c; Axis a(c); a.moveTo(1); for (int i = 0; i < 1000; ++i) CHECK(!a.tick().step); CHECK(a.state() == AxisState::kUnhomed);
  a.setPosition(0); long motor = 0, sl = 0, wrong = 0, outside = 0; const long B = std::lround(c.backlash_mm / c.ustep_mm()), lo = std::lround(c.min_mm / c.ustep_mm()), hi = std::lround(c.max_mm / c.ustep_mm()); std::uniform_int_distribution<int> T(-900, 6000), W(0, 40);
  for (int n = 0; n < 1000000; ++n) {
    const int want = T(rng); a.moveSteps(want); const bool rest = n % 100 == 99;
    for (int i = 0, w = rest ? 400000 : W(rng); i < w; ++i) { const Axis::Pulse p = a.tick(); if (p.step) { motor += p.dir ? 1 : -1; if (motor - sl > B) sl = motor - B; if (motor < sl) sl = motor; } if (rest && !a.busy()) break; }
    if (rest) wrong += a.busy() || sl != a.position() || a.position() != std::min<long>(hi, std::max<long>(lo, want));
    outside += a.position() < lo - 40 || a.position() > hi + 40;
  }
  CHECK(wrong == 0, "%ld wrong positions", wrong); CHECK(outside == 0);
  // Homing from both sides of the edge, on a switch that looks every 75 ms; then a stall is noticed; then a missing magnet
  for (double start : {-1.0, 2.5}) {
    Axis h(c); double m = 0, car = start; bool on = car < 0, seen = on; long next = 0; auto run = [&](double s, bool slip = false, bool dead = false) { for (long i = 0; i < long(s * c.tick_hz); ++i) { const Axis::Pulse p = h.tick(); if (p.step && !slip) { m += p.dir ? c.ustep_mm() : -c.ustep_mm(); if (m > c.backlash_mm) { car += m - c.backlash_mm; m = c.backlash_mm; } if (m < 0) { car += m; m = 0; } } if (car < 0) on = true; if (car > .25) on = false; if (i >= next) { seen = on && !dead; next = i + 1500; } if (i % 200 == 0) { static int64_t t = 0; h.poll(t += 10000, seen); } } next = 0; };
    h.home(); h.moveTo(2.f); for (int i = 0; i < 200 && h.state() == AxisState::kHoming; ++i) run(.1); CHECK(h.ready(), "homing from %.1f", start); while (h.busy()) run(.1);
    CHECK(std::fabs(h.mm() - 2) < .002 && std::fabs((h.mm() - car) - c.hall_mm) < .02, "scale off by %.4f mm", (h.mm() - car) - c.hall_mm); run(1); CHECK(!h.stallSuspect());
    h.moveTo(0); run(4); CHECK(!h.stallSuspect(), "false alarm"); h.moveTo(3); run(4, true); CHECK(h.stallSuspect(), "the carriage did not move"); h.clearStall();
    Axis d(c); d.home(); long k = 0; int64_t t = 0; while (d.state() == AxisState::kHoming && k < 40L * c.tick_hz) { d.tick(); if (++k % 200 == 0) d.poll(t += 10000, false); } CHECK(d.state() == AxisState::kFault, "no magnet must end in a fault");
    // A switch that never lets go: the search runs towards near, and must not leave the lens there
    Axis e(c); e.home(); k = 0; long at = 0, most = 0; while (e.busy() && k < 80L * c.tick_hz) { const Axis::Pulse p = e.tick(); if (p.step) at += p.dir ? 1 : -1; most = std::max(most, at); if (++k % 200 == 0) e.poll(t += 10000, true); }
    CHECK(e.state() == AxisState::kFault && !e.busy() && most * c.ustep_mm() > 8.9f && at * c.ustep_mm() < .1f, "stuck switch: went to %.1f, ended at %.1f mm", most * c.ustep_mm(), at * c.ustep_mm());
  }
  a.moveTo(0); while (a.busy()) a.tick();
  a.moveTo(2.4f); long k = 0; while (a.busy()) { a.tick(); ++k; } CHECK(std::fabs(double(k) / c.tick_hz - a.moveTime(2.4f + c.backlash_mm)) < .03, "moveTime %.3f, took %.3f", a.moveTime(2.4f + c.backlash_mm), double(k) / c.tick_hz);
}

// ------------------------------------------------------------------------------------------------ protocol
static void tProto() {
  using namespace proto; CHECK(crc16(reinterpret_cast<const uint8_t*>("123456789"), 9) == 0x29B1);
  uint8_t w[kMaxFrame], b[kMaxPayload]; static Decoder d; long bad = 0, lost = 0, sent = 0; std::vector<uint8_t> good;
  auto feed = [&](const uint8_t* p, size_t n, int& got, bool& same, const uint8_t* ref, size_t rn) { for (size_t i = 0; i < n; ++i) if (d.push(p[i])) { ++got; same = d.size() == rn && !memcmp(d.data(), ref, rn); } };
  for (int k = 0; k < 20000; ++k) {
    const size_t n = sizeof(Header) + rng() % (kMaxPayload - sizeof(Header) + 1), cut = sizeof(Header) + rng() % (n - sizeof(Header) + 1); const int kind = k % 4; for (size_t i = 0; i < n; ++i) b[i] = kind == 0 ? 0 : kind == 1 ? uint8_t(1 + rng() % 255) : kind == 2 ? uint8_t(rng() % 3) : uint8_t(rng());
    const size_t len = encode(b, cut, b + cut, n - cut, w, sizeof w); CHECK(len && len <= kMaxFrame && w[len - 1] == 0 && !memchr(w, 0, len - 1)); int got = 0; bool same = false; ++sent;
    if (k % 2) { feed(w, len, got, same, b, n); lost += got != 1 || !same; continue; }
    // damage it: flip, drop, insert, truncate, or garbage in front. It must be dropped or, if untouched, come through. Then recover
    std::vector<uint8_t> v(w, w + len); switch (rng() % 5) { case 0: v[rng() % v.size()] ^= uint8_t(1 + rng() % 255); break; case 1: v.erase(v.begin() + long(rng() % v.size())); break; case 2: v.insert(v.begin() + long(rng() % v.size()), uint8_t(rng())); break; case 3: v.resize(rng() % v.size()); break; default: for (int i = 0; i < 20; ++i) v.insert(v.begin(), uint8_t(rng())); }
    feed(v.data(), v.size(), got, same, b, n); if (got && !same) ++bad;
    const uint8_t z = 0; feed(&z, 1, got, same, b, n); got = 0; same = false; feed(w, len, got, same, b, n); lost += got != 1 || !same;
  }
  CHECK(bad == 0, "%ld damaged messages accepted", bad); CHECK(lost == 0, "%ld of %ld good messages lost", lost, sent);
  for (int k = 0; k < 2000000; ++k) d.push(uint8_t(rng() % 7 ? rng() : 0));                    // noise: must survive
  CHECK(!encode(b, 4, nullptr, 0, w, sizeof w) && !encode(b, 1000, b, 100, w, sizeof w) && !encode(b, 100, nullptr, 0, w, 50));
}

// Rev B: near or far. Thresholds, neutral zone, minimum time between switches, flipping by hand
static void tSwitch() {
  NearSwitch w; const auto D = [](double m) { return float(1 / m); }; int64_t t = 1000000; const auto at = [&](double m) { t += 300000; return w.update(t, D(m)); };
  CHECK(!w.near()); CHECK(!at(4) && !w.near()); CHECK(!at(.7) && !w.near(), "a laptop leaves far alone"); CHECK(at(.4) && w.near()); CHECK(!at(.7) && w.near(), "and near too"); CHECK(at(.9) && !w.near());
  CHECK(!at(.61) && !at(.79) && !w.near()); CHECK(at(.59) && w.near()); CHECK(!at(.79) && w.near()); CHECK(at(.81) && !w.near());
  { NearSwitch q; int n = 0; for (int i = 0; i < 1000; ++i) n += q.update(int64_t(i + 1) * 16667, i & 1 ? 2.5f : .2f); CHECK(n <= 1000 * 16.667 / 250 + 1 && n > 0, "%d switches in 17 s of nonsense", n); CHECK(q.switches() == uint32_t(n)); }
  { NearSwitch q; const float nan = std::nanf(""); q.update(1, 2.5f); CHECK(q.near()); CHECK(!q.update(9000000, nan) && q.near(), "no number, no change"); }
  // by hand: at the laptop, then up to the wall and down to the phone
  t += 1000000; CHECK(!w.near()); w.flip(t, D(.7)); CHECK(w.near() && w.byHand()); CHECK(!at(.7) && w.near()); CHECK(!at(.65) && w.near()); CHECK(at(3) && !w.near() && !w.byHand()); CHECK(at(.4) && w.near());
  // by hand against the distance: far while reading. It stays far for as long as he reads
  w.flip(t, D(.4)); CHECK(!w.near()); for (int i = 0; i < 100; ++i) at(.35 + .002 * i); CHECK(!w.near(), "still by hand"); CHECK(!at(.7) && !w.near()); CHECK(!at(.4) && !w.near(), "the laptop zone does not end it"); CHECK(!at(2) && !w.near() && !w.byHand()); CHECK(at(.4) && w.near());
  w.flip(t, D(.4)); w.reset(); CHECK(!w.byHand()); CHECK(at(.4) && w.near());
}

int main() {
  struct { const char* n; void (*f)(); } t[] = {{"ellipse", tEllipse}, {"tracker", tTracker}, {"orientation", tOrient}, {"calibration", tCalib}, {"gaze events", tGaze}, {"fusion", tFusion}, {"focus", tFocus}, {"rules", tRules}, {"near and far", tSwitch}, {"exposure", tExposure}, {"axis", tAxis}, {"protocol", tProto}};
  for (auto& q : t) { g_name = q.n; const int f0 = g_fail; const auto t0 = std::chrono::steady_clock::now(); printf("%s\n", q.n); q.f(); printf("  %s, %.1f s\n", g_fail == f0 ? "ok" : "FAILED", std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count()); }
  printf("%d checks, %d failed\n", g_checks, g_fail); return g_fail != 0;
}
