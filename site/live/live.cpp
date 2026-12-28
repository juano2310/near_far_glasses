// The glasses, in the browser: the firmware's own eye tracker, gaze estimator and near/far switch, fed by the simulated eye cameras of the
// test bench. One call is one camera frame of one eye, as on the chip (30 per eye and second). Built by build.sh, run by worker.js.
#include "eye_render.h"
#include "nf_gaze.h"
#include "nf_switch.h"
using namespace sim;
namespace {
constexpr int W = 320, H = 240;
struct Live {
  Renderer R{revB(), Camera{183.3, W, H, 0.9, 3.0}, Eye(), 7};
  nf::EyeTracker trk[2]; nf::GazeEstimator est; nf::NearSwitch sw; int64_t t = 0; int warm = 0;
  Live() { nf::EyeCfg k; k.right = true; trk[1].configure(k); }
} * L;
uint8_t img[2][W * H];
float out[32];
bool eye(int side, V3 g, nf::EyeObs& o) { const Frame f = L->R.render(side, g); std::copy(f.px.begin(), f.px.end(), img[side < 0]); return L->trk[side < 0].process(f.px.data(), o); }
}
extern "C" {
__attribute__((export_name("nf_init"))) void nf_init() { delete L; L = new Live(); L->est.setCal(nf::nominalGaze(59, -13)); }
__attribute__((export_name("nf_image"))) uint8_t* nf_image(int right) { return img[right]; }
__attribute__((export_name("nf_out"))) float* nf_out() { return out; }
// One look of the calibration, like the wearer's: `frames` of each eye. Five of them, then nf_solve. Returns the frames that were good.
static nf::CalPoint cp[5];
__attribute__((export_name("nf_look"))) int nf_look(int i, int frames) {
  static const double P[5][3] = {{3, 0, 0}, {.4, 0, -5}, {.5, 0, -24}, {.5, 14, -10}, {.5, -14, -10}};
  const V3 t = at(P[i][0], P[i][1], P[i][2]), d = t - V3{0, 0.0145, 0.016}; nf::EyeMean m[2];
  for (int k = 0; k < frames; ++k) for (int e = 0; e < 2; ++e) { nf::EyeObs o; eye(e ? -1 : 1, gazeTo(e ? -1 : 1, L->R.geo().pd, t), o); m[e].add(o); }
  cp[i].v = {m[0].mean(), m[1].mean()}; cp[i].u = float(3.5 + std::atan2(d.x, d.z) / kRad / 5.625); cp[i].w = float(3.5 - (std::atan2(d.y, std::hypot(d.x, d.z)) / kRad + 13) / 5.625); cp[i].dioptres = float(1 / P[i][0]);
  return std::min(m[0].count(), m[1].count());
}
__attribute__((export_name("nf_solve"))) int nf_solve() { nf::GazeCal c; if (!nf::solveGaze(cp, 5, 59, -13, c)) return 0; L->est.setCal(c); return 1; }
// The wearer looks at (az, el) degrees, dist metres. close: 0 open .. 1 shut. pupil: radius in mm. dt in ms since the last call.
__attribute__((export_name("nf_frame"))) void nf_frame(int right, float dist, float az, float el, float close, float pupil, float dt) {
  const int side = right ? -1 : 1; Eye& e = L->R.eye(side); e.close = close; e.pupil_r = pupil; const V3 g = gazeTo(side, L->R.geo().pd, at(dist, az, el));
  nf::EyeObs o; const bool ok = eye(side, g, o); const nf::GazeState& s = L->est.push(right, L->t += int64_t(dt * 1000), o);
  if (s.usable() && s.s_verg < 8) L->sw.update(L->t, s.p_verg);
  float* q = out; *q++ = ok; *q++ = o.px; *q++ = o.py; *q++ = o.conf; *q++ = o.major; *q++ = o.minor; *q++ = o.angle; *q++ = o.glints;
  *q++ = o.ax; *q++ = o.ay; *q++ = o.bx; *q++ = o.by; *q++ = float(int(s.event)); *q++ = s.eyes; *q++ = s.az; *q++ = s.el; *q++ = s.p_verg; *q++ = s.s_verg; *q++ = s.pupil_mm; *q++ = L->sw.near(); *q++ = float(L->sw.switches());
}
}
