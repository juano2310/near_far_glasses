// How well does the whole eye path measure gaze and vergence? Images in, dioptres out. Calibrates the way a wearer would
// (five looks, imperfect fixation, target position known only from the depth grid), then tests at 100 other places.
//   gaze_bench [out.csv]
#include "eye_render.h"
#include "nf_gaze.h"
#include <cstdio>
#include <cstdlib>
#include <functional>
using namespace sim;

static const double kPitch = -13;                                  // depth sensor axis, degrees below straight ahead
static const V3 kTof{0, 0.0145, 0.016};
static void cellOf(V3 t, double& u, double& w) { const V3 d = t - kTof; u = 3.5 + std::atan2(d.x, d.z) / kRad / 5.625; w = 3.5 - (std::atan2(d.y, std::hypot(d.x, d.z)) / kRad - kPitch) / 5.625; }

#ifdef NF_FRAME_REVB
static Geometry frame() { return revB(); }
#else
static Geometry frame() { return Geometry(); }
#endif

struct Rig {
  Renderer R; nf::EyeTracker trk[2]; nf::GazeCal cal; std::mt19937 rng; double fix_noise = 0.25;
  Rig(Geometry g, Camera c, Eye e, uint32_t seed) : R(g, c, e, seed), rng(seed) { nf::EyeCfg k; k.right = true; trk[1].configure(k); }
  double N(double s) { return s > 0 ? std::normal_distribution<double>(0, s)(rng) : 0; }
  bool eye(int side, V3 g, V3 slip, nf::EyeObs& o) { const Frame f = R.render(side, g, slip); return trk[side < 0].process(f.px.data(), o); }
  bool calibrate(bool noisy = true) {
    static const double P[5][3] = {{3, 0, 0}, {.4, 0, -5}, {.5, 0, -24}, {.5, 14, -10}, {.5, -14, -10}};
    nf::CalPoint cp[5];
    for (int i = 0; i < 5; ++i) {
      const V3 t = at(P[i][0], P[i][1], P[i][2]); double u, w; cellOf(t, u, w); nf::EyeMean m[2];
      const double s = noisy ? 1 : 0, vx = N(.3 * s), vy = N(.3 * s);                    // the wearer looks a little beside the target...
      const double ex[2] = {N(.1 * s), N(.1 * s)};                                      // ...and not exactly with both eyes
      for (int k = 0; k < 20; ++k) for (int e = 0; e < 2; ++e) { const int side = e ? -1 : 1; V3 g = gazeTo(side, R.geo().pd, t); g = unit(rotY(g, vx + ex[e]) + V3{0, vy * kRad, 0}); nf::EyeObs o; eye(side, g, {}, o); m[e].add(o); }
      if (m[0].count() < 10 || m[1].count() < 10) { printf("look %d lost (%d, %d frames)\n", i + 1, m[0].count(), m[1].count()); return false; }
      cp[i].v = {m[0].mean(), m[1].mean()}; cp[i].u = float(u + N(.15 * s)); cp[i].w = float(w + N(.15 * s)); cp[i].dioptres = float(1 / P[i][0] * (1 + N(.02 * s)));
    }
    const bool ok = nf::solveGaze(cp, 5, float(R.geo().pd), float(kPitch), cal); if (!ok) printf("calibration refused: %.2f px, %.2f cells, %.2f D\n", cal.rms_px, cal.rms_cell, cal.rms_d); return ok;
  }
};
struct Res { double seen, deg, dio, noise, bias, d[5], slip[3], worst; };
static Res test(Rig& g, const nf::GazeCal& c, V3 slip = {}) {
  static const double D[] = {4, 1.5, 1, .6, .4}; nf::GazeEstimator est; est.setCal(c); Res r{}; double sd = 0, sg = 0, sn = 0, sb = 0, ad[5] = {}; int an[5] = {}, n = 0, tot = 0, places = 0, order[100]; int64_t t = 0;
  for (int i = 0; i < 100; ++i) order[i] = i;
  std::shuffle(order, order + 100, g.rng);
  auto look = [&](int i, bool count) {
    const int k = i / 20; const double az = -14 + 7 * (i % 5), el = 5 - 10 * (i / 5 % 4); const V3 p = at(D[k], az, el); double u, w, m = 0, m2 = 0; int q = 0; cellOf(p, u, w);
    for (int f = 0; f < 6; ++f) for (int side : {1, -1}) {
      nf::EyeObs o; g.eye(side, gazeTo(side, g.R.geo().pd, p), slip, o); const nf::GazeState& s = est.push(side < 0, t += 16667, o);
      if (f < 2 || !count) continue;                        // the first two pairs after a jump are the saccade and its end
      ++tot; if (!s.usable() || s.s_verg > 8) continue;
      const nf::GazeState& v = s; const double e = v.p_verg - 1 / D[k]; ++n; sd += e * e; sb += e; ad[k] += e * e; ++an[k]; m += e; m2 += e * e; ++q; r.worst = std::max(r.worst, std::fabs(e));
      sg += (v.col - u) * (v.col - u) + (v.row - w) * (v.row - w);
    }
    if (q > 3) { sn += m2 / q - m / q * m / q; ++places; }
  };
  for (int i = 0; i < 6; ++i) look(order[i * 7 % 100], false);   // the wearer puts the glasses on and looks around
  const int places_n = getenv("NF_QUICK") ? 30 : 100; for (int i = 0; i < places_n; ++i) look(order[i], true);
  r.seen = 100. * n / tot; r.deg = std::sqrt(sg / n) * 5.625; r.dio = std::sqrt(sd / n); r.bias = sb / n; r.noise = std::sqrt(sn / std::max(1, places));
  for (int k = 0; k < 5; ++k) r.d[k] = std::sqrt(ad[k] / std::max(1, an[k]));
  for (int i = 0; i < 3; ++i) r.slip[i] = est.state().slip[i];
  return r;
}
static FILE* csv;
static void show(const char* nm, const Res& r) {
  printf("%-46s seen %5.1f%% gaze %.2f deg | vergence rms %.2f D bias %+.2f noise %.2f worst %.2f | 4m %.2f 1.5m %.2f 1m %.2f 0.6m %.2f 0.4m %.2f | slip %+.2f %+.2f %+.2f\n", nm, r.seen, r.deg, r.dio, r.bias, r.noise, r.worst, r.d[0], r.d[1], r.d[2], r.d[3], r.d[4], r.slip[0], r.slip[1], r.slip[2]); fflush(stdout);
  if (csv) fprintf(csv, "%s,%.1f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f\n", nm, r.seen, r.deg, r.dio, r.bias, r.noise, r.d[0], r.d[1], r.d[2], r.d[3], r.d[4]);
}

int main(int argc, char** argv) {
  if (argc > 1) { csv = fopen(argv[1], "w"); fprintf(csv, "case,seen_pct,gaze_deg,verg_rms_D,bias_D,noise_D,d4,d1p5,d1,d0p6,d0p4\n"); }
  Geometry geo = frame(); Eye eye; const Camera hm{183.3, 320, 240, 0.9, 3.0};
  Rig g(geo, hm, eye, 7);
  show("nominal eye, never calibrated", test(g, nf::nominalGaze(float(geo.pd), float(kPitch))));
  if (g.calibrate(false)) show("nominal eye, 5 perfect looks", test(g, g.cal));
  if (g.calibrate()) show("nominal eye, 5 looks", test(g, g.cal));
  show("  frame 1 mm down the nose", test(g, g.cal, {0, -1, 0.4}));
  show("  frame 2 mm down the nose", test(g, g.cal, {0, -2, 0.8}));
  show("  frame 1 mm sideways", test(g, g.cal, {1, 0, 0}));
  for (double p : {1.2, 3.2}) { Eye e = eye; e.pupil_r = p; g.R.setEyes(e); char b[64]; snprintf(b, 64, "  pupil %.1f mm (calibrated at 4.0 mm)", 2 * p); show(b, test(g, g.cal)); }
  g.R.setEyes(eye);
  // Other people, other units: left and right eye differ, camera and LEDs are not where the drawing says
  double s2 = 0, w2 = 0; int k = 0;
  for (int i = 0; i < 6; ++i) {
    std::mt19937 r(100 + i); auto N = [&](double s) { return std::max(-2 * s, std::min(2 * s, std::normal_distribution<double>(0, s)(r))); };
    Geometry q = frame(); Camera c = hm; c.k1 = 0.03; Eye a; a.cornea_r += N(.25); a.cor_depth += N(.5); a.iris_depth += N(.15); a.kappa_deg += N(1.5); a.kappa_v += N(1); a.pupil_shift += N(.03); a.cornea_q += N(.1); Eye b = a; b.kappa_deg += N(.7); b.kappa_v += N(.5); b.cornea_r += N(.05);
    q.pd += N(1.5); for (auto& t : q.tol) { t.cam = {N(.15), N(.15), N(.15)}; t.led_a = {N(.1), N(.1), N(.1)}; t.led_b = {N(.1), N(.1), N(.1)}; t.yaw = N(1); t.pitch = N(1); t.roll = N(1); t.f = 1 + N(.01); }
    Rig p(q, c, a, 50 + i); p.R.eye(-1) = b; char nm[64];
    if (i < 2) { snprintf(nm, 64, "person %d, real unit, never calibrated", i + 1); show(nm, test(p, nf::nominalGaze(float(q.pd), float(kPitch)))); }
    if (!p.calibrate()) continue;
    snprintf(nm, 64, "person %d, real unit, 5 looks", i + 1); Res x = test(p, p.cal); show(nm, x); s2 += x.dio * x.dio;
    snprintf(nm, 64, "  same, 1 mm slip in a random direction"); V3 d = unit({N(1), N(1), N(1)}); x = test(p, p.cal, d); show(nm, x); w2 += x.dio * x.dio; ++k;
  }
  printf("mean over %d people: %.2f D rms, with 1 mm slip %.2f D rms\n", k, std::sqrt(s2 / k), std::sqrt(w2 / k));
  { Camera bl = hm; bl.blur_px = 2.0; Rig q(geo, bl, eye, 7); if (q.calibrate()) show("lens left at factory focus (2 px blur)", test(q, q.cal)); }
  if (csv) fclose(csv);
}
