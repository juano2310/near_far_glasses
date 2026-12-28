#include "nf_motion.h"
#include <algorithm>
#include <cmath>

namespace nf {
namespace {
constexpr double kQ32 = 4294967296.0;
uint32_t q32(double x) { return uint32_t(std::min(std::max(x * kQ32, 1.0), kQ32 - 1)); }
}  // namespace

int32_t Axis::us(float mm) const { return int32_t(std::lround(mm / c_.ustep_mm())); }

void Axis::setSpeed(float pps) { vmax_ = q32(std::min(0.98, double(pps) * c_.micro / c_.tick_hz)); }

void Axis::configure(const AxisCfg& c) {
  c_ = c; if (!c_.micro) c_.micro = 8;
  v_ = 0; phase_ = 0; homed_ = stall_ = fault_ = false; h_ = H::kIdle; bad_since_ = 0;
  vmin_ = q32(double(c_.pps_start) * c_.micro / c_.tick_hz);
  acc_ = q32(double(c_.pps_s) * c_.micro / (double(c_.tick_hz) * c_.tick_hz));
  inv2a_ = uint32_t(kQ32 / (2.0 * acc_)) + 1;           // rounded up: brake a step early rather than late
  setSpeed(c_.pps_max);
  backlash_ = us(c_.backlash_mm); slack_ = 0; lo_ = us(c_.min_mm); hi_ = us(c_.max_mm); pos_ = 0; want_ = 0; raw(0);
}

// One timer tick. The position changes exactly when a pulse leaves, so it cannot drift from what the motor was told.
// Retargeting needs nothing special: every tick asks "can I still stop in time?" and speeds up or brakes.
Axis::Pulse Axis::tick() {
  const int32_t togo = target_.load(std::memory_order_relaxed) - pos_;
  const uint32_t top = vmax_, slow = vmin_ < top ? vmin_ : top;      // homing creeps below the start speed
  uint32_t v = v_;
  if (v == 0) {
    if (togo == 0) return {false, dir_ != c_.invert};
    dir_ = togo > 0; v = slow; phase_ = 0;
  }
  // Pulses left in this direction, with the backlash still to cross. Zero or less: the target is behind, brake and turn.
  int32_t left = dir_ ? togo : -togo; if (left > 0) left += dir_ ? backlash_ - slack_ : slack_;
  if (left <= 0 && v <= slow) { v_ = 0; return {false, dir_ != c_.invert}; }
  const uint32_t v2 = uint32_t((uint64_t(v) * v) >> 32), brake = uint32_t((uint64_t(v2) * inv2a_) >> 32) + 1;
  if (left <= int32_t(brake)) v = v > slow + acc_ ? v - acc_ : slow;
  else if (v < top) v = top - v > acc_ ? v + acc_ : top;
  else if (v - top > acc_) v -= acc_;                 // the limit was lowered while running
  v_ = v;
  const uint32_t p = phase_ + v; const bool step = p < phase_; phase_ = p;
  if (step) {
    if (dir_) { if (slack_ < backlash_) ++slack_; else pos_ = pos_ + 1; }
    else { if (slack_ > 0) --slack_; else pos_ = pos_ - 1; }
  }
  return {step, dir_ != c_.invert};
}

void Axis::moveSteps(int32_t u) { want_ = clamp(u); if (homed_ && h_ == H::kIdle) raw(want_); }
void Axis::moveTo(float mm) { moveSteps(us(mm)); }
void Axis::jog(int32_t u) { if (h_ != H::kIdle) return; const int32_t t = target_.load(std::memory_order_relaxed) + u; if (homed_) moveSteps(t); else raw(t); }
void Axis::stop() {
  h_ = H::kIdle; setSpeed(c_.pps_max);
  const uint32_t v = v_; const int32_t b = v ? int32_t((((uint64_t(v) * v) >> 32) * inv2a_) >> 32) + 2 : 0;
  want_ = pos_ + (dir_ ? b : -b); if (homed_) want_ = clamp(want_); raw(want_);
}
void Axis::setPosition(float mm) { if (v_ == 0) { pos_ = us(mm); want_ = pos_; raw(pos_); homed_ = true; fault_ = false; clearStall(); } }

// The hall switch only looks at the magnet every 27 to 75 ms, so where it switches depends on the speed. Three passes:
// a fast one to find the edge, a slow one to narrow it down, then small steps with a pause longer than its sample period.
// The edge is always crossed in the same direction (towards far), with the backlash taken up.
void Axis::home() {
  homed_ = stall_ = fault_ = false; bad_since_ = 0; h_from_ = pos_; h_t_ = 0; h_ = H::kLeave; setSpeed(c_.home_pps_fast);
}
void Axis::homed(int32_t edge) {
  // Called with the axis standing still: shift the scale so that the edge reads hall_mm
  pos_ = pos_ - edge + us(c_.hall_mm); raw(pos_); h_ = H::kIdle; homed_ = true; setSpeed(c_.pps_max); raw(want_ = clamp(want_));
}

void Axis::poll(int64_t t, bool on) {
  const float um = c_.ustep_mm(); const int32_t far = us(c_.home_travel_mm), gap = us(c_.hall_hyst_mm + 0.1f);
  const float creep = c_.home_mm_s / (um * c_.micro);   // full steps per second
  const int32_t fine = std::max<int32_t>(1, us(0.005f));
  const bool still = v_ == 0 && pos_ == target_.load(std::memory_order_relaxed), waited = t - h_t_ > int64_t(c_.hall_wait_ms * 1000);
  auto go = [&](H next, int32_t to) { h_ = next; h_from_ = pos_; h_t_ = t; raw(to); };
  if (h_ != H::kIdle && std::abs(pos_ - h_from_) >= far) {
    // A switch that never lets go sends the carriage all the way to near. Far is the safe place to give up in, so push it
    // back over the whole travel: at worst it leans on the far stop.
    const bool near_end = h_ == H::kLeave;
    stop(); homed_ = false; fault_ = true;
    if (near_end) raw(pos_ - far);
    return;
  }
  switch (h_) {
    case H::kIdle: {
      // Away from the edge the switch must agree with the position. If it does not for a while, steps were lost.
      if (!homed_) return;
      const float d = pos_ * um - c_.hall_mm; const bool wrong = d < -c_.hall_hyst_mm ? !on : d > c_.hall_hyst_mm ? on : false;
      if (!wrong) bad_since_ = 0; else if (!bad_since_) bad_since_ = t; else if (t - bad_since_ > 300000) stall_ = true;
      return;
    }
    case H::kLeave:                                     // get to the idle side of the edge first
      if (on) { if (still) go(H::kLeave, pos_ + far + 1); h_t_ = t; }
      else if (!h_t_) h_t_ = t;
      else if (waited || !still) go(H::kSeek, still ? pos_ - far - 1 : pos_ + gap);
      return;
    case H::kSeek:
      if (on) go(H::kBack, pos_ + gap); else if (still) raw(pos_ - far - 1);
      return;
    case H::kBack:                                      // clear the edge again, whatever the hysteresis turns out to be
      if (still && waited) { if (on) go(H::kBack, pos_ + gap); else { setSpeed(creep); go(H::kCreep, pos_ - 3 * gap); } }
      return;
    case H::kCreep:
      if (on) { h_edge_ = pos_; setSpeed(c_.home_pps_fast); go(H::kRetreat, pos_ + gap); } else if (still) { h_t_ = t; raw(pos_ - gap); }
      return;
    case H::kRetreat:                                   // the true edge lies within one sample period of travel above h_edge_
      if (still && waited) { if (on) go(H::kRetreat, pos_ + gap); else go(H::kApproach, h_edge_ + us(c_.home_mm_s * c_.hall_wait_ms * 1.3e-3f) + 2 * fine); }
      return;
    case H::kApproach:
      if (still) { h_ = H::kWait; h_t_ = t; }
      return;
    case H::kWait:
      if (on) { homed(pos_ + fine / 2); return; }
      if (waited) go(H::kApproach, pos_ - fine);
      return;
  }
}

AxisState Axis::state() const {
  return fault_ ? AxisState::kFault : h_ != H::kIdle ? AxisState::kHoming : !homed_ ? AxisState::kUnhomed : busy() ? AxisState::kMoving : AxisState::kReady;
}
float Axis::speedMmS() const { return float(v_ / kQ32 * c_.tick_hz) * c_.ustep_mm() * (dir_ ? 1 : -1); }
float Axis::moveTime(float mm) const {
  const float s = std::fabs(mm) / (c_.ustep_mm() * c_.micro), a = c_.pps_s, v0 = c_.pps_start, v1 = std::max(v0, std::min(c_.pps_max, 0.98f * c_.tick_hz / c_.micro)), ramp = (v1 * v1 - v0 * v0) / a;
  if (s >= ramp) return 2 * (v1 - v0) / a + (s - ramp) / v1;
  return 2 * (std::sqrt(v0 * v0 + a * s) - v0) / a;     // never reaches full speed
}

}  // namespace nf
