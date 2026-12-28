#include "nf_focus.h"
#include <algorithm>
#include <cmath>

namespace nf {

float FocusController::target(float d) const { return cfg_.far_d + std::max(0.f, std::min(cfg_.max_add, cfg_.gain * d)); }
void FocusController::reset() { const float d = o_.lens_d; const uint32_t m = o_.moves; o_ = FocusOut(); o_.lens_d = d; o_.moves = m; t_ = t_seen_ = t_pend_ = t_creep_ = 0; has_ema_ = false; open_ = true; }
void FocusController::command(float d, FocusState s) { o_.lens_d = d; o_.state = s; o_.changed = true; ++o_.moves; }

const FocusOut& FocusController::update(int64_t t, const GazeState& g, const FusionOut& f) {
  o_.changed = false; if (!t_) t_ = t_seen_ = t;
  const float dt = float(t - t_) * 1e-6f; t_ = t;
  if (f.valid && g.usable()) t_seen_ = t;
  const bool as_listed = mode_ == FuseMode::kList && !cfg_.list_safe;
  if (as_listed) { list(t, g, f); return o_; }                               // the list freezes when it loses the eyes, for ever
  if (t - t_seen_ > int64_t(cfg_.safe_ms * 1000)) {                          // near focus with nobody watching: back to distance
    const float d = target(0);
    if (std::fabs(o_.lens_d - d) > 0.005f) { const float s = cfg_.glide_d_s * std::min(dt, 0.1f); if (o_.state != FocusState::kSafe) ++o_.moves; o_.lens_d += std::max(-s, std::min(s, d - o_.lens_d)); o_.changed = true; }
    o_.state = FocusState::kSafe; open_ = true; t_pend_ = 0; has_ema_ = false; return o_;
  }
  if (mode_ == FuseMode::kList) list(t, g, f); else ours(t, g, f);
  return o_;
}

void FocusController::ours(int64_t t, const GazeState& g, const FusionOut& f) {
  if (g.fixations != fix_) { fix_ = g.fixations; open_ = true; t_pend_ = t_creep_ = 0; }
  if (!f.valid || !g.usable()) { o_.state = FocusState::kHold; t_creep_ = 0; if (g.event == GazeEvent::kSaccade) t_pend_ = 0; return; }   // blinks and saccades: stay put
  const float want = target(f.add_d), e = want - o_.lens_d;
  if (open_ || std::fabs(e) > 1.5f * cfg_.move_d) {
    // A new place, or the thing looked at has moved: answer once, as soon as the demand has held still for a moment
    if (std::fabs(e) <= cfg_.move_d) { t_pend_ = 0; if (g.fix_frames > 8) open_ = false; o_.state = FocusState::kHold; }
    else {
      if (!t_pend_ || std::fabs(want - pend_) > 0.25f) { t_pend_ = t; pend_ = want; }
      pend_ += 0.3f * (want - pend_); o_.state = FocusState::kPending;
      const float need = !open_ ? 2 * cfg_.dwell_ms : f.source == kSrcBoth ? cfg_.snap_ms : cfg_.dwell_ms;
      if (float(t - t_pend_) >= need * 1000 - 500) { command(want, FocusState::kSnap); open_ = false; t_pend_ = t_creep_ = 0; }
    }
    return;
  }
  t_pend_ = 0;
  if (std::fabs(e) > cfg_.creep_d) {                                         // inside a fixation small steady errors are trimmed, slowly
    if (!t_creep_) { t_creep_ = t; pend_ = want; }
    pend_ += 0.05f * (want - pend_);
    if (t - t_creep_ > int64_t(cfg_.creep_ms * 1000)) { command(pend_, FocusState::kTrim); t_creep_ = 0; return; }
  } else t_creep_ = 0;
  o_.state = FocusState::kHold;
}

// EMA with alpha 0.25 at 30 Hz (the list's own frame rate), 0.20 D deadband, 150 ms dwell
void FocusController::list(int64_t t, const GazeState& g, const FusionOut& f) {
  o_.state = FocusState::kHold;
  if (!f.valid || !g.usable() || t - t_creep_ < 30000) return;
  t_creep_ = t; const float want = target(f.add_d);
  ema_ = has_ema_ ? ema_ + cfg_.ema_alpha * (want - ema_) : want; has_ema_ = true;
  if (std::fabs(ema_ - o_.lens_d) <= cfg_.list_deadband) { t_pend_ = 0; return; }
  if (!t_pend_) t_pend_ = t;
  o_.state = FocusState::kPending;
  if (t - t_pend_ >= int64_t(cfg_.list_dwell_ms * 1000)) { command(ema_, FocusState::kSnap); t_pend_ = 0; }
}

}  // namespace nf
