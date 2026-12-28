// Near Far: decides when the lenses move. Snaps on a confirmed refixation, holds still through blinks and jitter,
// goes back to distance when nothing has been tracked for a while (walking with near focus is a hazard).
#pragma once
#include <cstdint>
#include "nf_fusion.h"
#include "nf_gaze.h"

namespace nf {

struct FocusCfg {
  float far_d = 0.0f;               // lens power for distance, dioptres (user trim)
  float max_add = 2.5f;             // user add limit
  float gain = 1.0f;                // 1 = full correction, 0.6 = wearer still accommodates 40 %
  float move_d = 0.20f;             // a new fixation moves the lens only when it is off by more than this
  float creep_d = 0.12f;            // inside one fixation, a steady error above this is trimmed out after creep_ms
  float creep_ms = 600;
  float snap_ms = 32;               // the new demand must hold this long before the first move
  float dwell_ms = 150;             // same, when only one sensor supports the demand
  float safe_ms = 1500;             // nothing tracked for this long: glide to far
  float glide_d_s = 1.5f;           // dioptres per second of that glide
  // kList chain
  float ema_alpha = 0.25f, list_deadband = 0.20f, list_dwell_ms = 150;
  bool  list_safe = false;          // true: the glide to far works in kList too. The list has none, so comparisons leave it off
};

enum class FocusState : uint8_t { kHold = 0, kPending = 1, kSnap = 2, kTrim = 3, kSafe = 4 };

struct FocusOut {
  float lens_d = 0;                 // lens power to command, dioptres
  FocusState state = FocusState::kHold;
  bool  changed = false;            // lens_d is new in this call
  uint32_t moves = 0;               // commanded refocuses so far
};

class FocusController {
 public:
  explicit FocusController(const FocusCfg& c = FocusCfg()) : cfg_(c) {}
  FocusCfg& cfg() { return cfg_; }
  void setMode(FuseMode m) { mode_ = m; reset(); }
  void reset();
  // Call after every eye frame, and at least every 50 ms when the cameras are off so the safety glide runs.
  const FocusOut& update(int64_t t_us, const GazeState& g, const FusionOut& f);
  const FocusOut& out() const { return o_; }
  float target(float demand_d) const;   // user gain, limits and far trim applied

 private:
  void ours(int64_t t, const GazeState& g, const FusionOut& f);
  void list(int64_t t, const GazeState& g, const FusionOut& f);
  void command(float d, FocusState s);
  FocusCfg cfg_;
  FuseMode mode_ = FuseMode::kAssociate;
  FocusOut o_;
  int64_t t_ = 0, t_seen_ = 0, t_pend_ = 0, t_creep_ = 0;
  float pend_ = 0, ema_ = 0;
  uint32_t fix_ = 0;
  bool has_ema_ = false, open_ = true;      // open_: this fixation has not been answered yet
};

}  // namespace nf
