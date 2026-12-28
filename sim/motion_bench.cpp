// The slider, simulated tick by tick: homing repeatability on a slow hall switch, exactness, and how long a refocus takes
// for the range of sliders the shops sell.   motion_bench [out.csv]
#include "nf_motion.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>
using namespace nf;

// The real thing: motor steps move a nut with play, the hall switch samples the magnet when it feels like it.
struct Slider {
  Axis ax; double motor = 0, car, play, um, edge, hyst, period, next = 0, t = 0, dt; bool on; std::mt19937& r; long pulses = 0; double jitter = 0.002;
  Slider(const AxisCfg& c, std::mt19937& g) : ax(c), r(g) {
    std::uniform_real_distribution<double> U(0, 1); um = c.ustep_mm(); play = c.backlash_mm; edge = 0; hyst = 0.15 + 0.2 * U(r); period = 0.027 + 0.048 * U(r); car = -1.2 + 3.2 * U(r); motor = car + play * U(r); dt = 1.0 / c.tick_hz; on = car < edge;
  }
  void run(double s) {
    const long n = long(s / dt); const long every = long(0.01 / dt);
    for (long i = 0; i < n; ++i) {
      const Axis::Pulse p = ax.tick(); t += dt;
      if (p.step) { ++pulses; motor += p.dir ? um : -um; if (motor - car > play) car = motor - play; if (motor < car) car = motor; }   // car lags inside the play
      if (t >= next) { next = t + period; const double x = car + std::normal_distribution<double>(0, jitter)(r); if (x < edge) on = true; if (x > edge + hyst) on = false; }
      if (i % every == 0) ax.poll(int64_t(t * 1e6), on);
    }
  }
};

int main(int argc, char** argv) {
  std::mt19937 r(5); FILE* f = argc > 1 ? fopen(argv[1], "w") : nullptr; if (f) fprintf(f, "gear,pitch_mm,pps,mm_per_s,full_swing_s,step_2D_s,home_std_um,home_max_um,home_s\n");
  struct M { float gear, pitch, pps, start; } m[] = {{20, .4f, 1000, 150}, {20, .5f, 1000, 150}, {20, .7f, 1000, 150}, {20, 1.f, 1000, 150}, {20, .5f, 1800, 150}, {20, 1.f, 1800, 150}, {1, .4f, 600, 150}, {1, .5f, 1000, 150}};
  printf("%5s %9s %8s %7s | %12s %8s | %s\n", "gear", "pitch mm", "steps/s", "mm/s", "3.6 mm swing", "2 D step", "homing: std, worst (um), time (s), 200 tries from anywhere");
  for (auto& k : m) {
    AxisCfg c; c.gear = k.gear; c.pitch_mm = k.pitch; c.pps_max = k.pps; c.pps_start = k.start; c.backlash_mm = k.gear > 1 ? 0.06f : 0.03f; c.tick_hz = 20000; c.micro = k.gear > 1 ? 8 : 16;
    std::vector<double> e; double ts = 0, mean = 0; int bad = 0;
    for (int i = 0; i < 200; ++i) {
      Slider s(c, r); s.ax.home(); double t0 = 0; while (s.ax.state() == AxisState::kHoming && t0 < 40) { s.run(0.02); t0 += 0.02; }
      if (!s.ax.ready()) { ++bad; continue; }
      while (s.ax.busy()) s.run(0.02);
      s.ax.moveTo(2.0f); while (s.ax.busy()) s.run(0.02); s.ax.moveTo(1.0f); while (s.ax.busy()) s.run(0.02);
      const double x = s.ax.mm() - (s.car - s.edge); e.push_back(x); mean += x; ts += t0;                  // scale offset: must be the same every time
    }
    mean /= e.size(); double sd = 0, mx = 0; for (double x : e) { sd += (x - mean) * (x - mean); mx = std::max(mx, std::fabs(x - mean)); } sd = std::sqrt(sd / e.size());
    Axis a(c); const double v = c.pps_max * c.pitch_mm / (c.full_steps * c.gear);
    printf("%5.0f %9.2f %8.0f %7.2f | %10.2f s %6.2f s | %5.1f %6.1f %6.1f%s\n", k.gear, k.pitch, k.pps, v, a.moveTime(3.6f), a.moveTime(2.4f), sd * 1e3, mx * 1e3, ts / e.size(), bad ? "  FAILURES" : "");
    if (f) fprintf(f, "%.0f,%.2f,%.0f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f\n", k.gear, k.pitch, k.pps, v, a.moveTime(3.6f), a.moveTime(2.4f), sd * 1e3, mx * 1e3, ts / e.size());
  }
  // A million random targets, many of them in the middle of a move
  AxisCfg c; Axis a(c); a.setPosition(0); std::uniform_int_distribution<int> T(-200, 2600), W(0, 60); long motor = 0, sl = 0, n = 0, steps = 0, wrong = 0; const long B = lround(c.backlash_mm / c.ustep_mm()); double vprev = 0, amax = 0;
  for (; n < 1000000; ++n) {
    a.moveSteps(T(r)); const int w = n % 50 ? W(r) : 200000;
    for (int i = 0; i < w; ++i) { const Axis::Pulse p = a.tick(); if (p.step) { ++steps; motor += p.dir ? 1 : -1; if (motor - sl > B) sl = motor - B; if (motor < sl) sl = motor; } const double v = a.speedMmS(); amax = std::max(amax, std::fabs(v - vprev)); vprev = v; if (n % 50 == 0 && !a.busy()) break; }
    if (n % 50 == 0 && (a.busy() || sl != a.position())) ++wrong;
  }
  printf("%ld random retargets, %ld steps: %ld position errors at rest. Largest speed jump %.3f mm/s (start speed %.3f)\n", n, steps, wrong, amax, c.pps_start * c.micro * c.ustep_mm());
  if (f) fclose(f);
}
