#include "nf_gaze.h"
#include <algorithm>
#include <cmath>

namespace nf {
namespace {
constexpr float kSaccadeOn = 1.3f, kSaccadeOff = 0.8f;    // deg an eye moves between two of its own frames (33 ms)
constexpr float kNewPlace = 1.2f;                         // deg from the last fixation that make a new one
constexpr float kNewDepth = 0.25f;                        // dioptres of vergence that make a new one without a saccade
constexpr float kSizeJump = 0.06f;                         // share a pupil cannot change by from one frame to the next
constexpr float kSlipWalk = 0.05f;                        // mm per root second the frame may creep
constexpr int64_t kBlinkMax = 500000, kPairMax = 60000, kOneEye = 130000;   // us
}  // namespace

void GazeEstimator::setCal(const GazeCal& c) { cal_ = c; reset(); }
void GazeEstimator::reset() {
  const uint32_t n = s_.fixations; s_ = GazeState(); s_.fixations = n; e_[0] = e_[1] = Eye(); slip_.reset(); t_slip_ = 0; strange_ = 0; off_ = 0; var_ = 0.01f;
}

void GazeEstimator::grid() {
  float par[2]; s_.par_p = s_.eyes == 3 ? std::max(0.f, std::min(4.f, s_.p_verg)) : 0;
  gridOf(cal_, {s_.az, s_.el}, s_.eyes, s_.par_p, s_.col, s_.row, par); s_.par_col = par[0]; s_.par_row = par[1];
}

void GazeEstimator::fixate(bool fresh) {
  if (fresh) { ++s_.fixations; az_fix_ = s_.az; el_fix_ = s_.el; }
  s_.event = GazeEvent::kFixation;
}

const GazeState& GazeEstimator::push(bool right, int64_t t, const EyeObs& o) {
  Eye &e = e_[right], &f = e_[!right];
  s_.t_us = t; e.t = t; const bool was = e.ok; e.ok = false;
  if (o.valid) {
    // The slip may have crept since the last frame. Never believe it to better than 0.03 mm: model errors are not noise.
    const float dt = t_slip_ ? std::min(1.f, float(t - t_slip_) * 1e-6f) : 0, q = kSlipWalk * kSlipWalk * dt; t_slip_ = t;
    for (int i : {0, 3, 5}) slip_.P[i] = std::max(slip_.P[i] + q, 0.0009f);
    SlipState next = slip_; const EyeFix x = solveEye(cal_, right, sampleOf(o), next); s_.misfit = x.misfit;
    // An ellipse fitted to the wrong edge has the wrong size. The pupil itself takes far longer to change: skip such a frame,
    // unless it insists.
    if (x.ok && e.good >= 4 && std::fabs(x.pupil_mm - e.pupil) > kSizeJump * e.pupil && ++e.odd < 4) { if (t - e.t_ok < kPairMax) { e.ok = was; return s_; } }
    else if (e.odd >= 4) { e.pupil = x.pupil_mm; e.odd = 0; } else e.odd = 0;
    if (x.ok && x.misfit < 3) {
      slip_ = next; strange_ = 0;
      e.move = e.t_ok && t - e.t_ok < kPairMax ? std::hypot(x.a.az - e.a.az, x.a.el - e.a.el) : 0;
      e.a = x.a; e.ok = true; e.t_ok = t; e.pupil += (e.good ? 0.2f : 1.f) * (x.pupil_mm - e.pupil);
    } else if (++strange_ > 12) { slip_.reset(1.0f); strange_ = 0; }     // clean pictures that no gaze explains: the frame moved
  }
  if (e.ok) { e.bad = 0; if (e.good < 255) ++e.good; } else { e.good = 0; if (e.bad < 255) ++e.bad; }
  const bool here = e.ok && e.good >= 2, there = f.ok && f.good >= 2 && t - f.t < kPairMax;   // first frame after a blink: lid still in the way
  s_.eyes = uint8_t((right ? there : here) | (right ? here : there) << 1);
  for (int i = 0; i < 3; ++i) s_.slip[i] = slip_.s[i];

  if (!s_.eyes) {
    const int64_t gone = t - std::max(e.t_ok, f.t_ok);
    s_.event = (e.t_ok || f.t_ok) && gone < kBlinkMax ? GazeEvent::kBlink : GazeEvent::kLost;
    s_.fix_frames = 0; s_.s_verg = 9; return s_;
  }
  const bool both = s_.eyes == 3;
  if (!both) {                                                          // one eye missing for a moment is how a blink begins
    const Eye& g = here ? f : e;
    if (g.t_ok && t - g.t_ok < kOneEye) { s_.event = GazeEvent::kBlink; s_.fix_frames = 0; return s_; }
  }
  const Eye &L = e_[0], &R = e_[1], &one = here ? e : f;
  const float az = both ? 0.5f * (L.a.az + R.a.az) : one.a.az, el = both ? 0.5f * (L.a.el + R.a.el) : one.a.el;
  s_.pupil_mm = both ? 0.5f * (L.pupil + R.pupil) : one.pupil;

  const float move = std::max(here ? e.move : 0.f, there ? f.move : 0.f);
  if (move > (s_.event == GazeEvent::kSaccade ? kSaccadeOff : kSaccadeOn)) {
    s_.event = GazeEvent::kSaccade; s_.fix_frames = 0; s_.az = az; s_.el = el; s_.s_verg = 9; grid(); return s_;
  }
  const bool landed = s_.event != GazeEvent::kFixation;
  const uint16_t n = s_.fix_frames = uint16_t(std::min(s_.fix_frames + 1, 60000));
  const float k = std::max(1.f / n, 0.25f);
  s_.az = n == 1 ? az : s_.az + k * (az - s_.az); s_.el = n == 1 ? el : s_.el + k * (el - s_.el);
  if (both) {
    const float p = vergence(cal_, L.a, R.a);
    if (n == 1) { s_.p_verg = fast_ = p; off_ = 0; }
    else {
      const float d = p - s_.p_verg; if (n > 4) var_ += 0.02f * (std::min(d * d, 0.25f) - var_);
      fast_ += 0.4f * (p - fast_); s_.p_verg += std::max(1.f / n, 0.06f) * d;
      // The eyes can also change distance without a saccade, along one line of sight
      if (std::fabs(fast_ - s_.p_verg) > std::max(kNewDepth, 1.5f * std::sqrt(var_)) && n > 4) { if (++off_ >= 3) { s_.p_verg = fast_; s_.fix_frames = 1; off_ = 0; p_fix_ = fast_; fixate(true); } }
      else off_ = 0;
    }
    const float bias = cal_.points ? 0.12f : 0.6f;                     // what averaging cannot remove: model error, or an unknown wearer
    s_.s_verg = std::sqrt(var_ / std::min<int>(n, 16) + bias * bias);
  } else s_.s_verg = 9;
  grid();
  if (landed) {
    const bool fresh = std::hypot(s_.az - az_fix_, s_.el - el_fix_) > kNewPlace || (both && std::fabs(s_.p_verg - p_fix_) > 0.20f) || !s_.fixations;
    if (both) p_fix_ = s_.p_verg;
    fixate(fresh);
  }
  if (s_.fix_frames > 4) { az_fix_ = s_.az; el_fix_ = s_.el; if (both) p_fix_ = s_.p_verg; }      // compare the next landing with the settled values
  return s_;
}

}  // namespace nf
