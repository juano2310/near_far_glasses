// Runs the firmware's own list rule and focus chain on random scenes and prints what went in and what came out (JSON),
// so that the page's version of the rule can be held against it.
#include <cmath>
#include <cstdio>
#include <random>
#include "nf_focus.h"
#include "nf_fusion.h"
using namespace nf;
int main() {
  std::mt19937 r(7); std::uniform_real_distribution<float> u(0, 1);
  FusionCfg c; c.mode = FuseMode::kList; Fusion f(c); FocusController k; k.setMode(FuseMode::kList);
  GazeState g; TofFrame t; int64_t now = 1000000; float mm = 600; printf("[");
  for (int i = 0; i < 4000; ++i, now += 16667) {
    if (i % 90 == 0) { mm = 300 + 3200 * u(r) * u(r); g.col = 7 * u(r); g.row = 7 * u(r); for (int j = 0; j < 64; ++j) { t.mm[j][0] = uint16_t(u(r) < 0.6f ? mm : 300 + 3500 * u(r)); t.ok[j][0] = uint8_t(u(r) < 0.8f ? 1 : u(r) < 0.5f ? 2 : 0); } ++g.fixations; }
    g.t_us = t.t_us = now; g.event = i % 200 < 9 ? GazeEvent::kBlink : GazeEvent::kFixation; g.eyes = i % 333 < 20 ? 1 : 3; g.p_verg = std::fmax(0.f, 1000 / mm + 0.3f * (u(r) - 0.5f)); g.s_verg = 0.1f;
    FusionIn in; in.t_us = now; in.gaze = g; in.tof = &t; const FusionOut& o = f.update(in); const FocusOut& l = k.update(now, g, o);
    printf("%s{\"t\":%.3f,\"v\":%.6f,\"c\":%.6f,\"r\":%.6f,\"e\":%d,\"y\":%d,\"ok\":%d,\"add\":%.6f,\"lens\":%.6f", i ? "," : "", now / 1000.0, g.p_verg, g.col, g.row, int(g.event), g.eyes, int(o.valid), o.add_d, l.lens_d);
    if (i % 90 == 0) { printf(",\"mm\":["); for (int j = 0; j < 64; ++j) printf("%s%u", j ? "," : "", t.ok[j][0] ? t.mm[j][0] : 0); printf("]"); }
    printf("}");
  }
  printf("]\n");
}
