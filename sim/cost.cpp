// What does a frame cost? Run through cost.sh: it counts executed instructions with callgrind, so the numbers do not depend
// on this machine's load. `cost write <file>` renders the test pictures, `cost <stage> <file>` runs one stage on them.
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "eye_render.h"
#include "nf_focus.h"
#include "nf_fusion.h"
#include "nf_gaze.h"
#include "nf_motion.h"
#define STAGE __attribute__((noinline))
extern "C" {   // plain names for --toggle-collect
STAGE bool stage_track(nf::EyeTracker* t, const uint8_t* p, nf::EyeObs* o) { return t->process(p, *o); }
STAGE void stage_gaze(nf::GazeEstimator* g, bool r, int64_t t, const nf::EyeObs* o) { g->push(r, t, *o); }
STAGE void stage_fuse(nf::Fusion* f, nf::FocusController* c, const nf::FusionIn* in) { c->update(in->t_us, in->gaze, f->update(*in)); }
STAGE bool stage_calib(const nf::CalPoint* p, nf::GazeCal* c) { return nf::solveGaze(p, 5, 63, -13, *c); }
STAGE void stage_tick(nf::Axis* a) { a->tick(); }
}
constexpr int kOpen = 24, kShut = 6;
int main(int argc, char** argv) {
  using namespace sim; if (argc < 3) return 1;
  if (!strcmp(argv[1], "write")) {
    FILE* f = fopen(argv[2], "wb"); if (!f) return 1;
    for (int i = 0; i < kOpen + kShut; ++i) { Eye e; if (i % 4 == 2) e = mascara(e); if (i % 4 == 3) e.iris_level = 34; e.pupil_r = 1.1 + 0.1 * (i % 24); if (i >= kOpen) e.close = 1.25; Renderer R({}, {183.3, 320, 240, 0.9, 3.0}, e, uint32_t(i)); fwrite(R.render(1, dir(-12 + i % 24, -25 + i % 24)).px.data(), 76800, 1, f); }
    fclose(f); return 0;
  }
  std::vector<uint8_t> px(76800 * (kOpen + kShut)); FILE* f = fopen(argv[2], "rb"); if (!f || fread(px.data(), px.size(), 1, f) != 1) return 1;
  fclose(f); nf::EyeTracker t; nf::EyeObs o; const std::string s = argv[1]; int n = 0;
  if (s == "open") for (; n < kOpen; ++n) stage_track(&t, &px[76800 * n], &o);
  if (s == "hold") for (; n < kOpen; ++n) { t.process(&px[76800 * n], o); stage_track(&t, &px[76800 * n], &o); }      // second look at the same place
  if (s == "shut") for (; n < kShut; ++n) stage_track(&t, &px[76800 * (kOpen + n)], &o);
  if (s == "gaze") { nf::GazeEstimator g; nf::GazeCal c = nf::nominalGaze(63, -13); c.points = 5; g.setCal(c); for (int i = 0; i < kOpen; ++i) if (t.process(&px[76800 * i], o)) { stage_gaze(&g, false, 33333 * (i + 1), &o); ++n; } }
  if (s == "fuse") { nf::Fusion fu; nf::FocusController fo; nf::TofFrame d; for (int i = 0; i < 64; ++i) { d.mm[i][0] = uint16_t(500 + 20 * i); d.ok[i][0] = 1; d.mm[i][1] = 3000; d.ok[i][1] = 1; } nf::FusionIn in; in.tof = &d; in.gaze.event = nf::GazeEvent::kFixation; in.gaze.eyes = 3; in.gaze.s_verg = .15f; in.gaze.p_verg = 1.2f; in.gaze.pupil_mm = 4; in.gaze.fix_frames = 9; for (; n < 40; ++n) { in.gaze.fixations = uint32_t(1 + n / 8); in.t_us = d.t_us = 16667 * (n + 1); stage_fuse(&fu, &fo, &in); } }
  if (s == "tick") { nf::Axis a; a.setPosition(0); a.moveTo(3); for (; n < 20000; ++n) stage_tick(&a); }
  if (s == "calib") {
    static const double L[5][3] = {{3, 0, 0}, {.4, 0, -5}, {.5, 0, -24}, {.5, 14, -10}, {.5, -14, -10}}; nf::CalPoint c[5]; nf::EyeParams p; p.kh = 4; p.cam[0] = 0.7f; const float z[3] = {}; nf::GazeCal g;
    for (int i = 0; i < 5; ++i) { const V3 q = at(L[i][0], L[i][1], L[i][2]), d = q - V3{0, 0.0145, 0.016}; c[i].u = float(3.5 + std::atan2(d.x, d.z) / kRad / 5.625); c[i].w = float(3.5 - (std::atan2(d.y, std::hypot(d.x, d.z)) / kRad + 13) / 5.625); c[i].dioptres = float(1 / L[i][0]);
      for (int e = 0; e < 2; ++e) { const double x = (e ? -1 : 1) * q.x * 1000 - 31.5, y = q.y * 1000, w = q.z * 1000 + 13.5; const float az = float(std::atan2(x, w) / kRad) + p.kh, el = float(std::atan2(y, std::hypot(x, w)) / kRad) - p.kv; float h[6]; nf::projectEye(p, az, el, z, 2, h); nf::EyeSample& v = e ? c[i].v.r : c[i].v.l; for (int k = 0; k < 2; ++k) { v.p[k] = h[k]; v.a[k] = h[2 + k]; v.b[k] = h[4 + k]; } v.seen = 3; v.major = nf::pupilMajor(p, az, el, z, 2); } }
    n = stage_calib(c, &g);
  }
  if (s == "ram") { printf("RAM: tracker %zu bytes per eye, gaze %zu, fusion %zu, focus %zu, axis %zu each, calibration %zu\n", sizeof(nf::EyeTracker), sizeof(nf::GazeEstimator), sizeof(nf::Fusion), sizeof(nf::FocusController), sizeof(nf::Axis), sizeof(nf::GazeCal)); return 0; }
  printf("%d\n", n);
}
