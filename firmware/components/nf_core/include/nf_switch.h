// Near Far, Rev B: one switched lens power. On means near (distance prescription plus the add), off means far. Off is also what
// a flat battery gives.
//   The thresholds leave a gap on purpose: a laptop stands in it, and there the lens keeps the state it had. See docs/two_state.md.
// No platform code: test_core.cpp and sim/two_state.cpp run this very class.
#pragma once
#include <cstdint>

namespace nf {

struct SwitchCfg {
  float near_d = 1.667f;            // demand above this (closer than 60 cm): near
  float far_d = 1.25f;              // demand below this (beyond 80 cm): far
  float hold_ms = 250;              // two switches are at least this far apart, so that doubt cannot flicker
};

class NearSwitch {
 public:
  explicit NearSwitch(const SwitchCfg& c = SwitchCfg()) : cfg_(c) {}
  SwitchCfg& cfg() { return cfg_; }
  // demand: what the focus controller asks for, dioptres. It already waits for a confirmed look and glides to far when the
  // eyes are lost, so this only has to decide between two states. Returns true when the state changed
  bool update(int64_t t_us, float demand) {
    const int8_t z = zone(demand);
    if (by_hand_) {                                        // the wearer flipped it: that holds until he looks into another zone
      if (z == hand_zone_ || z == 0) return false;
      by_hand_ = false;
    }
    const bool want = z > 0 ? true : z < 0 ? false : near_;
    if (want == near_ || (t_ && t_us - t_ < int64_t(cfg_.hold_ms * 1000))) return false;
    near_ = want; t_ = t_us; ++n_;
    return true;
  }
  void flip(int64_t t_us, float demand) { near_ = !near_; by_hand_ = true; hand_zone_ = zone(demand); t_ = t_us; ++n_; }
  void reset() { by_hand_ = false; t_ = 0; }               // the next update decides afresh, starting from the state it has
  bool near() const { return near_; }
  bool byHand() const { return by_hand_; }
  uint32_t switches() const { return n_; }

 private:
  int8_t zone(float d) const { return d > cfg_.near_d ? 1 : d < cfg_.far_d ? -1 : 0; }   // NaN: in between, nothing changes
  SwitchCfg cfg_;
  bool near_ = false, by_hand_ = false;
  int8_t hand_zone_ = 0;
  int64_t t_ = 0;
  uint32_t n_ = 0;
};

}  // namespace nf
