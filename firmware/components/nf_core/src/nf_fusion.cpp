#include "nf_fusion.h"
#include <algorithm>
#include <cmath>
#include "nf_linalg.h"

namespace nf {
namespace {
constexpr float kPupilRef = 4.0f;
inline float dioptresOf(uint16_t mm) { return 1000.f / (mm + 16.f); }        // the sensor sits 16 mm in front of the eyes
inline float sigmaOf(float p) { return 0.03f + 0.04f * p; }                  // VL53L5CX: about 4 % of range
}  // namespace

void Fusion::reset() { o_ = FusionOut(); held_p_ = -1; fix_ = 0; }

// Every target in the cells around the gaze point, grouped into surfaces. Nearest surface first.
int Fusion::candidates(const TofFrame& f, const GazeState& g, Cand* out, int max) const {
  Cand t[32]; int n = 0; const float R2 = cfg_.radius * cfg_.radius;
  for (int i = 0; i < 64; ++i) for (int k = 0; k < 2; ++k) if (f.ok[i][k] && f.mm[i][k] > 40 && n < 32) {
    // Where the gaze would cross the grid if this were the thing looked at
    const float p = dioptresOf(f.mm[i][k]), dc = (i & 7) - g.col - g.par_col * (p - g.par_p), dr = (i >> 3) - g.row - g.par_row * (p - g.par_p), d2 = dc * dc + dr * dr;
    if (d2 < R2) t[n++] = {p, sigmaOf(p), std::exp(-d2 / (2 * 0.7f * 0.7f)) * (f.ok[i][k] == 1 ? 1.f : 0.5f), uint8_t(i)};
  }
  std::sort(t, t + n, [](const Cand& a, const Cand& b) { return a.p > b.p; });
  int m = 0; float best = 0;
  for (int i = 0; i < n; ++i) {
    Cand* g = m ? &out[m - 1] : nullptr;
    if (g && g->p - t[i].p < 2.5f * t[i].s) {                                // same surface: weighted mean, keep the strongest cell
      const float w = g->w + t[i].w; g->p += (t[i].p - g->p) * t[i].w / w; if (t[i].w > best) { best = t[i].w; g->cell = t[i].cell; } g->w = w;
    } else if (m < max) { out[m++] = t[i]; best = t[i].w; }
  }
  return m;
}

namespace {
// Weight of the cells around the gaze point that see nothing, to compare with the weight of those that do
float emptyAt(const TofFrame& f, const GazeState& g) {
  float w = 0;
  for (int i = 0; i < 64; ++i) if (!f.ok[i][0] && !f.ok[i][1]) { const float dc = (i & 7) - g.col + g.par_col * g.par_p, dr = (i >> 3) - g.row + g.par_row * g.par_p, d2 = dc * dc + dr * dr; if (d2 < 1.7f) w += std::exp(-d2 / (2 * 0.7f * 0.7f)); }
  return w;
}
}  // namespace

const FusionOut& Fusion::update(const FusionIn& in) {
  if (cfg_.mode == FuseMode::kList) list(in); else associate(in);
  o_.t_us = in.t_us; return o_;
}

void Fusion::associate(const FusionIn& in) {
  const GazeState& g = in.gaze;
  limit_ = cfg_.bias_limit * (g.s_verg > 0.4f && g.s_verg < 5 ? 2.f : 1.f);     // never calibrated: the wearer's own offset can be large
  const float bias = std::max(-limit_, std::min(limit_, b0_ + b1_ * (g.pupil_mm - kPupilRef)));
  o_.slip_bias = bias; o_.cands = 0;
  if (!g.usable()) { o_.valid = false; o_.source = kSrcHold; o_.cell = 255; return; }   // blink, saccade, nothing tracked: say nothing new
  if (g.fixations != fix_) { fix_ = g.fixations; held_p_ = -1; }
  const bool eyes2 = g.eyes == 3 && g.s_verg < 5; const float pv = g.p_verg - bias, sv = g.s_verg;
  o_.p_verg = eyes2 ? pv : 0; o_.p_tof = 0; o_.cell = 255;

  Cand c[8]; int n = 0; float total = 0;
  const bool fresh = in.tof && in.t_us - in.tof->t_us < int64_t(cfg_.tof_max_age_ms * 1000);
  if (fresh) n = candidates(*in.tof, g, c, 8);
  for (int i = 0; i < n; ++i) total += c[i].w;
  o_.cands = uint8_t(n);

  // Which surface explains the vergence best? Being near the gaze point helps, being the one already in use helps a little.
  int bi = -1; float bs = -1e9f, bz = 99;
  for (int i = 0; i < n; ++i) {
    const float z = eyes2 ? (pv - c[i].p) / std::sqrt(sv * sv + c[i].s * c[i].s) : 0;
    const float s = -0.5f * z * z + std::log(c[i].w / total) + (held_p_ >= 0 && std::fabs(held_p_ - c[i].p) < 3 * c[i].s ? 1.f : 0.f);
    if (s > bs) { bs = s; bi = i; bz = std::fabs(z); }
  }
  auto use = [&](float p, float s, uint8_t src) { o_.valid = true; o_.add_d = std::max(0.f, std::min(4.f, p)); o_.sigma_d = s; o_.source = src; };
  if (bi >= 0 && eyes2 && bz < cfg_.gate) {                                  // both agree: weighted by how good each one is
    const float wv = 1 / (sv * sv), wt = 1 / (c[bi].s * c[bi].s); held_p_ = c[bi].p; o_.p_tof = c[bi].p; o_.cell = c[bi].cell;
    use((pv * wv + c[bi].p * wt) / (wv + wt), 1 / std::sqrt(wv + wt), kSrcBoth);
  } else if (eyes2) {
    // No surface where the eyes converge: a thin object the grid does not resolve, glass in front of a far view, sky, sun,
    // or a gaze outside the grid. The eyes decide. With an empty grid and nearly parallel eyes it is simply far away.
    const bool far = fresh && !n && pv < 2.5f * sv; use(far ? 0.3f * std::max(0.f, pv) : pv, sv, kSrcVergence); held_p_ = -1;
  } else if (fresh && emptyAt(*in.tof, g) > total) {
    use(0.2f, 0.4f, kSrcDepth); held_p_ = -1;                                // one eye, and nothing within the sensor's range: far is the safe guess
  } else if (bi >= 0 && c[bi].w > 0.55f * total) {                           // one eye: direction only, so the scene must be unambiguous
    held_p_ = c[bi].p; o_.p_tof = c[bi].p; o_.cell = c[bi].cell; use(c[bi].p, c[bi].s + 0.1f, kSrcDepth);
  } else { o_.valid = false; o_.source = kSrcHold; }

  // Steady gaze, both eyes, one surface all around the gaze point: a chance to check the vergence against the depth sensor
  if (cfg_.learn && eyes2 && fresh && g.fix_frames >= 15 && g.fixations != learned_fix_ && n == 1 && total > 1.2f) { learned_fix_ = g.fixations; learn(g, c[0]); }
}

// The bias is what stays the same whatever the distance. A window, or a view past a near object, also makes vergence and
// depth disagree, but then the difference changes with the depth of what is in front. So: a robust fit over the last looks,
// and full trust only when near and far looks tell the same story. Otherwise it may move by bias_solo at most.
void Fusion::learn(const GazeState& g, const Cand& c) {
  const float r = g.p_verg - c.p; if (std::fabs(r) > limit_ + 0.4f) return;
  for (int i = std::min(n_, kLooks - 1); i > 0; --i) look_[i] = look_[i - 1];
  look_[0] = {r, c.p, g.pupil_mm}; n_ = std::min(n_ + 1, kLooks); if (n_ < 4) return;
  float v[kLooks]; for (int i = 0; i < n_; ++i) v[i] = look_[i].r;
  std::nth_element(v, v + n_ / 2, v + n_); float b[2] = {v[n_ / 2], 0};
  float w[kLooks]; int in = 0;
  for (int it = 0; it < 3; ++it) {                                           // offset and pupil slope, outliers fade out
    float M[2][3] = {{4.f, 0, 0}, {0, 100.f, 0}}; in = 0;                    // priors: 0 +- 0.5 D, 0 +- 0.1 D per mm, for looks good to 0.2 D (weights / 25)
    for (int i = 0; i < n_; ++i) {
      const float x = look_[i].pupil - kPupilRef, e = (look_[i].r - b[0] - b[1] * x) / 0.35f; w[i] = std::fabs(e) < 1 ? (1 - e * e) * (1 - e * e) * 25 : 0; in += w[i] > 6;
      M[0][0] += w[i]; M[0][1] += w[i] * x; M[1][0] += w[i] * x; M[1][1] += w[i] * x * x; M[0][2] += w[i] * look_[i].r; M[1][2] += w[i] * x * look_[i].r;
    }
    if (!solve<2>(M, b)) return;
  }
  if (in < 4 || in * 2 < n_) return;                                         // no clear majority
  float s[2] = {}; int k[2] = {};                                            // residual of the near and of the far looks, on their own
  for (int i = 0; i < n_; ++i) if (std::fabs(look_[i].r - b[0] - b[1] * (look_[i].pupil - kPupilRef)) < 0.6f) { const int q = look_[i].p > 1.2f; s[q] += look_[i].r; ++k[q]; }
  const bool two = k[0] >= 2 && k[1] >= 2 && std::fabs(s[0] / k[0] - s[1] / k[1]) < 0.25f;
  float goal = two ? b[0] : std::max(anchor_ - cfg_.bias_solo, std::min(anchor_ + cfg_.bias_solo, b[0]));
  goal = std::max(-limit_, std::min(limit_, goal));
  b0_ += std::max(-cfg_.bias_step, std::min(cfg_.bias_step, 0.4f * (goal - b0_)));
  if (two) { anchor_ = b0_; b1_ += 0.3f * (std::max(-0.3f, std::min(0.3f, b[1])) - b1_); }
}

// The V2 list, section 5, word for word where it has words:
//   P_tof = 1 / clamp(median of the valid readings in the 2x2 cells around the gaze point, 0.25 m, 2.5 m)
//   P_verg > 1.5 and they disagree sharply:  0.7 P_verg + 0.3 P_tof
//   P_verg <= 1.5:                           0.15 P_verg + 0.85 P_tof
// Not said: P_verg > 1.5 and they agree (we take 0.5 / 0.5), what "sharply" is (0.5 D), and an empty 2x2 patch (vergence alone).
void Fusion::list(const FusionIn& in) {
  const GazeState& g = in.gaze; o_.slip_bias = 0; o_.cands = 0; o_.cell = 255;
  if (!g.usable() || g.eyes != 3) { o_.valid = false; o_.source = kSrcHold; return; }   // "freeze the last valid focus state"
  const float pv = g.p_verg; float v[4]; int n = 0; const int r0 = int(std::floor(g.row)), c0 = int(std::floor(g.col));
  if (in.tof) for (int r = r0; r <= r0 + 1; ++r) for (int c = c0; c <= c0 + 1; ++c) if (r >= 0 && r < 8 && c >= 0 && c < 8 && in.tof->ok[r * 8 + c][0]) v[n++] = in.tof->mm[r * 8 + c][0] * 0.001f;
  for (int i = 1; i < n; ++i) for (int j = i; j > 0 && v[j] < v[j - 1]; --j) std::swap(v[j], v[j - 1]);
  const float d = n ? (n & 1 ? v[n / 2] : 0.5f * (v[n / 2 - 1] + v[n / 2])) : 0, pt = n ? 1 / std::max(0.25f, std::min(2.5f, d)) : 0;
  float p = pv;
  if (n) p = pv > 1.5f ? (std::fabs(pv - pt) > 0.5f ? 0.7f * pv + 0.3f * pt : 0.5f * (pv + pt)) : 0.15f * pv + 0.85f * pt;
  o_.valid = true; o_.p_verg = pv; o_.p_tof = pt; o_.add_d = std::max(0.f, p); o_.sigma_d = g.s_verg; o_.source = n ? kSrcBoth : kSrcVergence;
  if (n) o_.cell = uint8_t(std::max(0, std::min(7, r0)) * 8 + std::max(0, std::min(7, c0)));
}

// Nearest surface in [min, max] mm, as the centroid of the cells that belong to it. A hand and forearm spread over many
// cells: the top of the blob is what the wearer looks at, so only the nearest 8 % of the depth counts.
bool locateTarget(const TofFrame& f, float lo, float hi, float& col, float& row, float& mm) {
  float best = 1e9f;
  for (int i = 0; i < 64; ++i) for (int k = 0; k < 2; ++k) if (f.ok[i][k] == 1 && f.mm[i][k] >= lo && f.mm[i][k] <= hi) best = std::min<float>(best, f.mm[i][k]);
  if (best > hi) return false;
  float w = 0, x = 0, y = 0, z = 0; int n = 0;
  for (int i = 0; i < 64; ++i) for (int k = 0; k < 2; ++k) if (f.ok[i][k] && f.mm[i][k] >= lo && f.mm[i][k] <= 1.08f * best + 10) { const float q = f.ok[i][k] == 1 ? 1 : 0.5f; w += q; x += q * (i & 7); y += q * (i >> 3); z += q * f.mm[i][k]; ++n; break; }
  if (n > 12) return false;                                                  // a wall or a table, not a hand-held target
  col = x / w; row = y / w; mm = z / w; return true;
}

}  // namespace nf
