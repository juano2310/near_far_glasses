// Tracker against exact ground truth: detection, pupil and glint error, wrong locks. One independent image per trial,
// random eye, random gaze in the working range (az +-15, el +5..-28), random slip. No temporal help for the tracker.
//   track_bench [frames per case] [csv]      NF_CACHE=file keeps the rendered frames for the next run
#include "eye_render.h"
#include "nf_eye.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
using namespace sim;

struct Trial { int cs, side; float az, el, diam, vis; Truth t; std::vector<uint8_t> px; };
static const char* kCase[] = {"normal", "dark iris", "mascara", "bright sclera", "partial blink", "exposure x0.5", "exposure x1.8", "window on cornea", "soft focus", "unit tolerance", "saccade blur", "lid closed"};
constexpr int kCases = 12;
static uint32_t kSeed = 0;         // NF_SEED: tuning used 0, the numbers in the docs use 1000000

static Trial make(int cs, int i) {
  std::mt19937 r(uint32_t(cs * 100003 + i) + kSeed); auto U = [&](double a, double b) { return std::uniform_real_distribution<double>(a, b)(r); };
  auto N = [&](double s) { return std::max(-2.5 * s, std::min(2.5 * s, std::normal_distribution<double>(0, s)(r))); };
  Geometry g; Camera c{183.3, 320, 240, 0.9, 3.0}; Eye e;
  Trial t; t.cs = cs; t.side = i & 1 ? -1 : 1; t.az = float(U(-15, 15)); t.el = float(U(-28, 5)); t.diam = float(U(2, 7)); e.pupil_r = t.diam / 2;
  e.cornea_r += N(.25); e.cor_depth += N(.5); e.iris_depth += N(.15); e.kappa_deg += N(1.5); e.kappa_v += N(1); e.iris_level = U(45, 75); e.lid_up += N(.6); e.lid_dn += N(.5); e.sclera_gain = U(.8, 1.2);
  V3 slip{N(.4), N(.7), N(.3)};
  if (cs == 1) e.iris_level = U(27, 36);
  if (cs == 2) e = mascara(e);
  if (cs == 3) e.sclera_gain = U(1.6, 2.2);
  if (cs == 4) e.close = U(.25, .6);
  if (cs == 9) for (auto& q : g.tol) { q.cam = {N(.15), N(.15), N(.15)}; q.led_a = {N(.1), N(.1), N(.1)}; q.led_b = {N(.1), N(.1), N(.1)}; q.yaw = N(1); q.pitch = N(1); q.roll = N(1); q.f = 1 + N(.015); c.k1 = 0.05; }
  if (cs == 8) c.blur_px = 2.0;
  if (cs == 11) e.close = 1.25;
  Renderer R(g, c, e, r()); if (cs == 5) R.light().gain = .5; if (cs == 6) R.light().gain = 1.8; if (cs == 7) R.light().window = U(30, 70);
  const V3 a = dir(t.az, t.el); const double th = U(0, 2 * M_PI); const V3 b = dir(t.az + 2.4 * std::cos(th), t.el + 2.4 * std::sin(th));   // 400 deg/s over 6 ms
  Frame f = R.render(t.side, a, slip, cs == 10 ? &b : nullptr); t.t = R.truth(t.side, cs == 10 ? unit(a + b) : a, slip); t.vis = float(f.vis); t.px = std::move(f.px); return t;
}

int main(int argc, char** argv) {
  const int n = argc > 1 ? atoi(argv[1]) : 400; FILE* csv = argc > 2 ? fopen(argv[2], "w") : nullptr; const char* cache = getenv("NF_CACHE"); if (getenv("NF_SEED")) kSeed = uint32_t(atol(getenv("NF_SEED")));
  std::vector<Trial> T; FILE* f = cache ? fopen(cache, "rb") : nullptr;
  if (f) { int k = 0; if (fread(&k, 4, 1, f) != 1 || k != n) k = 0; for (int i = 0; i < k * kCases; ++i) { Trial t; t.px.resize(76800); if (fread(&t, offsetof(Trial, px), 1, f) != 1 || fread(t.px.data(), 76800, 1, f) != 1) break; T.push_back(std::move(t)); } fclose(f); }
  if (T.empty()) { for (int c = 0; c < kCases; ++c) for (int i = 0; i < n; ++i) T.push_back(make(c, i));
    if (cache && (f = fopen(cache, "wb"))) { fwrite(&n, 4, 1, f); for (auto& t : T) { fwrite(&t, offsetof(Trial, px), 1, f); fwrite(t.px.data(), 76800, 1, f); } fclose(f); } }
  nf::EyeTracker trk[2]; { nf::EyeCfg k; k.right = true; trk[1].configure(k); }
  struct Acc { int n = 0, vis = 0, det = 0, wrong = 0, dhid = 0, whid = 0, g2 = 0, ng = 0, ngbad = 0; double e2 = 0, g = 0; std::vector<float> e; } A[kCases + 6];
  if (csv) fprintf(csv, "case,side,az,el,diam_mm,visible,valid,err_x,err_y,glints,gerr_a,gerr_b,major,minor,conf,true_major\n");
  long kept = 0, cut = 0, slipped = 0, valid = 0;       // what a 5 % pupil-size test would do (GazeEstimator uses 6 %)
  double us = 0; const bool dump = getenv("NF_DUMP");
  for (size_t i = 0; i < T.size(); ++i) {
    Trial& t = T[i]; nf::EyeTracker& k = trk[t.side < 0]; k.reset(); nf::EyeObs o;
    const auto t0 = std::chrono::steady_clock::now(); const bool ok = k.process(t.px.data(), o); us += std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() * 1e6;
    const double ex = o.px - t.t.px, ey = o.py - t.t.py, e = std::hypot(ex, ey); const bool vis = t.vis >= 0.6 && t.cs != 11, wrong = ok && (e > 2 || t.cs == 11);
    const double ga = std::hypot(o.ax - t.t.ax, o.ay - t.t.ay), gb = std::hypot(o.bx - t.t.bx, o.by - t.t.by);
    auto add = [&](Acc& a) { ++a.n; a.vis += vis; if (vis) { a.det += ok; a.wrong += wrong; if (ok && !wrong) { a.e2 += e * e; a.e.push_back(float(e)); a.g2 += o.glints == 2;
        for (int q = 0; q < 2; ++q) if (o.seen >> q & 1) { const double d = q ? gb : ga; ++a.ng; if (d > 1.5) ++a.ngbad; else a.g += d * d; } } }
      else { a.dhid += ok; a.whid += wrong; } };
    if (ok && t.cs != 11) { const bool odd = std::fabs(o.major / t.t.major - 1) > 0.05; ++valid; if (!wrong) { ++kept; cut += odd; } else slipped += !odd; }
    add(A[t.cs]); if (t.cs == 0 || t.cs == 9) add(A[kCases + std::min(4, int(t.diam) - 2)]); if (t.cs < 10) add(A[kCases + 5]);
    if (csv) fprintf(csv, "%s,%d,%.2f,%.2f,%.2f,%.3f,%d,%.3f,%.3f,%d,%.3f,%.3f,%.2f,%.2f,%.2f,%.2f\n", kCase[t.cs], t.side, t.az, t.el, t.diam, t.vis, ok, ok ? ex : 0, ok ? ey : 0, o.glints, o.seen & 1 ? ga : -1, o.seen & 2 ? gb : -1, o.major, o.minor, o.conf, t.t.major);
    if (dump && ((vis && !ok) || wrong)) printf("  %s #%zu side %d az %.0f el %.0f d %.1f vis %.2f: %s err %.1f (%.1f %.1f) true (%.1f %.1f) ab %.1f %.1f true %.1f %.1f gl %d conf %.2f why %d\n", kCase[t.cs], i, t.side, t.az, t.el, t.diam, t.vis, ok ? "WRONG" : "miss", e, o.px, o.py, t.t.px, t.t.py, o.major, o.minor, t.t.major, t.t.minor, o.glints, o.conf, o.why);
  }
  printf("%-18s %6s %8s %9s %9s %9s %9s %9s %8s %8s | %s\n", "case", "n", ">=60% vis", "found %", "rms px", "p95 px", "wrong %", "glint rms", "2 glints", "bad gl %", "hidden: accepted / wrong");
  auto show = [&](const char* nm, Acc& a) { std::sort(a.e.begin(), a.e.end()); const double k = std::max<size_t>(1, a.e.size());
    printf("%-18s %6d %8d %9.1f %9.3f %9.3f %9.2f %9.3f %8.1f %8.2f | %d / %d of %d\n", nm, a.n, a.vis, 100. * a.det / std::max(1, a.vis), std::sqrt(a.e2 / k), a.e.empty() ? 0 : a.e[size_t(0.95 * (a.e.size() - 1))], 100. * a.wrong / std::max(1, a.vis),
           std::sqrt(a.g / std::max(1, a.ng - a.ngbad)), 100. * a.g2 / k, 100. * a.ngbad / std::max(1, a.ng), a.dhid, a.whid, a.n - a.vis); };
  for (int c = 0; c < kCases; ++c) show(kCase[c], A[c]);
  const char* d[6] = {"pupil 2-3 mm", "pupil 3-4 mm", "pupil 4-5 mm", "pupil 5-6 mm", "pupil 6-7 mm", "ALL (still, open)"}; for (int i = 0; i < 6; ++i) show(d[i], A[kCases + i]);
  printf("size test against the true pupil size, 5 %%: %.2f %% of good frames dropped, wrong ones left: %.3f %% of frames\n", 100. * cut / std::max(1L, kept), 100. * slipped / std::max(1L, valid));
  printf("host time %.0f us per frame\n", us / T.size()); if (csv) fclose(csv);
}
