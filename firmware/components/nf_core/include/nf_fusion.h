// Near Far: which distance is the wearer looking at? Vergence says roughly how far, the depth grid says exactly how far
// a few candidate surfaces are. Fusion picks the candidate that both agree on, instead of averaging two different objects.
#pragma once
#include <cstdint>
#include "nf_gaze.h"

namespace nf {

// One VL53L5CX frame, 8x8, up to 2 targets per cell. Row 0 = top. Column 0 = wearer's right, so col grows with az+.
struct TofFrame {
  int64_t  t_us = 0;
  uint16_t mm[64][2] = {};
  uint8_t  ok[64][2] = {};          // 0 = no target, 1 = range status 5 (sure), 2 = status 6 or 9 (usable, half the weight)
};

enum class FuseMode : uint8_t {
  kAssociate = 0,                   // ours
  kList = 1                         // the rule from the V2 list, kept for comparison
};
enum FuseSource : uint8_t { kSrcNone = 0, kSrcVergence = 1, kSrcDepth = 2, kSrcBoth = 3, kSrcHold = 4 };

struct FusionIn {
  int64_t t_us = 0;
  GazeState gaze;
  const TofFrame* tof = nullptr;    // newest depth frame, may be old or null
};

struct FusionOut {
  int64_t t_us = 0;
  bool    valid = false;            // false: nothing to act on, add_d repeats the last good value
  float   add_d = 0;                // focus demand, dioptres = 1 / distance
  float   sigma_d = 9;              // its 1-sigma
  uint8_t source = kSrcNone;        // FuseSource
  float   p_verg = 0;               // vergence after the learned bias is removed
  float   p_tof = 0;                // depth candidate in use, 0 when none
  float   slip_bias = 0;            // vergence bias learned from the depth sensor, dioptres
  uint8_t cell = 255;               // grid cell that supplied p_tof, 255 = none
  uint8_t cands = 0;                // distinct surfaces near the gaze point
};

struct FusionCfg {
  FuseMode mode = FuseMode::kAssociate;
  float radius = 1.3f;              // cells around the gaze point that may hold the target
  float tof_max_age_ms = 220;       // 15 Hz sensor: three missed frames
  float gate = 3.0f;                // sigma: vergence and depth describe the same object
  float bias_limit = 0.8f;          // dioptres. The re-zero can never move further than this (twice this before the first calibration)
  float bias_solo = 0.20f;          // ...and only this far on evidence from a single depth (it could be a window)
  float bias_step = 0.10f;          // dioptres per fixation, fastest learning
  bool  learn = true;
};

class Fusion {
 public:
  explicit Fusion(const FusionCfg& c = FusionCfg()) : cfg_(c) {}
  FusionCfg& cfg() { return cfg_; }
  void setMode(FuseMode m) { cfg_.mode = m; reset(); }
  void reset();                     // forgets everything but the learned bias
  void setBias(float d) { b0_ = anchor_ = d; b1_ = 0; n_ = 0; }   // restore from flash, or 0 after a calibration
  float bias() const { return b0_; }
  // Surfaces near the gaze point, nearest first. For the display and the tests
  struct Cand { float p, s, w; uint8_t cell; };                 // dioptres, sigma, weight, main cell
  int  candidates(const TofFrame& f, const GazeState& g, Cand* c, int max) const;
  const FusionOut& update(const FusionIn& in);   // call after every eye frame
  const FusionOut& out() const { return o_; }

 private:
  struct Look { float r, p, pupil; };     // one steady fixation on one clear surface: vergence minus depth, depth, pupil size
  void associate(const FusionIn& in);
  void list(const FusionIn& in);
  void learn(const GazeState& g, const Cand& c);
  FusionCfg cfg_;
  FusionOut o_;
  float b0_ = 0, b1_ = 0, anchor_ = 0;    // vergence bias, its slope per mm of pupil, last value confirmed at two depths
  float limit_ = 0.8f;                    // bias_limit, doubled while there is no calibration
  float held_p_ = -1;                     // surface chosen in this fixation
  uint32_t fix_ = 0, learned_fix_ = 0;
  static constexpr int kLooks = 16;
  Look look_[kLooks];
  int n_ = 0;
};

// Finds a hand-held calibration target: the nearest compact surface in the grid. False when there is none in [min,max].
bool locateTarget(const TofFrame& f, float min_mm, float max_mm, float& col, float& row, float& mm);

}  // namespace nf
